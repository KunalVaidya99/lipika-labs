"""eval/reranker/examples.py: public-only guard, label check, sampling. All text is invented."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rex", ROOT / "eval/reranker/examples.py")
rex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rex)


def task(set_="miracl", lang="hi", qid="1", cands=(("a", "x y", 1), ("b", "z", 0))):
    return {"set": set_, "lang": lang, "slice": "native", "qid": qid, "query": "q", "cands": [list(c) for c in cands]}


def test_refuses_private_suites(tmp_path):
    for bad in (task(set_="miracl_train"), task(qid="hl-7")):
        p = tmp_path / "s.jsonl"
        p.write_text(json.dumps(bad))
        with pytest.raises(SystemExit):
            rex.load(p)


def test_audit_finds_identical_text_with_two_labels():
    a = rex.audit([task(), task(qid="2", cands=(("a", "x y", 1), ("b", "x  y", 0)))])["miracl/hi/native"]
    assert (a["questions"], a["questions_with_mislabelled_copy"], a["distinct_questions"]) == (2, 1, 1)


def test_pick_keeps_every_relevant_passage_and_caps_candidates():
    cands = [(str(i), f"t{i}", 1 if i == 90 else 0) for i in range(100)]
    got = rex.pick([task(cands=cands)], 5)
    assert len(got) == 1 and len(got[0]["cands"]) == 20 and any(c[2] for c in got[0]["cands"])


def test_load_keeps_unicode_line_breaks_inside_a_record(tmp_path):
    p = tmp_path / "s.jsonl"
    t = task(cands=(("a", "one\u2028two\x85three", 1),))
    p.write_text(json.dumps(t, ensure_ascii=False) + "\n", encoding="utf-8")
    assert rex.load(p) == [t]
