"""Compare two rerankers on the same private questions.  [P] protected: fixed code, run by CI.

  score   one part of the hidden suites, both models in one job; writes sums per group only
  merge   adds the parts up, checks the question counts against the manifests, writes result.json
  check   refuses anything but those numbers, writes table.md (run before the commit)

For each question d = nDCG@10 of A minus nDCG@10 of B. n, sum(a), sum(b), sum(d) and sum(d*d) per group are
enough for the paired interval (normal approximation), so no per-question score ever leaves the job.
The average gives the four main groups equal weight, as in eval/reranker/hidden_report.py.

Usage: python eval/reranker/paired.py score --suite A.jsonl B.jsonl --a MODEL --b MODEL --part 0/14 --out f.json
       python eval/reranker/paired.py merge --results DIR --out DIR
       python eval/reranker/paired.py check DIR/result.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _mod(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sc = _mod("reranker_scorer", "eval/scorers/reranker.py")
hr = _mod("reranker_hidden_report", "eval/reranker/hidden_report.py")
NAMES = dict(zip(hr.MAIN, ("Hindi", "Bengali", "Telugu", "Romanised Hindi")))
SUMS = ("n", "a", "b", "d", "d2")
PART = {"model_a", "model_b", "part", "aggregate_only", "groups"}
TOP = {"model_a", "model_b", "questions", "aggregate_only", "average", "groups"}


def sums(ra: list[dict], rb: list[dict]) -> dict:
    """Per-question rows of both models, same questions in the same order -> sums per group."""
    key = [(r["set"], r["lang"], r["slice"], r["qid"]) for r in ra]
    if key != [(r["set"], r["lang"], r["slice"], r["qid"]) for r in rb]:
        raise SystemExit("the two models were not scored on the same questions")
    g = defaultdict(lambda: dict.fromkeys(SUMS, 0))
    for (s, lang, sl, _), x, y in zip(key, ra, rb):
        a, b = x["ndcg10"], y["ndcg10"]
        for k, v in zip(SUMS, (1, a, b, a - b, (a - b) ** 2)):
            g[f"{s}/{lang}/{sl}"][k] += v
    return {k: {x: (y if x == "n" else round(y, 6)) for x, y in v.items()} for k, v in sorted(g.items())}


def _row(a: float, b: float, d: float, se: float) -> dict:
    return {"a": round(a, 4), "b": round(b, 4), "diff": round(d, 4),
            "diff_ci95": [round(d - 1.96 * se, 4), round(d + 1.96 * se, 4)]}


def merge(parts: list[dict], expected: dict[str, int]) -> dict:
    want = {g: expected[g] for g in hr.MAIN}
    if len({(p["model_a"], p["model_b"]) for p in parts}) != 1:
        raise SystemExit("parts of different comparisons (or none)")
    if any(set(p) != PART or p["aggregate_only"] is not True
           or any(set(v) != set(SUMS) for v in p["groups"].values()) for p in parts):
        raise SystemExit("a part holds more than group sums: refusing")
    if len({p["part"] for p in parts}) != len(parts):
        raise SystemExit("the same part twice")
    t = {g: {k: sum(p["groups"].get(g, {}).get(k, 0) for p in parts) for k in SUMS} for g in want}
    if {g: v["n"] for g, v in t.items()} != want or any(set(p["groups"]) - set(want) for p in parts):
        raise SystemExit("the parts do not add up to the whole test")
    groups, var = {}, 0.0
    for g, v in t.items():
        n = v["n"]
        s2 = max(v["d2"] - v["d"] ** 2 / n, 0.0) / (n - 1) / n if n > 1 else 0.0
        var += s2
        groups[g] = _row(v["a"] / n, v["b"] / n, v["d"] / n, math.sqrt(s2))
    k = len(want)
    a, b, d = (sum(t[g][x] / t[g]["n"] for g in want) / k for x in ("a", "b", "d"))
    return {"model_a": parts[0]["model_a"], "model_b": parts[0]["model_b"], "questions": sum(want.values()),
            "aggregate_only": True, "average": _row(a, b, d, math.sqrt(var) / k), "groups": groups}


def check(r: dict) -> None:
    num = (int, float)
    rows = [r.get("average", {}), *r.get("groups", {}).values()]
    ok = (set(r) == TOP and r["aggregate_only"] is True and set(r["groups"]) == set(NAMES)
          and isinstance(r["questions"], int)
          and all(isinstance(r[k], str) and len(r[k]) < 120 for k in ("model_a", "model_b"))
          and all(set(m) == {"a", "b", "diff", "diff_ci95"} and all(isinstance(m[k], num) for k in ("a", "b", "diff"))
                  and len(m["diff_ci95"]) == 2 and all(isinstance(x, num) for x in m["diff_ci95"]) for m in rows))
    if not ok:
        raise SystemExit("not a numbers-only comparison: refusing")


def table(r: dict) -> str:
    out = [f"# Rerankers compared on the same {r['questions']} private questions", "",
           f"A = `{r['model_a']}`, B = `{r['model_b']}`. Scores are nDCG@10 (0 to 1, higher is better). The last column "
           "is A minus B with its 95% interval; if the interval includes 0, this test does not show a difference.", "",
           "| Questions | A | B | A minus B [95% CI] |", "| --- | --- | --- | --- |"]
    for name, m in [("**Average of 4**", r["average"]), *((NAMES[g], r["groups"][g]) for g in NAMES)]:
        lo, hi = m["diff_ci95"]
        out.append(f"| {name} | {m['a']:.3f} | {m['b']:.3f} | {m['diff']:+.3f} [{lo:+.3f}, {hi:+.3f}] |")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score")
    s.add_argument("--suite", nargs="+", required=True)
    for x in ("--a", "--b", "--part", "--out"):
        s.add_argument(x, required=True)
    m = sub.add_parser("merge")
    m.add_argument("--results", required=True)
    m.add_argument("--out", required=True)
    c = sub.add_parser("check")
    c.add_argument("file")
    x = ap.parse_args()
    if x.cmd == "score":
        tasks = [json.loads(ln) for p in x.suite for ln in open(p, encoding="utf-8") if ln.strip()]
        tasks = sc.part_of(tasks, x.part)
        rows = []
        for name in (x.a, x.b):
            fn, _ = sc.load_model(name, 512)
            rows.append(sc.score_tasks(tasks, fn))
        Path(x.out).write_text(json.dumps({"model_a": x.a, "model_b": x.b, "part": x.part, "aggregate_only": True,
                                           "groups": sums(*rows)}, indent=1) + "\n")
    elif x.cmd == "merge":
        r = merge([json.loads(p.read_text()) for p in sorted(Path(x.results).rglob("*.json"))], hr.expected_counts())
        check(r)
        Path(x.out).mkdir(parents=True, exist_ok=True)
        (Path(x.out) / "result.json").write_text(json.dumps(r, indent=1) + "\n")
    else:
        r = json.loads(Path(x.file).read_text())
        check(r)
        Path(x.file).with_name("table.md").write_text(table(r), encoding="utf-8")
        print(table(r))


if __name__ == "__main__":
    main()
