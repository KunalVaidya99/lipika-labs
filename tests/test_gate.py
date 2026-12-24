"""Gate, model card and publisher, with invented numbers. Planted cheats must fail."""
import copy
import importlib.util
import json
import struct
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
import card  # noqa: E402
import model_check  # noqa: E402
import publish as pub  # noqa: E402

_s = importlib.util.spec_from_file_location("gate", ROOT / "eval/gate.py")
gate = importlib.util.module_from_spec(_s)
_s.loader.exec_module(gate)
GOALS = yaml.safe_load((ROOT / "config/goals.yaml").read_text())
SPEC = {"id": "exp-01", "area": "reranker", "purpose": "train", "release_name": "lipika-rerank-small"}
MODEL = {"base": "jhu-clsp/mmBERT-small", "params": 140_600_000, "sha256": "a" * 64, "trained_on_sha256": "d1", "trained_offline": True}
DATA = {"sha256": "d1", "rows": 9000, "rows_by_language": {"hi": 3000, "te": 6000}, "written_by_ai": 0,
        "removed_by_cleaning": {"matched": 41}, "sources": {"m": {"repo": "r/m", "link": "https://x", "licence": "apache-2.0", "what": "w"}}}
OVER = {"passed": True, "data_sha256": "d1", "rows": 9000, "matched": 0, "tests": {"hidden/hi": 178}}


def row(a, b, w=0.01):
    return {"a": a, "b": b, "diff": round(a - b, 4), "diff_ci95": [round(a - b - w, 4), round(a - b + w, 4)]}


def result(ours=0.85, avg=0.89, roman=0.80, w=0.01):
    r = GOALS["reranker"]
    return ({"candidate": {"macro": ours, "by_group": {"x/hi/native": ours}}, "questions": 5283,
             "rival": {"macro": 0.822, "by_group": {"x/hi/native": 0.8}, "model": r["public"]["rival"]}},
            {"model_a": "candidate", "model_b": r["private"]["rival"], "questions": 1081, "average": row(avg, 0.863, w),
             "groups": {**{g: row(0.9, 0.9) for g in gate.pp.hr.MAIN[:3]}, gate.pp.hr.MAIN[3]: row(roman, 0.784)}})


def decide(pubpriv=None, champion=None, **kw):
    p, q = pubpriv or result()
    return gate.decide(GOALS, {**SPEC, **kw.get("spec", {})}, {**MODEL, **kw.get("model", {})}, {**DATA, **kw.get("data", {})},
                       {**OVER, **kw.get("overlap", {})}, p, q, champion)


def test_promotion():
    d = decide()
    assert d["verdict"] == "promoted" and d["claims"] == ["best_small"] and d["private"]["lead"] == 0.027
    assert decide(result(ours=0.856))["claims"] == ["best_small", "best_any_size"]


@pytest.mark.parametrize("kw,failed", [
    ({"pubpriv": result(ours=0.8415)}, "public_test"), ({"pubpriv": result(avg=0.8825)}, "private_test"),
    ({"pubpriv": result(w=0.03)}, "private_test"), ({"pubpriv": result(roman=0.783)}, "private_test"),
    ({"model": {"params": 150_000_001}}, "size"), ({"model": {"params": 0}}, "size"),
    ({"overlap": {"passed": False}}, "no_test_data_in_training"), ({"overlap": {"passed": "yes"}}, "no_test_data_in_training"),
    ({"overlap": {"data_sha256": "other"}}, "no_test_data_in_training"), ({"model": {"trained_on_sha256": "other"}}, "no_test_data_in_training"),
    ({"model": {"trained_offline": False}}, "no_test_data_in_training")])
def test_rejection(kw, failed):
    d = decide(**kw)
    assert d["verdict"] == "rejected" and d["claims"] == [] and [k for k, v in d["checks"].items() if not v] == [failed]
    assert "private" not in d and "0.8" not in json.dumps({k: v for k, v in d.items() if k != "public"})   # no private number leaks


def test_practice_can_never_be_released():
    d = decide(spec={"purpose": "dry-run"})
    assert all(d["checks"].values()) and d["verdict"] == "practice" and d["claims"] == [] and "private" not in d


def test_wrong_rival_or_unruled_replacement_stops():
    p, q = result()
    with pytest.raises(SystemExit):
        decide((p, {**q, "model_b": "weak/model"}))
    with pytest.raises(SystemExit):
        decide(({**p, "rival": {**p["rival"], "model": "weak/model"}}, q))
    with pytest.raises(SystemExit):
        decide(champion="exp-00")


def test_public_parts_must_be_complete():
    man = {"groups": [{"set": "s", "lang": "hi", "slice": "native", "queries": 4}]}
    q = [{"set": "s", "lang": "hi", "slice": "native", "qid": str(i), "ndcg10": i / 4} for i in range(4)]
    parts = [{"model": "candidate", "per_query": q[:2]}, {"model": "candidate", "per_query": q[2:]}, {"model": "r", "per_query": q}]
    assert gate.merge_public(parts, man, "candidate")["macro"] == 0.375
    for bad in (parts[:1], [parts[0], parts[0]], [*parts, parts[0]], []):
        with pytest.raises(SystemExit):
            gate.merge_public(bad, man, "candidate")


# --- card ---

def test_card_and_planted_changes():
    d = decide()
    text = card.build(d, SPEC, DATA, OVER, "Trained for the 1081 private questions. Weakest on Hindi.")
    assert "best search reranker of at most 150 million" in text and "{{" not in text and "0.890" in text
    card.check(text, d, SPEC, DATA, OVER, "Trained for the 1081 private questions. Weakest on Hindi.")
    for a, b in (("0.890", "0.990"), ("Not for:", "For:"), ("41 rows", "0 rows"), ("Apache-2.0. Base", "Free. Base")):
        assert a in text
        with pytest.raises(card.Refused):
            card.check(text.replace(a, b, 1), d, SPEC, DATA, OVER, "Trained for the 1081 private questions. Weakest on Hindi.")


@pytest.mark.parametrize("note", ["It scores 0.95 on Hindi.", "10x faster", "State-of-the-art results", "SOTA", "Production-ready.",
                                  "see [this](x)", "<b>hi</b>", "https://x"])
def test_planted_notes(note):
    with pytest.raises(card.Refused):
        card.build(decide(), SPEC, DATA, OVER, note)


def test_claims_need_their_proof():
    bad = decide(overlap={"passed": False}, spec={"purpose": "dry-run"})
    for note in ("The best small model.", "It beats others.", "Never trained on test questions."):
        with pytest.raises(card.Refused):
            card.build(bad, SPEC, DATA, {**OVER, "passed": False}, note)
    assert "The best small model" in card.build(decide(), SPEC, DATA, OVER, "The best small model.")
    t = card.build(decide(spec={"purpose": "dry-run"}), SPEC, DATA, OVER, "")
    assert "not a usable model" in t and "best search reranker" not in t


def test_card_from_another_run_is_refused():
    with pytest.raises(card.Refused):
        card.build(decide(), {**SPEC, "id": "exp-02"}, DATA, OVER, "")
    with pytest.raises(card.Refused):
        card.build(decide(), SPEC, DATA, {**OVER, "data_sha256": "x"}, "")


# --- publisher ---

class Api:
    def __init__(self, private=True, lose=()):
        self.private, self.lose, self.files, self.calls = private, set(lose), [], []

    def create_repo(self, repo, repo_type, private, exist_ok):
        self.calls.append((repo, private))

    def repo_info(self, repo, repo_type):
        return type("I", (), {"private": self.private})()

    def upload_folder(self, folder_path, **kw):
        self.files = [p.name for p in Path(folder_path).iterdir() if p.name not in self.lose]

    def list_repo_files(self, repo, repo_type):
        return [*self.files, ".gitattributes"]


@pytest.fixture
def model(tmp_path):
    head = json.dumps({"w": {"dtype": "F32", "shape": [2], "data_offsets": [0, 8]}}).encode()
    (tmp_path / "model.safetensors").write_bytes(struct.pack("<Q", len(head)) + head + b"\0" * 8)
    (tmp_path / "config.json").write_text('{"architectures": ["ModernBertForSequenceClassification"], "id2label": {"0": "a"}}')
    for f in ("tokenizer.json", "tokenizer_config.json", "train_log.json"):
        (tmp_path / f).write_text("{}")
    return tmp_path


def test_publisher(model):
    sha = model_check.check(model, 10)["sha256"]
    api = Api()
    assert pub.publish(api, "lipika-labs/x", model, "card", sha, 10) == ["README.md", "config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json"]
    assert api.calls == [("lipika-labs/x", True)]
    open_repo = Api(private=False)
    with pytest.raises(pub.Refused):
        pub.publish(open_repo, "lipika-labs/x", model, "card", sha, 10)
    assert open_repo.files == []                                  # nothing went to a public repo
    with pytest.raises(pub.Refused):
        pub.publish(Api(), "lipika-labs/x", model, "card", "0" * 64, 10)
    with pytest.raises(pub.Refused):
        pub.publish(Api(lose=["README.md"]), "lipika-labs/x", model, "card", sha, 10)


def test_publisher_targets():
    assert pub.target(decide(), SPEC, GOALS) == "lipika-labs/lipika-rerank-small"
    assert pub.target(decide(spec={"purpose": "dry-run"}), SPEC, GOALS) == "lipika-labs/practice-release"
    forged = copy.deepcopy(decide(result(ours=0.8)))
    with pytest.raises(pub.Refused):
        pub.target(forged, SPEC, GOALS)
    with pytest.raises(pub.Refused):
        pub.target({**forged, "verdict": "promoted"}, SPEC, GOALS)
    for flag in (True, None, "no"):
        with pytest.raises(pub.Refused):
            pub.target(decide(), SPEC, {**GOALS, "publishing": {"public": flag}})
