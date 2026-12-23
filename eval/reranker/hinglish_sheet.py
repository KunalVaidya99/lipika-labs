"""Hidden romanised-Hinglish reranker queries, written by Kunal (gate-1 decision R1, option C).
[P] protected. Runs only in CI against the private dataset; never prints query or passage text.

  make   pick N held-out MIRACL Hindi tasks from the hidden suite and write a sheet:
         qid, hindi_query, answer_passage, your_query, still_answers, notes
         Kunal fills your_query (how a person would type it in Roman letters, Hinglish is fine)
         and still_answers (yes/no: the passage still answers his version).
  merge  read the filled sheet back and build hinglish_suite.jsonl: same candidates and grades
         as the source task, query replaced, set "hinglish_hidden", lang "hi-Latn", slice
         romanised. Rows that are empty, not 'yes', or not mostly Latin letters are skipped.

The agent never reads the sheet. Only counts reach the repo.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import unicodedata
from pathlib import Path

SEED = 20261220
N = 120          # about 100 usable after skips
COLUMNS = ["qid", "hindi_query", "answer_passage", "your_query", "still_answers", "notes"]


def latin_share(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if "LATIN" in unicodedata.name(c, "")) / len(letters)


def make(hidden_suite: Path, out_csv: Path, n: int = N) -> dict:
    tasks = [json.loads(l) for l in hidden_suite.read_text(encoding="utf-8").splitlines() if l.strip()]
    hi = sorted((t for t in tasks if t["lang"] == "hi"), key=lambda t: t["qid"])
    random.Random(SEED).shuffle(hi)
    rows = []
    for t in hi[:n]:
        pos = next(c for c in t["cands"] if c[2] > 0)
        rows.append({"qid": t["qid"], "hindi_query": t["query"],
                     "answer_passage": re.sub(r"\s+", " ", pos[1])[:700],
                     "your_query": "", "still_answers": "", "notes": ""})
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return {"rows": len(rows), "available_hi_tasks": len(hi)}


def merge(hidden_suite: Path, filled_csv: Path, out_dir: Path) -> dict:
    by_qid = {}
    for l in hidden_suite.read_text(encoding="utf-8").splitlines():
        if l.strip():
            t = json.loads(l)
            if t["lang"] == "hi":
                by_qid[t["qid"]] = t
    skipped = {"empty": 0, "not_yes": 0, "not_latin": 0, "unknown_qid": 0, "same_as_hindi": 0}
    out = []
    with filled_csv.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            q = (row.get("your_query") or "").strip()
            if not q:
                skipped["empty"] += 1
                continue
            if (row.get("still_answers") or "").strip().lower() not in ("yes", "y"):
                skipped["not_yes"] += 1
                continue
            if latin_share(q) < 0.8:
                skipped["not_latin"] += 1
                continue
            src = by_qid.get((row.get("qid") or "").strip())
            if src is None:
                skipped["unknown_qid"] += 1
                continue
            if q == src["query"]:
                skipped["same_as_hindi"] += 1
                continue
            out.append({**src, "set": "hinglish_hidden", "lang": "hi-Latn", "slice": "romanised",
                        "qid": "hl-" + src["qid"], "query": q})
    out_dir.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(t, ensure_ascii=False) + "\n" for t in out)
    (out_dir / "hinglish_suite.jsonl").write_text(body, encoding="utf-8")
    manifest = {"suite": "reranker_hinglish_hidden", "version": 1, "option": "C (romanised questions; written by an AI model unless Kunal fills the sheet, decision D2)",
                "tasks": len(out), "pairs": sum(len(t["cands"]) for t in out), "skipped": skipped,
                "sha256": hashlib.sha256(body.encode()).hexdigest()}
    (out_dir / "hinglish_manifest.json").write_text(json.dumps(manifest, indent=1))
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["make", "merge"])
    ap.add_argument("--hidden-suite", required=True)
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--out", help="merge: output folder")
    a = ap.parse_args()
    if a.step == "make":
        print(json.dumps(make(Path(a.hidden_suite), Path(a.sheet))))
    else:
        m = merge(Path(a.hidden_suite), Path(a.sheet), Path(a.out))
        print(json.dumps({k: m[k] for k in ("tasks", "pairs", "skipped")}))


if __name__ == "__main__":
    main()
