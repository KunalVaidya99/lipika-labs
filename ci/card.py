"""Model card writer and claim checker (brief 6.8).  [P] protected: fixed code, run by CI.

  python ci/card.py build --run runs/x --spec S --notes state/card_notes/x.md --out README.md
  python ci/card.py check --run runs/x --spec S --notes ... --card README.md

Every number comes from the run's own files. The check writes the card again from those files and
refuses any difference, so a changed number cannot pass. The one part the agent writes, the notes, may hold only numbers
that appear in the results, and no claim (config/claims.yaml) without its proof.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
LANG = {"hi": "Hindi", "bn": "Bengali", "te": "Telugu"}


class Refused(Exception):
    pass


def proofs(d: dict) -> set[str]:
    return {k for k, v in d["checks"].items() if v is True} | set(d["claims"])


def results(d: dict) -> str:
    p = d["public"]
    out = ["nDCG@10: how near the top the right passages are, from 0 to 1; higher is better.", "",
           "| Test | This model | Compared with |", "| --- | --- | --- |",
           f"| Public, average of {len(p['by_group'])} groups ({p['questions']} questions) | {p['candidate']:.3f} | "
           f"{p['rival']:.3f} (`{p['rival_name']}`) |"]
    if q := d.get("private"):
        out.append(f"| Private, average of 4 groups ({q['questions']} questions) | {q['candidate']:.3f} | "
                   f"{q['rival']:.3f} (`{q['rival_name']}`) |")
        out += ["", f"Lead on the private test: {q['lead']:+.3f} (95% interval {q['lead_ci95'][0]:+.3f} to {q['lead_ci95'][1]:+.3f}), "
                "both models on the same questions."]
    if "best_small" in d["claims"]:
        out += ["", "On our tests this was the best search reranker of at most 150 million parameters when it was released"
                + (", and level with or ahead of larger open models on the public test." if "best_any_size" in d["claims"] else ".")]
    out += ["", "| Public group | This model | " + f"`{p['rival_name']}` |", "| --- | --- | --- |"]
    return "\n".join(out + [f"| {k} | {v['candidate']:.3f} | {v['rival']:.3f} |" for k, v in p["by_group"].items()])


def overlap_text(o: dict, data: dict) -> str:
    if not o["passed"]:
        return "This check did not pass."
    r = data["removed_by_cleaning"]
    return (f"While building the data, {r['matched']} rows that matched a test were removed. A separate check of the final "
            f"{o['rows']} rows then found {o['matched']} matches. It looks for the same question, a nearly identical question, a "
            "question with the same meaning (by an embedding model) and passages that answer a test question. Tests covered: "
            + ", ".join(f"{k} ({v})" for k, v in o["tests"].items()) + ".")


def notes_problems(notes: str, d: dict, claims: list[dict]) -> list[str]:
    known: set[str] = set()

    def walk(x):
        if isinstance(x, dict):
            [walk(v) for v in x.values()]
        elif isinstance(x, list):
            [walk(v) for v in x]
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            known.update({f"{abs(x):.2f}", f"{abs(x):.3f}", f"{abs(x):.4f}"} if isinstance(x, float) else {str(x), f"{x:,}"})
    walk(d)
    out = [f"number {n} is not in the results" for n in re.findall(r"\d+(?:[.,]\d+)*", notes) if n not in known]
    have = proofs(d)
    for c in claims:
        m = re.search(c["words"], notes, re.I)
        if m and c["proof"] not in have:
            out.append(f"claim {m.group(0)!r} has no proof")
    return out + (["notes may not hold links or HTML"] if re.search(r"https?:|<\w|\]\(", notes) else [])


def build(d: dict, spec: dict, data: dict, overlap: dict, notes: str, root: Path = ROOT) -> str:
    bad = notes_problems(notes, d, yaml.safe_load((root / "config/claims.yaml").read_text()))
    if bad:
        raise Refused("; ".join(bad))
    if spec["id"] != d["run"] or overlap["data_sha256"] != data["sha256"]:
        raise Refused("these files belong to different runs")
    langs = [x for x in LANG if data["rows_by_language"].get(x)]
    fill = {
        "name": spec["release_name"] if d["verdict"] == "promoted" else "practice-release",
        "status": "" if d["verdict"] == "promoted" else
                  "**Practice run of the release tools. This is not a usable model and it will not be published.**",
        "languages": ", ".join(langs), "covered": ", ".join(LANG[x] for x in langs), "base": d["model"]["base"],
        "results": results(d), "overlap": overlap_text(overlap, data), "run": d["run"], "sha256": d["model"]["sha256"],
        "sources": "\n".join(f"- [{s['repo']}]({s['link']}), {s['licence']}: {s['what']}." for s in data["sources"].values()),
        "rows": str(data["rows"]), "ai_rows": str(data["written_by_ai"]), "notes": notes.strip() or "None.",
    }
    text = (root / "templates/model_card.md").read_text(encoding="utf-8")
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m.group(1)], text)
    return re.sub(r"\n{3,}", "\n\n", text)


def check(card: str, *files) -> None:
    want = build(*files)
    if card != want:
        a, b = card.split("\n"), want.split("\n")
        n = next((i for i, (x, y) in enumerate(zip(a, b), 1) if x != y), min(len(a), len(b)) + 1)
        raise Refused(f"the card differs from the results at line {n}")


def load(run: Path, spec: Path, notes: Path) -> tuple:
    r = lambda f: json.loads((run / f).read_text())  # noqa: E731
    return (r("decision.json"), yaml.safe_load(spec.read_text(encoding="utf-8")), r("data.json"), r("overlap.json"),
            notes.read_text(encoding="utf-8") if notes.is_file() else "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "check"])
    for x in ("--run", "--spec", "--notes"):
        ap.add_argument(x, type=Path, required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--card", type=Path)
    a = ap.parse_args()
    files = load(a.run, a.spec, a.notes)
    try:
        if a.cmd == "build":
            a.out.write_text(build(*files), encoding="utf-8")
        else:
            check(a.card.read_text(encoding="utf-8"), *files)
    except Refused as e:
        sys.exit(f"CARD CHECK: {e}")
    print(f"card {a.cmd}: ok")


if __name__ == "__main__":
    main()
