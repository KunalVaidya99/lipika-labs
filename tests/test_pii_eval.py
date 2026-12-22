"""PII suite, scorer and report. Every value below is invented (the Aadhaar-, PAN- and phone-shaped
strings are made up and belong to no one)."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


suite = _load("pii_suite", "eval/pii/suite.py")
sc = _load("pii_scorer", "eval/scorers/pii.py")
report = _load("pii_report", "eval/pii/report.py")
CFG = sc.load_config()
HR, LABELS = CFG["high_risk"], CFG["labels"]


# ---------- labels.yaml ----------

def test_labels_yaml_v1_set_and_maps_point_into_it():
    assert LABELS == ["PERSON", "ADDRESS", "PHONE", "EMAIL", "AADHAAR", "PAN", "GSTIN", "IFSC", "UPI_ID",
                      "VEHICLE_REG", "DATE_OF_BIRTH", "BANK_ACCOUNT", "VOTER_ID"]
    assert set(HR) == {"AADHAAR", "PAN", "UPI_ID", "PHONE", "GSTIN", "DATE_OF_BIRTH"}
    assert set(CFG["prompts"]) == set(LABELS)
    for where in (CFG["sets"], CFG["models"]):
        for name, c in where.items():
            for src, ours in c.get("map", {}).items():
                assert ours is None or ours in LABELS, (name, src, ours)
    assert CFG["models"]["CobuildX-AI/cbx-indic-pii-extractor-17M"]["map"]["TAX_ID"] == "GSTIN"  # merge key works
    assert CFG["models"]["altslate/indic-pii-redactor-base"]["adapter"] == "pipeline"


# ---------- suite: offsets and label mapping ----------

SMAP = CFG["sets"]["indicpiidetx"]["map"]


def test_convert_checks_offsets_and_maps_labels():
    text = "Mera naam Ravi Kumar hai, Aadhaar 2345 6789 0124, TAN DELA12345B"
    raw = [(10, 20, "PERSON", None, "Ravi Kumar"), (34, 48, "AADHAAR", None, "2345 6789 0124"),
           (54, 64, "TAX_ID", "tan", "DELA12345B")]
    c = suite.convert("d1", text, raw, SMAP)
    assert c["spans"] == [[10, 20, "PERSON"], [34, 48, "AADHAAR"]]
    assert c["ignore"] == [[54, 64, "TAX_ID:tan"]] and c["dropped"] == {"TAX_ID:tan": 1}
    with pytest.raises(ValueError):  # slice does not match the set's span text
        suite.convert("d2", text, [(9, 20, "PERSON", None, "Ravi Kumar")], SMAP)
    with pytest.raises(ValueError):  # offsets past the end
        suite.convert("d3", text, [(60, 99, "PERSON", None, None)], SMAP)
    with pytest.raises(KeyError):  # never guess a label
        suite.convert("d4", text, [(10, 20, "NICKNAME", None, None)], SMAP)


def test_id_type_key_wins_over_plain_label():
    assert suite.map_label(SMAP, "TAX_ID", "gstin") == "GSTIN"
    assert suite.map_label(SMAP, "TAX_ID", "tan") is None
    assert suite.map_label(SMAP, "TAX_ID", None) is None


def test_set_loaders_keep_hard_negatives_out_of_gold():
    row = {"id": "x1", "lang": "hi-en", "text": "Order INV-20250101-0001 ka refund priya.s@okpay pe bhejo",
           "entities": [{"start": 6, "end": 23, "label": "ORDER_ID_SHAPED", "value_class": "hard_negative"},
                        {"start": 34, "end": 47, "label": "UPI_VPA", "value_class": "positive"}]}
    s = CFG["sets"]["indiapii"]
    d = suite.from_indiapii(row, s["map"], tuple(s["hard_negatives"]))
    assert d["spans"] == [[34, 47, "UPI_ID"]] and d["hard_negatives"] == [[6, 23, "ORDER_ID_SHAPED"]]
    assert d["script"] == "Latin-Hinglish"
    y = suite.from_ylemis({"id": "y1", "language": "hi", "text": "मरीज Asha Rao का पता", "category": "x",
                           "entities": [{"type": "person", "start": 5, "end": 13},
                                        {"type": "location", "start": 18, "end": 20}]}, CFG["sets"]["ylemis"]["map"])
    assert y["spans"] == [[5, 13, "PERSON"]] and y["ignore"] == [[18, 20, "location"]] and y["script"] == "Devanagari"


def test_script_slice():
    assert suite.script_slice("hi", "native", "मेरा नाम Ravi है") == "Devanagari"  # the set's field wins
    assert suite.script_slice("mr", "native", "माझे नाव") == "Devanagari"
    assert suite.script_slice("ta", "native", "என் பெயர்") == "other"
    assert suite.script_slice("hi", "romanised", "mera naam") == "Latin-Hinglish"
    assert suite.script_slice("ta", "romanised", "en peyar") == "other"
    assert suite.script_slice("en", None, "My name is Ravi") == "Latin-English"
    assert suite.script_slice("hi", None, "Sir payment bheja hai कृपया जल्दी करें") == "mixed"
    assert suite.script_slice("hi", "mixed", "ग्राहक: Tanvi Patel") == "mixed"
    assert suite.script_slice("bn", "mixed", "আমার নাম Ravi") == "other"


def test_sample_is_seeded_and_capped(tmp_path):
    docs = [{"set": "toy", "doc_id": str(i), "text": "t", "script": "Latin-English", "lang": "en",
             "spans": [], "ignore": [], "hard_negatives": [], "dropped": {}} for i in range(50)]
    a, b = suite.sample(docs, 10, "toy"), suite.sample(docs, 10, "toy")
    assert a == b and len(a) == 10 and [int(d["doc_id"]) for d in a] == sorted(int(d["doc_id"]) for d in a)
    mixed = [dict(d, script="other" if i < 40 else "Devanagari") for i, d in enumerate(docs)]
    got = suite.sample(mixed, 15, "toy")
    assert sum(d["script"] == "Devanagari" for d in got) == 10 and len(got) == 15  # v1 slices first
    m = suite.write(a, tmp_path, cap=10, totals={"toy": 50})
    assert m["docs"] == 10 and m["sets"]["toy"]["docs_in_source"] == 50 and len(m["sha256"]) == 64
    assert m["sets"]["toy"]["no_pii_docs"] == 10
    assert "dropped" not in json.loads((tmp_path / "suite.jsonl").read_text().splitlines()[0])


# ---------- scorer: prediction post-processing ----------

def test_window_offsets_shift_back_to_document():
    text = " ".join(f"w{i}" for i in range(450))
    wins = sc.word_windows(text, size=200, overlap=50)
    assert wins[0][0] == 0 and wins[-1][1] == len(text) and len(wins) == 3
    a, b = wins[1]
    i = text[a:b].index("w300")
    s = sc.shift([(i, i + 4, "person", 0.9)], a)[0]
    assert text[s[0]:s[1]] == "w300"


def test_map_predictions_trims_joins_and_ignores_unmapped():
    m = CFG["models"]["plingampally/meridianpii-hi-v2"]
    text = "Priya Sharma, 12 MG Road, Pune 411001. Pune is nice. Card ABCD"
    raw = [(0, 6, "GIVEN_NAME", 0.9), (6, 12, "SURNAME", 0.8),            # " Sharma" has a leading space
           (14, 24, "STREET_NAME", 0.9), (26, 30, "CITY", 0.7), (31, 37, "ZIP_CODE", 0.9),
           (39, 43, "CITY", 0.6),                                           # city alone: not an address
           (58, 62, "TAX_ID", 0.9)]                                        # no v1 equivalent
    out = sc.map_predictions(text, raw, m)
    mapped = [p[:3] for p in out if p[2]]
    assert mapped == [[0, 12, "PERSON"], [14, 37, "ADDRESS"]]
    assert {p[3] for p in out if not p[2]} == {"CITY", "TAX_ID"}


def test_overlapping_mapped_spans_keep_higher_score():
    m = CFG["models"]["presidio-india"]
    text = "Aadhaar 2345 6789 0124"
    out = sc.map_predictions(text, [(8, 22, "PHONE_NUMBER", 0.4), (8, 22, "IN_AADHAAR", 1.0)], m)
    assert [p[2] for p in out] == ["AADHAAR"]


# ---------- scorer: metrics ----------

def _row(gold, pred, ignore=(), hard=(), set_="s", script="Latin-English", doc="d"):
    return {"set": set_, "doc_id": doc, "script": script, "gold": [list(g) for g in gold],
            "ignore": [list(i) for i in ignore], "hard_negatives": [list(h) for h in hard],
            "pred": [[s, e, lab, lab, 1.0] for s, e, lab in pred]}


def test_exact_vs_overlap_f1():
    gold = [(0, 10, "PERSON"), (20, 34, "AADHAAR")]
    pred = [(0, 10, "PERSON"), (20, 30, "AADHAAR")]   # second is a partial hit
    s = sc.summarise([_row(gold, pred)], HR, LABELS, n_boot=0)
    assert s["f1_exact"] == 0.5 and s["f1_overlap"] == 1.0
    assert s["per_label"]["PERSON"]["f1_exact"] == 1.0 and s["per_label"]["AADHAAR"]["f1_exact"] == 0.0
    s2 = sc.summarise([_row(gold, [(0, 10, "ADDRESS")])], HR, LABELS, n_boot=0)  # wrong type, same span
    assert s2["f1_exact"] == 0.0 and s2["f1_overlap"] == 0.0


def test_matching_is_one_to_one():
    pairs = sc.match([(0, 10, "PERSON")], [(0, 5, "PERSON"), (5, 10, "PERSON")], exact=False)
    assert len(pairs) == 1


def test_high_risk_recall_and_char_recall():
    gold = [(0, 10, "PAN"), (20, 30, "PHONE"), (40, 50, "PERSON")]
    rows = [_row(gold, [(0, 10, "PAN"), (40, 45, "PERSON")])]
    rows[0]["pred"].append([20, 30, None, "SOME_ID", 0.9])   # unmapped label: ignored for typed metrics
    s = sc.summarise(rows, HR, LABELS, n_boot=0)
    assert s["high_risk_recall_exact"] == 0.5 and s["high_risk_recall_by_label"] == {"PAN": 1.0, "PHONE": 0.0}
    assert s["char_redaction_recall"] == round(25 / 30, 4)   # type-blind: the unmapped span counts here
    assert s["p_exact"] == 0.5 and s["unmapped_pred_labels"] == {"SOME_ID": 1}


def test_false_alarm_rate_and_ignore_regions():
    rows = [_row([], [], doc="a"), _row([], [(0, 4, "PERSON")], doc="b"),
            _row([], [(0, 6, "PHONE")], ignore=[(0, 6, "DATE")], doc="c"),        # not a no-PII doc
            _row([], [], hard=[(0, 12, "ORDER_ID_SHAPED")], doc="e")]
    rows[0]["pred"].append([0, 3, None, "CITY", 0.5])
    s = sc.summarise(rows, HR, LABELS, n_boot=0)
    assert s["no_pii_docs"] == 3 and s["false_alarm_rate"] == round(1 / 3, 4)
    assert s["false_alarm_rate_any_label"] == round(2 / 3, 4)
    assert s["pred_ignored_on_out_of_scope_gold"] == 1 and s["pred_spans_counted"] == 1


def test_hard_negative_hit_is_a_false_positive():
    rows = [_row([(0, 5, "PERSON")], [(0, 5, "PERSON"), (10, 20, "PAN")], hard=[(10, 20, "PAN_SHAPED_INVOICE_NO")])]
    s = sc.summarise(rows, HR, LABELS, n_boot=0)
    assert s["hard_negative_flag_rate"] == 1.0 and s["p_exact"] == 0.5


def test_slices_and_bootstrap():
    rows = [_row([(0, 5, "PERSON")], [(0, 5, "PERSON")], set_="a", script="Devanagari", doc="1"),
            _row([(0, 5, "PERSON")], [], set_="b", script="Latin-Hinglish", doc="2")]
    s = sc.summarise(rows, HR, LABELS, n_boot=200)
    assert s["by_script"]["Devanagari"]["f1_exact"] == 1.0 and s["by_script"]["Latin-Hinglish"]["f1_exact"] == 0.0
    assert s["by_set"]["a"]["docs"] == 1
    lo, hi = s["ci95"]["f1_exact"]
    assert 0.0 <= lo <= s["f1_exact"] <= hi <= 1.0


def test_hidden_fills_of_one_message_are_resampled_together():
    """6 identical fills of a message add no information, so the interval must not shrink."""
    def rows(fills):
        return [_row([(0, 5, "PERSON")], [(0, 5, "PERSON")] if m % 2 else [], set_="pii_hidden_a",
                     doc=f"a{m:03d}-{k}") for m in range(20) for k in range(fills)]
    one, six = (sc.summarise(rows(n), HR, LABELS, n_boot=500) for n in (1, 6))
    assert six["distinct_messages"] == 20 and six["docs"] == 120
    assert one["ci95"]["f1_exact"] == six["ci95"]["f1_exact"]
    other = [{**r, "set": "ylemis"} for r in rows(6)]     # public sets: documents stay independent
    wide, narrow = six["ci95"]["f1_exact"], sc.summarise(other, HR, LABELS, n_boot=500)["ci95"]["f1_exact"]
    assert narrow[1] - narrow[0] < wide[1] - wide[0]


def test_print_pip_is_known_for_every_workflow_model():
    wf = (ROOT / ".github/workflows/baselines-pii.yml").read_text()
    for name in CFG["models"]:
        assert f"- {name}\n" in wf


# ---------- report ----------

def _shard(tmp, model, sets, rows, limit=0):
    p = tmp / f"{model.replace('/', '_')}-{sets}.json"
    p.write_text(json.dumps({"model": model, "sets": sets, "seconds": 2.0, "params": 17e6, "limit": limit,
                             "suite_sha256": "abc", "per_doc": rows}))
    return p


def test_report_merge_marks_incomplete_and_recomputes(tmp_path):
    hit = lambda s, d: _row([(0, 5, "PERSON")], [(0, 5, "PERSON")], set_=s, doc=d)  # noqa: E731
    miss = lambda s, d: _row([(0, 5, "PERSON")], [], set_=s, doc=d)  # noqa: E731
    files = [_shard(tmp_path, "m/a", "indicpiidetx", [hit("indicpiidetx", "1")]),
             _shard(tmp_path, "m/a", "ylemis", [miss("ylemis", "2")]),
             _shard(tmp_path, "m/b", "indicpiidetx", [hit("indicpiidetx", "1")]),
             _shard(tmp_path, "m/c", "indicpiidetx,ylemis", [hit("indicpiidetx", "1"), hit("ylemis", "2")], limit=50)]
    cfg = {**CFG, "models": {"m/a": {}, "m/b": {}, "m/c": {}, "m/d": {}}, "skipped": {"m/e": "needs private code"}}
    out = report.merge(files, {"indicpiidetx", "ylemis"}, cfg, n_boot=0)
    assert out["m/a"]["complete"] and out["m/a"]["f1_exact"] == round(2 / 3, 4)   # recomputed, not averaged
    assert not out["m/b"]["complete"] and out["m/b"]["missing_sets"] == ["ylemis"]
    assert out["m/c"]["complete"] and out["m/c"]["limited"]          # a dry run is flagged, not blanked
    md = report.table(out, cfg)
    b_line = next(line for line in md.splitlines() if "`m/b`" in line)
    assert "incomplete: missing ylemis" in b_line and "| – |" in b_line
    assert "--limit run" in md and "`m/d` (missing" in md and "`m/e` (skipped: needs private code)" in md
    assert md.index("`m/a`") < md.index("`m/b`")


def test_hidden_report_uses_summaries_only_and_refuses_rows(tmp_path):
    rows = [_row([(0, 5, "PERSON")], [(0, 5, "PERSON")], set_="pii_hidden_a", doc="1"),
            _row([], [], set_="pii_hidden_a", doc="2")]
    full = {"model": "m/a", "sets": "all", "seconds": 2.0, "params": 17e6, "limit": 0, "suite": "/tmp/x.jsonl",
            "suite_sha256": "abc", "docs_scored": 2, **sc.summarise(rows, HR, LABELS, 0), "per_doc": rows}
    agg = sc.aggregate_only(full)
    assert "per_doc" not in agg and "suite" not in agg and agg["aggregate_only"]
    d = tmp_path / "res"; d.mkdir()
    (d / "a.json").write_text(json.dumps(agg))
    cfg = {**CFG, "models": {"m/a": {}, "m/b": {}}, "skipped": {}}
    man = {"suite": "pii_hidden_a", "version": 1, "docs": 2, "no_pii_docs": 1, "sha256": "f" * 64}
    out = tmp_path / "out"; out.mkdir()
    res = report.merge(sorted(d.glob("*.json")), {"pii_hidden_a"}, cfg, 0)
    assert res["m/a"]["complete"] and res["m/a"]["f1_exact"] == 1.0
    report.hidden_report(man, res, cfg, out)
    md = (out / "table.md").read_text()
    assert "`m/a`" in md and "`m/b` (missing" in md and "IndicPIIDetX" not in md
    written = json.loads((out / "results.json").read_text())
    assert written["aggregate_only"] and "per_doc" not in json.dumps(written)
    (d / "b.json").write_text(json.dumps({**full, "model": "m/b"}))          # rows must never pass
    with pytest.raises(SystemExit):
        report.hidden_report(man, report.merge(sorted(d.glob("*.json")), {"pii_hidden_a"}, cfg, 0), cfg, out)


def test_nan_output_is_an_error():
    torch = pytest.importorskip("torch")

    class Broken(torch.nn.Module):
        def forward(self, x):
            return x * float("nan")

    m = Broken()
    sc.guard_nan(m, "toy", "cpu")
    with pytest.raises(RuntimeError, match="NaN"):
        m(torch.ones(2))
    with pytest.raises(RuntimeError, match="NaN"):
        sc._check_score("toy", float("nan"))


def test_distinct_note_wording():
    r = {"m": {"distinct_messages": 740, "distinct_no_pii_messages": 209}}
    assert "different message" in report.distinct_note(r, 740) and "several times" not in report.distinct_note(r, 740)
    assert "several times" in report.distinct_note(r, 4440)
