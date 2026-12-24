"""Experiment check, model file check, GPU launcher, and what the public workflow may reveal."""
import copy
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
import experiment as ex  # noqa: E402
import kaggle as kg  # noqa: E402
import model_check as mc  # noqa: E402

GOALS = {"reranker": {"approved": "2026-12-23"}, "training_unlocked": None}
SPEC = yaml.safe_load((ROOT / "experiments/reranker/practice-01.yaml").read_text())
SPEC = {**SPEC, "id": "plan-x"}
RECIPE = (ROOT / "train/recipes/reranker.py").read_text()


def test_practice_is_allowed_and_real_training_is_locked():
    assert ex.check(SPEC, "plan-x", GOALS) == []
    real = {**SPEC, "purpose": "train"}
    assert ex.check(real, "plan-x", GOALS) == ["real training is locked until Kunal has reviewed the safety checks"]
    assert ex.check(real, "plan-x", {**GOALS, "training_unlocked": "2026-12-30"}) == []


@pytest.mark.parametrize("change", [
    {"id": "other"}, {"area": "pii"}, {"purpose": "baseline"}, {"hours": 9}, {"hours": 0}, {"hours": True}, {"base": "someone/else"},
    {"release_name": "gpt"}, {"change": "x"}, {"params": {"path": "/kaggle"}}, {"recipe": "ci/budget.py"}, {"data": "../x.yaml"}, {"extra": 1}])
def test_planted_bad_plans(change):
    assert ex.check({**SPEC, **change}, "plan-x", GOALS)


def test_not_approved_ran_before_or_no_card(tmp_path):
    assert ex.check(SPEC, "plan-x", {"reranker": {}})
    for p in (SPEC["recipe"], SPEC["data"], "discovery/reranker.md"):
        (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / p).write_text((ROOT / p).read_text())
    assert ex.check(SPEC, "plan-x", GOALS, tmp_path) == []
    (tmp_path / "runs/plan-x").mkdir(parents=True)
    assert "already run" in ex.check(SPEC, "plan-x", GOALS, tmp_path)[0]
    (tmp_path / "runs/plan-x").rmdir()
    (tmp_path / "discovery/reranker.md").write_text("## 1. Problem\nshort\n")
    assert len(ex.check(SPEC, "plan-x", GOALS, tmp_path)) == 8


@pytest.mark.parametrize("line", [
    "import requests", "from huggingface_hub import snapshot_download", "import os", "import subprocess", "from . import x", "eval('1')",
    "__import__('os')", "getattr(torch, 'x')", "torch.hub.load('a')", "x = 'mteb/MIRACLReranking'", "x = 'lipika-labs/reranker-hidden'",
    "x = '/kaggle/input'", "torch.__dict__", "y = 'https://x'", "a = dict(trust_remote_code=True)", "def ("])
def test_planted_training_code_that_reaches_out(line):
    assert ex.scan_recipe(RECIPE) == []
    assert ex.scan_recipe(RECIPE + "\n" + line + "\n")


# --- model files ---

def weights(path, shape=(3, 4), dtype="F32", extra=b""):
    size = shape[0] * shape[1] * 4
    head = json.dumps({"w": {"dtype": dtype, "shape": list(shape), "data_offsets": [0, size]}}).encode()
    path.write_bytes(struct.pack("<Q", len(head)) + head + b"\0" * size + extra)


@pytest.fixture
def model(tmp_path):
    d = tmp_path / "model"
    d.mkdir()
    (d / "config.json").write_text(json.dumps({"architectures": ["ModernBertForSequenceClassification"], "id2label": {"0": "LABEL_0"}}))
    for f in ("tokenizer.json", "tokenizer_config.json", "train_log.json"):
        (d / f).write_text("{}")
    weights(d / "model.safetensors")
    return d


def test_good_model(model):
    r = mc.check(model, 100)
    assert r == {"params": 12, "sha256": hashlib.sha256((model / "model.safetensors").read_bytes()).hexdigest()}


def plant(name, text):
    return lambda d: (d / name).write_text(text)


@pytest.mark.parametrize("spoil", [
    plant("modeling_x.py", "print(1)"), plant("pytorch_model.bin", "x"), plant("config.json", "{}"), plant("config.json", "["),
    plant("config.json", json.dumps({"architectures": ["ModernBertForSequenceClassification"], "id2label": {"0": "a"}, "auto_map": {"AutoModel": "x"}})),
    plant("config.json", json.dumps({"architectures": ["ModernBertForSequenceClassification"], "id2label": {"0": "a", "1": "b"}})),
    plant("tokenizer_config.json", '{"auto_map": {}}'), plant("model.safetensors", "xx"), lambda d: (d / "tokenizer.json").unlink(),
    lambda d: weights(d / "model.safetensors", (100, 100)), lambda d: weights(d / "model.safetensors", extra=b"hidden"),
    lambda d: weights(d / "model.safetensors", dtype="I8"), lambda d: (d / "special_tokens_map.json").symlink_to("/etc/hosts")])
def test_planted_bad_model_files(model, spoil):
    spoil(model)
    with pytest.raises(mc.Refused):
        mc.check(model, 1000)


def test_swapped_weights_are_refused(model):
    cmd = [sys.executable, str(ROOT / "ci/model_check.py"), str(model), "--max-params", "100", "--sha256"]
    assert subprocess.run([*cmd, "0" * 64], capture_output=True).returncode
    assert subprocess.run([*cmd, mc.check(model, 100)["sha256"]], capture_output=True).returncode == 0


# --- the GPU side ---

def launch(tmp_path, monkeypatch, sha=None, online=False, recipe="import sys"):
    import train_launch as tl
    monkeypatch.setattr(tl, "online", lambda: online)
    data = tmp_path / "input/x/train.jsonl"
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_text("{}\n")
    (tmp_path / "r.py").write_text(recipe)
    (tmp_path / "c.json").write_text(json.dumps({"run": "r", "params": {}, "data_sha256": sha or hashlib.sha256(b"{}\n").hexdigest()}))
    monkeypatch.setattr(sys, "argv", ["x", "--recipe", str(tmp_path / "r.py"), "--config", str(tmp_path / "c.json"),
                                      "--input", str(tmp_path / "input"), "--work", str(tmp_path)])
    tl.main()
    return json.loads((tmp_path / "launch.json").read_text())


def test_launcher(tmp_path, monkeypatch):
    assert launch(tmp_path, monkeypatch)["recipe_exit"] == 0
    for bad in ({"sha": "0" * 64}, {"online": True}, {"recipe": "raise SystemExit(4)"}):
        with pytest.raises(SystemExit, match="LAUNCH"):
            launch(tmp_path, monkeypatch, **bad)


def test_training_kernel_is_private_and_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("KAGGLE_USERNAME", "t")
    out = kg.bundle("lipika-x", [], "true", tmp_path, 1, dataset="lipika-x", internet=False, accelerator="NvidiaTeslaT4")
    m = json.loads((out / "kernel-metadata.json").read_text())
    assert m["enable_internet"] is False and m["is_private"] is True and m["dataset_sources"] == ["t/lipika-x"]


def test_error_lines_hold_no_data():
    log = 'Traceback\n  File "a.py", line 3, in f\n    x = rows["SECRET question"]\nSECRET passage\nKeyError: 1\n'
    for text in (log, json.dumps([{"stream_name": "stderr", "data": log}])):
        assert kg.error_lines(text) == ['File "a.py", line 3, in f', "KeyError: 1"]


# --- the workflow is public: logs and artifacts can be read by anyone ---

FLOW = (ROOT / ".github/workflows/run-experiment.yml").read_text()


def leaks(flow: dict) -> list[str]:
    ok = {"public", "report", "model-report", "out-public"}
    steps = [s for j in flow["jobs"].values() for s in j["steps"]]
    out = [s["with"]["path"] for s in steps if "upload-artifact" in s.get("uses", "") and s["with"]["path"] not in ok]
    for j, v in flow["jobs"].items():
        out += [f"{j}: secret for the whole job" for x in (v.get("env") or {}).values() if "secrets." in str(x)]
    for s in steps:
        names = set(re.findall(r"secrets\.(\w+)", json.dumps(s.get("env", {}))))
        if "HF_TOKEN" in names and len(names) > 1 or names and re.search(r"scorers/|paired\.py|train/recipes/\S+ --data", s.get("run", "")):
            out.append(f"{s.get('name')}: secret where it is not needed")
    return out


def test_workflow_keeps_private_things_private():
    flow = yaml.safe_load(FLOW)
    assert leaks(flow) == []
    for path in ("candidate", "${{ runner.temp }}/pkg", "."):
        bad = copy.deepcopy(flow)
        bad["jobs"]["train"]["steps"].append({"uses": "actions/upload-artifact@v4", "with": {"path": path}})
        assert leaks(bad)
    bad = copy.deepcopy(flow)
    next(s for s in bad["jobs"]["score"]["steps"] if s.get("name", "").startswith("Score"))["env"]["T"] = "${{ secrets.HF_TOKEN }}"
    assert leaks(bad)


def test_no_check_is_hidden_behind_a_pipe():
    """GitHub's default shell ignores a failure on the left of a pipe."""
    for f in ("run-experiment", "gatekeeper"):
        text = (ROOT / f".github/workflows/{f}.yml").read_text()
        assert not re.search(r"^\s*python3? (?:ci|eval)/[^\n#]*[^|]\|[^|]", text, re.M), f
        assert "continue-on-error" not in text


def test_every_file_a_plan_needs_is_in_git():
    """The first practice run failed because .gitignore kept data/recipes out of the repo."""
    need = ["data/public_sources.yaml", "train/contract.md", "config/agent_paths.txt", "config/claims.yaml", "templates/model_card.md",
            *(str(p.relative_to(ROOT)) for d in ("data/recipes", "experiments", "train/recipes") for p in (ROOT / d).rglob("*.*") if "__pycache__" not in str(p))]
    r = subprocess.run(["git", "check-ignore", "--no-index", *need], cwd=ROOT, capture_output=True, text=True)
    assert r.stdout == "" and len(need) > 7


def test_dataset_and_kernel_names_differ():
    """Kaggle refused a kernel that had the same name as its dataset (practice-01)."""
    for f in ("run-experiment", "kaggle-selftest"):
        text = (ROOT / f".github/workflows/{f}.yml").read_text()
        for slug, data in re.findall(r'bundle --slug "([^"]+)" --dataset "([^"]+)"', text):
            assert data == slug + "-data"
        assert text.count("delete-dataset") >= 1
