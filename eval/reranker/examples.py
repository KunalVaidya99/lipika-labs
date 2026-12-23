"""Checks the PUBLIC reranker suite and shows what models rank first on a few public questions.
Never run on a private test: it prints questions and passages.

  audit   per group: questions, relevant passages per question, and label problems: a passage marked
          "not relevant" whose text is identical to a relevant one for the same question.
  rank    a seeded sample of questions (romanised Hindi from the Hinglish bench, Hindi from MIRACL dev),
          at most 20 candidates each (all relevant ones kept, then first-stage order), one model.

Usage: python eval/reranker/examples.py --suite SUITE.jsonl --audit audit.json
       python eval/reranker/examples.py --suite SUITE.jsonl --model NAME --out NAME.json [--n 8]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC_SETS = {"miracl", "indicqa", "hinglish", "wikirerank"}
PICK = (("hinglish", "hi-Latn"), ("miracl", "hi"))


def load(path: Path) -> list[dict]:
    tasks = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    if any(t["set"] not in PUBLIC_SETS or str(t["qid"]).startswith("hl-") for t in tasks):
        raise SystemExit("not the public suite: refusing to print it")
    return tasks


def audit(tasks: list[dict]) -> dict:
    g = defaultdict(lambda: {"questions": 0, "relevant": 0, "cands": 0, "questions_with_mislabelled_copy": 0,
                             "all_relevant": 0, "texts": set()})
    for t in tasks:
        a = g[f"{t['set']}/{t['lang']}/{t['slice']}"]
        good = {" ".join(c[1].split()) for c in t["cands"] if c[2] > 0}
        a["questions"] += 1
        a["cands"] += len(t["cands"])
        a["relevant"] += sum(c[2] > 0 for c in t["cands"])
        a["all_relevant"] += all(c[2] > 0 for c in t["cands"])
        a["questions_with_mislabelled_copy"] += any(
            c[2] <= 0 and " ".join(c[1].split()) in good for c in t["cands"])
        a["texts"].add(" ".join(t["query"].split()))
    return {k: {**{x: y for x, y in v.items() if x != "texts"}, "distinct_questions": len(v["texts"])}
            for k, v in sorted(g.items())}


def pick(tasks: list[dict], n: int, seed: int = 20261223) -> list[dict]:
    out = []
    for set_, lang in PICK:
        pool = sorted((t for t in tasks if t["set"] == set_ and t["lang"] == lang), key=lambda t: t["qid"])
        for t in random.Random(f"{seed}-{set_}").sample(pool, min(n, len(pool))):
            good = [c for c in t["cands"] if c[2] > 0]
            keep = {c[0] for c in good + [c for c in t["cands"] if c[2] <= 0][: max(0, 20 - len(good))]}
            out.append({**t, "cands": [c for c in t["cands"] if c[0] in keep]})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", type=Path, required=True)
    ap.add_argument("--audit", type=Path)
    ap.add_argument("--model")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--n", type=int, default=8)
    a = ap.parse_args()
    tasks = load(a.suite)
    if a.audit:
        a.audit.write_text(json.dumps(audit(tasks), indent=1) + "\n", encoding="utf-8")
        print(a.audit.read_text())
    if a.model:
        spec = importlib.util.spec_from_file_location("rs", ROOT / "eval/scorers/reranker.py")
        rs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rs)
        fn, _ = rs.load_model(a.model, 512)
        rows = []
        for t in pick(tasks, a.n):
            order = rs.rank(fn(t["query"], [c[1] for c in t["cands"]]))
            rows.append({"set": t["set"], "qid": t["qid"], "query": t["query"], "n_cands": len(t["cands"]),
                         "ranked": [{"label": t["cands"][i][2], "text": t["cands"][i][1][:300]} for i in order[:3]],
                         "first_relevant_rank": next(r for r, i in enumerate(order, 1) if t["cands"][i][2] > 0),
                         "a_relevant_text": next(c[1][:300] for c in t["cands"] if c[2] > 0)})
        a.out.write_text(json.dumps({"model": a.model, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
