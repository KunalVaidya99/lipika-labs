"""Public PII test split by release scope.  [P] protected: fixed code, no model is run.

The public suite (eval/pii/suite.py) mixes Hindi, Hinglish and English with 11 other languages, and
two of its sets have quirks that change the ranking. This reads the per-document predictions the
scorer already wrote and reports, per model:
  scope      Hindi, Hinglish and English documents (first release); "later" = every other language;
  names      IndiaPII chat logs do not label the customer's name in front of each line
             ("[10:49] Dax: ..."), so a model that marks it loses precision. The adjusted score ignores
             (neither rewards nor punishes) predictions on those unlabelled names. "Agent" is not a name.
It also counts distinct texts among documents without personal details: repeats are not evidence.

Usage: python eval/pii/scope.py --suite SUITE.jsonl --results DIR --out runs/baselines/pii/YYYY-MM-DD
DIR is searched for the scorer's JSON files (one per model x set). Writes scope.json and scope.md.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _scorer():
    spec = importlib.util.spec_from_file_location("pii_scorer", ROOT / "eval" / "scorers" / "pii.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sc = _scorer()
SPEAKER = re.compile(r"(?m)^\[\d\d:\d\d\] ([^:\n]{1,40}):")
# the suite's own language codes that mean Hindi, Hinglish or English
CODES = {"hi": "hi", "mixed": "hi", "code": "hi", "en": "en", "ocr": "en", "llm": "en"}


def language(lang: str) -> str:
    base = lang.split("/")[0].split("-")[0]
    return CODES.get(base, base)


def in_scope(doc: dict) -> bool:
    return language(doc["lang"]) in ("hi", "en")


def unlabelled_speakers(doc: dict) -> list[list]:
    """Spans of customer names in front of IndiaPII chat lines that the answers do not label."""
    if doc["set"] != "indiapii":
        return []
    return [[*m.span(1), "UNLABELLED_SPEAKER"] for m in SPEAKER.finditer(doc["text"])
            if m.group(1) != "Agent" and not any(s < m.end(1) and m.start(1) < e for s, e, _ in doc["spans"])]


def split(suite: list[dict], results: list[dict], high_risk) -> dict:
    docs = {(d["set"], d["doc_id"]): d for d in suite}
    hr, preds = set(high_risk), defaultdict(dict)
    for r in results:
        for row in r["per_doc"]:
            preds[r["model"]][(row["set"], row["doc_id"])] = row
    models = {}
    for name, rows in preds.items():
        if set(rows) != set(docs):
            continue  # incomplete: never average over the part it has
        groups = defaultdict(list)
        for k, d in docs.items():
            raw = sc.doc_stats(rows[k], hr)
            groups["all"].append(raw)
            if in_scope(d):
                groups["scope"].append(raw)
                fixed = {**rows[k], "ignore": rows[k].get("ignore", []) + unlabelled_speakers(d)}
                groups["scope_adjusted"].append(sc.doc_stats(fixed, hr))
            else:
                groups["later"].append(raw)
                groups["later:" + language(d["lang"])].append(raw)
        models[name] = {}
        for g, s in groups.items():
            h = sc._headline(s)
            models[name][g] = {k: h[k] for k in ("f1_exact", "high_risk_recall_exact", "docs", "gold_spans")}
    empty = [d for d in suite if in_scope(d) and not d["spans"] and not d["ignore"]]
    return {"models": models,
            "scope_docs": sum(map(in_scope, suite)), "later_docs": sum(not in_scope(d) for d in suite),
            "speaker_names_unlabelled": sum(len(unlabelled_speakers(d)) for d in suite),
            "scope_no_pii_docs": len(empty), "scope_no_pii_distinct_texts": len({d["text"] for d in empty})}


def table(res: dict) -> str:
    ms = sorted(res["models"].items(), key=lambda kv: -kv[1]["scope_adjusted"]["f1_exact"])
    langs = sorted({g for _, m in ms for g in m if g.startswith("later:")})
    out = ["# Public PII test split by release scope", "",
           f"Exact F1 (0 to 1, higher is better). First release = Hindi, Hinglish and English "
           f"({res['scope_docs']} documents); later languages = {res['later_docs']} documents, nearly all from "
           "IndicPIIDetX, which the CobuildX team made. \"Names fixed\" ignores predictions on "
           f"{res['speaker_names_unlabelled']} customer names that IndiaPII's chat logs leave unlabelled. "
           f"The first-release part has {res['scope_no_pii_docs']} documents without personal details but only "
           f"{res['scope_no_pii_distinct_texts']} different texts, so no false-alarm rate is shown here; use the "
           "private test for that. Lists the models whose predictions were given to the script, if complete. Made by eval/pii/scope.py.", "",
           "| Model | All | First release | First release, names fixed | Later languages |",
           "| --- | --- | --- | --- | --- |"]
    out += [f"| `{n}` | " + " | ".join(f"{m[g]['f1_exact']:.3f}" for g in ("all", "scope", "scope_adjusted", "later"))
            + " |" for n, m in ms]
    n0 = ms[0][1]
    out += ["", "## Later languages (about 90 to 180 documents each: small, treat as a first look)", "",
            "| Model | " + " | ".join(f"{g[6:]} ({n0[g]['docs']})" for g in langs) + " |",
            "| --- |" + " --- |" * len(langs)]
    out += [f"| `{n}` | " + " | ".join(f"{m[g]['f1_exact']:.2f}" for g in langs) + " |" for n, m in ms]
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", type=Path, required=True)
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    suite = [json.loads(x) for x in a.suite.read_text(encoding="utf-8").split("\n") if x.strip()]
    results = []
    for p in sorted(a.results.rglob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(r, dict) and "per_doc" in r and "model" in r and not int(r.get("limit") or 0):
            results.append(r)
    res = split(suite, results, sc.load_config()["high_risk"])
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "scope.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    (a.out / "scope.md").write_text(table(res), encoding="utf-8")
    print(table(res))


if __name__ == "__main__":
    main()
