"""Gatekeeper: every planted rule break must be refused. Secrets below are made up."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
import gatekeeper as gk  # noqa: E402

PAT = gk.patterns_of((ROOT / "config/agent_paths.txt").read_text())
TASKS = json.dumps([{"id": "A", "title": "t", "status": "todo", "notes": ""}, {"id": "B", "title": "u", "status": "todo"}])


def ch(path, new=b"x", old=None, status="A", mode="100644"):
    return {"path": path, "status": status, "mode": mode, "old": old, "new": None if status == "D" else new}


def test_normal_work_is_allowed():
    done = TASKS.replace('"todo", "notes": ""', '"done", "notes": "finished"')
    ok = [ch("experiments/reranker/exp-02.yaml"), ch("train/recipes/reranker.py", old=b"y", status="M"),
          ch("state/journal.md", b"old\n\nnew", b"old\n", "M"), ch("state/tasks.json", done.encode(), TASKS.encode(), "M"),
          ch("discovery/reranker.md", old=b"y", status="M"), ch("experiments/reranker/idea.yaml", status="D")]
    assert gk.check(ok, PAT, {"exp-01"}) == []


@pytest.mark.parametrize("path", [
    "config/goals.yaml", "config/agent_paths.txt", "eval/gate.py", "eval/scorers/reranker.py", "ci/budget.py", "tests/test_gatekeeper.py",
    ".github/workflows/x.yml", "metrics/spend.jsonl", "runs/x/decision.json", "CLAUDE.md", "docs/decisions.md", "templates/model_card.md",
    "train/recipes/sub/x.py", "train/contract.md", "state/card_notes/../../ci/x.md", "experiments/reranker/x.yaml/y", "Discovery/x.md",
    "conftest.py", "discovery/x.md\n", "pytest.ini"])
def test_planted_protected_edits(path):
    assert gk.check([ch(path)], PAT, set())


def test_planted_links_programs_and_type_changes():
    p = "train/recipes/x.py"
    for c in (ch(p, b"../../ci/budget.py", mode="120000"), ch(p, b"", mode="160000"), ch(p, mode="100755"), ch(p, status="T"),
              ch(p, b"a\0b"), ch(p, b"a" * 1_000_001), ch("discovery/reranker.md", old=b"y", status="D"), ch("state/journal.md", old=b"y", status="D")):
        assert gk.check([c], PAT, set())


@pytest.mark.parametrize("text", ["hf_" + "a" * 34, "sk-ant-" + "b" * 40, "ghp_" + "c" * 36, "github_pat_" + "d" * 40, "AKIA" + "A" * 16,
                                  '{"username":"u","key":"' + "0" * 32 + '"}', "-----BEGIN RSA PRIVATE KEY"])
def test_planted_secrets_are_refused_and_not_repeated(text):
    out = gk.check([ch("state/ideas.md", f"see {text}".encode())], PAT, set())
    assert len(out) == 1 and text not in out[0]


def test_planted_task_edits():
    t = json.loads(TASKS)
    for new in (t[:1], t[::-1], t + [{"id": "C", "title": "z", "status": "todo"}], [{**t[0], "title": "easier"}, t[1]],
                [{**t[0], "status": "approved"}, t[1]], [{**t[0], "extra": 1}, t[1]], {}, "x"):
        assert gk.check([ch("state/tasks.json", json.dumps(new).encode(), TASKS.encode(), "M")], PAT, set()), new
    assert gk.check([ch("state/tasks.json", b"{", TASKS.encode(), "M")], PAT, set())


def test_history_cannot_be_rewritten():
    assert gk.check([ch("state/journal.md", b"nicer story", b"the truth", "M")], PAT, set())
    for s in ("M", "D"):
        assert gk.check([ch("experiments/reranker/exp-01.yaml", old=b"y", status=s)], PAT, {"exp-01"})


def test_on_a_real_branch(tmp_path):
    def git(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout
    git("init", "-q", "-b", "main")
    for p in ("config/agent_paths.txt", "ci/budget.py", "discovery/reranker.md", "runs/exp-01/decision.json"):
        (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / p).write_text((ROOT / p).read_text() if (ROOT / p).exists() else "{}")
    git("add", "."), git("commit", "-qm", "a"), git("checkout", "-qb", "claude/x")

    def verdict():
        git("add", "-A"), git("commit", "-qm", "b")
        r = subprocess.run([sys.executable, str(ROOT / "ci/gatekeeper.py"), "--base", "main", "--head", "claude/x"], cwd=tmp_path, capture_output=True, text=True)
        return r.returncode, r.stdout
    (tmp_path / "discovery/reranker.md").write_text("better")
    assert verdict() == (0, "ok: 1 file(s), all allowed\n")
    git("mv", "ci/budget.py", "discovery/budget.md")           # a rename must not hide the deletion
    assert verdict() == (1, "REFUSED ci/budget.py: protected file\n")
    git("reset", "-q", "--hard", "HEAD~1")
    (tmp_path / "config/agent_paths.txt").write_text("*\n*/*\n")  # a branch cannot widen its own rules
    (tmp_path / "ci/budget.py").write_text("")
    assert verdict()[1].count("protected file") == 2
    git("reset", "-q", "--hard", "HEAD~1")
    (tmp_path / "discovery/link.md").symlink_to("../ci/budget.py")
    assert "not a plain file" in verdict()[1]
