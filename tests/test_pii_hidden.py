import csv
import json
import sys
from pathlib import Path

import importlib.util

_spec = importlib.util.spec_from_file_location(
    "lipika_pii_hidden", Path(__file__).resolve().parents[1] / "eval" / "pii" / "hidden.py")
hidden = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hidden)

ROWS = [
    {"context": "Mera Aadhaar {AADHAAR} hai aur PAN {PAN}. Call karo {PHONE} pe.", "lang": "hi-Latn", "notes": ""},
    {"context": "मेरा नाम {PERSON} है, जन्म तिथि {DATE_OF_BIRTH}।", "lang": "hi", "notes": ""},
    {"context": "Invoice ref {NOT_PAN}, please email {EMAIL}", "lang": "en", "notes": ""},
    {"context": "Kal meeting 5 baje hai.", "lang": "hi-Latn", "notes": ""},
    {"context": "Bad {FOO}", "lang": "en", "notes": ""},
    {"context": "", "lang": "en", "notes": ""},
]


def test_build(tmp_path):
    sheet = tmp_path / "contexts.csv"
    with sheet.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["context", "lang", "notes"])
        w.writeheader()
        w.writerows(ROWS)
    m = hidden.build(sheet, tmp_path / "out", fills=3, seed=7)
    assert m["docs"] == 12 and m["contexts_skipped"] == {"unknown_slot": 1, "empty": 1}
    docs = [json.loads(l) for l in (tmp_path / "out" / "suite_a.jsonl").read_text().splitlines()]
    for d in docs:
        for s, e, lab in d["spans"]:
            value = d["text"][s:e]
            assert value and "{" not in value
            if lab == "AADHAAR":
                assert hidden.ids.verhoeff_valid(value.replace(" ", "").replace("-", ""))
        for s, e, lab in d["hard_negatives"]:
            assert lab == "PAN" and len(d["text"][s:e]) == 10
    assert docs[0]["script"] == "Latin-Hinglish" and docs[3]["script"] == "Devanagari"
    assert m["no_pii_docs"] == 3
    # different fills give different values
    assert len({d["text"] for d in docs[:3]}) == 3
