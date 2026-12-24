"""Training data builder (brief 6.5).  [P] protected: fixed code, run by CI.

  python ci/build_data.py hidden --out DIR                      fetch the private tests (needs HF_TOKEN)
  python ci/build_data.py build --recipe R --hidden DIR --public suite.jsonl --out train.jsonl --report DIR
  python ci/build_data.py check --data train.jsonl --hidden DIR --public suite.jsonl --report DIR

Rows: {"query", "pos", "neg": [...], "lang"}. No ids are kept. The held-out private questions are
dropped by id first, then ci/overlap.py removes everything that still matches a test. The file itself
stays private: compared with the public source it would show which questions were held out.
Prints and reports counts only; run with PYTHONHASHSEED=0 so ties are broken the same way every time.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "ci"), str(ROOT / "eval" / "reranker")]
import overlap  # noqa: E402
from hidden import read_qrels, read_topics  # noqa: E402
from suite import BM25  # noqa: E402

HIDDEN_REPO = "lipika-labs/reranker-hidden"
SUITES = (("suite.jsonl", "reranker_hidden"), ("hinglish_suite.jsonl", "reranker_hinglish_hidden"))
RECIPE_KEYS = {"sources", "languages", "negatives", "positives_per_question", "max_questions"}
SEED = 20261224


def lines(path) -> list[dict]:
    """One record per newline. Not splitlines(): some passages hold other line-break characters."""
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").split("\n") if x.strip()]


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources(recipe: dict, listed: dict) -> dict:
    """The recipe's sources with their licence entry. Refuses anything not cleared for training."""
    if set(recipe) != RECIPE_KEYS or not set(recipe["languages"]) <= {"hi", "bn", "te"}:
        raise SystemExit("recipe fields are not as expected")
    if any(isinstance(recipe[k], bool) or not isinstance(recipe[k], int) or recipe[k] < lo
           for k, lo in (("negatives", 1), ("positives_per_question", 1), ("max_questions", 0))):
        raise SystemExit("recipe numbers are not usable")
    out = {}
    for s in recipe["sources"]:
        e = listed.get(s) or {}
        if e.get("use") != "train" or not e.get("licence") or not e.get("revision"):
            raise SystemExit(f"source {s!r} has no licence that allows training")
        out[s] = e
    if set(out) != {"miracl_train", "miracl_corpus"}:
        raise SystemExit("the builder can only combine miracl_train and miracl_corpus today")
    return out


def rows_for(lang: str, topics: dict, qrels: dict, docs: dict, held_out: set[str], recipe: dict) -> list[dict]:
    """Right passages as marked by people. Wrong ones: marked wrong first, then the closest unmarked."""
    k = recipe["negatives"]
    pids = sorted(docs)
    bm = BM25([docs[p] for p in pids])
    qids = [q for q in sorted(topics) if q not in held_out and any(r > 0 for r in qrels.get(q, {}).values())]
    if recipe["max_questions"] and len(qids) > recipe["max_questions"]:
        qids = sorted(random.Random(f"{SEED}-{lang}").sample(qids, recipe["max_questions"]))
    out = []
    for q in qids:
        right = {p for p, r in qrels[q].items() if r > 0}
        wrong = sorted(p for p, r in qrels[q].items() if r <= 0 and p in docs)
        close = [pids[i] for i in bm.top(topics[q], k * 3) if pids[i] not in right and pids[i] not in wrong]
        neg = [docs[p] for p in (wrong + close)[:k]]
        if len(neg) == k:
            out += [{"query": topics[q], "pos": docs[p], "neg": neg, "lang": lang}
                    for p in sorted(right & set(docs))[:recipe["positives_per_question"]]]
    return out


def fetch_hidden(out: Path) -> None:
    from huggingface_hub import HfApi, hf_hub_download
    token = os.environ["HF_TOKEN"]
    if not HfApi(token=token).repo_info(HIDDEN_REPO, repo_type="dataset").private:
        raise SystemExit("the hidden tests must be private")
    man = {m: json.loads((ROOT / f"eval/manifests/{m}.json").read_text()) for _, m in SUITES}
    want = {f: man[m]["sha256"] for f, m in SUITES}
    want["train_exclusions.json"] = man["reranker_hidden"]["exclusions_sha256"]
    for name, h in want.items():
        if sha(hf_hub_download(HIDDEN_REPO, name, repo_type="dataset", local_dir=out, token=token)) != h:
            raise SystemExit(f"{name} does not match its manifest")
        print(name, "ok")


def test_items(hidden: Path, public: Path) -> list[dict]:
    """All test questions with their right answers: private tests, the public test we score on, and the
    full public MIRACL dev questions (the public test uses only part of them)."""
    out = [{"set": f"{t['set']}/{t['lang']}", "query": t["query"], "answers": [c[1] for c in t["cands"] if c[2] > 0]}
           for p in (*(hidden / f for f, _ in SUITES), public) for t in lines(p)]
    from huggingface_hub import hf_hub_download
    for lang in ("hi", "bn", "te"):
        b = f"miracl-v1.0-{lang}"
        t = read_topics(hf_hub_download("miracl/miracl", f"{b}/topics/topics.{b}-dev.tsv", repo_type="dataset"))
        out += [{"set": f"miracl_dev_all/{lang}", "query": q, "answers": []} for q in t.values()]
    return out


def load_miracl(lang: str, src: dict) -> tuple[dict, dict, dict]:
    from huggingface_hub import HfApi, hf_hub_download
    t, c = src["miracl_train"], src["miracl_corpus"]
    b = f"miracl-v1.0-{lang}"
    get = lambda part: hf_hub_download(t["repo"], f"{b}/{part}.{b}-train.tsv", repo_type="dataset",  # noqa: E731
                                       revision=t["revision"])
    topics, qrels = read_topics(get("topics/topics")), read_qrels(get("qrels/qrels"))
    judged, docs = {p for q in qrels.values() for p in q}, {}
    for f in HfApi().dataset_info(c["repo"], revision=c["revision"]).siblings:
        if f.rfilename.startswith(f"miracl-corpus-v1.0-{lang}/"):
            path = hf_hub_download(c["repo"], f.rfilename, repo_type="dataset", revision=c["revision"])
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                for ln in fh:
                    d = json.loads(ln)
                    if d["docid"] in judged:
                        docs[d["docid"]] = (d.get("title", "") + " " + d["text"]).strip()
    return topics, qrels, docs


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("hidden")
    h.add_argument("--out", required=True)
    b, c = sub.add_parser("build"), sub.add_parser("check")
    b.add_argument("--recipe", required=True)
    b.add_argument("--out", required=True)
    c.add_argument("--data", required=True)
    for p in (b, c):
        for x in ("--hidden", "--public", "--report"):
            p.add_argument(x, required=True)
    a = ap.parse_args()
    if a.cmd == "hidden":
        return fetch_hidden(Path(a.out))
    report = Path(a.report)
    report.mkdir(parents=True, exist_ok=True)
    tests = overlap.Tests(test_items(Path(a.hidden), Path(a.public)), overlap.embedder())
    if a.cmd == "check":
        r = {"data_sha256": sha(a.data), **overlap.check(lines(a.data), tests)}
        (report / "overlap.json").write_text(json.dumps(r, indent=1) + "\n")
        print(f"overlap check: {r['matched']} of {r['rows']} rows match a test")
        sys.exit(0 if r["passed"] else 3)
    recipe = yaml.safe_load(Path(a.recipe).read_text(encoding="utf-8"))
    src = sources(recipe, yaml.safe_load((ROOT / "data/public_sources.yaml").read_text(encoding="utf-8")))
    held = json.loads((Path(a.hidden) / "train_exclusions.json").read_text())
    rows, answers_dropped = [], 0
    for lang in recipe["languages"]:
        topics, qrels, docs = load_miracl(lang, src)
        usable = {p: t for p, t in docs.items() if not tests.passage(t)}
        answers_dropped += len(docs) - len(usable)
        rows += rows_for(lang, topics, qrels, usable, set(held[lang]), recipe)
    kept, removed = overlap.clean(rows, tests)
    random.Random(SEED).shuffle(kept)
    with open(a.out, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in kept)
    (report / "data.json").write_text(json.dumps({
        "recipe": a.recipe, "sha256": sha(a.out), "rows": len(kept), "removed_by_cleaning": removed,
        "test_answer_passages_not_used": answers_dropped,
        "rows_by_language": dict(sorted(Counter(r["lang"] for r in kept).items())),
        "sources": {k: {x: v[x] for x in ("repo", "revision", "licence", "what", "link")} for k, v in src.items()},
        "written_by_ai": 0}, indent=1) + "\n")
    print(f"{len(kept)} training rows; {removed['matched']} removed because they match a test")


if __name__ == "__main__":
    main()
