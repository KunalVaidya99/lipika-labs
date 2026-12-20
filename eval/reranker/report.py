"""Merge reranker scorer shards into one baseline table.  [P] protected: fixed code, run by CI.

Usage: python eval/reranker/report.py --results DIR --manifest data/eval/reranker_dev/manifest.json \
           --out runs/baselines/reranker/YYYY-MM-DD
Reads every *.json the scorer wrote (one per model x shard), merges per-query rows by model,
recomputes the summary with the scorer's own function, and writes results.json + table.md.
A model with a missing or failed shard is reported as incomplete, never averaged.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scorers"))
from reranker import summarise  # noqa: E402


def merge(files: list[Path], expected_sets: set[str]) -> dict:
    by_model: dict[str, dict] = defaultdict(lambda: {"per_query": [], "shards": set(), "seconds": 0.0,
                                                    "pairs": 0, "params": None})
    for f in files:
        r = json.loads(f.read_text())
        if "model" not in r or "per_query" not in r:  # run_info.json, manifests
            continue
        m = by_model[r["model"]]
        m["per_query"] += r["per_query"]
        m["shards"] |= set(r["sets"].split(",")) if r["sets"] != "all" else set(expected_sets)
        m["seconds"] += r["seconds"]
        m["pairs"] += r["pairs"]
        m["params"] = r.get("params") or m["params"]
    out = {}
    for name, m in sorted(by_model.items()):
        complete = expected_sets <= m["shards"]
        s = summarise(m["per_query"])
        out[name] = {"complete": complete, "missing_sets": sorted(expected_sets - m["shards"]),
                     "params": m["params"], "pairs": m["pairs"],
                     "pairs_per_second": round(m["pairs"] / m["seconds"], 1) if m["seconds"] else None,
                     **{k: v for k, v in s.items()}}
    return out


def _avg(by_group: dict, prefix: str) -> float | None:
    v = [x for g, x in by_group.items() if g.startswith(prefix)]
    return round(mean(v), 4) if v else None


def table(results: dict) -> str:
    cols = ["Model", "Params", "Macro", "Native", "Romanised", "MIRACL hi", "MIRACL bn", "MIRACL te",
            "IndicQA (11)", "Hinglish rom.", "Hinglish hi", "Wiki hi/bn", "Pairs/s"]
    lines = ["| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
    rows = sorted(results.items(), key=lambda kv: -(kv[1]["ndcg10_macro"] or 0))
    for name, r in rows:
        g = r["by_group"]
        f = lambda x: "–" if x is None else f"{x:.3f}"  # noqa: E731
        p = f"{r['params'] / 1e6:.0f}M" if r["params"] else "–"
        flag = "" if r["complete"] else f" (incomplete: {', '.join(r['missing_sets'])})"
        lines.append("| " + " | ".join([
            f"`{name}`{flag}", p, f(r["ndcg10_macro"]), f(r["ndcg10_native_macro"]),
            f(r["ndcg10_romanised_macro"]), f(g.get("miracl/hi/native")), f(g.get("miracl/bn/native")),
            f(g.get("miracl/te/native")), f(_avg(g, "indicqa/")), f(g.get("hinglish/hi-Latn/romanised")),
            f(g.get("hinglish/hi/native")), f(_avg(g, "wikirerank/")),
            str(r["pairs_per_second"] or "–")]) + " |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hardware", default="a GitHub Actions CPU runner",
                    help="where the scores were computed, for the table header")
    a = ap.parse_args()
    manifest = json.loads(Path(a.manifest).read_text())
    expected = {g["set"] for g in manifest["groups"]}
    results = merge(sorted(Path(a.results).rglob("*.json")), expected)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    slim = {k: {kk: vv for kk, vv in v.items() if kk != "per_query"} for k, v in results.items()}
    (out / "results.json").write_text(json.dumps(
        {"suite_sha256": manifest["sha256"], "suite_version": manifest["version"],
         "metric": "nDCG@10, linear gain, macro over (set, lang, slice) groups",
         "models": slim}, indent=1) + "\n")
    (out / "table.md").write_text(
        f"# Reranker baselines — dev suite v{manifest['version']} ({manifest['sha256'][:12]})\n\n"
        "nDCG@10. Macro = mean over all (set, language, slice) groups. Native / Romanised = mean over "
        f"groups of that query form. Scored on {a.hardware} by "
        "eval/scorers/reranker.py; pairs/s is throughput on that hardware.\n\n" + table(results) + "\n")
    print(table(results))


if __name__ == "__main__":
    main()
