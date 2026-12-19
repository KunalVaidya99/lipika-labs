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
    for f in files:
        r = json.loads(f.read_text(encoding="utf-8"))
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
    return out


def _f(x) -> str:
    return "–" if x is None else f"{x:.3f}"


def table(results: dict, cfg: dict) -> str:
    cols = ["Model", "Params", "Exact F1 [95% CI]", "Overlap F1", "High-risk R", "Char R", "False alarm",
            "IndicPIIDetX", "IndiaPII", "Ylemis", "Devanagari", "Hinglish", "English", "Mixed", "Docs/s"]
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
            *[_f(bs.get(s, {}).get("f1_exact")) for s in ("indicpiidetx", "indiapii", "ylemis")],
            *[_f(bk.get(s, {}).get("f1_exact")) if ok else "–"
              for s in ("Devanagari", "Latin-Hinglish", "Latin-English", "mixed")],
            str(r["docs_per_second"] or "–")]) + " |")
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--bootstrap", type=int, default=1000)
    a = ap.parse_args()
    manifest = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    cfg = sc.load_config()
    expected = set(manifest["sets"])
    results = merge(sorted(Path(a.results).rglob("*.json")), expected, cfg, a.bootstrap)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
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
