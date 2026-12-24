"""Are these model files safe to load and small enough? (brief 6.6)  [P] protected: run by CI before scoring.

Training code is written by the agent, so its output is not trusted: only plain weight and tokenizer
files are allowed, never code or pickles, and no setting that makes a library load code. The size is
read from the weight file itself, not from what the run says about itself.

  python ci/model_check.py DIR --max-params 150000000 [--sha256 EXPECTED]      (prints {"params", "sha256"})
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

NEEDED = {"config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json"}
FILES = NEEDED | {"special_tokens_map.json", "train_log.json"}
ARCHITECTURES = {"ModernBertForSequenceClassification", "BertForSequenceClassification",
                 "XLMRobertaForSequenceClassification"}
DTYPES = {"F32": 4, "F16": 2, "BF16": 2}


class Refused(Exception):
    pass


def has_key(x, key: str) -> bool:
    if isinstance(x, dict):
        return key in x or any(has_key(v, key) for v in x.values())
    return isinstance(x, list) and any(has_key(v, key) for v in x)


def count_params(path: Path) -> int:
    size = path.stat().st_size
    with open(path, "rb") as f:
        head = f.read(8)
        n = struct.unpack("<Q", head)[0] if len(head) == 8 else 0
        if not 0 < n < min(size, 50_000_000):
            raise Refused("model.safetensors is damaged")
        tensors = json.loads(f.read(n))
    total = used = 0
    for name, t in tensors.items():
        if name == "__metadata__":
            continue
        if t["dtype"] not in DTYPES or any(not isinstance(d, int) or d < 0 for d in t["shape"]):
            raise Refused(f"unexpected weights ({t['dtype']})")
        total += math.prod(t["shape"])
        used += math.prod(t["shape"]) * DTYPES[t["dtype"]]
    if used != size - 8 - n:
        raise Refused("model.safetensors holds data its header does not list")
    return total


def check(d: Path, max_params: int) -> dict:
    found = {p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_symlink() or not p.is_dir()}
    if found - FILES or any((d / f).is_symlink() for f in found):
        raise Refused(f"files that are not allowed: {sorted(found - FILES)[:5] or 'links'}")
    if NEEDED - found:
        raise Refused(f"missing files: {sorted(NEEDED - found)}")
    try:
        cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
        for f in sorted(found - {"model.safetensors", "tokenizer.json"}):  # tokenizer.json is data only
            x = json.loads((d / f).read_text(encoding="utf-8"))
            if has_key(x, "auto_map") or has_key(x, "custom_pipelines"):
                raise Refused(f"{f} asks to load code")
        params = count_params(d / "model.safetensors")
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise Refused(f"unreadable model files ({type(e).__name__})") from None
    if len(cfg.get("architectures") or []) != 1 or cfg["architectures"][0] not in ARCHITECTURES:
        raise Refused("unknown model type")
    if len(cfg.get("id2label") or {0: 0, 1: 0}) != 1:
        raise Refused("a reranker must give one score")
    if params > max_params:
        raise Refused(f"{params:,} parameters; the limit is {max_params:,}")
    h = hashlib.sha256()
    with open(d / "model.safetensors", "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return {"params": params, "sha256": h.hexdigest()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--max-params", type=int, required=True)
    ap.add_argument("--sha256", default="", help="refuse any other weights")
    a = ap.parse_args()
    try:
        r = check(Path(a.dir), a.max_params)
        if a.sha256 and r["sha256"] != a.sha256:
            raise Refused("these are not the weights that were trained")
    except Refused as e:
        sys.exit(f"MODEL CHECK: {e}")
    print(json.dumps(r))


if __name__ == "__main__":
    main()
