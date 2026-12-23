"""Paired comparison of two rerankers. Scores are invented; "SECRET" must never leave a job."""
import importlib.util
import json
import random
import statistics
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("rr_paired", ROOT / "eval/reranker/paired.py")
pp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pp)
EXP = dict(zip(pp.hr.MAIN, (40, 50, 60, 30)))


def _rows(seed=1, lead=0.0):
    r = random.Random(seed)
    out = []
    for g, n in EXP.items():
        s, lang, sl = g.split("/")
        for i in range(n):
            b = r.uniform(0.2, 0.9)
            out.append(({"set": s, "lang": lang, "slice": sl, "qid": f"SECRET-{lang}{i}"}, b + lead + r.uniform(-.05, .05), b))
    r.shuffle(out)
    return [{**k, "ndcg10": a} for k, a, _ in out], [{**k, "ndcg10": b} for k, _, b in out]


def _parts(ra, rb, n=3):
    return [{"model_a": "x/a", "model_b": "x/b", "part": f"{i}/{n}", "aggregate_only": True,
             "groups": pp.sums(ra[i::n], rb[i::n])} for i in range(n)]


def test_parts_give_the_same_answer_as_all_questions_at_once():
    ra, rb = _rows(lead=0.03)
    r = pp.merge(_parts(ra, rb), EXP)
    g = pp.hr.MAIN[0]
    d = [x["ndcg10"] - y["ndcg10"] for x, y in zip(ra, rb) if x["lang"] == "hi"]
    m, se = statistics.mean(d), statistics.stdev(d) / len(d) ** 0.5
    assert r["groups"][g]["diff"] == pytest.approx(m, abs=1e-4)
    assert r["groups"][g]["diff_ci95"] == pytest.approx([m - 1.96 * se, m + 1.96 * se], abs=2e-4)
    assert r["average"]["diff"] == pytest.approx(statistics.mean(v["diff"] for v in r["groups"].values()), abs=1e-4)
    assert r["average"]["diff_ci95"][0] > 0 and r["questions"] == 180


def test_same_model_twice_shows_no_difference():
    ra, _ = _rows()
    r = pp.merge(_parts(ra, ra), EXP)
    assert r["average"]["diff"] == 0 and r["average"]["diff_ci95"] == [0, 0]


def test_missing_repeated_or_leaky_parts_are_refused():
    p = _parts(*_rows())
    leaky = [{**p[0], "per_query": ["SECRET"]}, *p[1:]]
    for bad in (p[:2], [p[0], p[0], p[2]], leaky, [{**p[0], "model_a": "x/c"}, *p[1:]], []):
        with pytest.raises(SystemExit):
            pp.merge(bad, EXP)
    r = pp.merge(p, EXP)
    pp.check(r)
    for bad in ({**r, "rows": []}, {**r, "groups": {**r["groups"], "SECRET": r["average"]}}):
        with pytest.raises(SystemExit):
            pp.check(bad)


def test_different_questions_are_refused():
    ra, rb = _rows()
    with pytest.raises(SystemExit):
        pp.sums(ra, rb[::-1])


def test_score_command_writes_no_text_or_ids(tmp_path, monkeypatch):
    t = [{"set": "miracl_hidden", "lang": "hi", "slice": "native", "qid": f"SECRET{i}", "query": "SECRET q",
          "cands": [["SECRETp", "SECRET bad", 0], ["p2", "SECRET good", 1]]} for i in range(4)]
    (tmp_path / "s.jsonl").write_text("".join(json.dumps(x) + "\n" for x in t))
    out = tmp_path / "o.json"
    monkeypatch.setattr(sys, "argv", ["x", "score", "--suite", str(tmp_path / "s.jsonl"), "--a", "first-stage",
                                      "--b", "first-stage", "--part", "0/2", "--out", str(out)])
    pp.main()
    assert "SECRET" not in out.read_text() and json.loads(out.read_text())["groups"]["miracl_hidden/hi/native"]["n"] == 2


def test_goals_name_real_rivals_and_keep_publishing_off():
    g = yaml.safe_load((ROOT / "config/goals.yaml").read_text())
    dev = json.loads((ROOT / "runs/baselines/reranker/2026-12-20/results.json").read_text())["models"]
    names = set(dev) if isinstance(dev, dict) else {m["model"] for m in dev}
    assert {g["reranker"][k]["rival"] for k in ("private", "public")} <= names
    assert g["publishing"]["public"] is False and g["pii"]["approved"] is None and g["budgets"]["paid_gpu_usd"] == 0
