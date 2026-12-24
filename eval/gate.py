"""The gate: may this model be released? (brief 6.7)  [P] protected: fixed code, run by CI.

  python eval/gate.py --spec experiments/reranker/x.yaml --work DIR --out runs/x --full DIR/full.json

Compares one trained reranker with the goals Kunal approved (config/goals.yaml). Everything must be
present and pass; a missing piece is a "no". Two results come out:
  decision.json  committed. Public-test numbers in full; for the private test only passed / not
                 passed, plus the average and the lead once a model is promoted (brief 6.7).
  full.json      all private group numbers; goes to the private Hugging Face repo for Kunal.
A practice run is judged by the same rules but can never be promoted.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = "candidate"  # the name the scoring jobs give our model


def _mod(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sc = _mod("reranker_scorer", "eval/scorers/reranker.py")
pp = _mod("reranker_paired", "eval/reranker/paired.py")


def merge_public(parts: list[dict], manifest: dict, model: str) -> dict:
    """Adds up the public-test parts of one model; refuses gaps and repeats."""
    rows = [q for p in parts if p["model"] == model for q in p["per_query"]]
    ids = {(q["set"], q["lang"], q["slice"], q["qid"]) for q in rows}
    s = summarise(rows)
    want = {f"{g['set']}/{g['lang']}/{g['slice']}": g["queries"] for g in manifest["groups"]}
    if len(ids) != len(rows) or s["queries"] != want:
        raise SystemExit(f"public test of {model} is not complete")
    return {"macro": s["ndcg10_macro"], "by_group": s["by_group"]}


def summarise(rows: list[dict]) -> dict:
    return sc.summarise(rows) if rows else {"queries": {}, "ndcg10_macro": None, "by_group": {}}


def decide(goals: dict, spec: dict, model: dict, data: dict, overlap: dict, public: dict, private: dict,
           champion: str | None = None) -> dict:
    """public = {"candidate": .., "rival": ..}; private = merged paired result, ours first."""
    g = goals[spec["area"]]
    lead = lambda a, b: round(a - b, 4)  # noqa: E731
    p_lead = lead(public["candidate"]["macro"], public["rival"]["macro"])
    avg, roman = private["average"], private["groups"][pp.hr.MAIN[3]]
    if private["model_a"] != CANDIDATE or private["model_b"] != g["private"]["rival"] \
            or public["rival"]["model"] != g["public"]["rival"]:
        raise SystemExit("scored against the wrong model")
    checks = {
        "size": 0 < model["params"] <= g["max_params"],
        "no_test_data_in_training": overlap["passed"] is True and overlap["data_sha256"] == data["sha256"]
                                    == model["trained_on_sha256"] and model["trained_offline"] is True,
        "public_test": p_lead >= g["public"]["min_lead"],
        "private_test": avg["diff"] >= g["private"]["min_lead"] and avg["diff_ci95"][0] > 0
                        and roman["diff"] >= g["private"]["romanised_min_lead"],
    }
    good = all(v is True for v in checks.values())
    practice = spec["purpose"] != "train"
    if good and not practice and champion:
        raise SystemExit(f"{champion} is already released and Kunal has not set the rule for replacing it")
    verdict = "practice" if practice else "promoted" if good else "rejected"
    claims = []
    if verdict == "promoted":
        claims.append("best_small")
        if public["candidate"]["macro"] >= g["claims"]["best_any_size"]["also_public_macro_at_least"]:
            claims.append("best_any_size")
    out = {"run": spec["id"], "area": spec["area"], "purpose": spec["purpose"], "verdict": verdict, "checks": checks,
           "claims": claims, "model": {k: model[k] for k in ("base", "params", "sha256")},
           "public": {"candidate": public["candidate"]["macro"], "rival": public["rival"]["macro"], "lead": p_lead,
                      "rival_name": public["rival"]["model"], "questions": public["questions"],
                      "by_group": {k: {"candidate": v, "rival": public["rival"]["by_group"][k]}
                                   for k, v in public["candidate"]["by_group"].items()}}}
    if verdict == "promoted":
        out["private"] = {"candidate": avg["a"], "rival": avg["b"], "lead": avg["diff"], "lead_ci95": avg["diff_ci95"],
                          "rival_name": private["model_b"], "questions": private["questions"]}
    return out


def table(d: dict) -> str:
    say = {True: "passed", False: "not passed"}
    out = [f"# {d['run']}: {d['verdict']}", "",
           "A practice run can never be released. " if d["verdict"] == "practice" else "", "| Check | Result |", "| --- | --- |",
           *[f"| {k.replace('_', ' ')} | {say[v]} |" for k, v in d["checks"].items()], "",
           f"Public test, nDCG@10 (0 to 1, higher is better): **{d['public']['candidate']:.3f}**, against "
           f"{d['public']['rival']:.3f} for `{d['public']['rival_name']}` on the same {d['public']['questions']} questions.", "",
           "| Public group | This model | Rival |", "| --- | --- | --- |",
           *[f"| {k} | {v['candidate']:.3f} | {v['rival']:.3f} |" for k, v in d["public"]["by_group"].items()]]
    if "private" in d:
        p = d["private"]
        out += ["", f"Private test: **{p['candidate']:.3f}** against {p['rival']:.3f} for `{p['rival_name']}` "
                f"(lead {p['lead']:+.3f}, 95% interval {p['lead_ci95'][0]:+.3f} to {p['lead_ci95'][1]:+.3f}, {p['questions']} questions)."]
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    for x in ("--spec", "--work", "--out", "--full"):
        ap.add_argument(x, required=True)
    a = ap.parse_args()
    w, spec = Path(a.work), yaml.safe_load(Path(a.spec).read_text())
    goals = yaml.safe_load((ROOT / "config/goals.yaml").read_text())
    read = lambda f: json.loads((w / f).read_text())  # noqa: E731
    parts = [json.loads(p.read_text()) for p in sorted((w / "public").rglob("*.json"))]
    man = read("suite_manifest.json")
    rival = goals[spec["area"]]["public"]["rival"]
    public = {"candidate": merge_public(parts, man, CANDIDATE), "questions": man["tasks"],
              "rival": {**merge_public(parts, man, rival), "model": rival}}
    private = pp.merge([json.loads(p.read_text()) for p in sorted((w / "private").rglob("*.json"))], pp.hr.expected_counts())
    pp.check(private)
    champion = next((p.parent.name for p in (ROOT / "runs").glob("*/decision.json")
                     if (x := json.loads(p.read_text())).get("verdict") == "promoted" and x["area"] == spec["area"]), None)
    d = decide(goals, spec, read("model.json"), read("data.json"), read("overlap.json"), public, private, champion)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "decision.json").write_text(json.dumps(d, indent=1) + "\n")
    (out / "table.md").write_text(table(d), encoding="utf-8")
    Path(a.full).write_text(json.dumps({**d, "private_full": private}, indent=1) + "\n")
    print(table(d))
    sys.exit(0)


if __name__ == "__main__":
    main()
