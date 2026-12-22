"""PII hidden test, Part A (gate-1 decision P3).  [P] protected: runs only in CI.

Kunal writes about 50 short, realistic messages (contexts) with slots, e.g.
  "Mera Aadhaar {AADHAAR} hai, PAN {PAN}. Call karo {PHONE} pe."
Slots: any v1 label in braces ({PERSON}, {ADDRESS}, {PHONE}, {EMAIL}, {AADHAAR}, {PAN}, {GSTIN},
{IFSC}, {UPI_ID}, {VEHICLE_REG}, {DATE_OF_BIRTH}, {BANK_ACCOUNT}, {VOTER_ID}) and near-miss slots
({NOT_AADHAAR}, {NOT_PAN}, {NOT_GSTIN}) that look like an ID but fail its rule. A context with no
slot is a no-PII document (counts for false alarms). Sheet columns: context, lang (hi, en or
hi-Latn), notes.

Each context is filled FILLS times with fresh invented values (synth/india_ids.py, seed from a
random key that is never stored), so 50 contexts give 300 documents in the dev-suite format.
Version 2 (2026-12-22) has about 1,000 messages and fills each once, so every document is a
different message.
Never prints text; only counts and hashes reach the repo.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import secrets
import sys
from collections import Counter
from pathlib import Path

import importlib.util


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_HERE = Path(__file__).resolve().parent
ids = _load("lipika_india_ids", _HERE.parents[1] / "synth" / "india_ids.py")
script_slice = _load("lipika_pii_suite", _HERE / "suite.py").script_slice

FILLS = 6
SLOT = re.compile(r"\{([A-Z_]+)\}")
NEAR = {"NOT_AADHAAR": "AADHAAR", "NOT_PAN": "PAN", "NOT_GSTIN": "GSTIN"}
DEV = re.compile(r"[ऀ-ॿ]")


class SheetError(ValueError):
    pass


def fill(context: str, rng: random.Random) -> tuple[str, list, list]:
    """Replace slots left to right; return text, spans and hard negatives (code-point offsets)."""
    out, spans, negs, pos = [], [], [], 0
    devanagari = bool(DEV.search(SLOT.sub("", context)))
    length = 0
    for m in SLOT.finditer(context):
        out.append(context[pos:m.start()])
        length += m.start() - pos
        slot = m.group(1)
        if slot in NEAR:
            value = ids.NEAR_MISSES[NEAR[slot]](rng)
        elif slot in ("PERSON", "ADDRESS"):
            value = ids.GENERATORS[slot](rng, "devanagari" if devanagari and rng.random() < 0.7 else "latin")
        elif slot == "DATE_OF_BIRTH":
            value = ids.date_of_birth(rng, "devanagari" if devanagari and rng.random() < 0.5 else "latin")
        elif slot in ids.GENERATORS:
            value = ids.GENERATORS[slot](rng)
        else:
            raise SheetError(f"unknown slot {{{slot}}}")
        (negs if slot in NEAR else spans).append([length, length + len(value), NEAR.get(slot, slot)])
        out.append(value)
        length += len(value)
        pos = m.end()
    out.append(context[pos:])
    return "".join(out), spans, negs


def build(sheet: Path, out_dir: Path, fills: int = FILLS, seed: int | None = None,
          version: int = 1) -> dict:
    rng = random.Random(seed if seed is not None else secrets.randbits(64))
    rows = list(csv.DictReader(sheet.open(encoding="utf-8-sig")))
    docs, bad = [], Counter()
    for i, row in enumerate(rows):
        ctx = (row.get("context") or "").strip()
        lang = (row.get("lang") or "").strip()
        if not ctx:
            bad["empty"] += 1
            continue
        if lang not in ("hi", "en", "hi-Latn"):
            bad["bad_lang"] += 1
            continue
        try:
            for k in range(fills):
                text, spans, negs = fill(ctx, rng)
                style = "romanised" if lang == "hi-Latn" else None
                docs.append({"set": "pii_hidden_a", "doc_id": f"a{i:03d}-{k}", "text": text,
                             "script": script_slice(lang.split("-")[0], style, text), "lang": lang,
                             "spans": spans, "ignore": [], "hard_negatives": negs})
        except SheetError:
            bad["unknown_slot"] += 1
    out_dir.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in docs)
    (out_dir / "suite_a.jsonl").write_text(body, encoding="utf-8")
    manifest = {"suite": "pii_hidden_a", "version": version, "fills": fills, "contexts_used": len(rows) - sum(bad.values()),
                "contexts_skipped": dict(bad), "docs": len(docs),
                "spans": sum(len(d["spans"]) for d in docs),
                "no_pii_docs": sum(1 for d in docs if not d["spans"]),
                "by_label": dict(Counter(s[2] for d in docs for s in d["spans"])),
                "by_script": dict(Counter(d["script"] for d in docs)),
                "sha256": hashlib.sha256(body.encode()).hexdigest()}
    (out_dir / "manifest_a.json").write_text(json.dumps(manifest, indent=1))
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fills", type=int, default=FILLS)
    ap.add_argument("--version", type=int, default=1)
    a = ap.parse_args()
    m = build(Path(a.sheet), Path(a.out), fills=a.fills, version=a.version)
    print(json.dumps({k: m[k] for k in ("contexts_used", "contexts_skipped", "docs", "spans")}))


if __name__ == "__main__":
    main()
