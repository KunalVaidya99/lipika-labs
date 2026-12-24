"""Budget guard (brief sections 6.13 and 12).  [P] protected: fixed code, run by CI before any paid or GPU job.

Every job reserves its worst case first and settles the real figure afterwards. A job that never
settles keeps counting at its worst case, so a crash can only make the guard stricter.

  python ci/budget.py reserve --kind api --name hidden-generate --area reranker --purpose test-data \
      --amount 3 --approval 123456789        # USD; approval = id of Kunal's comment on the priced issue
  python ci/budget.py reserve --kind gpu --name lipika-reranker-baselines --area reranker \
      --purpose baseline --amount 6          # hours on Kaggle's free GPU
  python ci/budget.py settle --kind gpu --name lipika-reranker-baselines --elapsed
  python ci/budget.py status

Limits come from config/goals.yaml and the ledger from metrics/spend.jsonl, both read from
origin/main, never from the job's own checkout. The ledger is append-only. An entry is pushed to
main before the job may start; if another job pushed first, the checks run again on its ledger.

Refused when: the month's API total, the USD 3 per job limit, Kaggle's 30 hours in 7 days, 6 hours
per run or an area's stop rule would be passed; another GPU run is open; training is asked for an
area whose goals are not approved; or a paid call has no yes from Kunal that covers the price.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

LEDGER = "metrics/spend.jsonl"
GOALS = "config/goals.yaml"
OWNER = "KunalVaidya99"
MAX_GPU_HOURS_PER_RUN = 6.0  # brief section 12
PURPOSES = ("train", "baseline", "score", "test-data", "train-data", "audit", "dry-run")
UNIT = {"api": "USD", "gpu": "GPU hours"}


class Refused(Exception):
    """The job must not start."""


def amount(x) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0:
        raise Refused(f"not a usable amount: {x!r}")
    return float(x)


def when(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def read_ledger(text: str) -> list[dict]:
    """Reservations in order, each with its settled amount if there is one."""
    out: list[dict] = []
    for n, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
            amount(e["amount"])
            if e["event"] == "reserve":
                out.append({**e, "at": when(e["at"]), "settled": None})
            elif e["event"] == "settle":
                r = open_entry(out, e["kind"], e["name"])
                if r is None:
                    raise ValueError("settles nothing")
                r["settled"] = e["amount"]
            else:
                raise ValueError("unknown event")
        except (ValueError, KeyError, TypeError, AttributeError, Refused) as err:
            raise Refused(f"{LEDGER} line {n} is not readable ({err}); fix the ledger first") from None
    return out


def open_entry(entries: list[dict], kind: str, name: str) -> dict | None:
    return next((e for e in entries if e["kind"] == kind and e["name"] == name and e["settled"] is None), None)


def used(entries) -> float:
    return sum(e["amount"] if e["settled"] is None else e["settled"] for e in entries)


def check(goals: dict, entries: list[dict], req: dict, now: datetime, approved_usd: float | None = None) -> str:
    """Raise Refused, or return one line saying what is left. Pure: no files, no network."""
    kind, area, ask = req["kind"], req["area"], amount(req["amount"])
    b, rules = goals["budgets"], goals.get(area) or {}
    if kind not in UNIT:
        raise Refused(f"unknown kind {kind!r}")
    if req["purpose"] not in PURPOSES:
        raise Refused(f"unknown purpose {req['purpose']!r}")
    if area not in goals["order"]:
        raise Refused(f"{area!r} is not an area in {GOALS}")
    if ask == 0:
        raise Refused("reserve the worst case, not 0")
    if open_entry(entries, kind, req["name"]):
        raise Refused(f"{req['name']} already has an open reservation; settle it first")
    if req["purpose"] in ("train", "train-data") and not rules.get("approved"):
        raise Refused(f"Kunal has not approved the {area} goals yet")

    if kind == "api":
        job, cap = amount(b["api_usd_per_ci_job"]), amount(b["api_usd_per_month"])
        if ask > job:
            raise Refused(f"USD {ask:.2f} is over the limit of USD {job:.2f} per job")
        month = [e for e in entries if e["kind"] == "api" and (e["at"].year, e["at"].month) == (now.year, now.month)]
        if used(month) + ask > cap:
            raise Refused(f"USD {used(month):.2f} used this month; USD {ask:.2f} more would pass USD {cap:.2f}")
        if b["api_needs_kunal_yes"] is not False:
            if not req.get("approval") or approved_usd is None:
                raise Refused("paid calls need Kunal's yes on an issue that states the price")
            spent = used(e for e in entries if e.get("approval") == req["approval"])
            if spent + ask > approved_usd:
                raise Refused(f"that yes covers USD {approved_usd:.2f}; USD {spent:.2f} of it is already used")
        return f"USD {cap - used(month) - ask:.2f} left this month after this job"

    if ask > MAX_GPU_HOURS_PER_RUN:
        raise Refused(f"{ask:g} hours is over the limit of {MAX_GPU_HOURS_PER_RUN:g} per run")
    gpu = [e for e in entries if e["kind"] == "gpu"]
    running = [e["name"] for e in gpu if e["settled"] is None]
    if running:
        raise Refused(f"one GPU run at a time; still open: {', '.join(running)}")
    cap = amount(b["gpu_hours_per_week"])
    week = used(e for e in gpu if e["at"] > now - timedelta(days=7))
    if week + ask > cap:
        raise Refused(f"{week:.1f} GPU hours used in 7 days; {ask:g} more would pass {cap:g}")
    stop = rules.get("stop_after")
    if req["purpose"] == "train" and not stop:
        raise Refused(f"{area} has no stop rule in {GOALS}")
    if stop:
        # The stop rule was agreed with the goals, so it counts from that day.
        start = str(rules.get("approved") or "9999-12-31")
        mine = [e for e in gpu if e["area"] == area and e["at"].date().isoformat() >= start]
        runs = sum(e["purpose"] == "train" for e in mine)
        if req["purpose"] == "train" and runs >= stop["full_runs"]:
            raise Refused(f"stop rule: {runs} full {area} training runs done; tell Kunal")
        if used(mine) + ask > amount(stop["gpu_hours"]):
            raise Refused(f"stop rule: {used(mine):.1f} of {stop['gpu_hours']} {area} GPU hours used; tell Kunal")
    return f"{cap - week - ask:.1f} GPU hours left in this 7-day window after this job"


def approval_usd(comment: dict, issue: dict) -> float:
    """How much Kunal's comment allows. Anything but a plain yes is refused: a person should read it."""
    body = comment["body"].strip()
    if comment["user"]["login"] != OWNER or body.lower().startswith("[build agent]"):
        raise Refused("that comment is not Kunal's")
    if not comment["issue_url"].endswith(f"/issues/{issue['number']}"):
        raise Refused("comment and issue do not match")
    price = re.search(r"^\W*price limit:\W*USD\s*(\d+(?:\.\d+)?)\W*$", issue["body"] or "", re.I | re.M)
    if not price:
        raise Refused("the issue has no 'Price limit: USD N' line")
    m = re.fullmatch(r"(?:approved|yes)(?:,?\s+up to\s+(?:\$|USD)\s*(\d+(?:\.\d+)?))?[.!]*", body, re.I)
    if not m:
        raise Refused("the comment is not a plain 'approved' or 'yes'")
    return min(float(price[1]), float(m[1])) if m[1] else float(price[1])


def fetch_approval(comment_id: str) -> float:
    if not re.fullmatch(r"\d+", comment_id):
        raise Refused("approval must be the number of an issue comment")

    def api(path: str) -> dict:
        r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
        if r.returncode:
            raise Refused(f"could not read {path} from GitHub")
        return json.loads(r.stdout)
    c = api(f"repos/{os.environ['GITHUB_REPOSITORY']}/issues/comments/{comment_id}")
    return approval_usd(c, api("repos/" + c["issue_url"].split("/repos/", 1)[1]))


def git(*args: str, stdin: str | None = None, env: dict | None = None, ok: bool = False) -> str | None:
    r = subprocess.run(["git", *args], input=stdin, capture_output=True, text=True, env={**os.environ, **(env or {})})
    if r.returncode:
        if ok:
            return None
        raise Refused(f"git {args[0]} failed: {r.stderr.strip()[-300:]}")
    return r.stdout


def on_main(path: str) -> str:
    return git("show", f"refs/remotes/origin/main:{path}") or ""


def append(make, message: str, tries: int = 6) -> dict:
    """Add one ledger line on top of the newest main and push it. `make` sees that newest state, so
    two jobs cannot both take the last hours. The job's own files and index are not touched."""
    who = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in
           (("NAME", "lipika-labs-ci"), ("EMAIL", "lipika-labs-ci@users.noreply.github.com"))}
    for _ in range(tries):
        git("fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")
        text = on_main(LEDGER)
        event = make(yaml.safe_load(on_main(GOALS)), read_ledger(text))
        if text and not text.endswith("\n"):
            text += "\n"
        blob = git("hash-object", "-w", "--stdin", stdin=text + json.dumps(event) + "\n").strip()
        with tempfile.TemporaryDirectory() as tmp:
            env = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
            git("read-tree", "refs/remotes/origin/main", env=env)
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{LEDGER}", env=env)
            tree = git("write-tree", env=env).strip()
        commit = git("commit-tree", tree, "-p", "refs/remotes/origin/main", "-m", message, env=who).strip()
        if git("push", "-q", "origin", f"{commit}:refs/heads/main", ok=True) is not None:
            return event
    raise Refused("could not record this in the ledger; not starting")


def stamp(now: datetime) -> str:
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def reserve(req: dict, approved_usd: float | None = None, now: datetime | None = None) -> str:
    now, left = now or datetime.now(timezone.utc), ""

    def make(goals: dict, entries: list[dict]) -> dict:
        nonlocal left
        left = check(goals, entries, req, now, approved_usd)
        return {"event": "reserve", "at": stamp(now), **{k: v for k, v in req.items() if v is not None}}
    append(make, f"CI: budget, {req['name']} reserves {req['amount']:g} {UNIT[req['kind']]}")
    return left


def settle(kind: str, name: str, real, now: datetime | None = None) -> float:
    """`real` is given the open reservation and returns what was used."""
    now = now or datetime.now(timezone.utc)

    def make(_goals: dict, entries: list[dict]) -> dict:
        e = open_entry(entries, kind, name)
        if e is None:
            raise Refused(f"{name} has no open {kind} reservation")
        return {"event": "settle", "at": stamp(now), "kind": kind, "name": name, "amount": round(amount(real(e, now)), 4)}
    return append(make, f"CI: budget, {name} settled")["amount"]


def elapsed_hours(e: dict, now: datetime) -> float:
    """Hours since the reservation. The kernel is killed at its reserved hours, so never more than that."""
    return min(e["amount"], (now - e["at"]).total_seconds() / 3600)


def recorded_cost(paths: list[str]):
    """Cost from the run records this job wrote (records of earlier jobs are already committed, so they
    show no change). If it wrote none, the whole reservation counts."""
    def real(e: dict, _now: datetime) -> float:
        costs = [json.loads(Path(p).read_text())["cost_usd"] for p in paths
                 if Path(p).exists() and git("status", "--porcelain", "--", p).strip()]
        return sum(costs) if costs else e["amount"]
    return real


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reserve")
    s = sub.add_parser("settle")
    for p in (r, s):
        p.add_argument("--kind", choices=list(UNIT), required=True)
        p.add_argument("--name", required=True)
    r.add_argument("--area", required=True)
    r.add_argument("--purpose", choices=PURPOSES, required=True)
    r.add_argument("--amount", type=float, required=True)
    r.add_argument("--approval", default="")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--full", action="store_true", help="count the whole reservation")
    g.add_argument("--elapsed", action="store_true", help="GPU: hours since the reservation")
    g.add_argument("--records", nargs="+", help="API: run records written by this job")
    sub.add_parser("status")
    a = ap.parse_args()
    try:
        if a.cmd == "reserve":
            ok = fetch_approval(a.approval) if a.kind == "api" and a.approval else None
            print("budget ok:", reserve({"kind": a.kind, "name": a.name, "area": a.area, "purpose": a.purpose,
                                         "amount": a.amount, "approval": a.approval or None}, ok))
        elif a.cmd == "settle":
            real = (lambda e, _n: e["amount"]) if a.full else elapsed_hours if a.elapsed else recorded_cost(a.records)
            print("budget settled:", settle(a.kind, a.name, real), UNIT[a.kind])
        else:
            git("fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")
            now, es = datetime.now(timezone.utc), read_ledger(on_main(LEDGER))
            month = [e for e in es if e["kind"] == "api" and (e["at"].year, e["at"].month) == (now.year, now.month)]
            week = [e for e in es if e["kind"] == "gpu" and e["at"] > now - timedelta(days=7)]
            print(f"API this month: USD {used(month):.2f}; GPU in 7 days: {used(week):.1f} hours; "
                  f"open: {[e['name'] for e in es if e['settled'] is None] or 'none'}")
    except Refused as e:
        sys.exit(f"BUDGET GUARD: {e}")


if __name__ == "__main__":
    main()
