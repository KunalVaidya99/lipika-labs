"""Paired comparison of two PII models. All rows are invented offsets; no text."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("pii_paired", ROOT / "eval/pii/paired.py")
pp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pp)
HR = ["PAN"]


def _res(name, hits, sha="s", n=100):
    """Message i holds one PAN (found when i is in hits); every 4th message holds nothing."""
    rows = []
    for i in range(n):
        gold = [] if i % 4 == 0 else [[0, 10, "PAN"]]
        pred = [[0, 10, "PAN", "PAN", 1.0]] if i in hits else []
        rows.append({"set": "pii_hidden_a", "doc_id": f"a{i:03d}-0", "script": "mixed", "gold": gold, "pred": pred})
    return {"model": name, "suite_sha256": sha, "limit": 0, "per_doc": rows}


def test_same_predictions_give_zero_difference():
    a = _res("m/a", set(range(0, 100, 3)))
    m = pp.compare(a, {**a, "model": "m/b"}, HR, n=200)["metrics"]
    assert all(v["diff"] == 0 and v["diff_ci95"] == [0, 0] for v in m.values())


def test_paired_interval_shows_a_lead_that_separate_intervals_hide():
    base = {i for i in range(100) if i % 4 and i % 3}
    better = base | {i for i in range(0, 100, 9) if i % 4}
    a, b = _res("m/a", better), _res("m/b", base)
    r = pp.compare(a, b, HR, n=1000)
    f = r["metrics"]["f1_exact"]
    assert f["diff"] > 0 and f["diff_ci95"][0] > 0
    ca, cb = (pp.sc.summarise(x["per_doc"], HR, ["PAN"], 1000) for x in (a, b))
    assert f["a"] == ca["f1_exact"] and f["b"] == cb["f1_exact"]          # same numbers as the scorer
    assert ca["ci95"]["f1_exact"][0] < cb["ci95"]["f1_exact"][1]          # separate intervals overlap


def test_order_of_rows_does_not_matter_but_documents_must_match():
    a, b = _res("m/a", {1, 2}), _res("m/b", {2, 3})
    want = pp.compare(a, b, HR, n=100)
    assert pp.compare(a, {**b, "per_doc": b["per_doc"][::-1]}, HR, n=100) == want
    for bad in ({**b, "suite_sha256": "other"}, {**b, "limit": 5}, {**b, "per_doc": b["per_doc"][1:]},
                {**b, "per_doc": b["per_doc"] + b["per_doc"][:1]}):
        with pytest.raises(SystemExit):
            pp.compare(a, bad, HR, n=10)


def test_check_refuses_planted_rows():
    r = pp.compare(_res("m/a", {1, 2}), _res("m/b", {2, 3}), HR, n=100)
    pp.check(r)
    assert "a001" not in json.dumps(r) and "per_doc" not in json.dumps(r)
    m = r["metrics"]
    for bad in ({**r, "per_doc": []}, {**r, "docs": ["a001-0"]}, {**r, "model_a": "x" * 500},
                {**r, "metrics": {**m, "a001-0": m["f1_exact"]}},
                {**r, "metrics": {**m, "f1_exact": {**m["f1_exact"], "text": "SECRET"}}},
                {**r, "metrics": {**m, "f1_exact": {**m["f1_exact"], "a": "SECRET"}}}):
        with pytest.raises(SystemExit):
            pp.check(bad)
