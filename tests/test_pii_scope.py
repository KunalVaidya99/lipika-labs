"""eval/pii/scope.py: scope split and unlabelled chat names. All values are invented."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pii_scope", ROOT / "eval/pii/scope.py")
scope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scope)

CHAT = "[10:01] Asha: mera PAN ABCDE1234F hai\n[10:02] Agent: ok\n"
PAN = [CHAT.index("ABCDE"), CHAT.index("ABCDE") + 10, "PAN"]


def doc(i, set_, lang, text, spans):
    return {"set": set_, "doc_id": i, "lang": lang, "script": "x", "text": text, "spans": spans,
            "ignore": [], "hard_negatives": []}


SUITE = [doc("1", "indiapii", "hi-en", CHAT, [PAN]),
         doc("2", "indicpiidetx", "ta/mixed", "abc", []),
         doc("3", "ylemis", "ocr-en-IN", "same", []), doc("4", "ylemis", "hi-Latn", "same", [])]


def result(model, preds):
    return {"model": model, "per_doc": [
        {"set": d["set"], "doc_id": d["doc_id"], "script": "x", "gold": d["spans"], "ignore": [],
         "hard_negatives": [], "pred": preds.get(d["doc_id"], [])} for d in SUITE]}


def test_language_scope():
    for lang, want in {"hi": 1, "hi/romanised": 1, "hi-en": 1, "code-mixed-IN": 1, "mixed-script-IN": 1,
                       "llm-prompt-IN": 1, "en-IN": 1, "mr": 0, "mr/mixed": 0, "ta/romanised": 0, "ur": 0}.items():
        assert scope.in_scope({"lang": lang}) == bool(want), lang


def test_only_unlabelled_customer_names_are_excused():
    assert [CHAT[s:e] for s, e, _ in scope.unlabelled_speakers(SUITE[0])] == ["Asha"]
    labelled = {**SUITE[0], "spans": [[8, 12, "PERSON"]]}
    assert scope.unlabelled_speakers(labelled) == []
    assert scope.unlabelled_speakers({**SUITE[0], "set": "ylemis"}) == []


def test_split_adjusts_names_but_not_real_mistakes():
    pan, name, wrong = [*PAN, "PAN", 1.0], [8, 12, "PERSON", "PER", 1.0], [18, 21, "PERSON", "PER", 1.0]
    res = scope.split(SUITE, [result("good", {"1": [pan, name]}), result("bad", {"1": [pan, wrong]}),
                              {"model": "part", "per_doc": result("x", {})["per_doc"][:2]}], ["PAN"])
    good, bad = res["models"]["good"], res["models"]["bad"]
    assert good["scope"]["f1_exact"] < 1 and good["scope_adjusted"]["f1_exact"] == 1
    assert bad["scope_adjusted"]["f1_exact"] == bad["scope"]["f1_exact"] < 1
    assert "part" not in res["models"]  # incomplete models are left out
    assert (res["scope_docs"], res["later_docs"]) == (3, 1)
    assert (res["scope_no_pii_docs"], res["scope_no_pii_distinct_texts"]) == (2, 1)
    assert "`good`" in scope.table(res)
