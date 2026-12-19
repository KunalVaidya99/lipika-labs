import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval" / "reranker"))
import hinglish_sheet as hs  # noqa: E402


def _suite(tmp_path):
    tasks = [{"set": "miracl_hidden", "lang": "hi", "slice": "native", "qid": f"q{i}",
              "query": "भारत की राजधानी क्या है", "cands": [["d1", "नई दिल्ली भारत की राजधानी है", 1],
                                                       ["d2", "कुछ और", 0]]} for i in range(5)]
    tasks.append({**tasks[0], "lang": "bn", "qid": "b0"})
    p = tmp_path / "suite.jsonl"
    p.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in tasks), encoding="utf-8")
    return p


def test_make_then_merge(tmp_path):
    suite = _suite(tmp_path)
    sheet = tmp_path / "sheet.csv"
    info = hs.make(suite, sheet, n=10)
    assert info["rows"] == 5  # Hindi only
    rows = list(csv.DictReader(sheet.open(encoding="utf-8")))
    assert rows[0]["answer_passage"] and rows[0]["your_query"] == ""
    fills = ["bharat ki capital kya hai", "", "india capital kya h", "भारत राजधानी", "capital of india pls"]
    yes = ["yes", "yes", "no", "yes", "Y"]
    for r, q, y in zip(rows, fills, yes):
        r["your_query"], r["still_answers"] = q, y
    with sheet.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=hs.COLUMNS)
        w.writeheader()
        w.writerows(rows)
    m = hs.merge(suite, sheet, tmp_path / "out")
    assert m["tasks"] == 2
    assert m["skipped"] == {"empty": 1, "not_yes": 1, "not_latin": 1, "unknown_qid": 0, "same_as_hindi": 0}
    out = [json.loads(l) for l in (tmp_path / "out" / "hinglish_suite.jsonl").read_text().splitlines()]
    assert all(t["slice"] == "romanised" and t["lang"] == "hi-Latn" and t["qid"].startswith("hl-") for t in out)
    assert out[0]["cands"][0][2] == 1  # grades carried over


def test_latin_share():
    assert hs.latin_share("kya haal hai") == 1.0
    assert hs.latin_share("क्या haal") < 0.8
