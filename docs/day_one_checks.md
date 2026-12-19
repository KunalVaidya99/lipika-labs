# Day-one checks (brief section 14)

Checked 2026-12-19 by Claude Code from public docs and the public Hugging Face API. Nothing was
signed into or created. Items marked "test" still need a live check once accounts exist.

## 1. mmBERT ids and licences

| Model | Licence | Downloads (HF API, 30 days) | Last modified |
| --- | --- | --- | --- |
| `jhu-clsp/mmBERT-small` | MIT | 54,992 | 2025-10-17 |
| `jhu-clsp/mmBERT-base` | MIT | 327,539 | 2025-10-07 |

Both ids are correct and both licences allow Apache-2.0 derived releases.

## 2. Kaggle: fully scripted kernel runs

- **Mechanics: supported.** `kaggle kernels push` uploads and runs a kernel (with
  `--accelerator`, e.g. `NvidiaTeslaT4`, and a time limit); `kernels status` and
  `kernels output` poll and fetch. Kernels are private by default (`is_private: true`).
  Source: https://github.com/Kaggle/kaggle-api/blob/main/docs/kernels.md and
  `docs/kernels_metadata.md`.
- **Terms: silent on API/CI job submission** (no ban found). The rules that matter
  (https://www.kaggle.com/terms, https://www.kaggle.com/aup, both dated 22 Jun 2025):
  - use must be "internal, personal, non-commercial", and not "for the benefit of any third
    party". Lipika Labs is unpaid and open, but releasing models *for others to use* sits close
    to the third-party wording. **Ambiguous → Kunal's call (9.4-style).**
  - one account per person; no shared or bot accounts. So the Kaggle account is Kunal's
    personal one, and only one.
  - no "abuse" of GPU resources (https://www.kaggle.com/docs/notebooks).
- **Quota:** "30 hours or sometimes higher" per week
  (https://www.kaggle.com/docs/efficient-gpu-usage); 12 h per GPU session; 20 GB output.
  Reset time is not documented now (old staff post: Saturday 00:00 UTC). Check the quota shown
  in account settings.
- **Private dataset attach:** `dataset_sources` takes `owner/slug`; UI docs say any dataset you
  can access. Not stated for the API. **Test once** with a tiny private dataset.
- **Recommendation:** brief already says "if unclear, use Modal/HF Jobs". It is unclear on the
  commercial/third-party point, so plan Modal first for anything that will be published, and
  use Kaggle only if Kunal reads the terms and is comfortable.

## 3. Claude Code scheduled tasks (routines)

Source: https://code.claude.com/docs/en/routines and
https://code.claude.com/docs/en/cloud-environments

- **Network:** each task uses a cloud environment with access level None / Limited / Full.
  Default is Limited with package managers and GitHub allowed. `huggingface.co`, `arxiv.org`,
  `kaggle.com` are **not** on the default list; add them under "Allowed domains" (`*.` prefix
  matches subdomains).
- **Branches:** the agent pushes to `claude/` branches by default, but the proxy **does not
  restrict which branch a push updates**. Only GitHub branch protection / rulesets stop a push
  to `main`. → Branch protection is mandatory (see the blocker in `phase0_setup.md`).
- **Issues and PRs:** `gh issue` / `gh pr` fail (GraphQL is blocked), but the REST API works:
  `gh api repos/<org>/lipika-labs/issues -f title=... -f body=... -f 'labels[]=needs-kunal'`.
  PROGRAM.md must use that form for escalation.
- **Secrets:** environment variables are visible to anyone using the environment. Keep the
  environment empty (Gate 0). "Network secrets" exist but the agent must hold none.
- **Schedule:** minimum interval one hour; available on Max as a research preview; runs use
  subscription usage. Twice daily is well within limits.

## 4. Licences of Hindi-BEIR, IndicMSMARCO, MIRACL

| Dataset | Real id | Licence | Train data? | Verdict |
| --- | --- | --- | --- | --- |
| Hindi-BEIR (arXiv 2408.09437) | HF collection by `ArkaAcharya`; 13 sets under `AIhnIndicRag/*` (paper says 15; MLDR, IndicQA, WikipediaRetrieval not in it) | Mixed or missing: Fever cc-by-sa-4.0; most a bare "cc" tag; Arguana, Fiqa, Trec_Covid none | Only Hindi_cc_news has train qrels; rest test/dev only | **Evaluation only.** mmarco_hindi is MS MARCO-derived (non-commercial research terms). |
| IndicMSMARCO (arXiv 2506.01615) | `ai4bharat/IndicMSMARCO` | MIT tag | Split named "train" but it is 1,000 hand-translated MS MARCO *dev* queries per language: a benchmark | **Evaluation only.** MIT tag cannot override MS MARCO's terms. Its training companion `ai4bharat/MSMARCO-XI` (≈11.45M rows) has no licence and is MS MARCO-derived: **do not train on it** for an Apache-2.0 release. |
| MIRACL | `miracl/miracl`, `miracl/miracl-corpus` | apache-2.0 (corpus is Wikipedia, CC BY-SA at source: attribute) | hi, bn, te have train + dev qrels | **Cleanest training source.** |

Consequence for 10.1's data plan: training data = MIRACL train + distillation + synthetic
Hinglish queries; Hindi-BEIR and IndicMSMARCO are public *test* sets only, and must be in
the overlap check. Note MIRACL dev is also used inside Hindi-BEIR (Hindi_Miracl).

## 5. What already exists (reranking, PII, LID)

AI4Bharat, Sarvam and Krutrim publish **no** Indic reranker and **no** PII model
(AI4Bharat has only general `IndicNER`; Krutrim has an embedder, `Vyakyarth`, custom licence).
But small third-party models appeared in 2026, so the brief's "no small model found"
(section 1) is now **out of date**:

**Rerankers**

| Model | Size | Licence | 30-day downloads | Modified | Note |
| --- | --- | --- | --- | --- | --- |
| `altslate/indic-rerank-small` | 141M | apache-2.0 | 74 | 2026-11-26 | mmBERT-small, distilled from bge-reranker-v2-m3, MIRACL, hi/bn/te/en + romanised queries. **Almost exactly plan 10.1.** |
| `quanfire-ai/rerank-gov-indic` | 118M | apache-2.0 | 140 | 2026-08-25 | multilingual-e5-small base |
| `BAAI/bge-reranker-v2-m3` | 568M | apache-2.0 | 12.76M | 2024-06-24 | General baseline / teacher |

`jinaai/jina-reranker-v2/v3` are cc-by-nc-4.0: usable as a scored competitor, **not** as a
distillation teacher.

**PII**

| Model | Size | Licence | 30-day downloads | Modified |
| --- | --- | --- | --- | --- |
| `LatentAILabs/chitragupta-pii-indic` | 559M | apache-2.0 | 368 | 2026-11-06 |
| `altslate/indic-pii-redactor-small` / `-base` | 141M / 308M | apache-2.0 | 288 / 285 | 2026-12-10 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` (+36M, 17M) | 58M | apache-2.0 | 190 | 2026-12-07 |
| others (`hiteshwadhwani`, `akashgenai`, `sach3v`, `OpenMed-PII-Hindi-*`) | 33M–568M | apache/MIT | < 60 each | 2026 |

All claim Aadhaar/PAN/Hinglish coverage; none has real adoption yet (top: 368/month).

**REDACT (arXiv 2606.19881):** exists (EMNLP 2026 Industry). 25 languages, but **Hindi is the
only Indian language**; no Aadhaar/PAN-specific types seen. Data under custom "REDACT Dataset
Terms" (defensive PII training allowed; terms travel with redistribution): fine as a public
test, do not mix into an Apache-2.0 data release.

**IndicLID:** `AI4Bharat/IndicLID` (HF `ai4bharat/IndicLID-FTN/-FTR/-BERT`). README says MIT
(no licence file detected). Handles romanised text (21 roman-script classes). Release v1.0
2023; last commit 2025-12-02. Covers the LID area well → that area likely scores low on
Improvement.

## What this changes (for Kunal)

1. **Correction (2026-12-19, Phase 1):** the "< 400/month" point holds only for models built
   *only* for Indian languages. `Horizon-Labs/multilingual-reranker-small` (141M, mmBERT-small,
   Apache-2.0, covers hi/mr/bn/ta/te/ur) has 167,324 downloads/month (3 likes) and is the real
   incumbent at our size. See `discovery/reranker.md` §4.
2. **The lane is still open on adoption, not on existence.** Small Indic rerankers and PII
   models exist, but none has > 400 downloads/month. Success now depends on beating them on a
   public test *and* better packaging/distribution, not on being first. Phase 1 discovery
   cards must score these models, especially `altslate/indic-rerank-small`.
3. **Kaggle's non-commercial / third-party wording** is ambiguous for public releases.
   Default to Modal / HF Jobs unless you decide otherwise.
4. **Branch protection is required** (the scheduled-task proxy does not limit pushes to
   `claude/` branches). On a free org that means a public repo.
