"""PII scorer (brief 6.7, discovery/pii.md section 3).  [P] protected: fixed code, run by CI.

Scores one model on a suite file from eval/pii/suite.py and writes metrics JSON with a summary and
the per-document predictions (so eval/pii/report.py can merge shards). Never loads Lipika code.
Adapters and label maps come from eval/pii/labels.yaml (models section):
  pipeline  transformers token-classification pipeline (character offsets; aggregation and
            threshold from the model card; 512-token windows, stride 64)
  repo      the model card's own loader class from the model repo (public code, pinned revision)
  gliner    `gliner` package with the v1 label prompts
  gliner2   `gliner2` package with the v1 label prompts
  presidio  Presidio 2.2.366, default recognizers + the six India recognizers, language "en"
Device: cuda > mps > cpu. A model that produces NaN is an error (some CPU torch builds do).

Predictions are trimmed of edge whitespace, adjacent spans with the same v1 label are joined, and
overlapping mapped spans keep the higher score. Predicted labels with no v1 equivalent are IGNORED:
they are not false positives; they count only in the two type-blind numbers (char_redaction_recall,
false_alarm_rate_any_label). A mapped prediction that overlaps an `ignore` region (gold of a type
outside v1) and no gold span of its own label is also ignored.

Metrics (micro over spans; one-to-one matching, largest overlap first):
  exact    typed, same start and end            (primary: f1_exact)
  overlap  typed, any overlap
  per label, per set, per script slice; high-risk recall (exact and overlap);
  char_redaction_recall: share of gold non-space characters covered by any prediction, any label;
  false_alarm_rate: share of docs with no PII (no gold, no ignore) that get a counted prediction;
  hard_negative_flag_rate: share of labelled hard negatives hit by a counted prediction;
  95% bootstrap intervals (seeded) for the headline numbers. Documents are resampled, except in
  the hidden suite: its documents are 60 messages filled 6 times each, so whole messages are
  resampled (treating the 6 copies as independent would make the intervals too narrow).

Usage: python eval/scorers/pii.py --suite data/eval/pii_dev/suite.jsonl --model MODEL --out results.json
           [--sets indicpiidetx,ylemis] [--limit N] [--bootstrap 1000]
       python eval/scorers/pii.py --print-pip MODEL     (extra pip packages for that model)
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import platform
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

LABELS_YAML = Path(__file__).resolve().parents[1] / "pii" / "labels.yaml"
NOTE_UNMAPPED = ("Predicted labels with no v1 equivalent are ignored (not counted as false positives); "
                 "they count only in char_redaction_recall and false_alarm_rate_any_label.")
WINDOW_WORDS, WINDOW_OVERLAP = 200, 50
_JOIN_GAP = re.compile(r"\s*")
_JOIN_GAP_ADDRESS = re.compile(r"[\s,\-/]*")


def load_config(path: Path = LABELS_YAML) -> dict:
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- span post-processing

def trim(text: str, s: int, e: int) -> tuple[int, int] | None:
    while s < e and text[s].isspace():
        s += 1
    while e > s and text[e - 1].isspace():
        e -= 1
    return (s, e) if e > s else None


def word_windows(text: str, size: int = WINDOW_WORDS, overlap: int = WINDOW_OVERLAP) -> list[tuple[int, int]]:
    """Character windows of at most `size` whitespace words, `overlap` words shared."""
    toks = [m.span() for m in re.finditer(r"\S+", text)]
    if len(toks) <= size:
        return [(0, len(text))]
    out, i = [], 0
    while True:
        j = min(i + size, len(toks))
        out.append((toks[i][0], toks[j - 1][1]))
        if j == len(toks):
            return out
        i = j - overlap


def shift(preds: list[tuple], offset: int) -> list[tuple]:
    """Window-relative (start, end, label, score) -> document offsets."""
    return [(s + offset, e + offset, lab, sc) for s, e, lab, sc in preds]


def map_predictions(text: str, raw: list[tuple], mcfg: dict, prompt_map: dict | None = None) -> list[list]:
    """raw: [(start, end, model_label, score)] -> [[start, end, v1_label_or_None, model_label, score]].
    Trim, map, join adjacent same-label pieces, drop lone address parts, resolve overlaps."""
    lmap = prompt_map if prompt_map is not None else mcfg.get("map", {})
    parts = set(mcfg.get("address_parts", []))
    spans, seen = [], set()
    for s, e, lab, sc in raw:
        t = trim(text, int(s), int(e))
        if t is None:
            continue
        key = (t[0], t[1], lab)
        if key in seen:  # duplicate from overlapping windows
            continue
        seen.add(key)
        spans.append({"s": t[0], "e": t[1], "label": lmap.get(lab), "raw": lab,
                      "score": float(sc) if sc is not None else 1.0, "weak": lab in parts})
    spans.sort(key=lambda x: (x["s"], x["e"]))
    joined: list[dict] = []
    for sp in spans:
        prev = next((p for p in reversed(joined) if p["label"] is not None), None) if sp["label"] else None
        if prev and prev["label"] == sp["label"] and prev["e"] <= sp["s"]:
            rx = _JOIN_GAP_ADDRESS if sp["label"] == "ADDRESS" else _JOIN_GAP
            if rx.fullmatch(text[prev["e"]:sp["s"]]):
                prev["e"] = sp["e"]
                prev["score"] = min(prev["score"], sp["score"])
                prev["weak"] = prev["weak"] and sp["weak"]
                if sp["raw"] not in prev["raw"].split("+"):
                    prev["raw"] += "+" + sp["raw"]
                continue
        joined.append(dict(sp))
    for sp in joined:
        if sp["label"] == "ADDRESS" and sp["weak"]:
            sp["label"] = None  # a city or state alone is not an address
    mapped = sorted((x for x in joined if x["label"]), key=lambda x: (-x["score"], -(x["e"] - x["s"]), x["s"]))
    keep: list[dict] = []
    for x in mapped:
        if all(x["e"] <= k["s"] or k["e"] <= x["s"] for k in keep):
            keep.append(x)
    out = keep + [x for x in joined if not x["label"]]
    return [[x["s"], x["e"], x["label"], x["raw"], round(x["score"], 4)]
            for x in sorted(out, key=lambda x: (x["s"], x["e"]))]


# ---------------------------------------------------------------- metrics

def match(gold: list, pred: list, exact: bool) -> list[tuple[int, int]]:
    """Typed one-to-one matching, largest overlap first. gold/pred: [(start, end, label), ...]."""
    pairs = []
    for gi, (gs, ge, gl) in enumerate(gold):
        for pi, (ps, pe, pl) in enumerate(pred):
            if gl != pl:
                continue
            if exact:
                if gs == ps and ge == pe:
                    pairs.append((ge - gs, 0, gi, pi))
            else:
                ov = min(ge, pe) - max(gs, ps)
                if ov > 0:
                    pairs.append((ov, -abs(gs - ps) - abs(ge - pe), gi, pi))
    pairs.sort(key=lambda x: (-x[0], -x[1], x[2], x[3]))
    ug, up, out = set(), set(), []
    for _, _, gi, pi in pairs:
        if gi not in ug and pi not in up:
            ug.add(gi)
            up.add(pi)
            out.append((gi, pi))
    return out


def _overlaps(a, b) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def doc_stats(row: dict, high_risk: set) -> dict:
    gold = [tuple(g[:3]) for g in row["gold"]]
    ignore = [tuple(g[:2]) for g in row.get("ignore", [])]
    counted, unmapped, on_ignore = [], Counter(), 0
    for p in row["pred"]:
        s, e, lab = p[0], p[1], p[2]
        if lab is None:
            unmapped[p[3]] += 1
            continue
        if any(_overlaps((s, e), ig) for ig in ignore) and not any(
                g[2] == lab and _overlaps((s, e), g) for g in gold):
            on_ignore += 1
            continue
        counted.append((s, e, lab))
    mx, mo = match(gold, counted, True), match(gold, counted, False)
    lab = defaultdict(lambda: [0, 0, 0, 0])  # tp_exact, tp_overlap, n_pred, n_gold
    for gi, _ in mx:
        lab[gold[gi][2]][0] += 1
    for gi, _ in mo:
        lab[gold[gi][2]][1] += 1
    for _, _, lb in counted:
        lab[lb][2] += 1
    for _, _, lb in gold:
        lab[lb][3] += 1
    hr_gold = sum(1 for g in gold if g[2] in high_risk)
    gold_chars = {i for s, e, _ in gold for i in range(s, e)} - set(row.get("space_chars", []))
    pred_chars = {i for p in row["pred"] for i in range(p[0], p[1])}
    nopii = not gold and not ignore
    hard = row.get("hard_negatives", [])
    return {
        "tp_x": len(mx), "tp_o": len(mo), "np": len(counted), "ng": len(gold),
        "hr_x": sum(1 for gi, _ in mx if gold[gi][2] in high_risk),
        "hr_o": sum(1 for gi, _ in mo if gold[gi][2] in high_risk), "hr_ng": hr_gold,
        "ch_cov": len(gold_chars & pred_chars), "ch_tot": len(gold_chars),
        "nopii": nopii, "flag": nopii and bool(counted), "flag_any": nopii and bool(row["pred"]),
        "hn": len(hard), "hn_hit": sum(1 for h in hard if any(_overlaps(h, c) for c in counted)),
        "labels": {k: v for k, v in lab.items()}, "unmapped": unmapped, "on_ignore": on_ignore,
    }


def prf(tp: int, n_pred: int, n_gold: int) -> dict:
    return {"p": round(tp / n_pred, 4) if n_pred else 0.0, "r": round(tp / n_gold, 4) if n_gold else 0.0,
            "f1": round(2 * tp / (n_pred + n_gold), 4) if n_pred + n_gold else 0.0}


def _ratio(a, b):
    return round(a / b, 4) if b else None


def _headline(stats: list[dict]) -> dict:
    t = Counter()
    for s in stats:
        for k in ("tp_x", "tp_o", "np", "ng", "hr_x", "hr_o", "hr_ng", "ch_cov", "ch_tot", "nopii", "flag",
                  "flag_any", "hn", "hn_hit", "on_ignore"):
            t[k] += int(s[k])
    x, o = prf(t["tp_x"], t["np"], t["ng"]), prf(t["tp_o"], t["np"], t["ng"])
    return {"f1_exact": x["f1"], "p_exact": x["p"], "r_exact": x["r"],
            "f1_overlap": o["f1"], "p_overlap": o["p"], "r_overlap": o["r"],
            "high_risk_recall_exact": _ratio(t["hr_x"], t["hr_ng"]),
            "high_risk_recall_overlap": _ratio(t["hr_o"], t["hr_ng"]),
            "char_redaction_recall": _ratio(t["ch_cov"], t["ch_tot"]),
            "false_alarm_rate": _ratio(t["flag"], t["nopii"]),
            "false_alarm_rate_any_label": _ratio(t["flag_any"], t["nopii"]),
            "hard_negative_flag_rate": _ratio(t["hn_hit"], t["hn"]),
            "docs": len(stats), "gold_spans": t["ng"], "pred_spans_counted": t["np"],
            "no_pii_docs": t["nopii"], "hard_negatives": t["hn"],
            "pred_ignored_on_out_of_scope_gold": t["on_ignore"]}


CI_KEYS = ("f1_exact", "f1_overlap", "high_risk_recall_exact", "char_redaction_recall", "false_alarm_rate")


FILLED_SETS = {"pii_hidden_a"}  # doc_id "a012-3" = message a012, fill 3


def message_id(row: dict) -> tuple:
    """What counts as one independent example: the message in filled suites, else the document."""
    d = row["doc_id"]
    return (row["set"], d.rsplit("-", 1)[0] if row["set"] in FILLED_SETS else d)


CI_COLS = ("tp_x", "tp_o", "np", "ng", "hr_x", "hr_ng", "ch_cov", "ch_tot", "nopii", "flag")


def ci_counts(stats: list[dict], clusters: list | None = None):
    """Count matrix for resampling: one row per cluster (default: per document), columns CI_COLS."""
    import numpy as np
    a = np.array([[int(s[c]) for c in CI_COLS] for s in stats], dtype=np.int64)
    if clusters is not None and len(set(clusters)) < len(stats):
        order = {c: i for i, c in enumerate(dict.fromkeys(clusters))}
        summed = np.zeros((len(order), len(CI_COLS)), dtype=np.int64)
        np.add.at(summed, [order[c] for c in clusters], a)
        a = summed
    return a


def ci_values(a, idx) -> dict:
    """Headline metrics of each resample. idx: (n resamples, rows drawn) row indices into `a`."""
    import numpy as np
    t = {c: a[:, i][idx].sum(axis=1).astype(float) for i, c in enumerate(CI_COLS)}
    with np.errstate(divide="ignore", invalid="ignore"):
        return {"f1_exact": 2 * t["tp_x"] / (t["np"] + t["ng"]),
                "f1_overlap": 2 * t["tp_o"] / (t["np"] + t["ng"]),
                "high_risk_recall_exact": t["hr_x"] / t["hr_ng"],
                "char_redaction_recall": t["ch_cov"] / t["ch_tot"],
                "false_alarm_rate": t["flag"] / t["nopii"]}


def bootstrap(stats: list[dict], n: int, seed: int = 0, clusters: list | None = None) -> dict:
    """95% percentile intervals of the headline numbers. Clusters (default: each document is its
    own) are resampled whole, with replacement."""
    if not n or not stats:
        return {}
    import numpy as np
    a = ci_counts(stats, clusters)
    vals = ci_values(a, np.random.default_rng(seed).integers(0, len(a), size=(n, len(a))))
    out = {}
    for k in CI_KEYS:
        v = vals[k][np.isfinite(vals[k])]
        if v.size:
            out[k] = [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
    return {"n": n, "seed": seed, **out}


def summarise(rows: list[dict], high_risk, labels, n_boot: int = 1000) -> dict:
    """rows: per-doc dicts {set, doc_id, script, gold, ignore, hard_negatives, pred}."""
    hr = set(high_risk)
    stats = [doc_stats(r, hr) for r in rows]
    out = _headline(stats)
    clusters = [message_id(r) for r in rows]
    out["distinct_messages"] = len(set(clusters))
    out["distinct_no_pii_messages"] = len({c for c, s in zip(clusters, stats) if s["nopii"]})
    out["ci95"] = bootstrap(stats, n_boot, clusters=clusters)
    for key in ("set", "script"):
        groups = defaultdict(list)
        for r, s in zip(rows, stats):
            groups[r[key]].append(s)
        out[f"by_{key}"] = {g: {k: v for k, v in _headline(ss).items()
                                if k in ("f1_exact", "f1_overlap", "high_risk_recall_exact",
                                         "char_redaction_recall", "false_alarm_rate", "docs", "gold_spans")}
                            for g, ss in sorted(groups.items())}
    lab = defaultdict(lambda: [0, 0, 0, 0])
    unmapped = Counter()
    for s in stats:
        for k, v in s["labels"].items():
            for i in range(4):
                lab[k][i] += v[i]
        unmapped.update(s["unmapped"])
    out["per_label"] = {}
    for k in labels:
        tx, to, npred, ng = lab.get(k, [0, 0, 0, 0])
        x, o = prf(tx, npred, ng), prf(to, npred, ng)
        out["per_label"][k] = {"f1_exact": x["f1"], "p_exact": x["p"], "r_exact": x["r"],
                               "f1_overlap": o["f1"], "r_overlap": o["r"], "n_gold": ng, "n_pred": npred}
    out["high_risk_recall_by_label"] = {k: out["per_label"][k]["r_exact"] for k in high_risk
                                        if out["per_label"][k]["n_gold"]}
    out["unmapped_pred_labels"] = dict(unmapped.most_common())
    out["note"] = NOTE_UNMAPPED
    return out


# ---------------------------------------------------------------- adapters

def pick_device() -> str:
    import torch
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def guard_nan(obj, name: str, device: str) -> list:
    """Forward hooks that raise if a model output holds NaN (some CPU torch builds yield NaN)."""
    import torch

    def has_nan(x) -> bool:
        if torch.is_tensor(x):
            return x.is_floating_point() and bool(torch.isnan(x).any())
        if hasattr(x, "logits") and x.logits is not None:
            return has_nan(x.logits)
        if isinstance(x, (list, tuple)):
            return any(has_nan(y) for y in x)
        if isinstance(x, dict):
            return any(has_nan(y) for y in x.values())
        return False

    def hook(_m, _i, out):
        if has_nan(out):
            raise RuntimeError(f"{name} produced NaN on {device}: refusing to score")

    mods, seen = [], set()
    for cand in (obj, getattr(obj, "model", None), getattr(getattr(obj, "model", None), "model", None)):
        if isinstance(cand, torch.nn.Module) and id(cand) not in seen:
            seen.add(id(cand))
            mods.append(cand)
    for m in mods:
        m.register_forward_hook(hook)
    return mods


def _check_score(name: str, score) -> float:
    s = float(score)
    if math.isnan(s):
        raise RuntimeError(f"{name} returned a NaN score: refusing to score")
    return s


def _params(mods) -> int | None:
    """Parameters of the outermost module (inner ones are part of it)."""
    return sum(p.numel() for p in mods[0].parameters()) if mods else None


def _revision(name: str, rev: str | None) -> str | None:
    try:
        from huggingface_hub import HfApi
        return HfApi().model_info(name, revision=rev).sha
    except Exception:  # noqa: BLE001  (offline: record nothing rather than fail the run)
        return rev


def load_pipeline(name: str, mcfg: dict, device: str):
    from transformers import AutoConfig, AutoTokenizer, pipeline
    tok = AutoTokenizer.from_pretrained(name)
    cfg = AutoConfig.from_pretrained(name)
    maxpos = getattr(cfg, "max_position_embeddings", 512) or 512
    tml = tok.model_max_length if tok.model_max_length and tok.model_max_length < 100_000 else 512
    tok.model_max_length = min(tml, maxpos, 512)
    agg = mcfg.get("aggregation", "simple")
    kw = {"stride": 64} if tok.is_fast else {}
    pipe = pipeline("token-classification", model=name, tokenizer=tok, aggregation_strategy=agg,
                    device=device, **kw)
    mods = guard_nan(pipe.model, name, device)
    thr = float(mcfg.get("threshold", 0.0))

    def run(texts: list[str]) -> list[list[tuple]]:
        outs = pipe(texts, batch_size=8)
        res = []
        for ents in outs:
            keep = []
            for e in ents:
                sc = _check_score(name, e["score"])  # raises on NaN
                if e.get("start") is not None and sc >= thr:
                    keep.append((e["start"], e["end"], e["entity_group"], sc))
            res.append(keep)
        return res
    info = {"aggregation": agg, "threshold": thr, "max_length": tok.model_max_length, "stride": kw.get("stride")}
    return run, mods, info, None


def load_repo(name: str, mcfg: dict, device: str):
    from huggingface_hub import snapshot_download
    path = snapshot_download(name, revision=mcfg["revision"])
    sys.path.insert(0, path)
    spec = importlib.util.spec_from_file_location(f"_repo_{mcfg['module']}", Path(path) / f"{mcfg['module']}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    obj = getattr(mod, mcfg["class"])(path, device=device)
    mods = guard_nan(obj, name, device)

    def norm(spans):
        return [(d["start"], d["end"], d["label"], _check_score(name, d.get("score", 1.0))) for d in spans]

    def run(texts):
        if mcfg.get("batch_call"):
            return [norm(x) for x in getattr(obj, mcfg["batch_call"])(texts)]
        return [norm(getattr(obj, mcfg["call"])(t)) for t in texts]
    return run, mods, {"revision_pinned": mcfg["revision"], "loader": f"{mcfg['module']}.{mcfg['class']}"}, None


def prompt_table(cfg: dict, mcfg: dict) -> dict:
    """v1 label -> prompt (with per-model overrides)."""
    return {lab: (mcfg.get("prompts") or {}).get(lab, cfg["prompts"][lab]) for lab in cfg["labels"]}


def load_gliner(name: str, mcfg: dict, device: str, cfg: dict):
    from gliner import GLiNER
    m = GLiNER.from_pretrained(name)
    m = m.to(device) if hasattr(m, "to") else m
    mods = guard_nan(m, name, device)
    prompts = prompt_table(cfg, mcfg)
    labels = list(prompts.values())
    thr = float(mcfg.get("threshold", 0.5))

    def run(texts):
        res = []
        for t in texts:
            preds = []
            for a, b in word_windows(t):
                ents = m.predict_entities(t[a:b], labels, threshold=thr)
                preds += shift([(e["start"], e["end"], e["label"], _check_score(name, e["score"])) for e in ents], a)
            res.append(preds)
        return res
    return run, mods, {"threshold": thr, "prompts": prompts}, {v: k for k, v in prompts.items()}


def load_gliner2(name: str, mcfg: dict, device: str, cfg: dict):
    from gliner2 import GLiNER2
    m = GLiNER2.from_pretrained(name)
    m = m.to(device) if hasattr(m, "to") else m
    mods = guard_nan(m, name, device)
    prompts = prompt_table(cfg, mcfg)
    labels = list(prompts.values())
    thr = float(mcfg.get("threshold", 0.5))

    def parse(chunk: str, result) -> list[tuple]:
        ents = result.get("entities", result) if isinstance(result, dict) else {}
        out = []
        for lab, vals in ents.items():
            for v in vals if isinstance(vals, list) else [vals]:
                if isinstance(v, dict) and v.get("start") is not None:
                    out.append((v["start"], v["end"], lab, _check_score(name, v.get("confidence", 1.0))))
                elif isinstance(v, str) and v and chunk.find(v) >= 0:  # no offsets: first occurrence
                    i = chunk.find(v)
                    out.append((i, i + len(v), lab, 1.0))
        return out

    def run(texts):
        res = []
        for t in texts:
            preds = []
            for a, b in word_windows(t):
                r = m.extract_entities(t[a:b], labels, threshold=thr, include_confidence=True, include_spans=True)
                preds += shift(parse(t[a:b], r), a)
            res.append(preds)
        return res
    return run, mods, {"threshold": thr, "prompts": prompts}, {v: k for k, v in prompts.items()}


INDIA_RECOGNIZERS = ("InAadhaarRecognizer", "InPanRecognizer", "InGstinRecognizer",
                     "InVehicleRegistrationRecognizer", "InVoterRecognizer", "InPassportRecognizer")


def load_presidio(name: str, mcfg: dict):
    from importlib.metadata import version

    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer import predefined_recognizers as pr
    engine = AnalyzerEngine()  # default registry and spaCy en_core_web_lg
    have = {type(r).__name__ for r in engine.registry.recognizers}
    for cls in INDIA_RECOGNIZERS:
        if cls not in have:
            engine.registry.add_recognizer(getattr(pr, cls)())
    enabled = sorted({type(r).__name__ for r in engine.registry.recognizers})

    def run(texts):
        return [[(r.start, r.end, r.entity_type, r.score) for r in engine.analyze(text=t, language="en")]
                for t in texts]
    return run, [], {"presidio_version": version("presidio-analyzer"),
                     "recognizers": enabled, "language": "en"}, None


def load_model(name: str, cfg: dict):
    mcfg = cfg["models"].get(name)
    if mcfg is None:
        raise SystemExit(f"{name} is not in eval/pii/labels.yaml models")
    ad = mcfg["adapter"]
    if ad == "presidio":
        run, mods, info, pmap = load_presidio(name, mcfg)
        device = "cpu"
    else:
        device = pick_device()
        if ad == "pipeline":
            run, mods, info, pmap = load_pipeline(name, mcfg, device)
        elif ad == "repo":
            run, mods, info, pmap = load_repo(name, mcfg, device)
        elif ad == "gliner":
            run, mods, info, pmap = load_gliner(name, mcfg, device, cfg)
        elif ad == "gliner2":
            run, mods, info, pmap = load_gliner2(name, mcfg, device, cfg)
        else:
            raise SystemExit(f"unknown adapter {ad!r}")
        info["revision"] = mcfg.get("revision") or _revision(name, None)  # pinned, else main's sha now
    info.update({"adapter": ad, "device": device, "params": _params(mods)})
    if mcfg.get("note"):
        info["model_note"] = mcfg["note"]
    return run, mcfg, info, pmap


def score_docs(docs: list[dict], run, mcfg: dict, pmap=None, batch: int = 16) -> list[dict]:
    rows = []
    for i in range(0, len(docs), batch):
        chunk = docs[i:i + batch]
        for d, raw in zip(chunk, run([d["text"] for d in chunk])):
            rows.append({"set": d["set"], "doc_id": d["doc_id"], "script": d["script"],
                         "gold": d["spans"], "ignore": d.get("ignore", []),
                         "hard_negatives": d.get("hard_negatives", []),
                         "space_chars": [j for s, e, _ in d["spans"] for j in range(s, e) if d["text"][j].isspace()],
                         "pred": map_predictions(d["text"], raw, mcfg, pmap)})
    return rows


def aggregate_only(result: dict) -> dict:
    """Hidden tests: keep only numbers. Per-document rows (offsets, predictions) and the suite's
    local path are dropped, so the file can leave the runner as a CI artifact."""
    out = {k: v for k, v in result.items() if k not in ("per_doc", "suite")}
    out["aggregate_only"] = True
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite")
    ap.add_argument("--model")
    ap.add_argument("--out")
    ap.add_argument("--limit", type=int, default=0, help="first N documents only (smoke tests)")
    ap.add_argument("--sets", default="", help="comma-separated set names (shards); default all")
    ap.add_argument("--bootstrap", type=int, default=1000)
    ap.add_argument("--print-pip", metavar="MODEL", help="print extra pip packages for MODEL and exit")
    ap.add_argument("--aggregate-only", action="store_true",
                    help="hidden tests: write the summary only (no per-document rows, no suite path)")
    a = ap.parse_args()
    cfg = load_config()
    if a.print_pip:
        print(" ".join(cfg["models"][a.print_pip].get("pip", [])))
        return
    if not (a.suite and a.model and a.out):
        ap.error("--suite, --model and --out are required")
    suite_bytes = Path(a.suite).read_bytes()
    docs = [json.loads(line) for line in suite_bytes.decode("utf-8").splitlines() if line.strip()]
    if a.sets:
        keep = set(a.sets.split(","))
        docs = [d for d in docs if d["set"] in keep]
    if a.limit:
        docs = docs[: a.limit]
    run, mcfg, info, pmap = load_model(a.model, cfg)
    t0 = time.time()
    rows = score_docs(docs, run, mcfg, pmap)
    secs = time.time() - t0
    result = {"model": a.model, **info, "suite": a.suite,
              "suite_sha256": hashlib.sha256(suite_bytes).hexdigest(),
              "docs_scored": len(rows), "seconds": round(secs, 1),
              "docs_per_second": round(len(rows) / secs, 2) if secs else None,
              "sets": a.sets or "all", "limit": a.limit, "machine": platform.platform(),
              **summarise(rows, cfg["high_risk"], cfg["labels"], a.bootstrap), "per_doc": rows}
    if a.aggregate_only:
        result = aggregate_only(result)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1, ensure_ascii=False)
    print(json.dumps({k: result[k] for k in ("model", "device", "docs_scored", "f1_exact", "f1_overlap",
                                             "high_risk_recall_exact", "char_redaction_recall",
                                             "false_alarm_rate", "docs_per_second")}))


if __name__ == "__main__":
    main()
