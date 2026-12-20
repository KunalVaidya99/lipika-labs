"""AI-written hidden test examples (decision D2, Kunal 2026-12-20).  [P] protected: runs only in CI.

Kunal asked the lab to write its own hidden test examples instead of him. To keep them hidden from
the agent that builds models, this runs only inside a GitHub Action: a Claude model writes the
examples, a second call checks them, code validates them, and the result goes straight into the
private Hugging Face dataset. Nothing here prints example text; logs show counts and cost only.

  hinglish  For each row of hinglish_sheet.csv (a held-out Hindi question + its answer passage),
            write how a person would type the question on a phone in Roman letters. A second,
            separate call checks that each rewrite still asks the same thing; rows that fail are
            left empty (the merge step skips them). Output: hinglish_sheet_filled.csv.
  pii       Write about 60 short everyday Indian messages with {SLOT} blanks where personal
            details go (the slot mix, language and scenario for each row are chosen by this code,
            not the model). Code rejects rows with missing/unknown slots or long digit runs.
            Output: pii_contexts.csv (input to eval/pii/hidden.py).

Style guidance comes from published work on romanised Hindi (vowel dropping such as "kb", "nhi";
several spellings for one word such as mai/main/mein; English words mixed in), see
docs/decisions.md D2. Budget: refuses to start without LIPIKA_LLM_BUDGET_USD and stops when the
running cost reaches it. Writes a run record (model, prompt hashes, tokens, cost, counts).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import secrets
import sys
import time
from pathlib import Path

MODEL = "claude-opus-5-5"
PRICES = {"claude-opus-5-5": (4.0, 20.0)}  # USD per million input / output tokens
FALLBACK_PRICE = (5.0, 25.0)               # assume the dearer rate if a fallback model served
BATCH = 20

HINGLISH_STYLES = [
    "plain Roman Hindi with full words, all lowercase, no question mark (e.g. 'bharat ki rajdhani kya hai')",
    "fast phone typing: drop some vowels and use short forms such as h for hai, k for ki/ke, nhi for nahi, kb for kab, kya/kia",
    "Hinglish: Hindi grammar with the key nouns in English (e.g. 'india ki capital kaunsi city hai')",
    "a short search-box query of 3-6 words, keywords only (e.g. 'taj mahal kisne banwaya')",
    "casual spoken style as if dictating to a phone, with a filler like 'yaar', 'bhai' or 'batao' at times",
]

HINGLISH_SYSTEM = """You write test data for a search system used in India.
You get Hindi questions written in Devanagari. For each one, write how a real person in India
would type the SAME question on a phone keyboard in Roman (English) letters.
Real people: spell Hindi words in different ways (mai / main / mein, hai / h / he, nahi / nhi / nai,
kya / kia), often drop vowels, often mix in English words, rarely use punctuation or capitals, and
sometimes make small typos. Follow the style given for each item. Keep every fact, name, number
and place from the original question so the same passage still answers it. Do not answer the
question. Do not translate fully into English. Use only Roman letters, digits and spaces."""

VERIFY_SYSTEM = """You check test data. For each item you get a Hindi question (Devanagari) and a
version typed in Roman letters. Answer same=true only if the Roman version asks for the same
information, with the same names, numbers and places, so the same text would answer both.
Spelling, word order, dropped vowels and mixed-in English words are fine. Answer same=false if
it asks something different, drops a needed detail, or adds one."""

SLOTS = ["PERSON", "ADDRESS", "PHONE", "EMAIL", "AADHAAR", "PAN", "GSTIN", "IFSC", "UPI_ID",
         "VEHICLE_REG", "DATE_OF_BIRTH", "BANK_ACCOUNT", "VOTER_ID"]
NEAR = ["NOT_AADHAAR", "NOT_PAN", "NOT_GSTIN"]
SCENARIOS = [
    "WhatsApp message to a friend or family member", "bank SMS or app alert", "KYC update form text",
    "online shopping customer-support chat", "job application email", "rental agreement clause",
    "courier or delivery message", "school or college admission form", "insurance claim email",
    "UPI payment request in a chat", "government scheme application note", "clinic appointment booking chat",
    "loan app customer chat", "train or bus ticket booking message", "housing society notice",
    "small shop GST invoice note", "vehicle service centre message", "office HR onboarding email",
]
LANGS = [("hi", "Hindi in Devanagari script"), ("hi-Latn", "Hindi or Hinglish typed in Roman letters"),
         ("en", "Indian English")]

PII_SYSTEM = """You write test data for a tool that finds personal details in Indian messages.
Write short, realistic everyday messages as Indians actually write them. NEVER write a real or
realistic personal detail: wherever one would appear, write a blank in curly braces exactly as
given (for example {AADHAAR}). Use every blank you are given exactly once, and no other blanks.
Blanks named NOT_... stand for codes that only look like an ID (an order number, a ticket number,
a reference code); write the sentence so that it is clearly that kind of code. Do not write long
numbers of your own (no runs of 6 or more digits). 1 to 3 sentences per message."""


class Budget:
    def __init__(self, limit: float):
        self.limit, self.cost, self.tin, self.tout = limit, 0.0, 0, 0

    def add(self, model: str, usage) -> None:
        pin, pout = PRICES.get(model, FALLBACK_PRICE)
        self.tin += usage.input_tokens
        self.tout += usage.output_tokens
        self.cost += usage.input_tokens * pin / 1e6 + usage.output_tokens * pout / 1e6
        if self.cost >= self.limit:
            raise SystemExit(f"budget reached: ${self.cost:.3f} of ${self.limit:.2f}; stopping")


def ask(client, budget: Budget, system: str, user: str, schema: dict) -> dict | None:
    """One structured call. Returns parsed JSON, or None if the model declined."""
    resp = client.beta.messages.create(
        model=MODEL, max_tokens=16000, system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )
    budget.add(resp.model, resp.usage)
    if resp.stop_reason == "refusal":
        return None
    text = next((b.text for b in resp.content if b.type == "text"), "")
    return json.loads(text)


def items_schema(props: dict) -> dict:
    return {"type": "object", "additionalProperties": False, "required": ["items"],
            "properties": {"items": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": list(props), "properties": props}}}}


def latin_only(s: str) -> bool:
    return bool(s.strip()) and not re.search(r"[^\x00-\x7F]", s)


def hinglish(client, budget: Budget, sheet: Path, out: Path, rng: random.Random) -> dict:
    rows = list(csv.DictReader(sheet.open(encoding="utf-8-sig")))
    for r in rows:
        r["_style"] = rng.randrange(len(HINGLISH_STYLES))
    written = checked = kept = 0
    for i in range(0, len(rows), BATCH):
        part = rows[i:i + BATCH]
        user = "Items:\n" + "\n".join(
            json.dumps({"qid": r["qid"], "hindi_question": r["hindi_query"],
                        "style": HINGLISH_STYLES[r["_style"]]}, ensure_ascii=False) for r in part)
        got = ask(client, budget, HINGLISH_SYSTEM, user,
                  items_schema({"qid": {"type": "string"}, "typed": {"type": "string"}})) or {"items": []}
        typed = {x["qid"]: x["typed"].strip() for x in got["items"] if latin_only(x["typed"])}
        written += len(typed)
        pairs = [r for r in part if r["qid"] in typed]
        if not pairs:
            continue
        user = "Items:\n" + "\n".join(
            json.dumps({"qid": r["qid"], "hindi_question": r["hindi_query"], "roman": typed[r["qid"]]},
                       ensure_ascii=False) for r in pairs)
        ver = ask(client, budget, VERIFY_SYSTEM, user,
                  items_schema({"qid": {"type": "string"}, "same": {"type": "boolean"}})) or {"items": []}
        same = {x["qid"] for x in ver["items"] if x["same"]}
        checked += len(pairs)
        for r in pairs:
            if r["qid"] in same:
                r["your_query"], r["still_answers"] = typed[r["qid"]], "yes"
                r["notes"] = f"ai-written style {r['_style']}"
                kept += 1
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["qid", "hindi_query", "answer_passage", "your_query",
                                          "still_answers", "notes"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return {"rows": len(rows), "written": written, "checked": checked, "kept": kept,
            "by_style": {str(k): sum(1 for r in rows if r["_style"] == k and r.get("your_query"))
                         for k in range(len(HINGLISH_STYLES))}}


def pii_plan(rng: random.Random, n: int = 60) -> list[dict]:
    """Code decides the mix: every label used several times, some near misses, some no-PII rows."""
    plan = []
    for i in range(n):
        lang, lang_desc = LANGS[i % 3]
        scenario = SCENARIOS[rng.randrange(len(SCENARIOS))]
        if i % 10 == 9:
            slots = []                                   # no personal details at all
        else:
            slots = rng.sample(SLOTS, rng.choice([1, 2, 2, 3]))
            if rng.random() < 0.25:
                slots.append(rng.choice(NEAR))
        plan.append({"id": f"c{i:02d}", "lang": lang, "lang_desc": lang_desc,
                     "scenario": scenario, "slots": slots})
    return plan


def valid_context(text: str, slots: list[str]) -> bool:
    found = re.findall(r"\{([A-Z_]+)\}", text)
    if sorted(found) != sorted(slots):
        return False
    if re.search(r"\d{6,}", re.sub(r"[\s\-]", "", re.sub(r"\{[A-Z_]+\}", " ", text))):
        return False
    return 10 <= len(text) <= 600


def pii(client, budget: Budget, out: Path, rng: random.Random) -> dict:
    plan = pii_plan(rng)
    rows, rejected = [], 0
    for i in range(0, len(plan), BATCH):
        part = plan[i:i + BATCH]
        user = "Write one message per item:\n" + "\n".join(json.dumps({
            "id": p["id"], "language": p["lang_desc"], "situation": p["scenario"],
            "blanks": ["{" + s + "}" for s in p["slots"]] or "none (a normal message with no personal details)"},
            ensure_ascii=False) for p in part)
        got = ask(client, budget, PII_SYSTEM, user,
                  items_schema({"id": {"type": "string"}, "message": {"type": "string"}})) or {"items": []}
        by_id = {x["id"]: x["message"].strip() for x in got["items"]}
        for p in part:
            text = by_id.get(p["id"], "")
            if valid_context(text, p["slots"]):
                rows.append({"context": text, "lang": p["lang"], "notes": f"ai-written; {p['scenario']}"})
            else:
                rejected += 1
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["context", "lang", "notes"])
        w.writeheader()
        w.writerows(rows)
    return {"planned": len(plan), "kept": len(rows), "rejected": rejected}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["hinglish", "pii"])
    ap.add_argument("--sheet", help="hinglish: the empty sheet")
    ap.add_argument("--out", required=True)
    ap.add_argument("--record", required=True, help="run record JSON (no example text)")
    a = ap.parse_args()
    limit = os.environ.get("LIPIKA_LLM_BUDGET_USD")
    if not limit:
        sys.exit("LIPIKA_LLM_BUDGET_USD is not set; refusing to start")
    import anthropic
    client = anthropic.Anthropic()
    budget = Budget(float(limit))
    rng = random.Random(secrets.randbits(64))  # never stored
    t0 = time.time()
    if a.step == "hinglish":
        counts = hinglish(client, budget, Path(a.sheet), Path(a.out), rng)
        prompts = HINGLISH_SYSTEM + VERIFY_SYSTEM + "".join(HINGLISH_STYLES)
    else:
        counts = pii(client, budget, Path(a.out), rng)
        prompts = PII_SYSTEM + "".join(SCENARIOS)
    record = {"step": a.step, "model": MODEL, "effort": "medium",
              "prompt_sha256": hashlib.sha256(prompts.encode()).hexdigest()[:16],
              "input_tokens": budget.tin, "output_tokens": budget.tout,
              "cost_usd": round(budget.cost, 4), "budget_usd": float(limit),
              "seconds": round(time.time() - t0), "counts": counts,
              "date": time.strftime("%Y-%m-%d", time.gmtime())}
    Path(a.record).write_text(json.dumps(record, indent=1))
    print(json.dumps(record))


if __name__ == "__main__":
    main()
