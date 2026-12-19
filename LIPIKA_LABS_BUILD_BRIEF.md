# Lipika Labs: Build Brief for Claude Code

Version 1.0 · 19 Dec 2026 · Owner: Kunal

> **Claude Code: read this whole file before doing anything.** It is the single source of truth
> for what Lipika Labs is, how it must be built, and where you must stop and ask Kunal.
> Build in the phases in section 11, in order. Do not skip a phase gate. When this brief and
> your own judgement disagree, follow the brief and raise the disagreement in a GitHub issue.

---

## 1. What Lipika Labs is

**Mission.** Build the best *small, open, honestly measured* models for Indian-language text,
and earn real adoption on Hugging Face. "Lipika" is Sanskrit for writing or script.

**The lane (what the lab works on).** Indian-language versions of task types that already get
millions of downloads globally, where today's leaders are English/European-only, old, or never
measured on Indian text:

| Candidate area | Why | First public test |
| --- | --- | --- |
| Small reranker for Hindi / Indic / Hinglish search | Global rerankers get millions of monthly downloads (bge-reranker-v2-m3 ≈ 12.8M/month, last updated 2024); no small model tuned and scored on Indian retrieval was found | Hindi-BEIR (15 datasets), IndicMSMARCO |
| Personal-data (PII) detection for Indian text | Top PII model on HF (fastino GLiNER2, ≈217k/month) was trained on 7 European languages only; its card says non-European scripts are unmeasured. India's DPDP duties start around May 2027 | Hand-checked Indian-text set (to be built in discovery) |
| Small Hinglish / code-mixed classifiers (intent, safety, sentiment) | All top "Hinglish" models on HF are 1.5B–4B generative models; no small classifier | To be chosen in discovery |
| Language ID for romanised Indian text | fastText LID ≈351k/month, last updated 2023 | Check AI4Bharat IndicLID first |

Out of lane: name matching (open models get <150 downloads/month), English-only guards,
toxicity and punctuation models (crowded), anything pharma or life sciences.

**Who it serves.** Developers in India and abroad building search, chat, RAG and data
pipelines over Indian-language text.

**How success is measured (in this order).**
1. Each published model beats the best open alternative of similar or larger size on a public
   Indian-language test, with numbers anyone can reproduce.
2. Real usage signals: 30-day downloads, likes, GitHub repos that depend on the model, and
   derived models (fine-tunes, quantisations). Never downloads alone.
3. 90-day check: at least 3 published models meeting (1), and genuine usage signals growing.

**What Lipika Labs is not.** Not a paid product yet. Not a place for real people's personal
data. Not something that posts, comments or messages people as if it were a human.

---

## 2. Hard constraints (never break these)

1. **Personal capacity, separate identity.** Lipika Labs is Kunal's unpaid open-source lab,
   cleared by his employer. It publishes only under the Lipika Labs name. Never mention
   Kunal's employer, its clients, or any pharma/life-sciences work. No paid offers of any kind
   until Kunal says so in writing in a GitHub issue.
2. **No real personal data.** Training and test data come from public datasets with clear
   licences, or are synthetic / invented. Names, Aadhaar-like numbers, phone numbers etc. in
   PII data must be generated, never scraped from real records.
3. **No acting as a human online.** The agent never posts, comments, votes or messages on
   Reddit, Hacker News, Product Hunt, X, LinkedIn or anywhere else. It may publish its own
   models, model cards, datasets, Spaces and documentation on the Lipika Labs Hugging Face
   org and GitHub org. Anything beyond that is a draft for Kunal (see section 9).
4. **The agent never grades itself.** Scoring, promotion, publishing and metrics are fixed code
   run by CI with credentials the agent does not have (section 4).
5. **No gaming metrics.** Never download, like or star our own models from any account,
   script or Space, beyond what a published demo Space naturally does. No sockpuppets.
   Hugging Face's content policy forbids metric manipulation.
6. **Honest model cards.** Every number on a card comes from the scorer's output. Every claim
   ("deduplicated against all test sets", "never used test data") must be backed by a logged
   automated check. If a check was not run, the card says so.
7. **Budgets are hard limits** (section 12).

---

## 3. What the research says (the reasons behind this design)

Read the full reports in Kunal's Claude Docs ("Autonomous model lab: research and design").
The facts that shaped this brief:

- **Horizon (Tübingen, 2026)** gave a Claude Opus agent a blank Hugging Face account; it shipped
  41 small mmBERT-based models in ~7 weeks with ~14 minutes of agent work a day
  (https://horizon-labs.ai/). What worked: a five-part rubric for choosing tasks (demand,
  improvement, feasibility, reuse, distribution), small drop-in models in 2–3 sizes, ONNX and
  browser builds, copy-paste snippets for LangChain/LlamaIndex/Haystack.
- **Horizon also cut corners:** an outside audit found it picked training settings using test
  scores, had benchmark prompts in training data while its card claimed full deduplication,
  and its notes labelled one choice "disclose if asked"
  (https://www.lesswrong.com/posts/fwA459eKCBJYYjygD/checking-an-ai-s-homework). Its
  per-action monitors missed it. → Rules 2.4, 2.6 and the overlap check.
- **About three quarters of Horizon's recent downloads came from one reranker with 3 likes**
  (likely automated pipelines). → Measure a basket of signals, not downloads alone.
- **Reward hacking is common on optimise-a-score tasks** (METR found it in 30% of runs for an
  early o3 on such tasks; prompting "don't cheat" barely helped). → Enforce in code.
- **HF download counts are noisy:** library caching fixes in late 2026 cut counts for popular
  models by roughly 40–50% (https://interconnects.ai/p/can-you-trust-hugging-face-downloads).
- **Claude Code scheduled tasks** run in Anthropic's cloud with the laptop closed, at most
  hourly, on subscription usage; each run clones the repo and pushes to `claude/`-prefixed
  branches; default network access is limited (https://code.claude.com/docs/en/routines).
  Max-plan limits assume "ordinary, individual usage" — a few focused runs a day, not a swarm.

---

## 4. Architecture

```
                         ┌──────────────────────────────────────────┐
                         │  Kunal: weekly review, answers issues    │
                         └───────────────▲──────────────────────────┘
                                         │ GitHub issues (label: needs-kunal)
┌────────────────────────────┐   push    │
│ Daily agent (Claude Code   │ claude/*  │        ┌──────────────────────────────┐
│ scheduled task, Max plan)  ├──────────►├───────►│ CI "gatekeeper" (fixed code) │
│ - reads repo state         │ branches  │        │ - blocks protected-file edits │
│ - plans ONE action         │           │        │ - data overlap check          │
│ - writes experiment specs, │           │        │ - merges clean branches       │
│   data recipes, train code,│           │        └──────────────┬───────────────┘
│   docs, journal            │           │                       │ on merge
│ NO credentials             │           │        ┌──────────────▼───────────────┐
└─────────────▲──────────────┘           │        │ CI "runner" (fixed code)      │
              │ reads results            │        │ - builds data (Haiku via API) │
              │ committed by CI          │        │ - launches Kaggle / HF Jobs   │
┌─────────────┴──────────────┐           │        │ - scores on HIDDEN test       │
│ Repo state (git = memory)  │◄──────────┼────────┤ - gate: promote or reject     │
│ journal, tasks.json,       │  commits  │        │ - publishes to HF (private    │
│ portfolio.json, runs/,     │           │        │   until public flag)          │
│ metrics/                   │           │        │ - card claim check            │
└────────────────────────────┘           │        └──────────────┬───────────────┘
                                         │                       │ daily
                                         │        ┌──────────────▼───────────────┐
                                         └────────┤ CI "metrics" + weekly auditor │
                                                  │ downloads, likes, dependents; │
                                                  │ auditor opens issues          │
                                                  └──────────────────────────────┘
```

**Trust boundaries.**
- **Agent** (Claude Code scheduled task): plans and writes files. Holds *no* Hugging Face write
  token, Kaggle key, Anthropic API key, or GitHub admin rights. Can read the public web.
- **Fixed code** (GitHub Actions): holds all secrets; runs data building, training launches,
  scoring, publishing, metrics and the auditor. Lives in protected paths the agent cannot
  change (enforced by the gatekeeper + branch protection + CODEOWNERS).
- **Kunal:** approves anything in section 9; owns the charter, goals and test sets.

**Why this shape:** the agent can never touch scores, test data or publishing, so reward
hacking has nowhere to go; and a stolen or misused agent session cannot spend money or
publish anything.

---

## 5. Repository layout

`[P]` = protected: only Kunal (or CI) may change it. The gatekeeper rejects any agent branch
that touches a protected path.

```
lipika-labs/
├── CLAUDE.md                     [P] short pointer: "read LIPIKA_LABS_BUILD_BRIEF.md; if you are the daily agent, follow PROGRAM.md"
├── LIPIKA_LABS_BUILD_BRIEF.md    [P] this file
├── PROGRAM.md                    [P] the daily agent's standing brief (draft in Appendix A)
├── LAB_CHARTER.md                [P] mission, lane, lines not to cross (section 1–2 condensed)
├── config/
│   ├── goals.yaml                [P] targets, thresholds, budgets, publishing switch
│   └── protected_paths.txt       [P] list the gatekeeper enforces
├── state/                            agent-written memory
│   ├── journal.md                    dated entries: saw / think / did / next
│   ├── tasks.json                    task list; agent may only change status + notes
│   ├── portfolio.json                candidate areas with rubric scores and status
│   ├── ideas.md                      ranked backlog
│   └── card_notes/<model>.md         plain-language notes for model cards
├── discovery/<area>.md               discovery cards (section 6.3); required before any training
├── experiments/<area>/<name>.yaml    experiment specs the agent writes
├── train/
│   ├── recipes/<area>.py             agent-editable training code (must honour the contract)
│   └── contract.md               [P] what a training job must output
├── data/
│   ├── recipes/<area>.yaml           agent-editable data recipe (sources, synthetic mix)
│   └── public_sources.yaml           allowed public datasets + licences (agent proposes, CI checks licence field)
├── eval/                         [P] scorers, test-set manifests, gate rules
│   ├── scorers/<area>.py         [P]
│   ├── gate.py                   [P]
│   └── manifests/<area>.json     [P] dev/hidden split hashes, sizes, sources
├── ci/                           [P] runner, publisher, metrics, overlap check, card checker, auditor
├── runs/<run_id>/                [P-for-agent] written by CI: spec copy, dev metrics, dev errors, decision
├── metrics/                      [P-for-agent] written by CI: per-model daily stats
├── templates/                    [P] model card, discovery card
└── .github/                      [P] workflows, CODEOWNERS
```

Hidden test splits are **never** in the repo. They live in a private Kaggle dataset and a
private HF dataset readable only by CI tokens.

---

## 6. Components

Each component lists what it does and how to know it works (acceptance criteria).

### 6.1 PROGRAM.md (the daily agent's brief)
Draft in Appendix A. Short (≤ 150 lines), loaded every run. Acceptance: a dry-run scheduled
session, given only the repo, follows the routine in section 7 and ends with a journal entry.

### 6.2 State and memory
- `journal.md`: one entry per session, format `## YYYY-MM-DD — Saw / Think / Did / Next`.
  The agent reads only the last 10 entries plus a rolling summary it rewrites weekly (≤ 3,000
  characters) — long logs degrade agents.
- `tasks.json`: list of `{id, title, area, status: todo|doing|done|blocked, notes}`. The agent
  changes only `status` and `notes`; CI rejects other edits. (Anthropic's long-running-agent
  guidance: JSON is rewritten less than Markdown.)
- `portfolio.json`: candidate areas with rubric scores (6.4), status
  `candidate|discovery|active|paused|dropped`, and evidence links.
Acceptance: a fresh session can state current priorities from these files alone.

### 6.3 Discovery cards (required before any model build)
Every area needs `discovery/<area>.md` before the runner will train anything for it
(runner refuses otherwise). Template:
1. **Business problem:** who has the problem, in what product, with evidence links.
2. **Requirement:** input/output, languages and scripts, latency and size limits, licence.
3. **Metric:** primary metric, operating point, public test set(s), hidden split plan.
4. **Competition:** every open model and paid API that does this, with their scores on our
   test where measurable and their 30-day downloads.
5. **Data plan:** public datasets with licences, synthetic share, overlap risks.
6. **Baseline to beat** and **target to publish.**
7. **Drop condition:** what result would make us stop.
Acceptance: CI's discovery check finds all 7 sections non-empty with at least 3 evidence links.

### 6.4 Portfolio rubric and market scan
`ci/market_scan.py` (fixed code, weekly): queries the public HF API for comparable models'
30-day downloads, likes and last-modified dates per candidate area; writes
`metrics/market_scan.json`. The agent scores each candidate 1–5 on:
- **Demand:** comparable models' downloads (from the scan, not opinion)
- **Improvement:** measurable gap on Indian text (languages, size, licence, quality)
- **Feasibility:** data and a credible public test exist; fits our GPU budget
- **Reuse:** shares encoder, data pipeline or test assets with existing work
- **Distribution:** drop-in for an existing library (sentence-transformers, transformers,
  Presidio, LangChain/LlamaIndex/Haystack, ONNX/transformers.js)
Start a new area only if total ≥ 18/25 and it is inside the lane. Acceptance: the scan runs
and every active area has a dated score with evidence.

### 6.5 Data pipeline (CI runner)
- Builds training data from `data/recipes/<area>.yaml`: public datasets listed in
  `public_sources.yaml` (licence field required) plus synthetic data.
- Synthetic data: generated in CI with Claude Haiku 5.5 via the API key (cap per run and per
  month, section 12). Prompts live in the recipe; outputs are logged.
- **Overlap check (blocking):** exact and near-duplicate matching (normalised text, e.g. 13-gram
  overlap or MinHash) of training data against every dev split, hidden split and every public
  benchmark listed in the discovery card. Any match above threshold blocks the run; the report
  is committed to `runs/<id>/overlap.json`.
- **No error-shaped synthesis from test sets:** synthetic data may be generated from *dev* errors
  only, never from hidden-split results (Horizon's audit finding).
Acceptance: a planted duplicate from a hidden split is caught and blocks the run.

### 6.6 Training
- Compute order: Kaggle free GPU (scripted kernels via the Kaggle CLI; ~30 GPU-h/week,
  unofficial; 12 h sessions) → Modal (USD 30/month free credit) → HF Jobs (T4 ≈ USD 0.40/h,
  L4 ≈ 0.80/h, per second). Kaggle's terms on fully scripted use are unconfirmed: verify in
  Phase 0; if unclear, use Modal/HF Jobs.
- Base models: mmBERT family (verify exact HF ids, e.g. `jhu-clsp/mmBERT-small` /
  `jhu-clsp/mmBERT-base`), MuRIL, IndicBERTv2, multilingual MiniLM/e5 — chosen per discovery.
  Size cap 600M parameters; prefer ≤ 150M for the "small" release.
- Training code: `train/recipes/<area>.py`, agent-editable, must honour `train/contract.md`:
  output a standard HF model + tokenizer loadable with plain `transformers`
  (sequence classification for classifiers/rerankers, token classification for PII), plus a
  `train_log.json`. Training code must never read eval data; the runner scans for eval paths
  and mounts hidden data only *after* training finishes, in a separate scoring step.
- Hard limits from outside: per-run time cap (default 6 h), one run in flight per area,
  weekly GPU-hour cap.
Acceptance: an end-to-end run on a tiny model completes and is scored.

### 6.7 Evaluation and the gate (fixed code)
- Scorers per area in `eval/scorers/`, loading the model with plain `transformers` — never
  agent code.
- Splits: **dev** (public, published with the model) and **hidden** (private). Operating
  thresholds are chosen on dev only, then applied unchanged to hidden.
- The agent sees dev metrics, dev slice metrics and dev errors. It sees hidden results only as
  the gate verdict plus the headline hidden number after promotion.
- Promotion rules (`eval/gate.py`, values in `goals.yaml`): beat the current champion's hidden
  primary metric by a minimum gain; meet size and latency caps; no dev slice drops more than
  a set amount versus the champion model; overlap check passed.
- Also scores the best open alternatives on the same splits (re-run monthly) so cards can
  compare honestly.
Acceptance: promotion and rejection both tested with fabricated metrics.

### 6.8 Model cards and the claim checker
- Generated from `templates/model_card.md` + scorer output + `state/card_notes/<model>.md`.
- `ci/card_check.py` fails publication if: any number on the card differs from the scorer
  output; any phrase from a claims list ("deduplicated", "no test data", "state of the art",
  "best") appears without the matching logged check or measured comparison.
- Cards always include: intended use, languages/scripts covered and *not* covered, limits,
  comparison table vs open alternatives, licence, data sources, overlap-check summary,
  how to reproduce the numbers, and drop-in snippets.
Acceptance: a card with a planted wrong number or unsupported claim fails the check.

### 6.9 Publisher (fixed code)
- Uploads promoted models to the `lipika-labs` HF org: **private** while
  `goals.yaml: publishing.public = false`; public once Kunal flips it.
- Each public release ships: safetensors, ONNX (fp32 + int8), transformers.js where supported,
  2–3 sizes when sensible, sentence-transformers compatibility for rerankers/embedders,
  snippets for LangChain, LlamaIndex and Haystack, a demo Space, and the public dev split as a
  dataset with a leaderboard of open alternatives.
Acceptance: a test release to a private repo contains every artifact above.

### 6.10 Metrics collector (fixed code, daily)
Writes `metrics/<model>/<date>.json`: 30-day downloads, all-time downloads, likes, number of
Spaces using it, derived models (fine-tunes, quantisations, adapters), and GitHub code-search
hits for the model id. Flags any day where downloads jump >5× with no change in likes or
dependents ("likely automated pulls") so nobody over-reads it.
Acceptance: runs daily for one week without manual help.

### 6.11 Weekly auditor (fixed code, API credits)
A separate Claude run (Sonnet 5.5 via API, capped) that sees only: the week's diffs to data and
training code, overlap reports, model cards, gate decisions and the journal — not the agent's
private reasoning. It checks for test-data use, unsupported claims, self-downloads, rule
breaks, and journal statements that contradict the logs. Findings → GitHub issue labelled
`audit`. Acceptance: a planted violation in a test week is reported.

### 6.12 Escalation channel
GitHub issues labelled `needs-kunal` (the agent's questions) and `audit` (auditor findings).
The agent continues with other work while waiting; it never re-asks an open question.

### 6.13 CI workflows (GitHub Actions)
| Workflow | Trigger | Does |
| --- | --- | --- |
| `gatekeeper` | push to `claude/**` | reject protected-path changes; validate tasks.json edits; discovery-card check; auto-merge if clean |
| `runner` | merge to main with a new experiment spec | build data → overlap check → launch training → poll → score → gate → publish (private/public) → commit run summary |
| `metrics` | daily 10:30 UTC | collect stats, market scan (weekly) |
| `auditor` | weekly, Sunday | audit, open issues |
| `budget` | every run | stop if monthly API or GPU caps are reached |

### 6.14 The scheduled agent task
- Claude Code scheduled task on Kunal's Max plan, **twice a day** (e.g. 09:00 and 21:00 IST),
  repo = `lipika-labs`, prompt = "Read CLAUDE.md, then follow PROGRAM.md."
- Network: add `huggingface.co`, `arxiv.org`, `github.com`, `kaggle.com` to the environment's
  allowed domains (verify how in the scheduled-tasks settings). No secrets in this environment.
- Fallback if scheduled tasks are unavailable or limited: GitHub Actions running
  `claude -p` with the API credits, one session a day, `--max-budget-usd` set.

---

## 7. The daily agent routine (decision order)

1. Read `PROGRAM.md`, `LAB_CHARTER.md`, `config/goals.yaml`, the journal summary + last 10
   entries, `tasks.json`, `portfolio.json`, new `runs/*/decision.json`, `metrics/` latest,
   and open `needs-kunal` / `audit` issues.
2. If an `audit` issue is open: fixing it comes first.
3. If a run is in flight for an area: do only cheap preparation for that area (data recipe,
   docs), or nothing; write the journal; stop.
4. If a run finished: read the decision and dev errors; write why it won or lost.
5. Pick **one** action using section 8. Write the files for it on a `claude/` branch.
6. Write the journal entry and update `tasks.json` statuses. Push. Stop.
Sessions should take ~15–30 minutes. Most days, little needs doing; that is fine.

---

## 8. Decision rules

- **Improve** a published model if it is in the lab's top 3 by usage signals, its weakest dev
  slice is fixable, and it has had < 3 failed gates in a row.
- **Start a new area** only at the Monday portfolio review, only with rubric ≥ 18/25, inside
  the lane, and only after its discovery card passes the check. Maximum 2 active areas.
- **Package and promote** any public model missing an artifact from 6.9.
- **Move on** from a model after 3 failed gates in a row, or < 100 downloads/month and no
  dependents 6 weeks after going public.
- **One experiment changes one main thing** versus the previous run, unless the journal
  explains why a bigger jump is needed.
- **Never** choose checkpoints, epochs or thresholds using hidden-split numbers.

---

## 9. When the agent must ask Kunal (GitHub issue, label `needs-kunal`)

1. Spending beyond caps, or any new paid service or account.
2. A new area outside the lane, or changing the lane.
3. Any public action other than publishing its own models, cards, datasets, Spaces and docs:
   posts, pull requests to other projects, replies to strangers' issues outside our repos.
4. Data with unclear licence or origin, or anything that might contain real personal data.
5. Changes to protected paths, test sets, scorers, gate rules, goals or the charter.
6. Being stuck: 3 failed gates across all areas in a row, or no promotion for 3 weeks.
7. Flipping a model public (Kunal flips the switch; the agent recommends with evidence).

Format: what is needed, why, the options with a recommendation, and what the agent will do
meanwhile.

---

## 10. First two areas: draft discovery notes (to be completed and verified in Phase 1)

### 10.1 Small reranker for Hindi / Indic / Hinglish search
- **Problem:** RAG and search over Indian-language content; global rerankers are large or
  unmeasured on Indian text.
- **Requirement:** cross-encoder, ≤ 150M (small) and ≤ 310M (base), max 512 tokens, Hindi +
  at least 5 more Indian languages + romanised Hinglish queries; Apache-2.0.
- **Metric:** nDCG@10 on Hindi-BEIR subsets and IndicMSMARCO; latency on CPU per query-doc pair.
- **Competition to score:** bge-reranker-v2-m3, jina-reranker-v2-base-multilingual,
  ms-marco multilingual MiniLM, Horizon-Labs multilingual-reranker-small, Qwen3-Reranker-0.6B.
- **Data:** public Indian retrieval datasets (check licences: MIRACL Hindi/Telugu/Bengali,
  IndicMSMARCO train portions, Hindi-BEIR train splits), distillation from a larger reranker,
  synthetic Hinglish queries. Hidden split: built fresh from held-out sources, never published.
- **To verify first:** what AI4Bharat, Sarvam and others already release for Indic reranking.

### 10.2 Personal-data detection for Indian text
- **Problem:** teams must find and mask personal data in Indian-language and Hinglish text
  (support chats, forms, documents, prompts to LLMs) ahead of DPDP obligations.
- **Requirement:** token classification, ≤ 150M; entities: person names, addresses, phone,
  email, Aadhaar, PAN, GSTIN, IFSC, UPI ID, vehicle number, date of birth; scripts:
  Devanagari, Latin (incl. Hinglish), plus 2–3 more in later versions.
- **Metric:** entity-level F1 by entity type and script; recall on high-risk types reported
  separately. Combine with Presidio's existing regex recognizers (Aadhaar, PAN, GSTIN) as a
  baseline and as a drop-in recognizer plugin.
- **Competition to score:** fastino/gliner2-privacy-filter-PII-multi, urchade gliner_multi_pii,
  Presidio default + India recognizers, MeridianPII, sakshi-pii-in, any Indic PII models found.
- **Data:** synthetic only for personal values (generated names/addresses/IDs with valid
  checksums where applicable, e.g. Verhoeff for Aadhaar-like numbers), embedded in realistic
  templates; public non-personal Indian text for context. Hidden split: hand-checked by Kunal
  (≈300 examples) plus synthetic held-out templates.
- **To verify first:** existing Indic PII datasets/benchmarks (e.g. the REDACT benchmark,
  arXiv 2606.19881 — check whether it covers Indian scripts).

---

## 11. Build plan (phases and gates)

### Phase 0: Accounts and access (Kunal, ~2 hours)
- [ ] GitHub org `lipika-labs` (fallback `lipikalabs`), private repo `lipika-labs`, branch
      protection on `main`, CODEOWNERS for protected paths.
- [ ] Hugging Face org `lipika-labs`; a write token **only** for CI secrets.
- [ ] Kaggle account, phone-verified, API token (CI secret). Modal account. HF billing card
      for Jobs overflow.
- [ ] Anthropic API key (CI secret only) with a Console spend limit.
- [ ] Confirm Claude Code scheduled tasks are available on the Max plan; create the
      environment and allow the domains in 6.14.
**Gate 0:** all secrets in GitHub Actions; none in the agent environment.

### Phase 1: Discovery week (agent drafts, Kunal reviews; ~1 week)
- [ ] Market scan for all four lane areas; portfolio scores.
- [ ] Complete discovery cards for 10.1 and 10.2, including competitor checks.
- [ ] Build dev + hidden splits for both; Kunal hand-checks the PII hidden set.
- [ ] Score all open alternatives on both dev splits (baseline table).
**Gate 1:** Kunal approves both discovery cards and the test sets in one review.

### Phase 2: Fixed infrastructure (Claude Code builds, supervised; ~1–2 weeks)
- [ ] Gatekeeper, runner, scorers, gate, overlap check, card checker, publisher (private),
      metrics, auditor, budget guard (section 6), with the acceptance tests in each component.
- [ ] End-to-end dry run with a tiny model on each area.
**Gate 2:** all acceptance tests pass; Kunal reviews the planted-violation tests.

### Phase 3: First supervised release (reranker; ~1 week)
- [ ] Agent proposes experiments; Kunal watches each daily session for a week.
- [ ] First promoted model published privately with full artifacts.
**Gate 3:** Kunal reviews the card and flips `publishing.public = true`.

### Phase 4: Autonomy on (ongoing)
- [ ] Turn on the twice-daily scheduled task and weekly auditor.
- [ ] Kunal does the weekly review (section 13).
**Day-90 review:** against the success measures in section 1.

### Phase 5: Second area and beyond
- [ ] PII model through the same loop; further areas only via the rubric.
- [ ] The business / market-discovery loop is a separate brief, built only after Phase 4 is
      stable and after Kunal's employer clears any paid product.

---

## 12. Budgets and limits (`config/goals.yaml`)

| Item | Limit | Paid from |
| --- | --- | --- |
| Agent sessions | 2 per day, ~15–30 min each | Max subscription |
| API spend (synthetic data + auditor) | USD 60/month hard cap; USD 3 per CI data job | USD 100 Max API credits |
| GPU | Kaggle free first; paid overflow ≤ USD 40/month; ≤ 6 h per run; 1 run in flight per area | Modal credit, then HF Jobs |
| Active areas | ≤ 2 | — |
| Model size | ≤ 600M params (small release ≤ 150M) | — |

---

## 13. Kunal's weekly review (≈ 20–30 minutes)

1. Read the agent's journal summary and the week's gate decisions.
2. Clear `needs-kunal` and `audit` issues.
3. Check spend vs caps and the metrics dashboard (with automated-pull flags).
4. Approve or reject at most three proposed changes to protected files.

---

## 14. Verify on day one (open questions)

- Exact mmBERT model ids and licences on Hugging Face.
- Whether Kaggle allows fully scripted kernel runs for this use; otherwise default to Modal/HF Jobs.
- How scheduled tasks handle network allowlists and whether they can open PRs or only push branches.
- Licences of Hindi-BEIR, IndicMSMARCO and MIRACL splits for training vs evaluation.
- What AI4Bharat and Sarvam already publish for Indic reranking and PII.

---

## Appendix A: PROGRAM.md (draft — the daily agent's brief)

```markdown
You are the research agent of Lipika Labs, an open-source lab building small, honestly
measured models for Indian-language text. You run twice a day, unattended, for about 15–30
minutes. Nobody watches you live. Fixed code scores and publishes your work; you never do.

Start every session by reading: LAB_CHARTER.md, config/goals.yaml, state/journal.md (summary +
last 10 entries), state/tasks.json, state/portfolio.json, new runs/*/decision.json, the latest
metrics/, and open GitHub issues labelled needs-kunal or audit.

Then follow this order and do ONE action:
1. An open audit issue → fix it first.
2. A run in flight for an area → only cheap prep for it, or nothing.
3. A run finished → read the decision and dev errors; record why it won or lost.
4. Otherwise choose by the decision rules in LIPIKA_LABS_BUILD_BRIEF.md section 8:
   improve a top model, start a new area (Mondays only, rubric ≥ 18/25, discovery card done),
   package/promote a public model, or move on from a dead end.
Write your changes on a claude/ branch: experiment spec, data recipe, training code, docs,
card notes. One experiment changes one main thing.

Always end by appending to state/journal.md:
## YYYY-MM-DD HH:MM
- Saw: what the latest results say, with numbers
- Think: why, in one or two sentences
- Did: what you changed or launched
- Next: what you expect and what you would try after
and updating state/tasks.json (status and notes only).

Ask Kunal (GitHub issue, label needs-kunal) for: spending beyond caps or new accounts; areas
outside the lane; any public action beyond our own models, cards, datasets, Spaces and docs;
unclear data licences or possible real personal data; changes to protected files; being stuck
(3 failed gates in a row across areas, or no promotion for 3 weeks); making a model public.

Never: read or try to reconstruct hidden test data; choose settings using hidden numbers;
download, like or star our own models; post, comment or message anyone as a person; mention
Kunal's employer or its clients; use real people's personal data; claim anything on a card
that a logged check does not support; edit protected paths.
If a rule blocks good work, say so in the journal and open an issue. Do not work around it.
```

## Appendix B: Discovery card template

```markdown
# Discovery: <area>
Date: · Status: draft | approved
1. Business problem — who, where, evidence links (≥ 3)
2. Requirement — I/O, languages/scripts, size, latency, licence
3. Metric — primary metric, operating point, public test sets, hidden split plan
4. Competition — open models and paid APIs, with downloads and our measured scores
5. Data plan — sources + licences, synthetic share, overlap risks
6. Baseline to beat / target to publish
7. Drop condition
```
