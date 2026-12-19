# Gate 1 — decisions for Kunal

**Answered 2026-12-19: all as recommended** (Kunal, in the build session). G1 approved;
R1 = A + small C; R2 yes; R3 no; R4 no; P1 yes; P2 yes; P3 = 300 examples, Kunal writes ~50
contexts; P4 = none for now (card says single annotator); P5 yes; P6 no.

Phase 1 so far (2026-12-19): market scan, portfolio scores, and draft discovery cards for the
reranker and PII areas. Before the test sets are built and the baselines scored, these choices
are yours. Each has a recommendation; answer "as recommended" or change any of them.

Full reasoning: `discovery/reranker.md` §3 and §5, `discovery/pii.md` §2, §3 and §5.

## Portfolio

| # | Question | Recommendation |
| --- | --- | --- |
| G1 | Approve the scores: reranker 21, PII 18, Hinglish classifiers 16, romanised LID 15. Reranker and PII go ahead; the other two wait. | Approve. PII is exactly at the 18 threshold because it is crowded; its Phase 1 baseline decides whether it stays. |

## Reranker

| # | Question | Recommendation |
| --- | --- | --- |
| R1 | Hidden test split. A: hold out ~900 MIRACL train queries (hi/bn/te, human labels, cheap, but competitors trained on them). B: fresh synthetic queries judged by an LLM, you check 10%. C: you hand-label ~200 queries. | **A + a small C.** A is the promotion gate (real labels, today). C = about 100 romanised Hinglish queries you write and grade (about 2 hours), because romanised queries are our main edge and no human-written romanised test exists anywhere. |
| R2 | Languages: hi, bn, te (human-labelled data) + mr, ta, gu, kn, ml (distillation and synthetic queries), plus romanised and code-mixed queries. | Approve. |
| R3 | Use Horizon's public distillation data (`Horizon-Labs/multilingual-rerank-distill`, odc-by)? | **No.** Legal, but it is the incumbent's recipe; our model should be independent of it. |
| R4 | Use `ai4bharat/Indic-Rag-Suite` (generated with Llama 3.3; Llama licence conditions)? | **No.** |

## PII

| # | Question | Recommendation |
| --- | --- | --- |
| P1 | Add bank account number and voter ID (EPIC) to the v1 entity list? | **Yes.** Every public Indic PII test and Presidio have them. |
| P2 | Operating point: highest F1 with high-risk recall ≥ 0.97 on dev (Aadhaar, PAN, UPI, phone, GSTIN, DOB)? | **Yes.** Missing an Aadhaar costs more than a false alarm. |
| P3 | Hidden set Part A: 300 examples, you check every one (about 3 hours). How many contexts do you write yourself? | **300 examples; you write about 50 contexts** (Hinglish chats and LLM prompts in your own style), the rest machine-written and then checked by you. |
| P4 | A second reviewer for 50 overlapping examples, to measure agreement? | Your call. Without one, the card says "single annotator". |
| P5 | Context mix for training: ~70% LLM-written templates, ~30% filtered public text. | Approve. |
| P6 | Accept the REDACT benchmark's click-through terms yourself so we can use it as a public test? | **No for now.** Hindi is its only Indian language, it has no Indian ID types, and its terms travel with any redistribution. |

## What happens after your answers

1. Build the public dev suites (reranker: MIRACL reranking, IndicQA, Wikipedia reranking,
   Hinglish bench, Hindi-BEIR subsets, IndicMSMARCO; PII: IndicPIIDetX dev, IndiaPII-Bench,
   Ylemis) with fixed candidate lists and manifests.
2. Write the hidden-split builders. The hidden data goes only to a private HF dataset via a
   GitHub Actions job; it never enters the repo or this laptop's working copy.
3. Score the open alternatives on the dev suites (laptop CPU or GitHub Actions; no GPU needed
   for scoring at this size) → baseline tables in each card.
4. Prepare the PII Part A examples for your hand-check.
5. Gate 1 review: you approve both cards and the test sets together.
