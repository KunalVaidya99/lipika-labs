"""Compare two PII models on the same documents.  [P] protected: fixed code, run by CI.

Usage: python eval/pii/paired.py --a A.json --b B.json --out DIR      (in the scoring job)
       python eval/pii/paired.py --check DIR/result.json              (before the commit)
A.json and B.json are full scorer outputs (eval/scorers/pii.py without --aggregate-only) for the same
suite. Each resample draws the same messages for both models, so what the two models find equally easy
or hard cancels out and the interval of the difference (A minus B) is usually narrower than the two
separate intervals suggest. Only numbers are written: no document ids, texts, offsets or predictions.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES = {"f1_exact": "Exact F1", "f1_overlap": "Overlap F1", "high_risk_recall_exact": "High-risk recall",
         "char_redaction_recall": "Character recall", "false_alarm_rate": "False alarms (lower is better)"}
TOP = {"model_a", "model_b", "suite_sha256", "docs", "distinct_messages", "resamples", "seed",
       "aggregate_only", "metrics"}
METRIC = {"a", "b", "diff", "diff_ci95"}


def _scorer():
    spec = importlib.util.spec_from_file_location("pii_scorer", ROOT / "eval" / "scorers" / "pii.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sc = _scorer()


def compare(ra: dict, rb: dict, high_risk, n: int = 5000, seed: int = 0) -> dict:
    import numpy as np
    if ra["suite_sha256"] != rb["suite_sha256"]:
        raise SystemExit("the two results come from different suites")
    if ra.get("limit") or rb.get("limit"):
        raise SystemExit("--limit runs cannot be compared")
    a, b = ({(r["set"], r["doc_id"]): r for r in x["per_doc"]} for x in (ra, rb))
    if set(a) != set(b) or len(a) != len(ra["per_doc"]) or len(b) != len(rb["per_doc"]):
        raise SystemExit("the two results do not cover the same documents")
    keys = sorted(a)
    clusters = [sc.message_id(a[k]) for k in keys]
    ca, cb = (sc.ci_counts([sc.doc_stats(x[k], set(high_risk)) for k in keys], clusters) for x in (a, b))
    whole = np.arange(len(ca))[None, :]
    idx = np.random.default_rng(seed).integers(0, len(ca), size=(n, len(ca)))
    pa, pb, va, vb = sc.ci_values(ca, whole), sc.ci_values(cb, whole), sc.ci_values(ca, idx), sc.ci_values(cb, idx)
    metrics = {}
    for k in sc.CI_KEYS:
        d = va[k] - vb[k]
        d = d[np.isfinite(d)]
        x, y = float(pa[k][0]), float(pb[k][0])
        if d.size and np.isfinite(x) and np.isfinite(y):
            metrics[k] = {"a": round(x, 4), "b": round(y, 4), "diff": round(x - y, 4),
                          "diff_ci95": [round(float(np.percentile(d, q)), 4) for q in (2.5, 97.5)]}
    return {"model_a": ra["model"], "model_b": rb["model"], "suite_sha256": ra["suite_sha256"],
            "docs": len(keys), "distinct_messages": len(ca), "resamples": n, "seed": seed,
            "aggregate_only": True, "metrics": metrics}


def check(r: dict) -> None:
    """Refuse anything but the known summary numbers (hidden rows must never be committed)."""
    ok = set(r) == TOP and r["aggregate_only"] is True and set(r["metrics"]) <= set(NAMES)
    num = (int, float)
    ok = ok and all(set(m) == METRIC and all(isinstance(m[k], num) for k in ("a", "b", "diff"))
                    and len(m["diff_ci95"]) == 2 and all(isinstance(x, num) for x in m["diff_ci95"])
                    for m in r["metrics"].values())
    ok = ok and all(isinstance(r[k], int) for k in ("docs", "distinct_messages", "resamples", "seed"))
    ok = ok and all(isinstance(r[k], str) and len(r[k]) < 120 for k in ("model_a", "model_b", "suite_sha256"))
    if not ok:
        raise SystemExit("not a numbers-only comparison: refusing")


def table(r: dict) -> str:
    out = [f"# PII models compared on the same {r['distinct_messages']} messages", "",
           f"A = `{r['model_a']}`, B = `{r['model_b']}`. Test {r['suite_sha256'][:12]}. The last column is A minus "
           "B with its 95% interval; if the interval includes 0, this test does not show a difference.", "",
           "| Measure | A | B | A minus B [95% CI] |", "| --- | --- | --- | --- |"]
    for k, m in r["metrics"].items():
        lo, hi = m["diff_ci95"]
        out.append(f"| {NAMES[k]} | {m['a']:.3f} | {m['b']:.3f} | {m['diff']:+.3f} [{lo:+.3f}, {hi:+.3f}] |")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a")
    ap.add_argument("--b")
    ap.add_argument("--out")
    ap.add_argument("--check")
    x = ap.parse_args()
    if x.check:
        r = json.loads(Path(x.check).read_text(encoding="utf-8"))
        check(r)
        Path(x.check).with_name("table.md").write_text(table(r), encoding="utf-8")
        print(table(r))
        return
    if not (x.a and x.b and x.out):
        ap.error("--a, --b and --out are required")
    ra, rb = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (x.a, x.b))
    r = compare(ra, rb, sc.load_config()["high_risk"])
    check(r)
    out = Path(x.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
