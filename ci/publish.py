"""Publisher (brief 6.9).  [P] protected: fixed code, run by CI. It can only create PRIVATE repos.

  python ci/publish.py --run runs/x --spec S --notes N --model DIR --card README.md      (needs HF_TOKEN)

Uploads a promoted model, or a practice run to the fixed name `practice-release`. Before anything is
sent: the card is checked against the results, the weights must be the ones that were scored, and
the target must be private. Making a model public is Kunal's step and is not built here.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import card  # noqa: E402
import model_check  # noqa: E402

ORG = "lipika-labs"
SHIP = ("config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json")


class Refused(Exception):
    pass


def target(decision: dict, spec: dict, goals: dict) -> str:
    if goals["publishing"]["public"] is not False:
        raise Refused("public release is not built; this publisher only makes private repos")
    if decision["verdict"] == "promoted" and all(v is True for v in decision["checks"].values()):
        return f"{ORG}/{spec['release_name']}"
    if decision["verdict"] == "practice":
        return f"{ORG}/practice-release"
    raise Refused(f"the gate said {decision['verdict']}")


def publish(api, repo: str, model: Path, card_text: str, sha: str, max_params: int) -> list[str]:
    if model_check.check(model, max_params)["sha256"] != sha:
        raise Refused("these are not the weights that were scored")
    api.create_repo(repo, repo_type="model", private=True, exist_ok=True)
    if api.repo_info(repo, repo_type="model").private is not True:
        raise Refused(f"{repo} is not private; nothing was uploaded")
    with tempfile.TemporaryDirectory() as tmp:
        for f in SHIP:
            if (model / f).exists():
                shutil.copy(model / f, tmp)
        (Path(tmp) / "README.md").write_text(card_text, encoding="utf-8")
        want = sorted(p.name for p in Path(tmp).iterdir())
        api.upload_folder(repo_id=repo, repo_type="model", folder_path=tmp, commit_message="Lipika Labs release (private)",
                          delete_patterns="*")
    there = sorted(set(api.list_repo_files(repo, repo_type="model")) - {".gitattributes"})
    if there != want:
        raise Refused(f"upload is not complete: {there}")
    if api.repo_info(repo, repo_type="model").private is not True:
        raise Refused(f"{repo} is not private any more")
    return there


def main() -> None:
    ap = argparse.ArgumentParser()
    for x in ("--run", "--spec", "--notes", "--model", "--card"):
        ap.add_argument(x, type=Path, required=True)
    a = ap.parse_args()
    goals = yaml.safe_load((card.ROOT / "config/goals.yaml").read_text())
    files = card.load(a.run, a.spec, a.notes)
    text = a.card.read_text(encoding="utf-8")
    try:
        card.check(text, *files)
        repo = target(files[0], files[1], goals)
        from huggingface_hub import HfApi
        done = publish(HfApi(token=os.environ["HF_TOKEN"]), repo, a.model, text, files[0]["model"]["sha256"],
                       goals[files[0]["area"]]["max_params"])
    except (Refused, card.Refused, model_check.Refused) as e:
        sys.exit(f"PUBLISHER: {e}")
    print(f"private repo {repo}: {len(done)} files, still private")


if __name__ == "__main__":
    main()
