import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval" / "reranker"))
sys.path.insert(0, str(ROOT / "eval" / "scorers"))

import reranker as sc  # noqa: E402
import suite  # noqa: E402


def test_tokens_keep_devanagari_words_whole():
    assert suite.tokens("कांग्रेस दल का नेता कौन है ?") == ["कांग्रेस", "दल", "का", "नेता", "कौन", "है"]
    assert suite.tokens("Aadhaar correction kaise kare।") == ["aadhaar", "correction", "kaise", "kare"]


def test_bm25_ranks_matching_doc_first():
    bm = suite.BM25(["आधार कार्ड सुधार", "पैन कार्ड", "मौसम आज"])
    assert bm.top("आधार सुधार", 2)[0] == 0


def test_pool_injects_missed_positive_at_the_bottom():
    assert suite.pool_with_positives(["a", "b", "c"], ["z"], 3) == ["a", "b", "z"]
    assert suite.pool_with_positives(["a", "z", "c"], ["z"], 3) == ["a", "z", "c"]
    assert suite.pool_with_positives(["a", "b", "c"], ["c", "y", "z"], 3) == ["z", "y", "c"]


def test_bm25_tasks_and_manifest(tmp_path):
    q = {"q1": "आधार सुधार", "q2": "no positives"}
    c = {"d1": "आधार कार्ड सुधार", "d2": "पैन कार्ड", "d3": "मौसम"}
    tasks = suite.bm25_tasks("toy", "hi", "native", q, c, {"q1": {"d1": 1}, "q2": {"d2": 0}}, k=2)
    assert [t["qid"] for t in tasks] == ["q1"]
    assert ["d1", "आधार कार्ड सुधार", 1] in tasks[0]["cands"]
    m = suite.write(tasks, tmp_path)
    assert m["tasks"] == 1 and m["groups"][0]["queries"] == 1 and len(m["sha256"]) == 64
    assert json.loads((tmp_path / "suite.jsonl").read_text())["qid"] == "q1"


def test_ndcg():
    assert sc.ndcg_at_k([1, 0, 0], [0, 1, 0]) == 1.0
    assert round(sc.ndcg_at_k([0, 1], [1, 0]), 4) == round(1 / 1.5849625, 4)
    assert sc.ndcg_at_k([0, 0], [0, 0]) == 0.0
    assert sc.ndcg_at_k([1, 2], [2, 1]) < 1.0  # graded gains


def test_score_tasks_and_summary_split_native_and_romanised():
    tasks = [
        {"set": "s", "lang": "hi", "slice": "native", "qid": "a", "query": "x",
         "cands": [["p", "bad", 0], ["q", "good", 1]]},
        {"set": "s", "lang": "hi-Latn", "slice": "romanised", "qid": "b", "query": "x",
         "cands": [["p", "good", 1], ["q", "bad", 0]]},
    ]
    oracle = sc.score_tasks(tasks, lambda q, docs: [1.0 if d == "good" else 0.0 for d in docs])
    s = sc.summarise(oracle)
    assert s["ndcg10_macro"] == 1.0 and s["ndcg10_romanised_macro"] == 1.0
    first = sc.summarise(sc.score_tasks(tasks, lambda q, docs: [-i for i in range(len(docs))]))
    assert first["by_group"]["s/hi/native"] < 1.0 and first["by_group"]["s/hi-Latn/romanised"] == 1.0


def test_hidden_holdout_is_about_15_percent_and_key_dependent():
    import hidden
    qids = [f"q{i}" for i in range(4000)]
    a, b = hidden.held_out(qids, "key-a"), hidden.held_out(qids, "key-b")
    assert 450 < len(a) < 750 and a != b and hidden.held_out(qids, "key-a") == a


def test_hidden_tasks_use_judged_pool_and_keep_positives():
    import hidden
    topics = {"q1": "आधार सुधार", "q2": "पैन"}
    qrels = {"q1": {"d1": 1, "d2": 0}, "q2": {"d2": 0}}
    docs = {"d1": "आधार कार्ड सुधार", "d2": "पैन कार्ड", "d3": "मौसम"}
    t = hidden.tasks_for("hi", topics, qrels, docs, {"q1", "q2"})
    assert [x["qid"] for x in t] == ["q1"]  # q2 has no positive
    assert ["d1", "आधार कार्ड सुधार", 1] in t[0]["cands"] and t[0]["set"] == "miracl_hidden"


def test_bm25_order_moves_matching_doc_up_and_keeps_all():
    import suite as s
    cands = [["a", "मौसम अच्छा है", 0], ["b", "नई दिल्ली भारत की राजधानी", 1], ["c", "क्रिकेट", 0]]
    out = s.bm25_order("भारत की राजधानी", cands)
    assert out[0][0] == "b" and sorted(c[0] for c in out) == ["a", "b", "c"]
