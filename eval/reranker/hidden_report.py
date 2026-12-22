"""Add up the hidden-test parts of each reranker into one table.  [P] protected: run by CI.

Usage: python eval/reranker/hidden_report.py --results DIR --out runs/hidden/reranker/YYYY-MM-DD
Reads the scorer's --aggregate-only files (n, sum, sum of squares per group; one file per model x
part). Refuses any file that carries per-question rows. A model whose parts do not add up to the
question counts in the committed manifests is listed as incomplete, without numbers.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAIN = ["miracl_hidden/hi/native", "miracl_hidden/bn/native", "miracl_hidden/te/native",
        "hinglish_hidden/hi-Latn/romanised"]
PAIRED = "paired/hi/native"  # the Hindi originals of the romanised questions; not in the macro
ALLOWED = {"model", "params", "device", "dtype", "max_length", "part", "pairs", "seconds",
           "aggregate_only", "groups"}


def expected_counts(root: Path = ROOT) -> dict[str, int]:
    m = json.loads((root / "eval/manifests/reranker_hidden.json").read_text())
    h = json.loads((root / "eval/manifests/reranker_hinglish_hidden.json").read_text())
    out = {f"miracl_hidden/{lang}/native": c["queries"] for lang, c in m["by_lang"].items()}
    out[MAIN[3]] = out[PAIRED] = h["tasks"]
    return out


def merge(files: list[Path], expected: dict[str, int]) -> dict:
    models: dict[str, dict] = {}
    for f in files:
        r = json.loads(f.read_text())
        extra = set(r) - ALLOWED
        bad = [g for g, v in r.get("groups", {}).items() if set(v) != {"n", "sum", "sum_sq"}]
        if extra or bad or not r.get("aggregate_only"):
            raise SystemExit(f"{f.name}: hidden results must be group sums only (found {sorted(extra) + bad})")
        m = models.setdefault(r["model"], {"parts": {}, "params": r.get("params"), "device": r.get("device")})
        m["parts"][r["part"]] = r
    out = {}
    for name, m in sorted(models.items()):
        tot = defaultdict(lambda: [0, 0.0, 0.0])
        for r in m["parts"].values():
            for g, v in r["groups"].items():
                for i, k in enumerate(("n", "sum", "sum_sq")):
                    tot[g][i] += v[k]
        complete = {g: v[0] for g, v in tot.items()} == expected
        row = {"complete": complete, "params": m["params"], "device": m["device"], "parts": len(m["parts"])}
        if complete:
            stat = {}
            for g, (n, s, sq) in sorted(tot.items()):
                var = max(sq - s * s / n, 0.0) / (n - 1) if n > 1 else 0.0
                stat[g] = {"n": n, "ndcg10": round(s / n, 4), "se": math.sqrt(var / n)}
            macro = sum(stat[g]["ndcg10"] for g in MAIN) / len(MAIN)
            half = 1.96 * math.sqrt(sum(stat[g]["se"] ** 2 for g in MAIN)) / len(MAIN)
            row["ndcg10_macro"] = round(macro, 4)
            row["macro_ci95"] = [round(macro - half, 4), round(macro + half, 4)]
            secs = sum(r["seconds"] for r in m["parts"].values())
            row["pairs_per_second"] = round(sum(r["pairs"] for r in m["parts"].values()) / secs, 1) if secs else None
            row["groups"] = {g: {**v, "se": round(v["se"], 4)} for g, v in stat.items()}
        out[name] = row
    return out


def table(results: dict, missing: list[str]) -> str:
    cols = ["Model", "Params", "Average of 4 [95% CI]", "Hindi", "Bengali", "Telugu", "Romanised Hindi",
            "Same questions in Devanagari", "Pairs/s"]
    lines = ["| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
    for name, r in sorted(results.items(), key=lambda kv: -kv[1].get("ndcg10_macro", -1)):
        if not r["complete"]:
            lines.append(f"| `{name}` (incomplete: {r['parts']} part(s) returned) |" + " – |" * (len(cols) - 1))
            continue
        p = f"{r['params'] / 1e6:.0f}M" if r["params"] else "–"
        lo, hi = r["macro_ci95"]
        lines.append("| " + " | ".join(
            [f"`{name}`", p, f"{r['ndcg10_macro']:.3f} [{lo:.3f}, {hi:.3f}]",
             *[f"{r['groups'][g]['ndcg10']:.3f}" for g in (*MAIN, PAIRED)],
             "–" if name == "first-stage" else str(r["pairs_per_second"] or "–")]) + " |")
    lines += [f"| `{m}` (missing: no result returned) |" + " – |" * (len(cols) - 1) for m in missing]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--models", default="", help="comma-separated models that were asked for")
    a = ap.parse_args()
    expected = expected_counts()
    results = merge(sorted(Path(a.results).rglob("*.json")), expected)
    missing = [m for m in a.models.split(",") if m and m not in results]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(
        {"suites": ["reranker_hidden v1", "reranker_hinglish_hidden v1"], "aggregate_only": True,
         "metric": "nDCG@10, linear gain; macro over the 4 main groups; normal-approximation 95% intervals",
         "models": results, "missing": missing}, indent=1) + "\n")
    md = table(results, missing)
    n = expected
    (out / "table.md").write_text(
        "# Reranker baselines — private test\n\n"
        "nDCG@10: a 0-to-1 score for how well the right passages are ranked near the top; higher is better. "
        f"Private questions: {n[MAIN[0]]} Hindi, {n[MAIN[1]]} Bengali and {n[MAIN[2]]} Telugu (held-out MIRACL "
        f"training questions) and {n[MAIN[3]]} romanised Hindi questions written by an AI model, not by people. "
        "\"Same questions in Devanagari\" is the score on the Hindi originals of those romanised questions "
        "(not part of the average). MIRACL's training questions are public, so existing models may have "
        "been trained on the three native-script sets; this was not checked. `first-stage` is keyword search "
        "(BM25) order. Only sums leave the CI runner; questions and passages are never printed. Scored on "
        "GitHub Actions CPU runners by eval/scorers/reranker.py.\n\n" + md + "\n")
    print(md)


if __name__ == "__main__":
    main()
