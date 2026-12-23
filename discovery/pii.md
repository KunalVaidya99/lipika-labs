# Discovery: Personal-data (PII) detection for Indian text
Date: 2026-12-19 · Status: draft

Area: token classification that finds personal data in Hindi (Devanagari), Hinglish
(romanised Hindi mixed with English) and Indian English text, so it can be masked
(brief 10.2). Builds on `docs/day_one_checks.md` §5; this card does not repeat those checks.

How facts were checked: Hugging Face numbers come from `https://huggingface.co/api/models/<id>`
and `.../api/datasets/<id>` on 2026-12-19 (`downloads` is the 30-day count). Presidio facts
come from its source code at release tag `2.2.366`. "(unverified)" means I did not open a
primary source for it. Nothing was signed into, accepted or downloaded beyond small JSON and
README files.

---

## 1. Business problem

**Who has the problem.** Teams in India that hold free text written by customers or staff:
- support chats and call-centre notes (banks, lenders, insurers, telecoms, e-commerce)
- KYC and application forms with free-text fields
- prompts and documents sent to LLMs, and RAG indexes built from them
- logs and analytics exports

This text mixes Indian ID numbers (Aadhaar, PAN, UPI IDs) with names and addresses written
in Devanagari or in romanised Hinglish. They need to find these values and mask them before
the text is stored, shared or sent to a third-party model.

**Why now: India's DPDP Act 2023 and DPDP Rules 2025.**

| Date | What takes effect | Source |
| --- | --- | --- |
| 13 Nov 2025 | DPDP Rules 2025 published (G.S.R. 846(E)). Rules 1, 2 and 17–21 (definitions, Data Protection Board) in force. | Bar & Bench (law firm view-point) |
| 13 Nov 2026 | Rule 4 (Consent Manager registration) in force. | Bar & Bench; The Privacy Labs |
| **13 May 2027** | Rules 3, 5–16, 22, 23: notice and consent, **reasonable security safeguards (Rule 6)**, breach reporting (Rule 7), erasure (Rule 8), children's data, Significant Data Fiduciary duties, data-principal rights. With them, Act sections 3–17 and the penalty schedule. | Bar & Bench; The Privacy Labs |

- The official PIB backgrounder (17 Nov 2025) says the Rules give "an eighteen-month period
  for phased compliance". It says it was notified on 14 Nov 2025; the Gazette date is 13 Nov.
- Penalties (PIB backgrounder): up to ₹250 crore for failing to keep reasonable security
  safeguards; up to ₹200 crore each for breach-notification and children's-data failures; up
  to ₹50 crore for other breaches.
- **Possible earlier date.** In January 2026 MeitY proposed cutting the 18 months to 12
  (13 Nov 2026), at least for Significant Data Fiduciaries (S.S. Rana, 13 Feb 2026). A
  compliance blog dated 8 Oct 2026 says no Gazette amendment to Rule 1 had been published.
  I could not open the Gazette or MeitY site directly (PIB page returned 403), so
  **13 May 2027 is the date in law as far as I could verify** (unverified after Oct 2026).

Masking tools do not by themselves make anyone compliant. But "reasonable security
safeguards" and data minimisation are where a masking step gets used, and that is the hook.

**Evidence that people are building and paying for this** (all opened 2026-12-19):
1. PIB backgrounder on DPDP Rules 2025 (official):
   https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf
2. Bar & Bench, "MeitY notifies final DPDP Rules 2025" (commencement dates):
   https://www.barandbench.com/view-point/meity-notifies-final-digital-personal-data-protection-rules-2025
3. The Privacy Labs, "DPDP 13 November 2026: what actually starts" (status as of 8 Oct 2026):
   https://theprivacylabs.com/blogs/dpdp-13-november-2026-what-starts
4. S.S. Rana, proposal to shorten the timeline (13 Feb 2026):
   https://ssrana.in/articles/meity-plans-to-cut-short-dpdp-compliance-timeline-and-notify-cross-border-restrictions-for-sdfs/
5. All three big clouds sell Indian-ID detection: AWS Comprehend (`IN_AADHAAR`, `IN_PERMANENT_ACCOUNT_NUMBER`, ...),
   Google Sensitive Data Protection (`INDIA_AADHAAR_INDIVIDUAL`, `INDIA_GST_INDIVIDUAL`, ...),
   Azure Language (`INUniqueIdentificationNumber`, `INPermanentAccount`). Links in section 4.
6. At least 8 Indic PII models and 3 Indic PII benchmarks appeared on Hugging Face in 2026
   (section 4), plus an open-source masking library with an India pack (MaskFlow) and a
   commercial Aadhaar/PAN redaction API (Ylemis), both named in their HF dataset cards.

---

## 2. Requirement

**Input / output.** Input: UTF-8 text, up to 512 tokens per window (longer text is windowed).
Output: character-offset spans `(start, end, label, score)`. Standard HF
`AutoModelForTokenClassification` + tokenizer, BIO tags, loadable with plain `transformers`.

**Entities (v1).** Format rules below. "Check" means a value can be validated by code.

| Label | Format rule | Check | Source |
| --- | --- | --- | --- |
| `PERSON` | Given name + surname, any script; honorifics (Shri, Smt., Dr.) and Hindi case endings (को, ने, ka, ko) stay **outside** the span | none | span convention as in IndicPIIDetX |
| `ADDRESS` | Free-form Indian address: house no., street/gali, locality, landmark ("near ..."), city, state, 6-digit PIN code | PIN = 6 digits, first digit 1–9 (unverified) | — |
| `PHONE` | Indian mobile: 10 digits, first digit 6–9 (unverified), optional `+91`, `91` or `0` prefix, any grouping; also landlines with STD code | none | — |
| `EMAIL` | `local@domain.tld` | syntax | — |
| `AADHAAR` | 12 digits, first digit 2–9, last digit is a **Verhoeff** check digit; often written 4-4-4. Masked form `XXXX XXXX 1234` (last 4 visible) also labelled. | Verhoeff | python-stdnum `in_/aadhaar.py`; Presidio `in_aadhaar_recognizer.py` (also rejects palindromes) |
| `PAN` | `[A-Z]{3}[ABCFGHJLPT][A-Z][0-9]{4}[A-Z]`. 4th letter = holder type (P individual, C company, H HUF, F firm, A AOP, B BOI, G government, J artificial juridical person, L local authority, T trust). 5th = first letter of surname (individuals). 10th letter is a check letter with an **unpublished** algorithm. | format only | python-stdnum `in_/pan.py` |
| `GSTIN` | 15 chars: 2-digit state code + the holder's PAN (10) + entity number (1–9, A–Z) + `Z` + check character. Check character = **Luhn mod 36** over `0-9A-Z`. | Luhn mod 36 | python-stdnum `in_/gstin.py` |
| `IFSC` | 11 chars: 4 letters (bank) + `0` + 6 alphanumeric (branch). | format only | RBI NEFT FAQ: https://www.rbi.org.in/Scripts/FAQView.aspx?id=60 |
| `UPI_ID` | `handle-part@psp`, local part letters/digits/`.`/`-`, one `@`, alphanumeric PSP handle. Local part is often a phone number. | format only | integrator docs only; NPCI spec not found (unverified) |
| `VEHICLE_REG` | State code (2 letters) + RTO number (1–2 digits) + series (1–3 letters) + 4 digits; Bharat series `YY BH #### XX` (G.S.R. 594(E), 26 Aug 2021, from search results, unverified). Devanagari plates exist. | format only | — |
| `DATE_OF_BIRTH` | Any date written as a birth date: `DD/MM/YYYY`, `DD-MM-YY`, "12 March 1990", Hindi month names, Devanagari digits. Only labelled when context says it is a birth date. | none | — |

Every ID type must also be found when written with spaces, dashes, dots, Devanagari digits
(०-९) or spoken as words in transcripts. Competitors already claim most of this (section 4).

Later candidates (not v1): voter ID (EPIC), passport, driving licence, bank account number,
16-digit Aadhaar VID, ABHA number. **Decided (P1, 2026-12-19):** bank account number (`BANK_ACCOUNT`) and voter ID
(`VOTER_ID`, EPIC) are in v1.

**Scripts and languages.** v1: Latin (Hinglish first, then Indian English) and Devanagari
(Hindi). Next releases add Indian languages a few at a time (decision D3, 2026-12-23); each needs
its own private test first. First look at how today's tools do on them: section 6.

**Size.** ≤ 150M parameters. Likely base: `jhu-clsp/mmBERT-small` (MIT, 141M as fine-tuned
by others). Note: two competitors already use that exact base (`altslate/indic-pii-redactor-small`,
`CobuildX-AI/cbx-indic-pii-extractor-58M` after vocabulary trimming).

**Latency target (proposal).** Median ≤ 20 ms per message of ≤ 128 tokens on a 4-core
laptop CPU with ONNX int8; p95 ≤ 60 ms. For reference, CobuildX reports 16 ms median for
its 58M model and 73 ms for the 559M Chitragupta (their hardware, unverified by us).

**Licence.** Apache-2.0 for the model, generator code and dev split. Training data sources
must all allow this (section 5).

**Presidio drop-in.** Ship a Presidio `EntityRecognizer` subclass that wraps the model and
returns Presidio's own entity names where they exist, so it can replace or sit beside the
built-in India recognizers.

What Presidio has today (source at tag `2.2.366`, released 27 Oct 2026; the GitHub repo id
now redirects to `data-privacy-stack/presidio`):
https://github.com/data-privacy-stack/presidio/tree/2.2.366/presidio-analyzer/presidio_analyzer/predefined_recognizers/country_specific/india

| Recognizer class | Entity | Added in | Validation |
| --- | --- | --- | --- |
| `InPanRecognizer` | `IN_PAN` | changelog 2.2.34 | regex + context words |
| `InAadhaarRecognizer` | `IN_AADHAAR` | 2.2.353 | Verhoeff, first digit ≥ 2, not a palindrome |
| `InVehicleRegistrationRecognizer` | `IN_VEHICLE_REGISTRATION` | 2.2.353 | regex + district map |
| `InVoterRecognizer` | `IN_VOTER` | 2.2.355 | regex |
| `InPassportRecognizer` | `IN_PASSPORT` | 2.2.355 | regex |
| `InGstinRecognizer` | `IN_GSTIN` | 2.2.361 (first tag with the file) | state code 01–37, PAN shape, 14th char `Z`; **15th check character is only tested as alphanumeric, not computed** |

Gaps worth noting:
- All six are **disabled by default** (`enabled: false` in `conf/default_recognizers.yaml`)
  and registered for language `en` only.
- No IFSC, UPI ID or date-of-birth recognizer. Phone numbers use the generic
  `PhoneRecognizer` (`phonenumbers`, region `IN` is in its default list).
- `PERSON`, `LOCATION`, `DATE_TIME` come from spaCy `en_core_web_lg`, English only. Nothing
  finds Devanagari names or addresses.
- Our recognizer would add `IN_IFSC`, `IN_UPI_ID` (new names) and return `PERSON`, `LOCATION`
  (or `ADDRESS`), `PHONE_NUMBER`, `EMAIL_ADDRESS`, `DATE_TIME` for the rest.
- How cleanly Presidio runs a non-English (`hi`) recognizer without a Hindi spaCy pipeline
  is not yet tested (unverified). Phase 2 must test this.

---

## 3. Metric

**Primary metric.** Entity-level typed micro F1, exact span (label and both character
boundaries must match), on the hidden split.

**Always reported next to it:**
- F1 per entity type and per script slice: Devanagari / Latin-Hinglish / Latin-English / mixed.
- **Recall on high-risk types**, reported separately: `AADHAAR`, `PAN`, `UPI_ID`, `PHONE`,
  `GSTIN`, `DATE_OF_BIRTH` (proposal).
- Character-level redaction recall (type ignored), which is fair to models with other label sets.
- False-alarm rate on messages with no personal data.
- 95% bootstrap interval for every headline number.

**Operating point.** Score threshold chosen on dev only: highest typed F1 subject to dev
high-risk recall ≥ 0.97 (proposal). The same threshold is then applied unchanged to hidden
and public tests. **Decided (P2, 2026-12-19):** recall floor 0.97 on high-risk types.

**Public test sets** (all checked via the HF API on 2026-12-19):

| Set | Id | Licence | Gated | Size | Indian scripts | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| IndicPIIDetX v0.1 | `CobuildX-AI/IndicPIIDetX` | CC-BY-4.0 | no | dev 2,007 / test 8,028 docs, 27 labels | 12 Indian languages, native + romanised + code-mixed | Best fit. Built by a competitor whose models share its labels and part of its text writer (Sarvam-30B): home advantage. Has a canary GUID; must never be in training. |
| IndiaPII-Bench v1.0 | `maskflow-ai/indiapii-bench` | CC-BY-4.0 | no | 2,000 docs, 13,468 spans, 20 positive labels + 5 hard-negative types | English + Hinglish; little Devanagari | Template-generated with a public generator and seed. Labelled hard negatives (e.g. a 12-digit number failing Verhoeff) make precision measurable. |
| Ylemis India-PII Benchmark v1 | `Pranshurs/ylemis-india-pii-benchmark` | CC0-1.0 | no | 10,000 cases, 16 types, 1,756 negatives | 9 languages incl. Hindi, Hinglish | Built by a commercial vendor; its own model tops the table. |
| REDACT | `guneeshv/REDACT-PII-Benchmark` (arXiv 2606.19881) | `other` (REDACT Dataset Terms) | **auto (click-through)** | 13,427 records, 51 types, 25 languages | Hindi only | Not used (P6, 2026-12-19). |
| ai4privacy open-pii-masking-500k | `ai4privacy/open-pii-masking-500k-ai4privacy` | tag `other`, name `cc-by-4.0` | no | — | Hindi, Telugu | Generic PII (no Aadhaar/PAN types seen). Licence wording needs a read (unverified). |

All five are synthetic. None is human-written real-world text. That is why the hidden split
below matters.

**Hidden split plan (private, never published).** Two parts.

*Part A: ≈ 300 hand-checked examples.* No real personal data at any step.
1. **Contexts.** Three sources, kept apart:
   - ≈ 100 written fresh by Kunal (short chats, form notes, LLM prompts in Hinglish and
     Hindi), with slots like `{PERSON}`, `{AADHAAR}`.
   - ≈ 150 written by an LLM from a list of scenarios (bank chat, delivery complaint, rental
     form, job application, LLM prompt asking to "summarise this customer email"). Use a
     **different model family from the one that writes training data**, so style does not
     leak.
   - ≈ 50 sentences from public licensed non-personal text (Sangraha verified Hindi, CC-BY-4.0)
     as background, after dropping any sentence where any detector or regex fires, or that
     names a person.
2. **Values.** All filled by our generator with a **separate seed and separate value pools**
   (held-out name and locality lists that training never sees; IDs random with valid
   checksums). About 15% of the docs carry hard negatives: a 12-digit number that fails
   Verhoeff, a PAN-shaped invoice number, an order ID.
3. **Mix (proposal).** 120 Hinglish (Latin), 100 Hindi (Devanagari), 50 Indian English,
   30 mixed-script; ≈ 15% with no personal data; every v1 type at least 25 times.
4. **Check.** The generator writes the gold spans. Kunal reads every example and fixes span
   boundaries and labels (about 3 hours, estimate). Disagreements with the generator are logged.

Example (invented; every value is fake and checksum-valid only by construction):
`Bhaiya mera refund {UPI_ID: neha.k92@okpay} pe bhej do, order mere naam {PERSON: Neha Kapoor} pe hai.`

*Part B: synthetic held-out templates.* Template families are split by a hash of the
template id: ≈ 20% of families (and the held-out value pools) are reserved for hidden. They
are stored where the agent cannot read them; the training generator never loads them. The
blocking overlap check (13-gram + MinHash, brief 6.5) runs training data against Part A, Part B
and every public set above.

**Risks.**
- 300 examples is small: a type with 25 instances has an F1 interval of roughly ±0.1
  (unverified estimate). Report intervals; do not gate on per-type hidden numbers.
- Synthetic contexts are easier than real ones; scores will be optimistic.
- One annotator (Kunal), so no agreement score (P4, 2026-12-19: no second reviewer for
  now; the model card says "single annotator").
- Name lists use real given names and surnames, paired at random. A random pair can match a
  real person's name. This is the same practice as IndicPIIDetX; it is not personal data
  about anyone, but the card must say how names were made.
- If the agent can see hidden *errors*, it can overfit them. Per brief 6.7 it sees only the
  verdict and headline number.

**Decided (P3, 2026-12-19):** Part A = 300 examples; Kunal writes about 50 contexts, so the
machine-written share grows to about 200 and public background stays about 50.

---

## 4. Competition

### Open models

Downloads = HF API `downloads` (30 days) on 2026-12-19. Params = `safetensors.total` from the
API unless noted. "Our measured score": exact typed F1 and high-risk recall on our public dev suite
(4,500 documents), from `runs/baselines/pii/2026-12-20/table.md`. Hidden-split scores come at Gate 1.

**Indic-specific**

| Model id | Params | Licence | 30-day downloads | Last modified | Claimed coverage | Our measured score |
| --- | --- | --- | --- | --- | --- | --- |
| `LatentAILabs/chitragupta-pii-indic` | 559M | Apache-2.0 | 368 | 2026-11-06 | 18 types incl. Aadhaar, PAN, voter ID, GSTIN, UPI, IFSC, vehicle reg; Hindi, Hinglish + 10 Indian languages + English; XLM-R-large + rule layer | exact F1 0.897, high-risk R 0.979 (dev, 2026-12-20) |
| `altslate/indic-pii-redactor-small` | 141M | Apache-2.0 | 236 | 2026-12-10 | 16 labels incl. Aadhaar (+VID, masked), GSTIN, IFSC, UPI, vehicle reg; English, Hindi, Hinglish; mmBERT-small | exact F1 0.815, high-risk R 0.943 (dev, 2026-12-20) |
| `altslate/indic-pii-redactor-base` | 308M | Apache-2.0 | 245 | 2026-12-10 | same labels, 9 languages | exact F1 0.809, high-risk R 0.965 (dev, 2026-12-20) |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 58M | Apache-2.0 | 175 | 2026-12-07 | 27 labels incl. Aadhaar, PAN, UPI, IFSC, voter ID, vehicle reg, `TAX_ID` (GSTIN/TAN); 12 Indian languages + English, native/romanised/code-mixed | exact F1 0.874, high-risk R 0.965 (dev, 2026-12-20) |
| `CobuildX-AI/cbx-indic-pii-extractor-36M` / `-17M` | 36M / 17M | Apache-2.0 | 171 / 109 | 2026-12-07 | same | 17M: exact F1 0.830, high-risk R 0.955 (dev, 2026-12-20); 36M not scored (between 17M and 58M) |
| `plingampally/meridianpii-hi-v2` (MeridianPII) | 57M | **CC-BY-4.0** | 27 | 2026-07-04 | 17 entity types; Hindi, Hinglish, Indian English; IDs handled by a separate regex+checksum layer; also `meridianpii-te-v1` (Telugu, 8 downloads) | exact F1 0.558, high-risk R 0.372 (dev, 2026-12-20) |
| `rotalabs/sakshi-pii-in` | 237M | Apache-2.0 | 39 | 2026-07-12 | PERSON, ADDRESS, DOB from the model; IDs (Aadhaar, PAN, IFSC, mobile, account) by regex; English, Hindi, Hinglish, Bengali, Tamil; MuRIL base | exact F1 0.399, high-risk R 0.030 (dev, 2026-12-20) |
| `hiteshwadhwani/pii-model-indic-v1` (and `-indicv2`) | 33M | Apache-2.0 | 55 (v2: 43) | 2026-03-18 | Indic PII (card not read) | not scored in v1 (no card read, or under 60 downloads) |
| `akashgenai/indic-pii-redactor-xlmr-large` | 559M | MIT | 36 | 2026-12-12 | not read | not scored in v1 (no card read, or under 60 downloads) |
| `sach3v/indicphi-muril-pii` | 237M | Apache-2.0 | 18 | 2026-09-09 | not read | not scored in v1 (no card read, or under 60 downloads) |
| `OpenMed/OpenMed-PII-Hindi-*` (≈ 20 variants) | 33M–600M | Apache-2.0 | 16–53 each | 2026-03 | Hindi PII, clinical-text bases | not scored in v1 (no card read, or under 60 downloads) |

**Global / multilingual**

| Model id | Params | Licence | 30-day downloads | Last modified | Claimed coverage | Our measured score |
| --- | --- | --- | --- | --- | --- | --- |
| `fastino/gliner2-privacy-filter-PII-multi` | 205M per card (API: 307M) | Apache-2.0 | 224,000 | 2026-12-08 | 42 labels, zero-shot label prompts; 7 European languages; card says non-European scripts "not measured" | exact F1 0.796, high-risk R 0.815 (dev, 2026-12-20) |
| `openai/privacy-filter` | 1.4B total, 50M active (card) | Apache-2.0 | 148,745 | 2026-04-22 | "primarily English" | not scored in v1 (no card read, or under 60 downloads) |
| `urchade/gliner_multi_pii-v1` | ≈ 280M (unverified; not in API) | Apache-2.0 | 105,509 | 2024-04-20 | ~50 zero-shot labels incl. national id, license plate, date of birth; 6 European languages | exact F1 0.700, high-risk R 0.786 (dev, 2026-12-20) |
| `nvidia/gliner-PII` | not in API | other | 17,478 | 2025-12-07 | not read | not scored in v1 (no card read, or under 60 downloads) |
| `Horizon-Labs/pii-redactor-small` / `-base` | 141M / 308M | Apache-2.0 | 1,987 / 1,979 | 2026-11-29 | 19 European languages | small: exact F1 0.535, high-risk R 0.341 (dev, 2026-12-20); base not scored |
| `ai4privacy/llama-ai4privacy-multilingual-categorical-anonymiser-openpii` | 150M | MIT | 1,313 (ONNX copy `onnx-community/...-ONNX`: 22,042) | 2025-03-24 | 8 languages incl. Hindi and Telugu; generic labels (names, email, dates), no Indian IDs | exact F1 0.082, high-risk R 0.154 (dev, 2026-12-20) |
| `iiiorg/piiranha-v1-detect-personal-information` | 278M | **CC-BY-NC-ND-4.0** | 147,538 | 2025-11-01 | European languages | not usable as a base or teacher; score only |
| Presidio 2.2.366, default + 6 India recognizers enabled | rules + spaCy | MIT | n/a (PyPI) | 2026-10-27 | see section 2 | exact F1 0.460, high-risk R 0.789 (dev, 2026-12-20) |

What others already report (their numbers, their scorers, not ours):

| Test | Best reported | ≤ 150M reported | Presidio |
| --- | --- | --- | --- |
| IndicPIIDetX test, 14 shared types, overlap typed F1 | Chitragupta 0.929 | CobuildX-58M 0.925 | 0.332 (2.2.366 with India recognizers) |
| Ylemis benchmark, overlap F1 | Ylemis (closed) 0.987 | — | 0.526 (English default) |
| altslate test (1,954 msgs), char recall | altslate-base 0.995 | altslate-small 0.969 | — |

The global leaders (GLiNER family) score 0.49 on IndicPIIDetX (CobuildX's run of
`knowledgator/gliner-pii-large-v1.0`) and 0.63–0.70 Hindi recall on altslate's test. So the
gap the brief describes is real for the popular models, but the Indic newcomers claim
0.92–0.93 already.

### Paid APIs

| Service | Hindi / Indian languages | Indian ID types | Link |
| --- | --- | --- | --- |
| AWS Comprehend PII | **English and Spanish only** | `IN_AADHAAR`, `IN_NREGA`, `IN_PERMANENT_ACCOUNT_NUMBER`, `IN_VOTER_NUMBER` | https://docs.aws.amazon.com/comprehend/latest/dg/how-pii.html |
| Google Sensitive Data Protection (DLP) | infoTypes not described as language-specific; Hindi not mentioned | `INDIA_AADHAAR_INDIVIDUAL`, `INDIA_GST_INDIVIDUAL`, `INDIA_PAN_INDIVIDUAL`, `INDIA_PASSPORT` | https://docs.cloud.google.com/sensitive-data-protection/docs/infotypes-reference |
| Azure Language PII (API 2026-05-01 GA) | Text PII lists Hindi, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu, Urdu, Assamese. Conversation PII: no Indian language | `INUniqueIdentificationNumber` (Aadhaar), `INPermanentAccount` (PAN) | https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/language-support |

None of the three lists IFSC or UPI IDs. None publishes scores on Hinglish. Scoring them
needs paid accounts; out of scope unless Kunal decides otherwise (no card, decision D1).

---

## 5. Data plan

**Rule: every personal value is generated.** No scraped records, no real IDs.

**Generators (our code, Apache-2.0, written fresh; python-stdnum is LGPL so we read it, not copy it).**
- Aadhaar: random 12 digits, first digit 2–9, Verhoeff check digit; also masked and VID forms.
- PAN: valid shape, real holder-type letters; random 10th letter (no public check algorithm).
- GSTIN: state code + generated PAN + entity char + `Z` + Luhn mod 36 check char.
- IFSC: 4 letters + `0` + 6 alphanumerics. Use made-up bank codes as well as shapes of real
  ones; bank codes are not personal data.
- UPI ID: generated local part (name-like or phone-based) + PSP-style handle.
- Phone: 10-digit mobile starting 6–9 in many groupings and prefixes.
- Vehicle reg: state code + RTO number + series + 4 digits; BH series.
- DOB: many formats, Devanagari digits, Hindi month names.
- Every generator gets a "near miss" mode for hard negatives (e.g. fails Verhoeff).

**Names and addresses.**

| Source | Use | Licence | Status |
| --- | --- | --- | --- |
| Wikidata items for given names and family names (with Hindi labels) | name parts, paired at random | CC0 | candidate (unverified: counts and Hindi label coverage not checked) |
| `ai4bharat/Aksharantar` | romanised ↔ Devanagari spellings of name parts | CC-BY (manual part) / CC0 (mined) | card read |
| All India Pincode Directory (Department of Posts, data.gov.in) | real localities, districts, PIN codes (places, not people) | GODL-India (search results; verify on data.gov.in) | candidate |
| `ai4bharat/naamapadam` | **not for values**: its names are real people in news text | CC0 | avoid as a name source |

House numbers, street names and landmarks are generated.

**Context text (non-personal).**

| Dataset | Use | Licence (HF tag / card) | Note |
| --- | --- | --- | --- |
| `ai4bharat/sangraha` (verified Hindi) | Devanagari background sentences | CC-BY-4.0 | web text: may hold real names/numbers; filter before use |
| `ai4bharat/IndicCorpV2` | Devanagari background | card says CC-0 (no HF tag) | web/news: same filter |
| `LingoIITGN/PHINC`, `LingoIITGN/COMI-LINGUA` | Hinglish style | CC-BY-4.0 | social-media origin: may contain real handles; filter |
| `ai4bharat/samanantar` | — | CC-BY-NC-4.0 | **exclude** (non-commercial) |
| `Abhishekcr448/Hinglish-Everyday-Conversations-1M` | — | MIT tag | **exclude**: per altslate's card, generated with GPT-4o-mini (API terms risk) |
| LLM-written templates (CI, Claude Haiku per brief 6.5) | chats, forms, prompts with slots | our output | logged prompts and outputs |

Filter for all web/social text: drop any sentence where a regex or any baseline detector
finds a name, phone, email, ID or address. Then only our generated values enter slots.

**Synthetic share.** 100% of personal values; ≈ 70% of contexts from LLM templates, ≈ 30%
from filtered public text (proposal). **Decided (P5, 2026-12-19):** 70/30.

**Public sets kept out of training** (all in the blocking overlap check): IndicPIIDetX (dev
and test, plus its canary GUID), IndiaPII-Bench, Ylemis, REDACT (if terms accepted),
ai4privacy test splits.

**Overlap risks.**
- *Template leakage:* hidden-split template families and value pools must never reach the
  training generator. Split by template-family hash; check 13-gram/MinHash before each run.
- *Generator leakage:* if our generators resemble IndiaPII-Bench's public generator, its
  scores will be inflated. Report it, and weight IndicPIIDetX and the hidden split higher.
- *Teacher leakage:* if an LLM that wrote a public benchmark (Sarvam-30B for IndicPIIDetX,
  Qwen for altslate's test) also writes our contexts, scores on that benchmark inflate.
  Do not use those models as writers.
- *REDACT terms* travel with redistribution: never mix REDACT text into any data we publish.

---

## 6. Baseline to beat / target to publish

**Baselines chosen before measuring (Phase 1, our scorer, same splits):**
1. Presidio 2.2.366 with all 6 India recognizers enabled (rules floor).
2. Best open model ≤ 150M on our hidden split: likely `CobuildX-AI/cbx-indic-pii-extractor-58M`
   or `altslate/indic-pii-redactor-small`.
3. Best open model of any size: likely `LatentAILabs/chitragupta-pii-indic`.
4. Most-downloaded global model: `fastino/gliner2-privacy-filter-PII-multi`.

**Measured on the public dev suite, 2026-12-20** (`runs/baselines/pii/2026-12-20/table.md`;
4,500 documents from IndicPIIDetX dev, IndiaPII-Bench and Ylemis; GitHub CPU runner):

| Model | Size | Exact F1 [95% CI] | High-risk recall | False alarm | Devanagari | Hinglish | Weakest label |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `LatentAILabs/chitragupta-pii-indic` | 559M | 0.897 [0.892, 0.902] | 0.979 | 0.197 | 0.863 | 0.852 | ADDRESS 0.66 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 58M | 0.874 [0.868, 0.879] | 0.965 | 0.127 | 0.955 | 0.833 | ADDRESS 0.46 |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 17M | 0.830 [0.824, 0.836] | 0.955 | 0.142 | 0.896 | 0.803 | ADDRESS 0.35 |
| `altslate/indic-pii-redactor-small` | 141M | 0.815 [0.806, 0.824] | 0.943 | 0.234 | 0.730 | 0.865 | VOTER_ID 0.60 |
| `fastino/gliner2-privacy-filter-PII-multi` | 307M | 0.796 [0.788, 0.803] | 0.815 | 0.546 | 0.871 | 0.732 | UPI_ID 0.09 |
| `urchade/gliner_multi_pii-v1` | 289M | 0.700 [0.687, 0.712] | 0.786 | 0.468 | 0.665 | 0.673 | UPI_ID 0.33 |
| `presidio-india` | rules | 0.460 [0.450, 0.469] | 0.789 | 0.602 | 0.558 | 0.288 | ADDRESS 0.00 |

What this says:
- **There is room.** The best model ≤ 150M (CobuildX 58M) reaches 0.874 exact F1 and 0.965
  high-risk recall: below drop condition 1 (0.95 and 0.98) and below our 0.97 recall floor.
  The best of any size (Chitragupta, 559M) reaches 0.897 and 0.979, at 1.6 documents a second on CPU.
- **The gaps are addresses, Hinglish and false alarms.** ADDRESS is the weakest label for both
  CobuildX models (0.36 and 0.46); their Hinglish slice is 0.80 to 0.83; they flag 13 to 14% of messages that have no PII.
- **CobuildX is favoured on one set.** IndicPIIDetX is published by the same team as the CobuildX models (we use its dev split; their models may have trained on its train split).
  On the other two sets the 58M model scores 0.830 (IndiaPII) and 0.975 (Ylemis). Our hidden test removes this advantage.
- **Rules are not enough.** Presidio with the India recognizers on: 0.460 exact F1, 0.789 high-risk recall.
- **Global leaders do not cover Indian IDs well.** GLiNER2 (224k downloads/month) 0.796, GLiNER multi PII 0.700.

So the target stands: on the hidden test, beat CobuildX 58M by 0.02 with non-overlapping intervals
(dev equivalent about 0.894), stay within 0.01 of Chitragupta (dev about 0.887), and reach high-risk recall ≥ 0.97.

**Target to publish (proposal; all on our scorer):**
- Hidden split typed micro F1 ≥ (best ≤ 150M open model) + 0.02, with non-overlapping 95%
  intervals, and ≥ the best model of any size minus 0.01.
- High-risk recall ≥ 0.97 on hidden; no high-risk type below 0.95.
- Devanagari slice F1 no more than 0.05 below the Latin-Hinglish slice.
- False alarms on no-PII messages ≤ 15% (CobuildX-58M reports 19.9% and Chitragupta 53%
  on IndicPIIDetX).
- On IndicPIIDetX test and IndiaPII-Bench: at least equal to the best ≤ 150M model within
  its interval, and ≥ +0.40 F1 over Presidio.
- Median CPU latency ≤ 20 ms per ≤ 128-token message (ONNX int8).
- Ships with a working Presidio recognizer and a test that runs it.

The targets are proposals. The table above is measured on the public test.

**Private test, version 2, measured 2026-12-22** (`runs/hidden/pii/2026-12-22/table.md`; 740 different
messages written and checked by an AI model, 209 of them without personal details; Kunal approved the
spend, USD 2.80). Version 1 (60 messages) was too small and is replaced; do not compare the two.

| Model | Size | Exact F1 [95% CI] | High-risk recall | False alarms [95% CI] | Look-alike codes flagged |
| --- | --- | --- | --- | --- | --- |
| `altslate/indic-pii-redactor-small` | 141M | 0.883 [0.865, 0.900] | 0.992 | 0.344 [0.282, 0.412] | 0.667 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 58M | 0.869 [0.853, 0.885] | 0.941 | 0.287 [0.223, 0.347] | 0.509 |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 17M | 0.832 [0.811, 0.853] | 0.873 | 0.206 [0.149, 0.263] | 0.407 |
| `altslate/indic-pii-redactor-base` | 308M | 0.830 [0.808, 0.851] | 1.000 | 0.455 [0.388, 0.522] | 0.917 |
| `LatentAILabs/chitragupta-pii-indic` | 559M | 0.828 [0.807, 0.846] | 0.990 | 0.464 [0.398, 0.532] | 0.884 |
| Presidio with India recognizers | – | 0.372 [0.349, 0.397] | 0.653 | 0.632 [0.565, 0.695] | 0.787 |

- **The model to beat (≤ 150M) is now altslate small, not CobuildX 58M**, but their intervals overlap, so
  the order of those two is not settled.
- **False alarms are the clearest gap.** None of the 12 models meets the 15% target; the five most accurate
  are at 21% to 46%. About half of the no-PII messages hold a look-alike code, which makes this
  test harder on purpose than ordinary messages.
- **Same-message comparison, 2026-12-23** (`eval/pii/paired.py`; `runs/hidden/pii-paired/`): altslate small minus
  CobuildX 58M is +0.015 exact F1 [-0.007, +0.036], so this test does not separate them on F1. altslate finds more
  high-risk values (+0.051 [+0.030, +0.074]); its false alarms look higher (+0.057, interval just touching 0).
- **For Gate 1.** The interval of a difference is about ±0.022. A rule "lead of at least 0.02 and the interval of the
  difference above 0" therefore needs a measured lead of about 0.022, against about 0.035 for "non-overlapping
  intervals". Proposal: use the first rule. Not decided; Kunal decides at Gate 1.

**Public test by release scope, 2026-12-23** (`eval/pii/scope.py`; `runs/baselines/pii/2026-12-20/scope.md`; no model was
re-run). About a quarter of the public suite (1,153 of 4,500 documents) is in languages outside the first release.

| Model | All | First release (hi, Hinglish, en) | First release, names fixed | Later languages |
| --- | --- | --- | --- | --- |
| Chitragupta (559M) | 0.897 | 0.911 | 0.935 | 0.847 |
| CobuildX 58M | 0.874 | 0.878 | 0.901 | 0.855 |
| altslate small (141M) | 0.815 | 0.896 | 0.896 | 0.439 |

- **IndiaPII's answers have a gap.** Its chat logs never label the customer's name in front of each line (699 names in
  210 documents), so models that mark it lose precision. "Names fixed" ignores those predictions. We report both numbers.
- **False alarms cannot be judged on the public test.** In scope it has 351 documents without personal details but only
  73 different texts (Ylemis: 289 documents, 11 texts). Use the private test (209 different messages). The public false
  alarm column higher up should not be used for a target.
- **Later languages have room:** the best is 0.855 against 0.935 in scope. Each language has only 86 to 176 documents,
  nearly all from the CobuildX team's own set, so this is a first look, not a ranking.
- **"Best" now means any size** (D3). Proposed for Gate 1, replacing the first and last rules of the target list above:
  private test ≥ 0.02 ahead of the best tool of any size, paired on the same messages with the interval above 0; public
  first-release score (names fixed) at least level with the best tool of any size (0.935).

---

## 7. Drop condition

Drop (or pause and open a `needs-kunal` issue) if any of these is true:

1. **No room.** In the Phase 1 baseline, the best open model ≤ 150M already reaches typed
   F1 ≥ 0.95 and high-risk recall ≥ 0.98 on our hidden split, on both script slices.
2. **Cannot win.** After 3 full training runs (about 20 Kaggle GPU-hours in total), our
   model is not ahead of the best ≤ 150M open model by ≥ 0.02 hidden F1 with
   non-overlapping intervals, or its Devanagari slice is below that model's.
3. **No clean data.** We cannot assemble Hinglish and Hindi context text that is both
   licence-clean for Apache-2.0 and free of real personal data after filtering (for
   example, the filter removes so much that < 20k usable contexts remain).
4. **Hidden split not ready.** The 300 hand-checked examples are not done within 3 weeks of
   this card's approval.
5. **Demand check.** At the 90-day review (brief §1), the Indic PII models in the weekly
   market scan still sit below 500 downloads/month in total and ours is no exception;
   then pause the area and spend GPU on the reranker.

**Note for Kunal on crowding.** Between July and December 2026 at least 8 Indic PII models
appeared; four of them are ≤ 150M and were updated in the last 3 weeks (altslate-small,
CobuildX 58M/36M/17M). Two use our likely base model. None has real adoption (top: 368/month).
Our edge would be an independent hidden test and Presidio packaging, not being first. That
should lower this area's Improvement score in the rubric (6.4).
