# Discovery: Small cross-encoder reranker for Hindi / Indic / Hinglish search

Date: 2026-12-19 · Status: approved by Kunal 2026-12-23 (issue 3, decision D5); first model to train

Builds on `docs/day_one_checks.md` (licences of Hindi-BEIR, IndicMSMARCO and MIRACL, and the first
competitor list). Every download count below is the `downloads` field (30 days) of
`https://huggingface.co/api/models/<id>`, fetched on 2026-12-19. Anything not checked today is
marked "(unverified)".

---

## 1. Business problem

**Who.** Developers who build search, RAG chat and question answering over Indian-language text:
campus and help-desk bots, document search apps, government-information and legal-aid assistants.
Users type in native script (Devanagari, Bengali, Telugu and others) or in romanised Hindi
("kiraya receipt", "bharat mein kitne rajya hain").

**Why reranking matters.** A RAG pipeline retrieves 20–100 candidates and a cross-encoder re-sorts
them before the LLM sees them. The default rerankers in common stacks are English-only
(`ms-marco-MiniLM-L6-v2`). The good multilingual one (`bge-reranker-v2-m3`, 568M) is too slow for
small CPU deployments, and it handles romanised queries badly (see section 4).

**Evidence (all opened on 2026-12-19).**

| Link | What it shows |
| --- | --- |
| https://arxiv.org/abs/2506.01615 | IndicRAGSuite (AI4Bharat authors). Says Indic RAG is held back by missing retrieval benchmarks and missing large training data. Releases IndicMSMARCO (13 languages). |
| https://arxiv.org/abs/2408.09437 | Hindi-BEIR: a 15-dataset Hindi retrieval benchmark, built because no large Hindi retrieval test existed. |
| https://huggingface.co/datasets/ai4bharat/Indic-Rag-Suite | 21.4M QA rows in 18 Indian languages, built for RAG. Shows demand for Indic RAG tooling. |
| https://github.com/jus-a-dev/Simple_RAG/issues/16 | Open issue (17 Dec 2026): the default reranker is English-only, so "an English-only reranker can undo much of what a multilingual embedder gains". Names Hindi and Devanagari. |
| https://github.com/pesu-dev/ask-pesu/issues/184 | Campus Q&A bot on a 2-CPU-core Space. Compares rerankers, needs Hindi and Kannada, and rules out bge-reranker-v2-m3 as "likely too slow on 2 cores". |
| https://github.com/sipyourdrink-ltd/andantino-community/issues/28 | Document search app: Hindi search plus romanised Hindi (`kiraya` vs `किराया`), to be reported per script. |
| https://github.com/harvatechs/indic-software-index/issues/46 | Request to index open Indian embedding and reranker models for RAG (gap issue, 15 Dec 2026). |
| https://huggingface.co/Horizon-Labs/multilingual-reranker-small | A 141M multilingual reranker gets 167,324 downloads in 30 days. Demand for small CPU rerankers is real. |
| https://docs.cohere.com/docs/rerank | Cohere's newest paid reranker (`rerank-v5.0`) names Hindi as a focus language. Paid vendors see Hindi demand. |

## 2. Requirement

| Item | Requirement |
| --- | --- |
| Type | Cross-encoder. Input: (query, passage) pair. Output: one relevance logit (sigmoid for 0–1). |
| Sizes | Small ≤ 150M parameters. Base ≤ 310M. Natural bases: `jhu-clsp/mmBERT-small` (140.6M as a reranker) and `jhu-clsp/mmBERT-base` (307.5M as a reranker). Both MIT (day-one checks). Param counts come from the safetensors totals of two mmBERT-based rerankers (`altslate/indic-rerank-small`, `Horizon-Labs/multilingual-reranker-base`). |
| Max length | 512 tokens per pair (query + passage), trained at 512. Competitors train at 384 (Horizon, altslate) or 256 (quanfire). |
| Languages, tier 1 (human-labelled train and test) | Hindi (hi), Bengali (bn), Telugu (te). |
| Languages, tier 2 (distillation + synthetic queries; public test exists) | Marathi (mr), Tamil (ta), Gujarati (gu), Kannada (kn), Malayalam (ml). This gives Hindi + 7 more. Odia, Punjabi, Assamese are tested (IndicQA has them) but not targeted. |
| Scripts | Devanagari (hi, mr), Bengali-Assamese (bn), Telugu, Tamil, Gujarati, Kannada, Malayalam, and Latin. |
| Query forms | Native script; fully romanised (Hinglish-style: "upi ka paisa wapas kab aayega"); half romanised / code-mixed (Hindi and English words mixed). Romanised queries must work against native-script passages of the same language. |
| Out of scope (v1) | Cross-language pairs (Hindi query, Bengali passage). Report as a slice only. English is kept as a guard slice, not a target. |
| CPU latency (proposal) | Small: median ≤ 400 ms to rerank 20 candidates of ≤ 256 tokens each, batch 20, 4 threads, ONNX fp32, on the CI CPU runner. That is about 20 ms per pair. Base: ≤ 2.5× the small model. Feasibility not measured yet (unverified); Phase 1 measures mMiniLM (118M) and Horizon small (141M) on the same runner first and the cap is then fixed. |
| Licence | Apache-2.0 weights. Training data must allow it (section 5). |

## 3. Metric

**Primary metric:** nDCG@10 over a fixed candidate list per query (reranking, not retrieval).
Headline = macro average over languages on the dev suite. Slices: per language, per script,
native vs romanised query.

**Operating point:** none (ranking metric). If a score threshold is ever shipped (for RAG
cut-offs), it is chosen on dev only.

**Public test sets (dev = public, published with the model).**

| Set | Repo id | Config / split | Languages | Size (queries) | Licence for evaluation |
| --- | --- | --- | --- | --- | --- |
| MIRACL reranking | `mteb/MIRACLReranking` | `{hi,bn,te}-queries / -qrels / -top_ranked`, split `dev` | hi, bn, te | hi 350, bn 411, te 84 (100 candidates each; human labels) | CC BY-SA 4.0. OK. |
| Wikipedia reranking | `mteb/WikipediaRerankingMultilingual` | `{hi,bn}-*`, split `test` | hi, bn | 1,500 each (9 candidates each) | CC BY-SA 3.0. OK. Easy set (Horizon small scores 0.93–0.97). |
| IndicQA retrieval | `mteb/IndicQARetrieval` | `{as,bn,gu,hi,kn,ml,mr,or,pa,ta,te}-*`, split `test` | 11 Indian languages | 1,517–2,015 per language | Tag says CC0; source IndicQA (`ai4bharat/IndicQA`) is CC BY 4.0. Treat as CC BY 4.0. OK. Retrieval set: we build fixed top-k candidates with BM25 + bge-m3 and freeze them. |
| Hindi-BEIR (subset) | `AIhnIndicRag/Hindi_*` | test/dev splits as listed in day-one checks | hi | varies | Mixed or missing tags (day-one checks). Evaluation only. Skip `mmarco_hindi` and `msmarco_dev_trimmed` (MS MARCO-derived). `Hindi_Miracl` = MIRACL dev, so it duplicates the row above. |
| IndicMSMARCO | `ai4bharat/IndicMSMARCO` | 13 configs, split `train` (it is the benchmark) | as, bn, gu, hi, kn, ml, mr, ne, or, pa, ta, te, ur | ~999 per language, one passage per query | MIT tag, but MS MARCO-derived; MS MARCO terms restrict use to non-commercial research (wording not re-read today, unverified). Evaluation only. Needs a candidate pool built by us. Rows carry `meta` naming Llama-3.1-405B, so translations were model-made then checked (unverified how). |
| Hinglish retrieval bench | `rahul27474/hinglish-retrieval-bench` | `queries-hinglish`, `queries-hindi`, `queries-english`; `qrels-*` split `test` | romanised Hinglish, hi, en | 5,439 Hinglish, 1,813 Hindi, 1,813 English; corpus 3,626 | Apache-2.0. Fully synthetic (Qwen3-14B-AWQ). The only public romanised-query test found. Graded labels (2/1/0). |

Romanised slice for MIRACL: romanise the dev queries with a rule + dictionary romaniser
(Aksharantar / Dakshina) using a fixed seed, as `altslate/indic-rerank-small` did. Note: that
favours any model trained with the same romaniser. A human-typed romanised test is a gap
(see hidden split options).

Check before use: MIRACL Telugu dev has 828 queries but the MTEB reranking version has 84, and
altslate's card says "350 per language". Phase 1 must confirm which Telugu set each published
number used.

**Latency measurement method.** Fixed script in `eval/scorers/`: plain `transformers` and
ONNX Runtime, fp32, `torch.set_num_threads(4)`, on the CI CPU runner (GitHub-hosted Linux; 4 vCPU
for public repos, unverified). Input: 200 fixed queries × 20 candidates, passages cut to 256
tokens, batch = 20. Discard 20 warm-up batches; report median and p95 ms per query and per pair.
Same script, same runner type and same day for every model in the comparison table.

**Hidden split plan — decided 2026-12-19: A + small C** (A is the promotion gate; C is about
100 romanised Hinglish queries written and graded by Kunal, reported as a separate slice).
Original options, for the record: None of the public sets is safe as the gate: MIRACL
train is in bge-reranker-v2-m3's, Horizon's and altslate's training data, and their dev sets
are public. Three options; not picked.

| Option | How it is built | How labels are made | Honesty risks |
| --- | --- | --- | --- |
| A. Held-out MIRACL train queries | Set aside ~15% of MIRACL train topics for hi, bn, te (≈ 900 queries) before any training. Never used by us. Candidates: MIRACL judged passages + top 30 from a fixed retriever. | MIRACL's own human qrels. | Real human labels, cheap, today. But competitors trained on these exact queries, so the comparison is unfair *to us* (they look better). Only 3 languages. Queries are public, so not truly hidden. Fine for our own champion-vs-challenger gate, weak for claims against others. |
| B. Fresh synthetic set from new text | Passages from Indian-language Wikipedia articles created after 2026-06-01 (after competitor release dates) and from `ai4bharat/sangraha`, 8 target languages. Queries (native, romanised, code-mixed) written by a model family not used for our training data (not Haiku). ~150 queries per language, 20 candidates each. | An LLM judge from a third model family grades 0/1/2. Kunal hand-checks a random 10% and the set is accepted only if agreement ≥ 85% (proposal). | Labels are model-made: they may favour LLM-based rerankers (Qwen3) and LLM-taught students. Generator style leaks into queries. Wikipedia text may still sit in pre-training data. Costs API budget (estimate unverified). Must be built and frozen before any training run. |
| C. Hand-labelled set by the owner | Kunal writes ~200 realistic queries (Hindi native + romanised Hinglish; other languages only if he reads them), over candidate pools from BM25 + bge-m3 on Wikipedia / sangraha. Can also use MIRACL `test-b` topics (public queries, no public labels) as query text. | Kunal grades 0/1/2 by hand. | Most honest labels and real typing style. But small (noisy at ±0.02 nDCG), one annotator, covers only languages he reads, pool depends on our retrievers. Takes several hours of his time. No personal data allowed in queries. |

Whatever is chosen: it lives only in the private Kaggle and HF datasets (brief §5), is hashed in
the manifest, and is in the overlap check.

## 4. Competition

Download counts and dates fetched 2026-12-19 from the HF API.

**Open models**

| Model | Params | Licence | 30-day downloads | Last modified | Indian languages | Our measured score |
| --- | --- | --- | --- | --- | --- | --- |
| `BAAI/bge-reranker-v2-m3` | 568M | apache-2.0 | 12,781,177 | 2024-06-24 | yes (multilingual) | macro 0.856, native 0.863, romanised 0.738 (dev, 2026-12-20) |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | 118M | apache-2.0 tag (trained on mMARCO, MS MARCO-derived) | 2,034,167 | 2025-04-15 | tag `hi` | macro 0.822, native 0.820, romanised 0.858 (dev, 2026-12-20) |
| `Alibaba-NLP/gte-multilingual-reranker-base` | 306M | apache-2.0 | 1,710,498 | 2026-11-21 | tag `hi`, 70+ languages | macro 0.833, native 0.831, romanised 0.862 (dev, 2026-12-20) |
| `Qwen/Qwen3-Reranker-0.6B` | 596M | apache-2.0 | 1,058,723 | 2026-04-16 | 100+ languages (card) | macro 0.720, native 0.713, romanised 0.847 (dev, 2026-12-20); scored via its sequence-classification conversion `tomaarsen/Qwen3-Reranker-0.6B-seq-cls`, card's prompt |
| `jinaai/jina-reranker-v3` | 597M | cc-by-nc-4.0 | 750,056 | 2026-08-10 | multilingual | not scored (non-commercial licence; v2 scored as the jina reference) |
| `jinaai/jina-reranker-v2-base-multilingual` | 278M | cc-by-nc-4.0 | 725,981 | 2025-10-21 | multilingual, 1024 tokens | macro 0.841, native 0.853, romanised 0.646 (dev, 2026-12-20, jina-only run `runs/baselines/reranker/2026-12-20-subset`, same suite) |
| `Horizon-Labs/multilingual-reranker-small` | 141M | apache-2.0 | 167,324 | 2026-11-30 | hi, mr, bn, ta, te, ur (card tags) | macro 0.757, native 0.753, romanised 0.831 (dev, 2026-12-20) |
| `jinaai/jina-reranker-v3.5` | 597M | cc-by-nc-4.0 | 21,184 | 2026-07-30 | multilingual | not scored (non-commercial licence) |
| `Horizon-Labs/multilingual-reranker-base` | 308M | apache-2.0 | 1,314 | 2026-11-30 | hi, mr, bn, ta, te, ur | macro 0.773, native 0.768, romanised 0.859 (dev, 2026-12-20) |
| `quanfire-ai/rerank-gov-indic` | 118M | apache-2.0 | 136 | 2026-08-25 | 15 Indian languages, government press releases, 256 tokens | macro 0.724, native 0.724, romanised 0.727 (dev, 2026-12-20) |
| `altslate/indic-rerank-small` | 141M | apache-2.0 | 74 (+309 for its `-GGUF` repo) | 2026-11-26 | hi, bn, te + romanised | macro 0.783, native 0.781, romanised 0.812 (dev, 2026-12-20) |
| `Qwen/Qwen3-Reranker-4B` (teacher candidate, not a size peer) | 4.02B | apache-2.0 | 1,984,558 | 2026-04-16 | 100+ languages | not scored (teacher candidate, not a size peer) |

Also found, too small to matter: `Chaitanya30/maatri-hindi-crossencoder` (no licence, 19),
`ahamad-ai/indicclaimver-fire2026-reranker` (18). Horizon small already has derived models
(`sno-lab/multilingual-reranker-small-int8` 913, `Q-P1NG/multilingual-reranker-small-GGUF` 425).
AI4Bharat, Sarvam and Krutrim publish no reranker (day-one checks).

**Published scores on Indian-language sets (their numbers, not ours; nDCG@10).**

| Source | Set | Model: hi / bn / te |
| --- | --- | --- |
| [Horizon small card](https://huggingface.co/Horizon-Labs/multilingual-reranker-small) | MIRACL, 60 dev queries per language, 100 candidates | Horizon small 0.692 / 0.844 / 0.866; bge-reranker-v2-m3 0.743 / 0.893 / 0.961; Qwen3-Reranker-4B 0.781 / 0.896 / 0.912. Card says MIRACL is in-domain for Horizon (v1.1+) and bge. Its own audit found paraphrase overlap with training: hi 2/60, bn 13/60, te 8/60. |
| same card | WikipediaReranking | Horizon small hi 0.932, bn 0.967; bge hi 0.917, bn 0.964 |
| [altslate card](https://huggingface.co/altslate/indic-rerank-small) | MIRACL dev (`mteb/MIRACLReranking`), native script | altslate 0.696 / 0.819 / 0.924 (avg 0.813); bge-reranker-v2-m3 0.754 / 0.859 / 0.958 (avg 0.857); mMiniLM-L12 0.676 / 0.754 / 0.892 (avg 0.774) |
| same card | same queries, rule-romanised | altslate 0.624 / 0.777 / 0.914 (avg 0.772); bge-reranker-v2-m3 0.483 / 0.503 / 0.695 (avg 0.560); mMiniLM 0.175 / 0.189 / 0.429 (avg 0.264). Card notes the romaniser favours altslate. |
| [quanfire card](https://huggingface.co/quanfire-ai/rerank-gov-indic) | Own cross-lingual press-release set | Recall@1 only (0.118). Not comparable. |
| [Qwen3-Reranker-0.6B card](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B) | MMTEB-R (all languages pooled) | Qwen3-0.6B 66.36; jina v2 63.73; gte-multilingual base 59.44; bge-v2-m3 58.36. No per-Indic number. |
| bge-reranker-v2-m3 card | MIRACL chart (image) | No Indic numbers in text. |

**Paid APIs** (not scored: each needs an account and a card, which decision D1 rules out; listed for context only).

| API | Model ids (from docs) | Hindi | Price | Our measured score |
| --- | --- | --- | --- | --- |
| Cohere Rerank | `rerank-v5.0-pro`, `rerank-v5.0-fast`, `rerank-v4.0-*`, `rerank-v3.5`, `rerank-multilingual-v3.0` | v5.0 names Hindi as a focus language | Not on pricing page; billed per "search unit" (1 query, ≤ 100 docs) | not scored (D1) |
| Voyage | `rerank-2.5`, `rerank-2.5-lite` (current), `rerank-3` listed | "multilingual", Hindi not named | `rerank-2.5` $0.05 / M tokens; `rerank-2.5-lite` $0.02 / M tokens | not scored (D1) |
| Jina API | `jina-reranker-v3.5` (current), `jina-reranker-m0` | multilingual, Hindi not named | not listed on page; new keys get 10M free tokens | not scored (D1) |

Sources: https://docs.cohere.com/docs/rerank, https://cohere.com/pricing,
https://docs.voyageai.com/docs/reranker, https://docs.voyageai.com/docs/pricing, https://jina.ai/reranker/

**What this means.** The lane is not empty. (Note: Horizon small has 167k downloads but only 3 likes, the pattern brief §3 flags as likely automated pulls; its real user base is unknown.) Horizon small (141M, Apache-2.0, mmBERT-small,
167k downloads/month) is the real incumbent at our size and already covers six Indian languages.
altslate is almost exactly plan 10.1 but has no adoption. Day-one checks said no small Indic
reranker had more than 400 downloads/month; that holds for Indic-only models, but Horizon's
general model is the one users actually pick. The clearest open gap is romanised queries:
bge-reranker-v2-m3 drops from 0.857 to 0.560 on them (altslate's numbers), and Horizon publishes
no romanised result.

## 5. Data plan

**Allowed training sources.**

| Source | Repo id | Licence (checked 2026-12-19) | Use |
| --- | --- | --- | --- |
| MIRACL train | `miracl/miracl` (`miracl-v1.0-{hi,bn,te}` train topics + qrels) | apache-2.0 | Human-labelled queries: hi 1,169, bn 1,631, te 3,452 (MIRACL README). Hold some out if hidden option A is chosen. |
| MIRACL corpus | `miracl/miracl-corpus` | apache-2.0 (Wikipedia text, CC BY-SA at source: attribute) | Passages and hard negatives for hi, bn, te. |
| Wikipedia | `wikimedia/wikipedia` | CC BY-SA 3.0 + GFDL | Passages for synthetic queries in mr, ta, gu, kn, ml. Any released data stays CC BY-SA. |
| Sangraha | `ai4bharat/sangraha` | cc-by-4.0 | Non-Wikipedia web passages (news, everyday text). |
| IndicCorp v2 | `ai4bharat/IndicCorpV2` | README says CC-0 for data; no HF licence tag | Passages. Record the README wording in `public_sources.yaml`. |
| Aksharantar | `ai4bharat/Aksharantar` | README: CC-BY (manual part), CC0 (mined part); HF tag just "cc" | Word romanisation pairs for rule-based romanised queries. |
| Dakshina | github.com/google-research-datasets/dakshina | CC BY-SA 4.0 (README) | Romanisation lexicons. |
| ~~Horizon distillation data~~ | `Horizon-Labs/multilingual-rerank-distill` | odc-by | **Not used** (decision R3, 2026-12-19): keeps our model independent of the incumbent's recipe. |
| WebFAQ | `PaDaS-Lab/webfaq` | cc-by-4.0 | Possible real FAQ pairs. Indian-language coverage unverified. |

**Not allowed for training.**
- Any MS MARCO-derived set: `unicamp-dl/mmarco` (card says Apache-2.0, but built from MS MARCO),
  `ai4bharat/MSMARCO-XI`, `ai4bharat/IndicMSMARCO`, `AIhnIndicRag/mmarco_hindi`,
  `AIhnIndicRag/msmarco_dev_trimmed`.
- All test sets in section 3, including the rest of Hindi-BEIR and `mteb/MIRACLReranking`.
- `ai4bharat/samanantar`: cc-by-nc-4.0.
- `ai4bharat/Indic-Rag-Suite`: MIT tag, but generated with Llama 3.3 70B. The Llama licence puts
  conditions on models trained with its outputs (naming rule; not re-read today, unverified).
  Excluded (decision R4, 2026-12-19).
- `rahul27474/hinglish-retrieval-train` (apache-2.0): legal, but made by the same generator as
  the Hinglish bench we test on. Do not train on it while that bench is in the dev suite.
- Outputs of jina rerankers (cc-by-nc-4.0) and of paid APIs (terms not checked; assume no).

**Teacher for distillation.**
- `BAAI/bge-reranker-v2-m3` (apache-2.0, 568M): default. Weak on romanised queries, so score the
  native-script query and give that score to its romanised forms (the altslate method).
- `Qwen/Qwen3-Reranker-4B` (apache-2.0, 4.02B): stronger on Horizon's MIRACL numbers (hi 0.781 vs
  0.743). Throughput on a Kaggle T4 unknown (unverified); test on 1,000 pairs first.
- Not allowed: jina v2 / v3 / v3.5 (non-commercial).

**Synthetic share (proposal).** Claude Haiku, in CI, within the USD 3 per job cap:
- New native-script queries for tier-2 languages over Wikipedia / sangraha passages.
- Romanised and code-mixed rewrites of real queries (MIRACL train) and synthetic ones.
- Mix shown to the model: ~40% native, ~45% fully romanised, ~15% half romanised (altslate used
  35/50/15). Rule-based romanisation (Aksharantar/Dakshina) covers part of the romanised share so
  the model does not learn one generator's spelling only.
- Synthetic queries ≤ 60% of all training queries; real MIRACL queries stay ≥ 40% of hi/bn/te.
- Cost per job not estimated yet (unverified).

**Overlap risks.**
- MIRACL dev is inside Hindi-BEIR (`Hindi_Miracl`) and is `mteb/MIRACLReranking`. Train only on
  MIRACL train. altslate found one Hindi train query identical to a dev query.
- Exact matching is not enough: Horizon's audit found paraphrase-level overlap between MIRACL
  train and dev (bn 13/60, te 8/60). The overlap check needs near-duplicate matching
  (13-gram / MinHash plus an embedding check) on queries and on (query, positive passage) pairs.
- Same Wikipedia passages appear in MIRACL, IndicQA and WikipediaReranking corpora. Remove from
  synthetic-query generation every passage that appears in any test corpus.
- Hidden option B: training synthetic data must use a different generator than the hidden set.
- No synthetic data built from hidden-split errors (brief §6.5).
- The teacher (bge-reranker-v2-m3) was trained on MIRACL train; that is fine for training but
  means teacher scores on MIRACL dev are partly in-domain.

## 6. Baseline to beat / target to publish

Proposals only. All numbers are recomputed by our scorer in Phase 1 before they are fixed in
`goals.yaml`.

**Baselines (best open models, by size).**
- ≤ 150M: best of Horizon small, altslate, mMiniLM-L12, quanfire on our dev suite.
- ≤ 310M: best of Horizon base, gte-multilingual-reranker-base, jina v2 (score only).
- Reference: bge-reranker-v2-m3 (568M) and Qwen3-Reranker-0.6B.

**Measured on the public dev suite, 2026-12-20** (`runs/baselines/reranker/2026-12-20/table.md`;
5,283 queries, nDCG@10, Kaggle T4 GPU). "Romanised" is one public set today (rahul27474 Hinglish
bench); Kunal's hidden Hinglish queries add a second.

| Model | Size | Macro | Native | Romanised | MIRACL hi | IndicQA (11 langs) |
| --- | --- | --- | --- | --- | --- | --- |
| `BAAI/bge-reranker-v2-m3` | 568M | 0.856 | 0.863 | 0.738 | 0.757 | 0.853 |
| `jinaai/jina-reranker-v2-base-multilingual` (non-commercial licence; separate run, same suite) | 278M | 0.841 | 0.853 | 0.646 | 0.705 | 0.848 |
| `Alibaba-NLP/gte-multilingual-reranker-base` | 306M | 0.833 | 0.831 | 0.862 | 0.714 | 0.822 |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | 118M | 0.822 | 0.820 | 0.858 | 0.678 | 0.810 |
| `altslate/indic-rerank-small` | 141M | 0.783 | 0.781 | 0.812 | 0.696 | 0.759 |
| `Horizon-Labs/multilingual-reranker-base` | 308M | 0.773 | 0.768 | 0.859 | 0.725 | 0.722 |
| `Horizon-Labs/multilingual-reranker-small` | 141M | 0.757 | 0.753 | 0.831 | 0.695 | 0.716 |
| `tomaarsen/Qwen3-Reranker-0.6B-seq-cls` | 596M | 0.720 | 0.713 | 0.847 | 0.734 | 0.646 |
| `first-stage` | BM25 | 0.654 | 0.664 | 0.479 | 0.514 | 0.681 |

What this says:
- **Headroom exists.** The best ≤ 150M model is mMiniLM-L12 (118M) at 0.822 macro, 0.043 below
  bge-reranker-v2-m3 on native script. Horizon small, the most-downloaded small Indic-capable model,
  is 0.110 below bge on native script, so drop condition 1 is not met.
- **The incumbent small models are not the best small models.** mMiniLM-L12 beats Horizon small
  (0.757) and altslate (0.783). Caveat: mMiniLM was trained on mMARCO
  (MS MARCO-derived), so its licence for commercial use is unclear even though the repo says apache-2.0.
- **Romanised queries are bge's weak spot** (0.738 vs 0.862 for gte and 0.858 for mMiniLM). Small models are
  already fine on this one public set, so a romanised win must be shown on the hidden Hinglish set too.
- **MIRACL Hindi is the hardest slice for most models** (best 0.757, bge); Qwen3 is the exception (weakest on IndicQA).

**Targets with today's numbers (small, ≤ 150M):** macro ≥ 0.842 (mMiniLM + 0.02); romanised ≥ 0.908
(mMiniLM + 0.05); native ≥ 0.833 (bge − 0.03); romanised ≥ 0.838 (bge + 0.10, already implied).
**Base (≤ 310M):** macro ≥ 0.853 (gte + 0.02; 0.861 if jina v2 counts, but its licence is non-commercial) and native ≥ 0.853.
jina v2 is the weakest on romanised queries (0.646), below bge.

**Private test, measured 2026-12-22** (`runs/hidden/reranker/2026-12-22/table.md`; nDCG@10, GitHub CPU
runners; 178 Hindi, 260 Bengali and 524 Telugu held-out MIRACL questions, plus 119 romanised Hindi
questions written by an AI model). "Average" gives the four groups equal weight.

| Model | Size | Average [95% CI] | Hindi | Bengali | Telugu | Romanised Hindi |
| --- | --- | --- | --- | --- | --- | --- |
| `altslate/indic-rerank-small` | 141M | 0.863 [0.847, 0.879] | 0.799 | 0.911 | 0.958 | 0.784 |
| `BAAI/bge-reranker-v2-m3` | 568M | 0.844 [0.827, 0.861] | 0.819 | 0.915 | 0.963 | 0.681 |
| `jinaai/jina-reranker-v2-base-multilingual` (non-commercial licence) | 278M | 0.844 [0.826, 0.862] | 0.872 | 0.958 | 0.973 | 0.573 |
| `Horizon-Labs/multilingual-reranker-base` | 308M | 0.828 [0.810, 0.845] | 0.806 | 0.880 | 0.922 | 0.701 |
| `Alibaba-NLP/gte-multilingual-reranker-base` (separate run, 2026-12-23) | 306M | 0.825 [0.809, 0.841] | 0.856 | 0.901 | 0.966 | 0.576 |
| `Horizon-Labs/multilingual-reranker-small` | 141M | 0.804 [0.786, 0.822] | 0.802 | 0.849 | 0.911 | 0.654 |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | 118M | 0.760 [0.742, 0.779] | 0.767 | 0.862 | 0.920 | 0.493 |

**altslate small against bge on the same 1,081 private questions, 2026-12-23**
(`runs/hidden/reranker-paired/2026-12-23-indic-rerank-small-vs-bge-reranker-v2-m3/table.md`): altslate leads the average by
+0.019 [+0.004, +0.033]. All of that lead comes from romanised Hindi (+0.103 [+0.050, +0.157]). On Hindi in Devanagari it is
behind bge (-0.020 [-0.037, -0.003]); Bengali and Telugu show no difference.

- **The small model to beat differs between the two tests.** On the private test it is altslate (0.863); on the
  public test it was mMiniLM (0.822, against 0.783 for altslate). The two tests cover different languages and
  question styles, so a win has to be shown on both.
- **The public romanised test looks too easy.** mMiniLM scores 0.858 there but 0.493 on the private romanised
  questions, below plain keyword search on the Devanagari originals (0.546). Do not rely on the public set
  alone for a romanised claim.
- **altslate already does what target 5 asks:** it is 0.103 above bge on romanised questions (0.784 against
  0.681; 119 questions, standard error about 0.03 each). Its romanised score is only 0.014 below its score on the same
  questions in Devanagari (0.798), so little is left to gain there without better Hindi overall.
- **The native-script groups may favour existing models.** They are MIRACL training questions; bge's,
  Horizon's and altslate's training data include MIRACL train (section 3).

**Label check of the public test, 2026-12-23** (`eval/reranker/examples.py`; CI run 51262271324):
- The public romanised set (rahul27474) has 7.7 relevant passages among 20 candidates on average (IndicQA has 1), so it
  barely separates models. Report it, but do not use it as evidence for a romanised claim.
- MIRACL's labels have gaps: in a sample of 8 Hindi questions, one (dev_query197, Sambhar Lake) marks a passage that states the
  answer as not relevant. This hits all models; the private native-script groups come from the same collection.
- Identical passages with two different labels: 2 questions of 5,283 (Wikipedia, Hindi). Not a problem.

**Proposed for the review** (`docs/reranker_review.md`), replacing targets 1, 2 and 5 below if Kunal approves: private average
≥ 0.02 ahead of altslate small, paired on the same questions with the interval above 0; public macro ≥ 0.02 ahead of
mMiniLM (0.842); private romanised not behind altslate small. The paired reranker comparison (task P2-01) must exist first.

**Target to publish, small (≤ 150M).**
1. Beat the best ≤ 150M model by ≥ 0.02 nDCG@10 on the dev macro average (all languages).
2. Beat it by ≥ 0.05 on the romanised-query slice.
3. No language slice more than 0.01 below that model.
4. Within 0.03 of bge-reranker-v2-m3 on the native-script average, at ≤ 1/4 of its size
   (141M / 568M ≈ 0.25). For scale: altslate is 0.044 below bge on MIRACL native today
   (0.813 vs 0.857), Horizon small is 0.051 below on Hindi.
5. Beat bge-reranker-v2-m3 on the romanised slice by ≥ 0.10.
6. Hidden split: at least half of the dev gain over the best ≤ 150M model holds.
7. Meets the latency cap in section 2.

**Target to publish, base (≤ 310M).** Beat the best ≤ 310M model by ≥ 0.02 on the dev macro
average, and match bge-reranker-v2-m3 (within 0.01) on native script at about half its size.

## 7. Drop condition

Stop the area (or narrow it) if any of these happen:
1. **No headroom.** Phase 1 shows Horizon small within 0.02 of bge-reranker-v2-m3 on every
   Indian-language slice, including romanised queries. Then a better small model cannot show a
   clear win.
2. **No win after budget.** After 3 supervised training runs or 60 Kaggle GPU hours (proposal),
   the small model does not beat the best ≤ 150M model by ≥ 0.01 on both dev and hidden.
3. **Only one slice wins.** The model wins only on the romanised slice and loses on native script
   by > 0.01. Then narrow to a "Hinglish/romanised query" model, not a general Indic one, or drop.
4. **Data licence.** No licence-clean source can give tier-2 languages real or well-judged
   training signal. Then cut scope to hi/bn/te + romanised; if that is no better than altslate,
   drop.
5. **Adoption.** 90 days after public release: < 100 downloads/month, no derived models and no
   dependent GitHub repos (brief §1 success rule). Stop new work on this area.
