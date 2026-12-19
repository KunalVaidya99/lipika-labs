"""Reranker hidden split, option A (decision R1, 2026-12-19).  [P] protected: run by CI only.

Holds out about 15% of MIRACL *train* queries for hi, bn and te, chosen with a random key that
exists only inside the CI job, and turns them into reranking tasks:
  candidates = BM25 top-30 over the language's judged-passage pool + every judged positive.
Unjudged candidates count as not relevant (standard pooled evaluation).

Outputs (to --out, then uploaded by CI to the PRIVATE dataset lipika-labs/reranker-hidden):
  suite.jsonl            tasks, same format as the dev suite
  train_exclusions.json  held-out MIRACL query ids per language; the training-data builder
                         downloads this in CI and drops those queries
  manifest.json          counts and sha256 only (no ids, no text). CI commits only this file to
                         eval/manifests/reranker_hidden.json.

The split is made once. If the private dataset already has a suite, CI refuses to rebuild it
unless a person re-runs the workflow with force=true (that would invalidate earlier gates).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import secrets
from collections import defaultdict
from pathlib import Path

from suite import BM25, pool_with_positives

LANGS = ("hi", "bn", "te")
FRACTION = 0.15
TOPK = 30
REPO = "miracl/miracl"
CORPUS = "miracl/miracl-corpus"


def held_out(qids: list[str], key: str, fraction: float = FRACTION) -> set[str]:
    """Deterministic given the key; the key is random per build and never stored in the repo."""
    cut = int(fraction * 2**32)
    return {q for q in qids
            if int.from_bytes(hashlib.sha256(f"{key}:{q}".encode()).digest()[:4], "big") < cut}


def read_topics(path) -> dict[str, str]:
    out = {}
    for line in open(path, encoding="utf-8"):
        qid, text = line.rstrip("\n").split("\t", 1)
        out[qid] = text
    return out


def read_qrels(path) -> dict[str, dict[str, int]]:
    q: dict[str, dict[str, int]] = defaultdict(dict)
    for line in open(path, encoding="utf-8"):
        qid, _, pid, rel = line.split()
        q[qid][pid] = int(rel)
    return q


def tasks_for(lang, topics, qrels, pool_docs, chosen):
    pids = sorted(pool_docs)
    bm = BM25([pool_docs[p] for p in pids])
    out = []
    for qid in sorted(chosen):
        pos = sorted(p for p, r in qrels[qid].items() if r > 0 and p in pool_docs)
        if not pos:
            continue
        cands = pool_with_positives([pids[i] for i in bm.top(topics[qid], TOPK)], pos, TOPK)
        out.append({"set": "miracl_hidden", "lang": lang, "slice": "native", "qid": qid,
                    "query": topics[qid],
                    "cands": [[p, pool_docs[p], int(qrels[qid].get(p, 0))] for p in cands]})
    return out


def build(out_dir: Path) -> dict:
    from huggingface_hub import HfApi, hf_hub_download
    key = secrets.token_hex(16)
    tasks, exclusions = [], {}
    for lang in LANGS:
        base = f"miracl-v1.0-{lang}"
        topics = read_topics(hf_hub_download(REPO, f"{base}/topics/topics.{base}-train.tsv", repo_type="dataset"))
        qrels = read_qrels(hf_hub_download(REPO, f"{base}/qrels/qrels.{base}-train.tsv", repo_type="dataset"))
        dev_qrels = read_qrels(hf_hub_download(REPO, f"{base}/qrels/qrels.{base}-dev.tsv", repo_type="dataset"))
        judged = {p for d in (qrels, dev_qrels) for q in d.values() for p in q}
        pool_docs = {}
        files = [f.rfilename for f in HfApi().dataset_info(CORPUS).siblings
                 if f.rfilename.startswith(f"miracl-corpus-v1.0-{lang}/")]
        for fn in files:
            with gzip.open(hf_hub_download(CORPUS, fn, repo_type="dataset"), "rt", encoding="utf-8") as f:
                for line in f:
                    d = json.loads(line)
                    if d["docid"] in judged:
                        pool_docs[d["docid"]] = (d.get("title", "") + " " + d["text"]).strip()
        chosen = held_out(sorted(q for q in qrels if q in topics), key)
        exclusions[lang] = sorted(chosen)
        tasks += tasks_for(lang, topics, qrels, pool_docs, chosen)
    out_dir.mkdir(parents=True, exist_ok=True)
    suite_path = out_dir / "suite.jsonl"
    with open(suite_path, "w", encoding="utf-8") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False, sort_keys=True) + "\n")
    (out_dir / "train_exclusions.json").write_text(json.dumps(exclusions) + "\n")
    counts = defaultdict(lambda: {"queries": 0, "pairs": 0})
    for t in tasks:
        counts[t["lang"]]["queries"] += 1
        counts[t["lang"]]["pairs"] += len(t["cands"])
    manifest = {"suite": "reranker_hidden", "version": 1, "option": "A (held-out MIRACL train)",
                "fraction": FRACTION, "topk": TOPK,
                "sha256": hashlib.sha256(suite_path.read_bytes()).hexdigest(),
                "exclusions_sha256": hashlib.sha256((out_dir / "train_exclusions.json").read_bytes()).hexdigest(),
                "by_lang": dict(counts), "tasks": len(tasks)}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    m = build(Path(ap.parse_args().out))
    print(json.dumps({"tasks": m["tasks"], "by_lang": m["by_lang"]}))  # counts only, never text
