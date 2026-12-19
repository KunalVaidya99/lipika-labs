"""PII dev suite builder (brief 6.7, discovery/pii.md section 3).  [P] protected: fixed code, run by CI.

Builds one JSONL file of documents from public PII test sets. Each line:
  {"set", "doc_id", "text", "script", "lang", "spans": [[start, end, label], ...],
   "ignore": [[start, end, source_label], ...], "hard_negatives": [[start, end, source_label], ...]}
Offsets are Python string indices (code points) into `text`, end exclusive. `spans` carry our v1
labels (eval/pii/labels.yaml). Gold spans whose source label maps to null are dropped from `spans`
and kept in `ignore`: a prediction overlapping one is neither right nor wrong. `hard_negatives` are
PII-shaped values the set marks as not PII. IndicPIIDetX lines also carry the set's canary string.

Sets (v1, discovery/pii.md section 3), each pinned to the revision read on 2026-12-19:
  indicpiidetx  CobuildX-AI/IndicPIIDetX, data/dev.jsonl ONLY (the test split is never read)
  indiapii      maskflow-ai/indiapii-bench, indiapii-v1.0.jsonl (the whole set; its only split)
  ylemis        Pranshurs/ylemis-india-pii-benchmark, benchmark.jsonl (the whole set; split "test")
All three give character offsets (checked: every span slices to its text; none uses token tags).

Script slice: Devanagari / Latin-Hinglish / Latin-English / mixed / other, from the set's own
language and style fields where they exist, else from character ranges (see script_slice).

Cap: a seeded sample of at most CAP documents per set, so that CPU scoring of a 560M model fits in
about 2-3 hours per set shard on a 4-vCPU GitHub runner. Documents in the v1 script slices are drawn
first and "other" fills the rest (IndicPIIDetX is ~75% other scripts). The manifest records the cap.

Usage: python eval/pii/suite.py --out data/eval/pii_dev [--cap 1500]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

import yaml

SEED = 20261219
CAP = 1500
LABELS_YAML = Path(__file__).resolve().parent / "labels.yaml"
DEVANAGARI_LANGS = {"hi", "mr", "ne", "sa", "kok", "mai", "doi", "bho", "brx"}

SOURCES = {
    "indicpiidetx": {"repo": "CobuildX-AI/IndicPIIDetX",
                     "revision": "a7d99d195af917c885a9ba01da98a2427b8c7fdc",
                     "file": "data/dev.jsonl", "split": "dev", "licence": "CC-BY-4.0",
                     "note": "dev split only; the test split is never downloaded. Synthetic "
                             "(Sarvam-30B text, Wikidata/Naamapadam names). Built by a competitor "
                             "(CobuildX) whose models share its labels: home advantage."},
    "indiapii": {"repo": "maskflow-ai/indiapii-bench",
                 "revision": "eca9abbc42000198d8ad32c450b3e34a0d4b4171",
                 "file": "indiapii-v1.0.jsonl", "split": "train (only split; a benchmark)",
                 "licence": "CC-BY-4.0",
                 "note": "Template-generated, seed 20260827. English + Hinglish, little Devanagari. "
                         "Labelled hard negatives."},
    "ylemis": {"repo": "Pranshurs/ylemis-india-pii-benchmark",
               "revision": "dafb239bab71cd336549de70d3328afc5a1cb652",
               "file": "benchmark.jsonl", "split": "test (only split)", "licence": "CC0-1.0",
               "sha256": "7003719c62f451b68ec68280fbccaca12990718ad9ee7aacbcaba66c4c43f914",
               "note": "Synthetic, 74 templates, seed 20260630. Built by a vendor whose model tops "
                       "its table."},
}

# Ylemis `language` -> (language, style). style None = read the characters.
YLEMIS_LANG = {
    "en-IN": ("en", None), "ocr-en-IN": ("en", None), "llm-prompt-IN": ("en", None),
    "hi": ("hi", "native"), "hi-Latn": ("hi", "romanised"),
    "mixed-script-IN": ("hi", "mixed"), "code-mixed-IN": ("hi", None),
}


def load_labels(path: Path = LABELS_YAML) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# ---------- script slice ----------

def char_counts(text: str) -> tuple[int, int, int]:
    """(Devanagari letters, Latin letters, letters/marks of any other script)."""
    d = lat = o = 0
    for ch in text:
        c = ord(ch)
        if 0x0900 <= c <= 0x097F or 0xA8E0 <= c <= 0xA8FF:
            d += 1
        elif ch.isascii():
            lat += ch.isalpha()
        elif ch.isalpha() or 0x0980 <= c <= 0x0DFF:  # other Indic blocks incl. their vowel signs
            o += 1
    return d, lat, o


def script_slice(lang: str | None, style: str | None, text: str) -> str:
    """Slice from the set's own fields where it has them; characters otherwise.
    native: Devanagari for Devanagari-script languages (hi, mr, ...), Latin-English for en, else other.
    romanised: Latin-Hinglish for Hindi, Latin-English for en, else other (romanised Tamil is not Hinglish).
    mixed / unknown: read the characters. Another script (Tamil, Bengali, Urdu, ...) -> other;
    Devanagari and Latin words together -> mixed; one script only -> that script's slice."""
    base = (lang or "").split("-")[0].lower()
    if style == "native":
        return "Devanagari" if base in DEVANAGARI_LANGS else "Latin-English" if base == "en" else "other"
    if style == "romanised":
        return "Latin-Hinglish" if base == "hi" else "Latin-English" if base == "en" else "other"
    d, lat, o = char_counts(text)
    if o > 0.2 * max(d + lat + o, 1):
        return "other"
    if d >= 3 and lat >= 3:
        return "mixed"
    if d > lat:
        return "Devanagari"
    if base == "hi":
        return "Latin-Hinglish"
    return "Latin-English" if base == "en" else "other"


# ---------- span conversion ----------

def map_label(smap: dict, label: str, id_type: str | None = None):
    """Explicit map only: 'LABEL:id_type' first, then 'LABEL'. Unknown label -> KeyError."""
    if id_type and f"{label}:{id_type}" in smap:
        return smap[f"{label}:{id_type}"]
    if label not in smap:
        raise KeyError(f"label {label!r} is not in the set's map (eval/pii/labels.yaml)")
    return smap[label]


def convert(doc_id: str, text: str, raw: list[tuple], smap: dict, hard_negative_labels=()) -> dict:
    """raw: [(start, end, label, id_type_or_None, span_text_or_None)].
    Checks every offset (and, where the set gives it, that the slice equals the span text).
    Returns spans (v1 labels), ignore (null-mapped), hard_negatives, and dropped counts by source label."""
    spans, ignore, hard, dropped = [], [], [], Counter()
    for s, e, label, id_type, span_text in raw:
        if not (isinstance(s, int) and isinstance(e, int) and 0 <= s < e <= len(text)):
            raise ValueError(f"{doc_id}: bad offsets {s}..{e} for text of {len(text)} chars")
        if span_text is not None and text[s:e] != span_text:
            raise ValueError(f"{doc_id}: text[{s}:{e}] = {text[s:e]!r} but span says {span_text!r}")
        if label in hard_negative_labels:
            hard.append([s, e, label])
            continue
        ours = map_label(smap, label, id_type)
        if ours is None:
            key = f"{label}:{id_type}" if id_type and f"{label}:{id_type}" in smap else label
            ignore.append([s, e, key])
            dropped[key] += 1
        else:
            spans.append([s, e, ours])
    key = lambda x: (x[0], x[1])  # noqa: E731
    return {"spans": sorted(spans, key=key), "ignore": sorted(ignore, key=key),
            "hard_negatives": sorted(hard, key=key), "dropped": dropped}


def from_indicpiidetx(row: dict, smap: dict) -> dict:
    raw = [(sp["start"], sp["end"], sp["label"], sp.get("id_type"), sp.get("text")) for sp in row["spans"]]
    c = convert(row["id"], row["text"], raw, smap)
    return {"set": "indicpiidetx", "doc_id": row["id"], "text": row["text"],
            "script": script_slice(row["language"], row["style"], row["text"]),
            "lang": row["language"] if row["style"] == "native" else f"{row['language']}/{row['style']}",
            "canary": row["canary"], **c}


def from_indiapii(row: dict, smap: dict, hard_negative_labels) -> dict:
    raw = []
    for e in row["entities"]:
        label = e["label"]
        if e.get("value_class") == "hard_negative" and label not in hard_negative_labels and label not in smap:
            raise KeyError(f"hard negative label {label!r} is not listed in labels.yaml")  # listed or mapped
        raw.append((e["start"], e["end"], label, None, None))
    c = convert(row["id"], row["text"], raw, smap, hard_negative_labels)
    lang = "hi" if row["lang"] == "hi-en" else row["lang"]
    return {"set": "indiapii", "doc_id": row["id"], "text": row["text"],
            "script": script_slice(lang, None, row["text"]), "lang": row["lang"], **c}


def from_ylemis(row: dict, smap: dict) -> dict:
    raw = [(e["start"], e["end"], e["type"], None, None) for e in row["entities"]]
    c = convert(row["id"], row["text"], raw, smap)
    lang, style = YLEMIS_LANG.get(row["language"], (row["language"], "native"))
    return {"set": "ylemis", "doc_id": row["id"], "text": row["text"],
            "script": script_slice(lang, style, row["text"]), "lang": row["language"], **c}


def sample(docs: list[dict], cap: int, tag: str) -> list[dict]:
    """Seeded sample of at most `cap` documents, kept in the set's own order. Documents in the v1
    script slices (anything but "other") are drawn first; "other" fills what is left of the cap."""
    if len(docs) <= cap:
        return docs
    rng = random.Random(f"{SEED}-{tag}")
    v1 = [i for i, d in enumerate(docs) if d["script"] != "other"]
    rest = [i for i, d in enumerate(docs) if d["script"] == "other"]
    keep = set(rng.sample(v1, min(cap, len(v1))))
    keep |= set(rng.sample(rest, min(cap - len(keep), len(rest))))
    return [d for i, d in enumerate(docs) if i in keep]


# ---------- loaders (network; run in CI) ----------

def _download(name: str) -> Path:
    from huggingface_hub import hf_hub_download
    src = SOURCES[name]
    assert "test" not in src["file"], "never read a test split file"
    p = Path(hf_hub_download(src["repo"], src["file"], repo_type="dataset", revision=src["revision"]))
    if "sha256" in src:
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got != src["sha256"]:
            raise RuntimeError(f"{name}: sha256 {got} != published {src['sha256']}")
    return p


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def load_all(cfg: dict) -> dict[str, list[dict]]:
    sets = cfg["sets"]
    hn = tuple(sets["indiapii"].get("hard_negatives", []))
    return {
        "indicpiidetx": [from_indicpiidetx(r, sets["indicpiidetx"]["map"]) for r in _jsonl(_download("indicpiidetx"))],
        "indiapii": [from_indiapii(r, sets["indiapii"]["map"], hn) for r in _jsonl(_download("indiapii"))],
        "ylemis": [from_ylemis(r, sets["ylemis"]["map"]) for r in _jsonl(_download("ylemis"))],
    }


def build(out_dir: Path, cap: int = CAP) -> dict:
    cfg = load_labels()
    by_set = load_all(cfg)
    canary = next((d["canary"] for d in by_set["indicpiidetx"] if d.get("canary")), None)
    totals = {k: len(v) for k, v in by_set.items()}
    docs = [d for name, v in by_set.items() for d in sample(v, cap, name)]
    return write(docs, out_dir, cap, totals, canary)


def write(docs: list[dict], out_dir: Path, cap: int, totals: dict | None = None, canary: str | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "suite.jsonl"
    per_set: dict[str, dict] = {}
    with open(path, "w", encoding="utf-8") as f:
        for d in docs:
            s = per_set.setdefault(d["set"], {"docs": 0, "spans": 0, "no_pii_docs": 0, "by_script": Counter(),
                                             "by_label": Counter(), "dropped_by_source_label": Counter(),
                                             "hard_negatives": Counter()})
            s["docs"] += 1
            s["spans"] += len(d["spans"])
            s["no_pii_docs"] += not d["spans"] and not d["ignore"]
            s["by_script"][d["script"]] += 1
            s["by_label"].update(x[2] for x in d["spans"])
            s["dropped_by_source_label"].update(d["dropped"])
            s["hard_negatives"].update(x[2] for x in d["hard_negatives"])
            line = {k: v for k, v in d.items() if k != "dropped"}
            f.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
    allc = {"by_script": Counter(), "by_label": Counter()}
    for s in per_set.values():
        allc["by_script"].update(s["by_script"])
        allc["by_label"].update(s["by_label"])
    srt = lambda c: dict(sorted(c.items()))  # noqa: E731
    manifest = {
        "suite": "pii_dev", "version": 1, "seed": SEED, "cap_per_set": cap,
        "cap_note": "seeded sample per set so CPU scoring of a 560M model fits in about 2-3 h "
                    "per set shard on a 4-vCPU GitHub runner; v1 script slices drawn first, "
                    "'other' fills the rest",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "labels_yaml_sha256": hashlib.sha256(LABELS_YAML.read_bytes()).hexdigest(),
        "docs": sum(s["docs"] for s in per_set.values()),
        "spans": sum(s["spans"] for s in per_set.values()),
        "by_script": srt(allc["by_script"]), "by_label": srt(allc["by_label"]),
        "sets": {name: {"docs_in_source": (totals or {}).get(name), "docs": s["docs"], "spans": s["spans"],
                        "no_pii_docs": s["no_pii_docs"], "by_script": srt(s["by_script"]),
                        "by_label": srt(s["by_label"]),
                        "dropped_by_source_label": srt(s["dropped_by_source_label"]),
                        "hard_negatives": srt(s["hard_negatives"])}
                 for name, s in sorted(per_set.items())},
        "sources": {k: {kk: vv for kk, vv in v.items()} for k, v in SOURCES.items() if k in per_set},
        "canary": {"indicpiidetx": canary} if canary else {},
        "rules": ["IndicPIIDetX: dev split only; never train on any document in this suite "
                  "(all three sets go in the blocking overlap check)."],
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/eval/pii_dev")
    ap.add_argument("--cap", type=int, default=CAP, help="max documents per set (seeded sample)")
    a = ap.parse_args()
    m = build(Path(a.out), a.cap)
    print(json.dumps({k: m[k] for k in ("docs", "spans", "by_script", "sha256")}))
