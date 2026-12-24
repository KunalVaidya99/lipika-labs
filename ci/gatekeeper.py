"""Gatekeeper (brief sections 5 and 6.13).  [P] protected: fixed code, run by CI from main.

Decides whether a claude/ branch may be merged. Default deny: a branch may only touch the files in
config/agent_paths.txt, as main has them. It also refuses links, submodules, programs marked
executable, binary or very large files, anything that looks like a secret, edits to tasks.json other than status and
notes, a shortened journal, and changes to an experiment that has already run.

  python ci/gatekeeper.py --base origin/main --head <commit>      (prints the problems; exit 1 if any)
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys

MAX_BYTES = 1_000_000
STATUSES = {"todo", "doing", "in_progress", "done", "blocked"}
SECRET = re.compile(r"\bhf_[A-Za-z0-9]{20,}|\bsk-ant-[A-Za-z0-9_\-]{10,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bgithub_pat_\w{20,}"
                    r"|\bAKIA[0-9A-Z]{16}\b|\bKGAT_\w{10,}|\"key\"\s*:\s*\"[0-9a-f]{32}\"|-----BEGIN [A-Z ]*PRIVATE KEY")


def allowed(path: str, patterns: list[str]) -> bool:
    parts = path.split("/")
    return any(len(parts) == len(p.split("/")) and all(map(fnmatch.fnmatchcase, parts, p.split("/")))
               for p in patterns) and ".." not in parts


def patterns_of(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]


def check_tasks(old: str, new: str) -> list[str]:
    try:
        a, b = json.loads(old), json.loads(new)
        if [t["id"] for t in a] != [t["id"] for t in b]:
            return ["state/tasks.json: tasks were added, removed or reordered"]
        strip = [[{k: v for k, v in t.items() if k not in ("status", "notes")} for t in x] for x in (a, b)]
        bad = [t["id"] for t in b if t["status"] not in STATUSES or not isinstance(t.get("notes", ""), str)]
    except (ValueError, KeyError, TypeError, AttributeError):
        return ["state/tasks.json: not readable"]
    out = [f"state/tasks.json: only status and notes may change ({t['id']})" for t, x, y in zip(a, *strip) if x != y]
    return out + [f"state/tasks.json: unknown status or notes ({i})" for i in bad]


def check(changes: list[dict], patterns: list[str], ran: set[str]) -> list[str]:
    """changes: {path, status (A/M/D/T), mode, old, new}; old and new are bytes or None. `ran` = run ids on main."""
    out = []
    for c in changes:
        p, new = c["path"], c["new"]
        shown = p if re.fullmatch(r"[\w./ -]{1,150}", p) else repr(p[:150])
        if not allowed(p, patterns):
            out.append(f"{shown}: protected file")
            continue
        if c["status"] == "D":
            if not p.startswith("experiments/"):
                out.append(f"{shown}: may not be deleted")
        elif c["status"] not in ("A", "M"):
            out.append(f"{shown}: changed its type")
        elif c["mode"] != "100644":
            out.append(f"{shown}: not a plain file (mode {c['mode']})")
        elif len(new) > MAX_BYTES or b"\0" in new:
            out.append(f"{shown}: binary or larger than 1 MB")
        elif SECRET.search(new.decode("utf-8", "replace")):
            out.append(f"{shown}: looks like it holds a secret")
        elif p == "state/tasks.json":
            out += check_tasks((c["old"] or b"[]").decode(), new.decode("utf-8", "replace"))
        elif p == "state/journal.md" and c["old"] and not new.startswith(c["old"].rstrip()):
            out.append(f"{shown}: earlier entries were changed; only add at the end")
        if p.startswith("experiments/") and c["status"] != "A" and p.rsplit("/", 1)[-1].removesuffix(".yaml") in ran:
            out.append(f"{shown}: this experiment has already run; write a new one")
    return out


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def changes_between(base: str, head: str) -> list[dict]:
    fork = git("merge-base", base, head).decode().strip()
    raw = git("diff", "--raw", "-z", "--no-renames", "--no-abbrev", fork, head).split(b"\0")
    out = []
    for meta, path in zip(raw[::2], raw[1::2]):
        _, mode, old, new, status = meta.decode().lstrip(":").split(" ")
        read = lambda sha, m: git("cat-file", "blob", sha) if int(sha, 16) and m != "160000" else None  # noqa: E731
        out.append({"path": path.decode("utf-8", "replace"), "status": status[0], "mode": mode,
                    "old": read(old, ""), "new": read(new, mode) if mode != "160000" else b""})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--head", required=True)
    a = ap.parse_args()
    changes = changes_between(a.base, a.head)
    ran = {ln.split("/")[1] for ln in git("ls-tree", "-r", "--name-only", a.base, "runs/").decode().splitlines()}
    problems = check(changes, patterns_of(git("show", f"{a.base}:config/agent_paths.txt").decode()), ran)
    if not changes:
        problems = ["the branch changes nothing"]
    print("\n".join(f"REFUSED {p}" for p in problems) or f"ok: {len(changes)} file(s), all allowed")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
