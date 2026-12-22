import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval" / "scorers"))
import reranker as sc  # noqa: E402

_spec = importlib.util.spec_from_file_location("hidden_report", ROOT / "eval" / "reranker" / "hidden_report.py")
hr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hr)


def _tasks():
    def t(set_, lang, slice_, qid):
        return {"set": set_, "lang": lang, "slice": slice_, "qid": qid, "query": "SECRET question",
                "cands": [["p1", "SECRET bad", 0], ["p2", "SECRET good", 1]]}
    out = [t("miracl_hidden", lang, "native", f"{lang}{i}") for lang in ("hi", "bn", "te") for i in range(4)]
    return out + [t("hinglish_hidden", "hi-Latn", "romanised", f"hl-hi{i}") for i in range(2)]


EXPECTED = {**{f"miracl_hidden/{x}/native": 4 for x in ("hi", "bn", "te")}, hr.MAIN[3]: 2, hr.PAIRED: 2}


def _run(tmp_path, monkeypatch, parts=3):
    tasks = _tasks()
    (tmp_path / "a.jsonl").write_text("".join(json.dumps(t) + "\n" for t in tasks[:12]))
    (tmp_path / "b.jsonl").write_text("".join(json.dumps(t) + "\n" for t in tasks[12:]))
    files = []
    for i in range(parts):
        out = tmp_path / f"out-{i}.json"
        monkeypatch.setattr(sys, "argv", ["x", "--suite", str(tmp_path / "a.jsonl"), str(tmp_path / "b.jsonl"),
                                          "--model", "first-stage", "--part", f"{i}/{parts}",
                                          "--aggregate-only", "--out", str(out)])
        sc.main()
        files.append(out)
    return files


def test_parts_add_up_to_the_whole_and_hold_no_text(tmp_path, monkeypatch):
    files = _run(tmp_path, monkeypatch)
    raw = "".join(f.read_text() for f in files)
    assert "SECRET" not in raw and "per_query" not in raw and "qid" not in raw and ".jsonl" not in raw
    r = hr.merge(files, EXPECTED)["first-stage"]
    whole = sc.summarise(sc.score_tasks(_tasks(), lambda q, d: [-i for i in range(len(d))]))
    assert r["complete"] and r["ndcg10_macro"] == whole["ndcg10_macro"]
    assert r["groups"][hr.PAIRED]["n"] == 2
    assert "first-stage" in hr.table({"first-stage": r}, ["m/x"]) and "m/x" in hr.table({}, ["m/x"])


def test_missing_part_gives_no_numbers(tmp_path, monkeypatch):
    r = hr.merge(_run(tmp_path, monkeypatch)[:2], EXPECTED)["first-stage"]
    assert not r["complete"] and "ndcg10_macro" not in r


def test_planted_per_question_rows_are_refused(tmp_path, monkeypatch):
    f = _run(tmp_path, monkeypatch, parts=1)[0]
    d = json.loads(f.read_text())
    f.write_text(json.dumps({**d, "per_query": [{"qid": "x"}]}))
    with pytest.raises(SystemExit):
        hr.merge([f], EXPECTED)
    d["groups"][hr.MAIN[0]]["qids"] = ["x"]
    f.write_text(json.dumps(d))
    with pytest.raises(SystemExit):
        hr.merge([f], EXPECTED)


def test_interval_matches_hand_calculation(tmp_path):
    g = {k: {"n": 4, "sum": 2.0, "sum_sq": 2.0} for k in hr.MAIN}  # scores 1,1,0,0: sd^2 = 1/3
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"model": "m", "part": "0/1", "pairs": 1, "seconds": 1, "aggregate_only": True, "groups": g}))
    r = hr.merge([f], {k: 4 for k in hr.MAIN})["m"]
    half = 1.96 * (4 * (1 / 3) / 4) ** 0.5 / 4
    assert r["macro_ci95"] == [round(0.5 - half, 4), round(0.5 + half, 4)]
