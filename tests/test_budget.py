"""Budget guard, with planted violations. Git tests use a throwaway repository, never the real one."""
import importlib.util
import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"ci/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bg = _load("budget")
GOALS = yaml.safe_load((ROOT / "config/goals.yaml").read_text())
NOW = datetime(2027, 1, 20, 12, tzinfo=timezone.utc)


def entry(kind="gpu", amount=5.0, days=1.0, settled="same", **kw):
    return {"kind": kind, "name": kw.pop("name", "old"), "area": "reranker", "purpose": "baseline", "amount": amount,
            "at": NOW - timedelta(days=days), "settled": amount if settled == "same" else settled, **kw}


def ask(kind="gpu", amount=6.0, **kw):
    return {"kind": kind, "name": "new", "area": "reranker", "purpose": "baseline", "amount": amount, **kw}


def refuse(match, req, entries=(), usd=None):
    with pytest.raises(bg.Refused, match=match):
        bg.check(GOALS, list(entries), req, NOW, usd)


def test_gpu_week():
    four = [entry(days=d) for d in (1, 2, 3, 4)]
    assert "4.0 GPU hours left" in bg.check(GOALS, four, ask(), NOW)
    refuse("25.0 GPU hours used", ask(), four + [entry(days=5)])
    assert bg.check(GOALS, four + [entry(days=7.1)], ask(), NOW)  # older than 7 days


def test_gpu_run_limit_and_one_at_a_time():
    refuse("per run", ask(amount=6.1))
    refuse("one GPU run at a time", ask(), [entry(settled=None)])
    refuse("one GPU run at a time", ask(), [entry(settled=None, days=30)])  # a forgotten run still blocks


def test_stop_rule_after_three_training_runs():
    runs = [entry(purpose="train", days=d) for d in (8, 9, 10)]
    assert bg.check(GOALS, runs[:2], ask(purpose="train"), NOW)
    refuse("3 full reranker training runs", ask(purpose="train"), runs)
    assert bg.check(GOALS, runs, ask(purpose="score"), NOW)


def test_stop_rule_hours_count_from_approval():
    old = [entry(amount=6, days=d) for d in range(8, 18)]  # 60 hours, all after 23 December
    refuse("60.0 of 60", ask(amount=1), old)
    before = [{**e, "at": datetime(2026, 12, 20, tzinfo=timezone.utc)} for e in old]
    assert bg.check(GOALS, before, ask(amount=1), NOW)


def test_no_training_before_approval():
    assert GOALS["pii"]["approved"] is None, "PII approved: point this test at another unapproved area"
    refuse("not approved the pii goals", ask(area="pii", purpose="train"))
    refuse("not approved the pii goals", ask("api", 1, area="pii", purpose="train-data", approval="1"), usd=3)


def test_api_limits():
    ok = ask("api", 3, approval="9")
    assert "USD 57.00 left" in bg.check(GOALS, [], ok, NOW, 3)
    refuse("per job", ask("api", 3.01, approval="9"), usd=10)
    month = [entry("api", 58, days=2)]
    refuse("would pass USD 60", ok, month, 3)
    assert bg.check(GOALS, [entry("api", 58, days=25)], ok, NOW, 3)  # last month
    refuse("would pass USD 60", ok, [entry("api", 58, settled=None)], 3)  # a crashed job counts in full


def test_api_needs_a_yes_that_covers_it():
    refuse("Kunal's yes", ask("api", 1))
    refuse("Kunal's yes", ask("api", 1, approval="9"))
    refuse("already used", ask("api", 1, approval="9"), [entry("api", 2.5, approval="9")], 3)


@pytest.mark.parametrize("bad", [-1, float("nan"), float("inf"), "5", None, True, 0])
def test_strange_amounts(bad):
    refuse("amount|not 0", ask(amount=bad))


def test_unknown_words_are_refused():
    refuse("unknown kind", ask("modal"))
    refuse("unknown purpose", ask(purpose="fun"))
    refuse("not an area", ask(area="translation"))


ISSUE = {"number": 7, "body": "Needs a paid job.\n\n**Price limit: USD 3**\n"}


def _comment(body, login=bg.OWNER, issue=7):
    return {"body": body, "user": {"login": login}, "issue_url": f"https://api.github.com/repos/x/y/issues/{issue}"}


def test_approval_reading():
    assert bg.approval_usd(_comment("Approved."), ISSUE) == 3
    assert bg.approval_usd(_comment("Yes, up to $2"), ISSUE) == 2
    assert bg.approval_usd(_comment("yes, up to $20"), ISSUE) == 3


@pytest.mark.parametrize("c", [
    _comment("Approved.", login="someone-else"), _comment("Approved.", issue=8), _comment("[build agent] Approved."),
    _comment("Yes, but wait until Monday"), _comment("Not approved."), _comment("Is this approved?")])
def test_planted_false_approvals(c):
    with pytest.raises(bg.Refused):
        bg.approval_usd(c, ISSUE)


def test_issue_without_price():
    with pytest.raises(bg.Refused, match="Price limit"):
        bg.approval_usd(_comment("Approved."), {"number": 7, "body": "It costs about USD 3."})


@pytest.mark.parametrize("line", [
    "not json", "[]", '{"event":"settle","kind":"gpu","name":"x","amount":1}',
    '{"event":"reserve","at":"2027-01-01T00:00:00Z","kind":"gpu","name":"x","amount":-5}'])
def test_damaged_ledger_stops_everything(line):
    with pytest.raises(bg.Refused, match="line 1"):
        bg.read_ledger(line)


def test_real_ledger():
    es = bg.read_ledger((ROOT / bg.LEDGER).read_text())
    costs = [json.loads(p.read_text())["cost_usd"] for p in (ROOT / "eval/manifests").glob("hidden_generation_*.json")]
    first = [e for e in es if e["kind"] == "api"][:3]
    assert bg.used(first) == pytest.approx(sum(costs))


# --- the ledger in git ---

def _git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", "origin.git")
    _git(tmp_path, "clone", "-q", "origin.git", "job")
    job = tmp_path / "job"
    for path, text in {bg.GOALS: (ROOT / bg.GOALS).read_text(), bg.LEDGER: "", "a.txt": "a\n"}.items():
        (job / path).parent.mkdir(exist_ok=True)
        (job / path).write_text(text)
    _git(job, "add", ".")
    _git(job, "commit", "-qm", "start")
    _git(job, "push", "-q", "origin", "HEAD:main")
    monkeypatch.chdir(job)
    return job


def _ledger(repo):
    _git(repo, "fetch", "-q")
    return bg.read_ledger(_git(repo, "show", "origin/main:" + bg.LEDGER))


def test_reserve_and_settle(repo):
    (repo / "a.txt").write_text("half-finished work\n")
    bg.reserve(ask(), now=NOW)
    with pytest.raises(bg.Refused, match="open reservation"):
        bg.reserve(ask(), now=NOW)
    assert bg.settle("gpu", "new", bg.elapsed_hours, now=NOW + timedelta(hours=2)) == 2
    assert [e["settled"] for e in _ledger(repo)] == [2]
    assert _git(repo, "status", "--porcelain").strip() == "M a.txt"  # the job's own files are untouched
    with pytest.raises(bg.Refused, match="no open"):
        bg.settle("gpu", "new", bg.elapsed_hours)


def test_elapsed_never_passes_the_reservation(repo):
    bg.reserve(ask(), now=NOW)
    assert bg.settle("gpu", "new", bg.elapsed_hours, now=NOW + timedelta(days=2)) == 6


def test_job_cannot_loosen_its_own_limits(repo):
    loose = {**GOALS, "budgets": {**GOALS["budgets"], "api_needs_kunal_yes": False, "api_usd_per_ci_job": 999}}
    (repo / bg.GOALS).write_text(yaml.safe_dump(loose, default_flow_style=False))
    _git(repo, "commit", "-qam", "planted: looser limits, not on main")
    with pytest.raises(bg.Refused, match="per job"):
        bg.reserve(ask("api", 50), now=NOW)


def test_two_jobs_at_once_cannot_both_start(repo, monkeypatch):
    """Another job pushes between our check and our push: the second try sees it and refuses."""
    real, raced = bg.git, []

    def racing(*a, **kw):
        if a[0] == "push" and not raced:
            raced.append(1)
            bg.reserve(ask(name="other"), now=NOW)
        return real(*a, **kw)
    monkeypatch.setattr(bg, "git", racing)
    with pytest.raises(bg.Refused, match="still open: other"):
        bg.reserve(ask(), now=NOW)
    assert [e["name"] for e in _ledger(repo)] == ["other"]


def test_cost_comes_from_this_jobs_records_only(repo):
    rec = repo / "rec.json"
    rec.write_text('{"cost_usd": 1.25}')
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "an earlier job's record")
    e = entry("api", 3, settled=None)
    assert bg.recorded_cost(["rec.json"])(e, NOW) == 3   # nothing new was written: count it all
    rec.write_text('{"cost_usd": 0.4}')
    assert bg.recorded_cost(["rec.json"])(e, NOW) == 0.4


# --- every workflow that can spend goes through the guard ---

def unguarded(text: str) -> bool:
    """True if a workflow can make paid calls or start a Kaggle run without reserving first."""
    spends = [m.start() for m in re.finditer(r"secrets\.ANTHROPIC_API_KEY|kaggle\.py push", text)]
    guard = text.find("ci/budget.py reserve")
    return bool(spends) and (guard < 0 or guard > min(spends))


def test_workflows_reserve_before_spending():
    flows = list((ROOT / ".github/workflows").glob("*.yml"))
    assert flows and [f.name for f in flows if unguarded(f.read_text())] == []
    assert all("continue-on-error" not in f.read_text() for f in flows if "ci/budget.py" in f.read_text())


def test_planted_unguarded_workflow_is_seen():
    assert unguarded("env: {K: '${{ secrets.ANTHROPIC_API_KEY }}'}")
    assert unguarded("run: python ci/kaggle.py push\nrun: python ci/budget.py reserve")


def test_kernel_stops_itself(tmp_path, monkeypatch):
    kg = _load("kaggle")
    monkeypatch.setenv("KAGGLE_USERNAME", "t")
    out = kg.bundle("s", [], "sleep 30", tmp_path / "k", max_hours=1 / 3600)
    code = (out / "run.py").read_text().replace("/kaggle/working/src", str(tmp_path))
    r = subprocess.run(["python3", "-c", code], capture_output=True, text=True, timeout=15)
    assert r.returncode and "reserved GPU hours" in r.stderr
