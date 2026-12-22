"""Reranker scorer (brief 6.7).  [P] protected: fixed code, run by CI.

Scores one model on a suite file from eval/reranker/suite.py and writes metrics JSON.
The model is loaded with sentence-transformers CrossEncoder (plain transformers underneath);
never with Lipika training code. Special model names:
  first-stage   keep the suite's candidate order (BM25 or the set's published retriever)

Metric: nDCG@10 with linear gain (trec_eval convention), per query, averaged per group
(set, lang, slice). Headlines: macro average over groups; plus native vs romanised.

Usage: python eval/scorers/reranker.py --suite data/eval/reranker_dev/suite.jsonl \
           --model BAAI/bge-reranker-v2-m3 --out results.json [--max-length 512] [--limit N]
           [--sets miracl,indicqa]   (shard; eval/reranker/report.py merges shards)
       Hidden tests: --suite a.jsonl b.jsonl --part 0/6 --aggregate-only
           writes only n / sum / sum of squares per group (eval/reranker/hidden_report.py adds the
           parts up); no question ids, no per-question rows, no file paths.
"""
from __future__ import annotations

import argparse
import json
import math
import platform
import time
from collections import defaultdict
from statistics import mean


def ndcg_at_k(labels_in_ranked_order: list[int], all_labels: list[int], k: int = 10) -> float:
    def dcg(ls):
        return sum(g / math.log2(i + 2) for i, g in enumerate(ls[:k]))
    ideal = dcg(sorted(all_labels, reverse=True))
    return dcg(labels_in_ranked_order) / ideal if ideal > 0 else 0.0


def rank(scores: list[float]) -> list[int]:
    """Indices by descending score; ties keep the first-stage order."""
    return sorted(range(len(scores)), key=lambda i: (-scores[i], i))


def summarise(per_query: list[dict]) -> dict:
    groups: dict[str, list[float]] = defaultdict(list)
    for r in per_query:
        groups[f"{r['set']}/{r['lang']}/{r['slice']}"].append(r["ndcg10"])
    by_group = {g: round(mean(v), 4) for g, v in sorted(groups.items())}
    native = [v for g, v in by_group.items() if g.endswith("/native")]
    roman = [v for g, v in by_group.items() if g.endswith("/romanised")]
    return {
        "ndcg10_macro": round(mean(by_group.values()), 4),
        "ndcg10_native_macro": round(mean(native), 4) if native else None,
        "ndcg10_romanised_macro": round(mean(roman), 4) if roman else None,
        "by_group": by_group,
        "queries": {g: len(v) for g, v in sorted(groups.items())},
    }


def part_of(tasks: list[dict], part: str) -> list[dict]:
    """"i/n" -> every n-th task starting at i (the n parts cover the suite once)."""
    i, n = (int(x) for x in part.split("/"))
    if not 0 <= i < n:
        raise ValueError(f"bad --part {part!r}")
    return tasks[i::n]


def aggregate(per_query: list[dict], paired_qids: set[str] = frozenset()) -> dict:
    """Hidden tests: sums per group only. `paired_qids` are the Hindi questions that also exist in
    romanised form; their native-script scores are added as an extra group `paired/...` so both
    spellings can be compared on the same questions."""
    groups: dict[str, list[float]] = defaultdict(list)
    for r in per_query:
        groups[f"{r['set']}/{r['lang']}/{r['slice']}"].append(r["ndcg10"])
        if r["lang"] == "hi" and r["qid"] in paired_qids:
            groups[f"paired/{r['lang']}/{r['slice']}"].append(r["ndcg10"])
    return {g: {"n": len(v), "sum": round(sum(v), 6), "sum_sq": round(sum(x * x for x in v), 6)}
            for g, v in sorted(groups.items())}


def score_tasks(tasks: list[dict], score_fn) -> list[dict]:
    out = []
    for t in tasks:
        labels = [c[2] for c in t["cands"]]
        scores = score_fn(t["query"], [c[1] for c in t["cands"]])
        order = rank(scores)
        out.append({"set": t["set"], "lang": t["lang"], "slice": t["slice"], "qid": t["qid"],
                    "ndcg10": ndcg_at_k([labels[i] for i in order], labels)})
    return out


_QWEN_PREFIX = ('<|im_start|>system\nJudge whether the Document meets the requirements based on the '
                'Query and the Instruct provided. Note that the answer can only be "yes" or "no".'
                '<|im_end|>\n<|im_start|>user\n<Instruct>: Given a web search query, retrieve '
                'relevant passages that answer the query\n<Query>: ')
_QWEN_SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"

# Input templates a model's own card requires (copied from the card, not tuned by us).
FORMATS = {
    "tomaarsen/Qwen3-Reranker-0.6B-seq-cls": (
        lambda q: f"{_QWEN_PREFIX}{q}\n", lambda d: f"<Document>: {d}{_QWEN_SUFFIX}"),
}


# Models scored with their own remote `compute_score` (as on their card), not sentence-transformers:
# their remote code needs an older transformers, and old sentence-transformers clashes with new datasets.
COMPUTE_SCORE = {"jinaai/jina-reranker-v2-base-multilingual"}


def _load_compute_score(name: str, max_length: int, fp16: bool):
    import torch
    from transformers import AutoModelForSequenceClassification
    device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    half = fp16 and device == "cuda"
    m = AutoModelForSequenceClassification.from_pretrained(
        name, trust_remote_code=True, torch_dtype=torch.float16 if half else torch.float32).to(device).eval()

    def fn(q, docs):
        with torch.no_grad():
            scores = m.compute_score([[q, d] for d in docs], max_length=max_length,
                                     batch_size=64 if device == "cuda" else 32)
        scores = [float(x) for x in (scores if isinstance(scores, list) else [scores])]
        if any(math.isnan(x) or math.isinf(x) for x in scores):
            raise RuntimeError(f"{name} returned NaN/inf scores on {device}: refusing to score")
        return scores
    return fn, {"params": sum(p.numel() for p in m.parameters()), "device": device,
                "dtype": "float16" if half else "float32"}


def load_model(name: str, max_length: int, fp16: bool = True):
    if name == "first-stage":
        return lambda q, docs: [-i for i in range(len(docs))], {}
    if name in COMPUTE_SCORE:
        return _load_compute_score(name, max_length, fp16)
    import torch
    from sentence_transformers import CrossEncoder
    device = ("cuda" if torch.cuda.is_available()
              else "mps" if torch.backends.mps.is_available() else "cpu")
    half = fp16 and device == "cuda"
    kw = {"torch_dtype": torch.float16} if half else None
    try:
        m = CrossEncoder(name, max_length=max_length, trust_remote_code=True, device=device,
                         model_kwargs=kw)
    except TypeError:  # sentence-transformers < 4 (side install for old remote code)
        m = CrossEncoder(name, max_length=max_length, trust_remote_code=True, device=device,
                         automodel_args=kw or {})
    params = sum(p.numel() for p in m.model.parameters())
    fq, fd = FORMATS.get(name, (lambda q: q, lambda d: d))
    if name in FORMATS:
        # The template's suffix sits after the document; plain truncation would cut it off and
        # break the yes/no read-out (Qwen3 scored 0.25 on Telugu on 2026-12-19). Cut the
        # document itself so query + document + template fit in max_length.
        tok = m.tokenizer
        overhead = len(tok(fq("") + fd(""), add_special_tokens=True)["input_ids"]) + 8

        def cut(q, d):
            room = max_length - overhead - len(tok(q, add_special_tokens=False)["input_ids"])
            ids = tok(d, add_special_tokens=False)["input_ids"]
            return d if len(ids) <= room else tok.decode(ids[:max(room, 16)])
    else:
        def cut(q, d):
            return d

    def fn(q, docs):
        scores = [float(s) for s in m.predict([(fq(q), fd(cut(q, d))) for d in docs],
                                               batch_size=64 if device == "cuda" else 32,
                                               show_progress_bar=False)]
        if any(math.isnan(x) or math.isinf(x) for x in scores):
            raise RuntimeError(f"{name} returned NaN/inf scores on {device}: refusing to score")
        return scores
    return fn, {"params": params, "device": str(m.model.device),
                "dtype": "float16" if half else "float32"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True, nargs="+")
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-length", type=int, default=512)
    ap.add_argument("--limit", type=int, default=0, help="first N tasks only (smoke tests)")
    ap.add_argument("--sets", default="", help="comma-separated set names (shards); default all")
    ap.add_argument("--part", default="0/1", help="i/n: score every n-th task starting at i")
    ap.add_argument("--aggregate-only", action="store_true", help="hidden tests: write group sums only")
    a = ap.parse_args()
    tasks = [json.loads(line) for path in a.suite for line in open(path, encoding="utf-8") if line.strip()]
    paired = {t["qid"][3:] for t in tasks if t["qid"].startswith("hl-")}
    if a.aggregate_only and (a.limit or a.sets):
        ap.error("--aggregate-only scores whole suites; use --part, not --limit or --sets")
    if a.sets:
        keep = set(a.sets.split(","))
        tasks = [t for t in tasks if t["set"] in keep]
    if a.limit:
        tasks = tasks[: a.limit]
    tasks = part_of(tasks, a.part)
    fn, info = load_model(a.model, a.max_length)
    t0 = time.time()
    try:
        per_query = score_tasks(tasks, fn)
    except RuntimeError as e:
        if info.get("dtype") != "float16":
            raise
        print(f"fp16 failed ({e}); rescoring in float32")
        fn, info = load_model(a.model, a.max_length, fp16=False)
        t0 = time.time()
        per_query = score_tasks(tasks, fn)
    secs = time.time() - t0
    pairs = sum(len(t["cands"]) for t in tasks)
    if a.aggregate_only:
        out = {"model": a.model, **info, "max_length": a.max_length, "part": a.part, "pairs": pairs,
               "seconds": round(secs, 1), "aggregate_only": True, "groups": aggregate(per_query, paired)}
        with open(a.out, "w") as f:
            json.dump(out, f, indent=1)
        return
    result = {"model": a.model, **info, "max_length": a.max_length, "suite": ",".join(a.suite),
              "pairs": pairs, "seconds": round(secs, 1),
              "pairs_per_second": round(pairs / secs, 1) if secs else None,
              "sets": a.sets or "all", "machine": platform.platform(),
              **summarise(per_query), "per_query": per_query}
    with open(a.out, "w") as f:
        json.dump(result, f, indent=1)
    print(json.dumps({k: result[k] for k in ("model", "ndcg10_macro", "ndcg10_native_macro",
                                             "ndcg10_romanised_macro", "pairs_per_second")}))


if __name__ == "__main__":
    main()
