"""Overlap check and data builder. Texts are invented; planted copies of test questions must block the run."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
import build_data as bd  # noqa: E402
import overlap as ov  # noqa: E402

LONG = "नदी के किनारे बसा यह पुराना नगर अपने मेले और मिट्टी के बर्तनों के लिए दूर दूर तक जाना जाता है और हर साल हजारों लोग आते हैं"
TESTS = [{"set": "hidden/hi", "query": "कुंभ मेला कितने साल में लगता है?", "answers": [LONG, "छोटा उत्तर"]},
         {"set": "hinglish/hi-Latn", "query": "kumbh mela kitne saal me lagta hai", "answers": []}]


def embed(texts):
    """Stand-in for the embedding model: texts that hold "बारह वर्ष" mean the same as test question 0."""
    v = np.array([[1.0, 0, 0] if "कुंभ" in t or "बारह वर्ष" in t else [0, 1.0, 0] if "kumbh" in t else [0, 0, 1.0] for t in texts])
    return v


T = ov.Tests(TESTS, embed)
GOOD = {"query": "सांभर झील किस राज्य में है?", "pos": "सांभर झील राजस्थान में है", "neg": ["और कुछ", "कुछ नहीं"], "lang": "hi"}


@pytest.mark.parametrize("change,kind", [
    ({"query": "कुंभ मेला  कितने साल में लगता है"}, 0), ({"query": "Kumbh Mela kitne saal me lagta hai??"}, 0),
    ({"query": "कुंभ\u200d मेला कितने साल में लगता है।"}, 0), ({"query": "kumbh mela kitne saal mein lagta hai"}, 1),
    ({"query": "बारह वर्ष वाला मेला कौन सा है?"}, 2), ({"pos": LONG}, 3), ({"neg": ["ठीक", LONG + "।"]}, 3),
    ({"pos": "पहले वाक्य में कुछ और लिखा है। " + LONG + " और फिर बहुत सारी नई बातें लिखी गई हैं।"}, 3), ({"pos": "छोटा उत्तर।"}, 3)])
def test_planted_copies_are_found(change, kind):
    r = ov.check([GOOD, {**GOOD, **change}], T)
    assert not r["passed"] and r["matched"] == 1 and r["by_kind"][ov.KINDS[kind]] == 1


def test_clean_then_check():
    rows = [GOOD, {**GOOD, "query": TESTS[0]["query"]}]
    kept, n = ov.clean(rows, T)
    assert kept == [GOOD] and n["matched"] == 1
    assert ov.check(kept, T)["passed"]
    assert not ov.check([*kept, rows[1]], T)["passed"]          # slipped in after cleaning


def test_a_check_that_could_not_run_does_not_pass():
    assert not ov.check([GOOD], ov.Tests(TESTS))["passed"]       # no meaning check
    assert not ov.check([], T)["passed"]
    assert not ov.check([GOOD], ov.Tests([], embed))["passed"]


def test_report_holds_counts_only():
    text = json.dumps(ov.check([{**GOOD, "query": TESTS[0]["query"]}], T), ensure_ascii=False)
    assert "कुंभ" not in text and "सांभर" not in text


def test_held_out_questions_and_unlabelled_passages():
    topics = {f"q{i}": f"प्रश्न {i} क्या है" for i in range(6)}
    docs = {f"d{i}": f"प्रश्न {i} का उत्तर यहाँ है" for i in range(20)}
    qrels = {q: {f"d{i}": 1, f"d{i + 6}": 0} for i, q in enumerate(topics)}
    rec = {"negatives": 3, "positives_per_question": 2, "max_questions": 0}
    rows = bd.rows_for("hi", topics, qrels, docs, {"q2", "q4"}, rec)
    assert {r["query"] for r in rows} == {topics[q] for q in ("q0", "q1", "q3", "q5")}
    assert all(set(r) == {"query", "pos", "neg", "lang"} and len(r["neg"]) == 3 and r["pos"] not in r["neg"] for r in rows)
    assert rows[0]["neg"][0] == docs["d6"]                       # passages people marked wrong come first
    assert len(bd.rows_for("hi", topics, qrels, docs, set(), {**rec, "max_questions": 2})) == 2


def test_only_licensed_sources():
    listed = yaml.safe_load((ROOT / "data/public_sources.yaml").read_text())
    for f in (ROOT / "data/recipes").glob("*.yaml"):
        assert len(bd.sources(yaml.safe_load(f.read_text()), listed)) == 2
    rec = yaml.safe_load((ROOT / "data/recipes/reranker-miracl.yaml").read_text())
    for bad in ({**rec, "sources": ["miracl_train", "mystery"]}, {**rec, "sources": ["miracl_train"]}, {**rec, "negatives": 0},
                {**rec, "languages": ["fr"]}, {**rec, "more": 1}):
        with pytest.raises(SystemExit):
            bd.sources(bad, listed)
    for field, v in (("licence", ""), ("use", "evaluation"), ("revision", None)):
        with pytest.raises(SystemExit):
            bd.sources(rec, {**listed, "miracl_corpus": {**listed["miracl_corpus"], field: v}})


def test_files_are_split_on_newline_only(tmp_path):
    (tmp_path / "x").write_text(json.dumps({"a": "one\u2028two"}, ensure_ascii=False) + "\n", encoding="utf-8")
    assert bd.lines(tmp_path / "x") == [{"a": "one\u2028two"}]
