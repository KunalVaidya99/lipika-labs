"""Merge PII scorer shards into one baseline table.  [P] protected: fixed code, run by CI.

Usage: python eval/pii/report.py --results DIR --manifest data/eval/pii_dev/manifest.json \
           --out runs/baselines/pii/YYYY-MM-DD
Reads every *.json the scorer wrote (one per model x shard), merges per-document rows by model,
recomputes the summary with the scorer's own function, and writes results.json + table.md.
A model with a missing or failed shard is marked incomplete: its overall numbers are not shown in
the table (never averaged over the sets it has). Runs made with --limit are flagged as such. A model listed in eval/pii/labels.yaml with no
result at all is listed as missing; models in its `skipped` section are listed with the reason.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _scorer():
    spec = importlib.util.spec_from_file_location("pii_scorer", ROOT / "eval" / "scorers" / "pii.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sc = _scorer()


def merge(files: list[Path], expected_sets: set[str], cfg: dict, n_boot: int = 1000) -> dict:
    by_model: dict[str, dict] = defaultdict(lambda: {"rows": {}, "shards": set(), "seconds": 0.0, "info": {},
                                                    "suite_sha256": set(), "limited": False})
    summaries: dict[str, dict] = {}
    for f in files:
        r = json.loads(f.read_text(encoding="utf-8"))
        if r.get("aggregate_only") and "model" in r:  # hidden tests: one shard per model, summary only
            summaries[r["model"]] = r
            continue
        if "per_doc" not in r or "model" not in r:
            continue
        m = by_model[r["model"]]
        for row in r["per_doc"]:
            m["rows"].setdefault((row["set"], row["doc_id"]), row)  # a duplicate shard is counted once
        m["shards"] |= set(r["sets"].split(",")) if r["sets"] != "all" else set(expected_sets)
        m["seconds"] += r.get("seconds", 0.0)
        m["suite_sha256"].add(r.get("suite_sha256"))
        m["limited"] |= bool(r.get("limit"))
        m["info"] = {k: r.get(k) for k in ("params", "adapter", "device", "revision", "threshold",
                                          "aggregation", "model_note", "machine")}
    out = {}
    for name, m in sorted(by_model.items()):
        rows = list(m["rows"].values())
        complete = expected_sets <= m["shards"]
        missing = sorted(expected_sets - m["shards"])
        out[name] = {"complete": complete, "missing_sets": missing, "limited": m["limited"],
                     "suite_sha256": sorted(x for x in m["suite_sha256"] if x), **m["info"],
                     "docs": len(rows),
                     "docs_per_second": round(len(rows) / m["seconds"], 2) if m["seconds"] else None,
                     **sc.summarise(rows, cfg["high_risk"], cfg["labels"], n_boot)}
    for name, r in sorted(summaries.items()):
        if name in out:
            continue
        shards = set(r["sets"].split(",")) if r["sets"] != "all" else set(expected_sets)
        out[name] = {k: v for k, v in r.items() if k not in ("model", "sets", "limit", "seconds",
                                                             "docs_scored", "suite_sha256", "aggregate_only")}
        out[name].update({"complete": expected_sets <= shards, "missing_sets": sorted(expected_sets - shards),
                          "limited": bool(r.get("limit")), "suite_sha256": [r.get("suite_sha256")],
                          "docs": r.get("docs_scored"), "aggregate_only": True})
    return dict(sorted(out.items()))


def _f(x) -> str:
    return "–" if x is None else f"{x:.3f}"


DEV_SETS = {"indicpiidetx": "IndicPIIDetX", "indiapii": "IndiaPII", "ylemis": "Ylemis"}


def table(results: dict, cfg: dict, sets: dict | None = None) -> str:
    sets = DEV_SETS if sets is None else sets
    cols = ["Model", "Params", "Exact F1 [95% CI]", "Overlap F1", "High-risk R", "Char R", "False alarm",
            *sets.values(), "Devanagari", "Hinglish", "English", "Mixed", "Docs/s"]
    lines = ["| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
    rows = sorted(results.items(), key=lambda kv: (not kv[1]["complete"], -(kv[1]["f1_exact"] or 0)))
    for name, r in rows:
        ok = r["complete"]
        o = (lambda k: _f(r[k]) if ok else "–")  # noqa: E731  overall numbers only for complete models
        ci = r.get("ci95", {}).get("f1_exact")
        head = f"{r['f1_exact']:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]" if ok and ci else o("f1_exact")
        bs, bk = r["by_set"], r["by_script"]
        flag = f" (incomplete: missing {', '.join(r['missing_sets'])})" if not ok else ""
        flag += " (--limit run: first N docs per shard only)" if r["limited"] else ""
        p = f"{r['params'] / 1e6:.0f}M" if r.get("params") else "–"
        lines.append("| " + " | ".join([
            f"`{name}`{flag}", p, head, o("f1_overlap"), o("high_risk_recall_exact"), o("char_redaction_recall"),
            o("false_alarm_rate"),
            *[_f(bs.get(s, {}).get("f1_exact")) for s in sets],
            *[_f(bk.get(s, {}).get("f1_exact")) if ok else "–"
              for s in ("Devanagari", "Latin-Hinglish", "Latin-English", "mixed")],
            str(r.get("docs_per_second") or "–")]) + " |")
    missing = [m for m in cfg.get("models", {}) if m not in results]
    for m in missing:
        lines.append(f"| `{m}` (missing: no shard returned; the job failed or was not run) |" + " – |" * (len(cols) - 1))
    for m, why in (cfg.get("skipped") or {}).items():
        lines.append(f"| `{m}` (skipped: {why}) |" + " – |" * (len(cols) - 1))
    return "\n".join(lines)


def label_table(results: dict, cfg: dict) -> str:
    labs = cfg["labels"]
    lines = ["| Model | " + " | ".join(labs) + " |", "|" + " --- |" * (len(labs) + 1)]
    for name, r in sorted(results.items()):
        if not r["complete"]:
            continue
        pl = r["per_label"]
        lines.append(f"| `{name}` | " + " | ".join(
            _f(pl[k]["f1_exact"]) if pl[k]["n_gold"] else "–" for k in labs) + " |")
    return "\n".join(lines)


def distinct_note(results: dict, docs: int | None = None) -> str:
    r = next((r for r in results.values() if r.get("distinct_messages")), None)
    if r is None:
        return ""
    k = r["distinct_no_pii_messages"]
    if r["distinct_messages"] == docs:
        return f"Every document is a different message; {k} of them have no personal details. "
    return (f"The documents are {r['distinct_messages']} distinct messages, each filled several times with "
            f"different invented details; intervals resample whole messages. Only {k} distinct messages have "
            f"no personal details, so the false alarm column is a rough indication, not a test of a target. ")


def hidden_report(manifest: dict, results: dict, cfg: dict, out: Path) -> None:
    """Hidden suite: every model must have come in aggregate-only (no per-document rows)."""
    leaked = [m for m, r in results.items() if not r.get("aggregate_only")]
    if leaked:
        raise SystemExit(f"hidden suite results must be aggregate-only; per-document rows from {leaked}")
    (out / "results.json").write_text(json.dumps(
        {"suite": manifest["suite"], "suite_sha256": manifest["sha256"], "suite_version": manifest["version"],
         "docs": manifest["docs"], "aggregate_only": True,
         "metric": "entity-level typed micro F1, exact character spans (primary); see eval/scorers/pii.py",
         "note": sc.NOTE_UNMAPPED, "models": results,
         "missing": [m for m in cfg.get("models", {}) if m not in results],
         "skipped": cfg.get("skipped") or {}}, indent=1, ensure_ascii=False) + "\n")
    (out / "table.md").write_text(
        f"# PII baselines — hidden suite {manifest['suite']} v{manifest['version']} ({manifest['sha256'][:12]})\n\n"
        f"{manifest['docs']} private documents ({manifest.get('no_pii_docs', '?')} with no personal details). "
        "Only these numbers leave the CI runner; the documents are never printed. Columns as in the dev "
        "table: exact F1 with 95% bootstrap interval, overlap F1, high-risk recall, character recall, false "
        "alarm rate, exact F1 by script. " + distinct_note(results, manifest["docs"]) + sc.NOTE_UNMAPPED + " Scored on a GitHub Actions CPU runner.\n\n"
        + table(results, cfg, sets={}) + "\n\n## Exact F1 by label (complete models)\n\n"
        + label_table(results, cfg) + "\n")
    print(table(results, cfg, sets={}))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--bootstrap", type=int, default=1000)
    a = ap.parse_args()
    manifest = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    cfg = sc.load_config()
    results_files = sorted(Path(a.results).rglob("*.json"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if "sets" not in manifest:  # a hidden suite: one set, numbers only
        hidden_report(manifest, merge(results_files, {manifest["suite"]}, cfg, a.bootstrap), cfg, out)
        return
    expected = set(manifest["sets"])
    results = merge(results_files, expected, cfg, a.bootstrap)
    (out / "results.json").write_text(json.dumps(
        {"suite_sha256": manifest["sha256"], "suite_version": manifest["version"],
         "cap_per_set": manifest["cap_per_set"],
         "metric": "entity-level typed micro F1, exact character spans (primary); see eval/scorers/pii.py",
         "note": sc.NOTE_UNMAPPED, "models": results,
         "missing": [m for m in cfg.get("models", {}) if m not in results],
         "skipped": cfg.get("skipped") or {}}, indent=1, ensure_ascii=False) + "\n")
    counts = ", ".join(f"{k} {v['docs']}" for k, v in manifest["sets"].items())
    (out / "table.md").write_text(
        f"# PII baselines — dev suite v{manifest['version']} ({manifest['sha256'][:12]})\n\n"
        f"Documents: {counts} (seeded sample, at most {manifest['cap_per_set']} per set). "
        "Exact F1 = entity-level typed micro F1 with exact character spans (primary), 95% bootstrap "
        "interval. Overlap F1 = any overlap and the same type. High-risk R = exact recall on "
        f"{', '.join(cfg['high_risk'])}. Char R = share of gold characters covered by any prediction, any "
        "type. False alarm = share of no-PII documents with a counted prediction. Set and script "
        "columns are exact F1. " + sc.NOTE_UNMAPPED + " Scored on a GitHub Actions CPU runner by "
        "eval/scorers/pii.py; docs/s is that runner's throughput. Incomplete models show no overall "
        "numbers.\n\n" + table(results, cfg) + "\n\n## Exact F1 by label (complete models)\n\n"
        + label_table(results, cfg) + "\n")
    print(table(results, cfg))


if __name__ == "__main__":
    main()
