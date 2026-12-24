"""Runs inside the private Kaggle kernel, around the training code.  [P] protected: fixed code.

Finds the attached dataset, checks it is the file that passed the overlap check, makes sure the
kernel is offline (so training code cannot fetch a test set), runs the recipe, and writes
/kaggle/working/launch.json with what was checked.

Usage: python ci/train_launch.py --recipe train/recipes/reranker.py --config build/config.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

WORK = Path("/kaggle/working")


def online(hosts=("huggingface.co", "github.com", "1.1.1.1")) -> bool:
    for h in hosts:
        try:
            socket.create_connection((h, 443), timeout=5).close()
            return True
        except OSError:
            pass
    return False


def find(root: Path) -> Path:
    hits = sorted(root.rglob("train.jsonl"))
    if len(hits) != 1:
        sys.exit(f"LAUNCH: expected one training file, found {len(hits)}")
    return hits[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--recipe", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--input", default="/kaggle/input")
    ap.add_argument("--work", default=str(WORK))
    a = ap.parse_args()
    cfg, work = json.loads(Path(a.config).read_text()), Path(a.work)
    data = find(Path(a.input))
    got = hashlib.sha256(data.read_bytes()).hexdigest()
    if got != cfg["data_sha256"]:
        sys.exit("LAUNCH: this is not the training file that passed the overlap check")
    if online():
        sys.exit("LAUNCH: the kernel has internet; training must run offline")
    t0 = time.time()
    rc = subprocess.call([sys.executable, a.recipe, "--data", str(data), "--base", str(data.parent),
                          "--params", json.dumps(cfg["params"]), "--out", str(work / "model")])
    (work / "launch.json").write_text(json.dumps({
        "run": cfg["run"], "trained_on_sha256": got, "trained_offline": True, "recipe_exit": rc,
        "recipe_sha256": hashlib.sha256(Path(a.recipe).read_bytes()).hexdigest(),
        "minutes": round((time.time() - t0) / 60, 1)}) + "\n")
    shutil.rmtree(work / "src" / "build", ignore_errors=True)
    if rc:
        sys.exit(f"LAUNCH: training stopped with code {rc}")


if __name__ == "__main__":
    main()
