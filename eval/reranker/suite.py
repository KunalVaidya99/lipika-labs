"""Reranker dev suite builder (brief 6.7).  [P] protected: fixed code, run by CI.

Builds one JSONL file of reranking tasks from public test sets. Each line:
  {"set", "lang", "slice", "qid", "query", "cands": [[pid, text, label], ...]}
label is the graded relevance (0 = not relevant). Candidate order is the first-stage order.

Sets (v1, decided in discovery/reranker.md section 3):
  miracl     mteb/MIRACLReranking dev, hi/bn/te, the published 100 candidates per query
  indicqa    mteb/IndicQARetrieval test, 11 languages, BM25 top-20 over the set's corpus,
             positives injected if BM25 missed them, up to 300 queries per language
  hinglish   rahul27474/hinglish-retrieval-bench, romanised Hinglish and Hindi queries,
             BM25 top-20 + injected positives, up to 300 queries per slice
  wikirerank mteb/WikipediaRerankingMultilingual test, hi/bn, up to 300 queries
Not yet in v1: Hindi-BEIR subsets, IndicMSMARCO (need our own candidate pools; v2).

Sampling is seeded, so the same code gives the same suite. The manifest records the hash.

Usage: python eval/reranker/suite.py --out data/eval/reranker_dev
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

SEED = 20261219
CAP = 300
TOPK = 20
INDICQA_LANGS = ["as", "bn", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"]
_SPLIT = re.compile(r"[\s\.,;:!?\"'()\[\]{}।॥\-–—/|]+")


def tokens(text: str) -> list[str]:
    """Whitespace-and-punctuation split. Keeps Indic vowel signs inside words
    (a \\w regex would break words at combining marks)."""
    return [t for t in _SPLIT.split(text.lower()) if t]


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.2, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(tokens(d)) for d in docs]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / max(len(self.len), 1)
        df = Counter(w for t in self.tf for w in t)
        n = len(docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
        self.inv: dict[str, list[int]] = defaultdict(list)
        for i, t in enumerate(self.tf):
            for w in t:
                self.inv[w].append(i)

    def top(self, query: str, k: int) -> list[int]:
        scores: dict[int, float] = defaultdict(float)
        for w in set(tokens(query)):
            idf = self.idf.get(w)
            if idf is None:
                continue
            for i in self.inv[w]:
                f = self.tf[i][w]
                scores[i] += idf * f * (self.k1 + 1) / (
                    f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
        return [i for i, _ in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:k]]


def pool_with_positives(ranked: list[str], positives: list[str], k: int) -> list[str]:
    """First-stage top-k, then replace the lowest-ranked negatives with any positive
    the first stage missed, so every task has something to find."""
    cands = list(ranked[:k])
    missing = [p for p in positives if p not in cands]
    i = len(cands) - 1
    for p in missing:
        while i >= 0 and cands[i] in positives:
            i -= 1
        if i < 0:
            cands.append(p)
        else:
            cands[i] = p
            i -= 1
    return cands


def sample(ids: list[str], cap: int, tag: str) -> list[str]:
    ids = sorted(ids)
    if len(ids) <= cap:
        return ids
    return sorted(random.Random(f"{SEED}-{tag}").sample(ids, cap))


def bm25_tasks(set_name, lang, slice_, queries, corpus, qrels, cap=CAP, k=TOPK):
    """queries: {qid: text}; corpus: {pid: text}; qrels: {qid: {pid: grade}}."""
    pids = sorted(corpus)
    bm = BM25([corpus[p] for p in pids])
    out = []
    for qid in sample([q for q in queries if any(g > 0 for g in qrels.get(q, {}).values())],
                      cap, f"{set_name}-{lang}-{slice_}"):
        pos = sorted(p for p, g in qrels[qid].items() if g > 0 and p in corpus)
        cands = pool_with_positives([pids[i] for i in bm.top(queries[qid], k)], pos, k)
        out.append({"set": set_name, "lang": lang, "slice": slice_, "qid": qid,
                    "query": queries[qid],
                    "cands": [[p, corpus[p], int(qrels[qid].get(p, 0))] for p in cands]})
    return out


# ---------- loaders (network; run in CI) ----------

def _rows(ds, config, split):
    from datasets import load_dataset
    return load_dataset(ds, config, split=split)


def _qrels(rows) -> dict:
    q: dict[str, dict[str, int]] = defaultdict(dict)
    for r in rows:
        q[str(r["query-id"])][str(r["corpus-id"])] = int(float(r["score"]))
    return q


def bm25_order(query: str, cands: list) -> list:
    """Re-order a fixed candidate list by BM25 over that list (stable on ties).
    Used where a set's own order leaks the labels (WikipediaRerankingMultilingual lists the
    positive first: first-stage nDCG@10 was 1.000 on 2026-12-19)."""
    bm = BM25([c[1] for c in cands])
    ranked = bm.top(query, len(cands))
    rest = [i for i in range(len(cands)) if i not in set(ranked)]
    return [cands[i] for i in ranked + rest]


def mteb_rerank(ds, set_name, lang, split, cap=None, reorder=False):
    queries = {r["_id"]: r["text"] for r in _rows(ds, f"{lang}-queries", split)}
    corpus = {r["_id"]: ((r.get("title") or "") + " " + r["text"]).strip()
              for r in _rows(ds, f"{lang}-corpus", split)}
    qrels = _qrels(_rows(ds, f"{lang}-qrels", split))
    top = {r["query-id"]: r["corpus-ids"] for r in _rows(ds, f"{lang}-top_ranked", split)}
    qids = [q for q in top if any(g > 0 for g in qrels.get(q, {}).values())]
    if cap:
        qids = sample(qids, cap, f"{set_name}-{lang}")
    out = []
    for qid in sorted(qids):
        ids = top[qid]
        if isinstance(ids, str):  # some configs store the list as a string
            ids = json.loads(ids.replace("'", '"'))
        cands = [[p, corpus[p], int(qrels[qid].get(p, 0))] for p in ids if p in corpus]
        if reorder:
            cands = bm25_order(queries[qid], cands)
        out.append({"set": set_name, "lang": lang, "slice": "native", "qid": qid,
                    "query": queries[qid], "cands": cands})
    return out


def indicqa(lang):
    ds = "mteb/IndicQARetrieval"
    queries = {r["_id"]: r["text"] for r in _rows(ds, f"{lang}-queries", "test")}
    corpus = {r["_id"]: ((r.get("title") or "") + " " + r["text"]).strip()
              for r in _rows(ds, f"{lang}-corpus", "test")}
    return bm25_tasks("indicqa", lang, "native", queries, corpus, _qrels(_rows(ds, f"{lang}-qrels", "test")))


def hinglish_bench():
    from huggingface_hub import hf_hub_download
    repo = "rahul27474/hinglish-retrieval-bench"

    def get(name):
        return hf_hub_download(repo, name, repo_type="dataset")

    corpus = {}
    for line in open(get("corpus.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        corpus[r["_id"]] = ((r.get("title") or "") + " " + r["text"]).strip()
    out = []
    for slice_, lang in (("hinglish", "hi-Latn"), ("hindi", "hi")):
        queries = {}
        for line in open(get(f"queries_{slice_}.jsonl"), encoding="utf-8"):
            r = json.loads(line)
            queries[r["_id"]] = r["text"]
        qrels: dict[str, dict[str, int]] = defaultdict(dict)
        with open(get(f"qrels_{slice_}.tsv"), encoding="utf-8") as f:
            next(f)
            for line in f:
                q, p, g = line.rstrip("\n").split("\t")
                qrels[q][p] = int(g)
        out += bm25_tasks("hinglish", lang, "romanised" if slice_ == "hinglish" else "native",
                          queries, corpus, qrels)
    return out


def build(out_dir: Path) -> dict:
    tasks = []
    for lang in ("hi", "bn", "te"):
        tasks += mteb_rerank("mteb/MIRACLReranking", "miracl", lang, "dev")
    for lang in INDICQA_LANGS:
        tasks += indicqa(lang)
    tasks += hinglish_bench()
    for lang in ("hi", "bn"):
        tasks += mteb_rerank("mteb/WikipediaRerankingMultilingual", "wikirerank", lang, "test", cap=CAP,
                             reorder=True)
    return write(tasks, out_dir)


def write(tasks: list[dict], out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "suite.jsonl"
    with open(path, "w", encoding="utf-8") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False, sort_keys=True) + "\n")
    groups = Counter((t["set"], t["lang"], t["slice"]) for t in tasks)
    pairs = Counter()
    for t in tasks:
        pairs[(t["set"], t["lang"], t["slice"])] += len(t["cands"])
    manifest = {
        "suite": "reranker_dev", "version": 1, "seed": SEED, "cap_per_group": CAP, "topk": TOPK,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "tasks": len(tasks), "pairs": sum(pairs.values()),
        "groups": [{"set": s, "lang": l, "slice": sl, "queries": n, "pairs": pairs[(s, l, sl)]}
                   for (s, l, sl), n in sorted(groups.items())],
        "sources": {
            "miracl": "mteb/MIRACLReranking (CC BY-SA 4.0), dev",
            "indicqa": "mteb/IndicQARetrieval (source ai4bharat/IndicQA, CC BY 4.0), test",
            "hinglish": "rahul27474/hinglish-retrieval-bench (Apache-2.0, synthetic), test",
            "wikirerank": "mteb/WikipediaRerankingMultilingual (CC BY-SA 3.0), test",
        },
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/eval/reranker_dev")
    m = build(Path(ap.parse_args().out))
    print(json.dumps({k: m[k] for k in ("tasks", "pairs", "sha256")}))
