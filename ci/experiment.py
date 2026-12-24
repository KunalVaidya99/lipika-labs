"""Is this experiment allowed to run? (brief sections 6.3 and 6.6)  [P] protected: run by CI before anything else.

  python ci/experiment.py experiments/reranker/dry-run-01.yaml      (prints the plan as key=value lines)

Refuses: an experiment that already ran, an unknown base model, too many hours, an area without a
complete discovery card or approved goals, a real training run before Kunal has reviewed the safety
checks (config/goals.yaml: training_unlocked), and training code that could reach test data. The
import list is a second lock: the training kernel also has no internet and holds no test data.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
KEYS = {"id", "area", "purpose", "change", "base", "recipe", "data", "hours", "release_name", "params"}
AREAS = {"reranker"}  # areas this runner can build, score and judge today
MAX_HOURS = {"train": 5.0, "dry-run": 1.0}  # one GitHub job waits at most 6 hours
BASES = {"jhu-clsp/mmBERT-small": "abc32620dd4f6ab06f5fbe905dc25f310618e09f"}  # MIT, day-one checks; pinned
IMPORTS = {"__future__", "argparse", "collections", "dataclasses", "itertools", "json", "math", "numpy", "pathlib",
           "random", "safetensors", "sys", "time", "torch", "transformers", "typing"}
CALLS = {"eval", "exec", "compile", "__import__", "globals", "getattr", "setattr"}
WORDS = re.compile(r"miraclreranking|indicqa|wikirerank|hinglish_(?:hidden|suite)|reranker[-_]hidden|pii[-_]hidden|lipika-labs/|"
                   r"/kaggle/input|\beval/|trust_remote_code|https?:", re.I)


def scan_recipe(code: str) -> list[str]:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"training code does not parse (line {e.lineno})"]
    out = []
    for n in ast.walk(tree):
        names = [a.name for a in n.names] if isinstance(n, ast.Import) else \
            [n.module or "."] if isinstance(n, ast.ImportFrom) else []
        out += [f"training code may not import {m}" for m in names if m.split(".")[0] not in IMPORTS]
        if isinstance(n, ast.Name) and n.id in CALLS:
            out.append(f"training code may not use {n.id}")
        if isinstance(n, ast.Attribute) and (n.attr in ("hub", "system", "popen") or n.attr.startswith("__")
                                             and n.attr not in ("__init__", "__version__")):
            out.append(f"training code may not use .{n.attr}")
    return out + [f"training code mentions {m.group(0)!r}" for m in WORDS.finditer(code)]


def card_problems(card: str) -> list[str]:
    parts = {int(n): body for n, body in re.findall(r"^## (\d)\.[^\n]*\n(.*?)(?=^## |\Z)", card, re.M | re.S)}
    out = [f"discovery card: section {i} is missing or empty" for i in range(1, 8) if len(parts.get(i, "").strip()) < 40]
    links = set(re.findall(r"https?://\S+", card))
    return out + ([] if len(links) >= 3 else ["discovery card: fewer than 3 evidence links"])


def check(spec: dict, stem: str, goals: dict, root: Path = ROOT) -> list[str]:
    if not isinstance(spec, dict) or set(spec) != KEYS:
        return [f"the experiment needs exactly these fields: {', '.join(sorted(KEYS))}"]
    out, area, purpose = [], spec["area"], spec["purpose"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,40}", str(spec["id"])) or spec["id"] != stem:
        out.append("id must match the file name (small letters, digits, dashes)")
    elif (root / "runs" / spec["id"]).exists():
        out.append(f"{spec['id']} has already run; write a new experiment")
    if area not in AREAS:
        return out + [f"the runner cannot build {area!r} yet"]
    if purpose not in MAX_HOURS:
        return out + ["purpose must be train or dry-run"]
    if not (goals.get(area) or {}).get("approved"):
        out.append(f"Kunal has not approved the {area} goals")
    if purpose == "train" and not goals.get("training_unlocked"):
        out.append("real training is locked until Kunal has reviewed the safety checks")
    h = spec["hours"]
    if isinstance(h, bool) or not isinstance(h, (int, float)) or not 0 < h <= MAX_HOURS[purpose]:
        out.append(f"hours must be above 0 and at most {MAX_HOURS[purpose]:g}")
    if spec["base"] not in BASES:
        out.append("unknown base model")
    if not re.fullmatch(r"lipika-[a-z0-9-]{3,50}", str(spec["release_name"])):
        out.append("release_name must look like lipika-something")
    if not isinstance(spec["change"], str) or len(spec["change"]) < 20:
        out.append("say in 'change' what this run changes and why")
    if not isinstance(spec["params"], dict) or not all(
            re.fullmatch(r"[a-z_]{1,30}", str(k)) and isinstance(v, (int, float)) for k, v in spec["params"].items()):
        out.append("params must be plain numbers")
    if spec["recipe"] != f"train/recipes/{area}.py" or not (root / spec["recipe"]).is_file():
        out.append(f"recipe must be train/recipes/{area}.py")
    else:
        out += scan_recipe((root / spec["recipe"]).read_text(encoding="utf-8"))
    if not re.fullmatch(r"data/recipes/[a-z0-9_-]+\.yaml", str(spec["data"])) or not (root / spec["data"]).is_file():
        out.append("data must be a file in data/recipes/")
    card = root / f"discovery/{area}.md"
    return out + (card_problems(card.read_text(encoding="utf-8")) if card.is_file() else ["no discovery card"])


def main() -> None:
    path = Path(sys.argv[1])
    if not re.fullmatch(r"experiments/[a-z]+/[a-z0-9-]+\.yaml", sys.argv[1]) or not (ROOT / path).is_file():
        sys.exit("REFUSED: not an experiment file")
    spec = yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))
    problems = check(spec, path.stem, yaml.safe_load((ROOT / "config/goals.yaml").read_text()))
    if problems:
        sys.exit("\n".join(f"REFUSED: {p}" for p in problems))
    for k in ("id", "area", "purpose", "base", "data", "hours", "release_name"):
        print(f"{k}={spec[k]}")
    print(f"revision={BASES[spec['base']]}")


if __name__ == "__main__":
    main()
