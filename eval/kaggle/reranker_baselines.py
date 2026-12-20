"""Kaggle GPU entry point for reranker baselines.  [P] protected: fixed code, run via CI.

Runs inside a private Kaggle kernel (see ci/kaggle.py). Builds the public dev suite from the
same code and seed as CI, checks its hash against the committed manifest (if present), then
scores each model in its own process so one broken model cannot stop the rest. Writes
/kaggle/working/results/<model>.json plus run_info.json (GPU, library versions, timings).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

MODELS = [
    "first-stage",
    "cross-encoder/ms-marco-MiniLM-L6-v2",
    "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
    "Horizon-Labs/multilingual-reranker-small",
    "Horizon-Labs/multilingual-reranker-base",
    "altslate/indic-rerank-small",
    "quanfire-ai/rerank-gov-indic",
    "Alibaba-NLP/gte-multilingual-reranker-base",
    "jinaai/jina-reranker-v2-base-multilingual",
    "BAAI/bge-reranker-v2-m3",
    "tomaarsen/Qwen3-Reranker-0.6B-seq-cls",
]
# Models whose remote code needs an older transformers: run them in a side install.
OLD_TRANSFORMERS = {"jinaai/jina-reranker-v2-base-multilingual":
                    "transformers==4.46.3 sentence-transformers==3.3.1 tokenizers==0.20.3 "
                    "huggingface_hub==0.26.5"}
OUT = Path("/kaggle/working/results")
SUITE = Path("/tmp/suite")  # outside /kaggle/working so it is not downloaded as output


def sh(cmd: str, env=None, timeout=None) -> int:
    print("+", cmd, flush=True)
    return subprocess.call(cmd, shell=True, env=env, timeout=timeout)


def versions() -> dict:
    out = {}
    for mod in ("torch", "transformers", "sentence_transformers", "datasets"):
        try:
            out[mod] = __import__(mod).__version__
        except Exception as e:  # noqa: BLE001
            out[mod] = f"missing ({e})"
    try:
        import torch
        out["gpu"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none"
    except Exception:  # noqa: BLE001
        out["gpu"] = "unknown"
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sh("pip install -q -U 'sentence-transformers>=5' 'datasets>=4' einops")
    info = {"started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **versions(), "models": {}}
    if sh(f"python eval/reranker/suite.py --out {SUITE}") != 0:
        sys.exit("suite build failed")
    built = json.loads((SUITE / "manifest.json").read_text())
    info["suite_sha256"] = built["sha256"]
    committed = Path("eval/manifests/reranker_dev.json")
    if committed.exists():
        want = json.loads(committed.read_text())["sha256"]
        info["suite_matches_committed_manifest"] = want == built["sha256"]
    only = [m for m in os.environ.get("MODELS", "").split(",") if m]
    for model in (only or MODELS):
        safe = model.replace("/", "__")
        env = dict(os.environ)
        if model in OLD_TRANSFORMERS:
            side = "/tmp/side"
            # --no-deps: keep Kaggle's own torch; only swap the libraries the remote code needs
            sh(f"pip install -q --no-deps --target {side} {OLD_TRANSFORMERS[model]}")
            env["PYTHONPATH"] = side
        t0 = time.time()
        log = Path(f"/tmp/{safe}.log")
        try:
            with log.open("w") as f:
                rc = subprocess.call(
                    ["python", "eval/scorers/reranker.py", "--suite", f"{SUITE}/suite.jsonl",
                     "--model", model, "--out", f"{OUT}/{safe}.json"],
                    env=env, timeout=3 * 3600, stdout=f, stderr=subprocess.STDOUT)
        except subprocess.TimeoutExpired:
            rc = "timeout"
        entry = {"rc": rc, "seconds": round(time.time() - t0)}
        if rc != 0:
            lines = [l for l in log.read_text(errors="replace").splitlines() if "warn" not in l.lower()]
            entry["error_tail"] = lines[-15:]
        info["models"][model] = entry
        (OUT / "run_info.json").write_text(json.dumps(info, indent=1))
    info["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (OUT / "run_info.json").write_text(json.dumps(info, indent=1))
    sh(f"cp {SUITE}/manifest.json {OUT}/suite_manifest.json")


if __name__ == "__main__":
    main()
