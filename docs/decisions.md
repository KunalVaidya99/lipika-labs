# Decisions

Decisions Kunal made that change the brief. The brief is protected; it stays as written and
this file records where it no longer applies. Phase 2 copies these into `config/goals.yaml`.

## D1 — Kaggle only, no payment card anywhere (2026-12-19)

**Decision (Kunal):** use Kaggle's free GPU only. No card on Modal, Hugging Face or any other
service. (Modal offers about USD 1 of credit and requires a card.)

**What changes in the brief**
- 6.6 compute order: Kaggle only. Modal and HF Jobs are dropped.
- 12 budgets: paid GPU overflow = USD 0. GPU = Kaggle's weekly free quota
  (≈ 30 h/week, 12 h per session, one account).
- 6.9 publisher and demo Spaces: unaffected; HF org, model repos and free CPU Spaces need no card.
- Phase 0: secrets are `HF_TOKEN`, `KAGGLE_USERNAME`, `KAGGLE_KEY` (+ `ANTHROPIC_API_KEY` if
  available without a card).

**Consequences to design around (Phase 2)**
- Training runs must fit one 12 h Kaggle session on a T4/P100; favour ≤ 150M-parameter models
  first. The runner must checkpoint so a cut-off run is not wasted.
- The runner tracks Kaggle GPU hours used per week and refuses to launch past the quota.
- Single point of failure: if the Kaggle account is suspended, training stops. There is no
  paid fallback; the agent opens a `needs-kunal` issue.
- Kaggle terms ask for "personal, non-commercial" use and not "for the benefit of any third
  party". Lipika Labs is unpaid and non-commercial; publishing open models is the ambiguous
  part. Kunal accepts this risk with D1 (see `day_one_checks.md` §2).

**Resolved (2026-12-19):** Kunal's personal Anthropic Console already has API credits, so
`ANTHROPIC_API_KEY` is created from them with no card. Synthetic data in CI and the weekly
auditor stay as the brief designs them. With no card there is no auto-reload: when the
credits run out, API calls fail. The budget guard treats that as a hard stop and opens a
`needs-kunal` issue; the USD 60/month workspace limit still applies.

## D2 — The lab writes its own hidden test examples (Kunal, 2026-12-20)

**Decision.** Kunal: "Create those examples on your own … it's going to be an autonomous lab."
This replaces gate-1 decisions R1 option C (Kunal writes ~100 romanised Hindi questions) and
P3 (Kunal writes ~50 PII messages).

**How the examples stay hidden.** No agent session writes or reads them. The `hidden-generate`
GitHub Action asks a Claude model (`claude-opus-5-5`) to write them, a second call checks the
Hindi rewrites, code checks the PII messages, and the results go straight into the private
Hugging Face datasets. Logs and the repo get counts, cost and hashes only. The code decides the
mix (writing style per question; language, situation and personal-detail types per message);
the model only fills in the words. Writing style follows published research on romanised Hindi:
dropped vowels ("kb", "nhi"), several spellings for one word (mai / main / mein), English words
mixed in ([Singh et al. 2018](https://arxiv.org/pdf/1804.00804), [PHINC](https://arxiv.org/pdf/2004.09447)).

**What this costs us in honesty, and how we handle it.**
- Text written by an AI model is cleaner and more regular than real typing. The cards will say
  "hidden test written by an AI model, not by people", and public claims will lean on public
  tests as well.
- Our own synthetic training data must not be written with the same prompts. The training data
  pipeline will use separate prompts and the overlap check (Phase 2) will compare training text
  with these tests.
- Budget: at most USD 3 for the job (brief section 12); the run record is in
  `eval/manifests/hidden_generation_*.json`.
- If Kunal ever writes his own examples, the same workflows accept them
  (`hinglish_sheet_filled.csv`, `pii_contexts.csv`), and they are used instead.

**Extension (Kunal, 2026-12-22: "Yes, up to $3").** The first private personal-details test had 60
distinct messages, 6 of them without personal details: too few to show a 0.02 lead or a false alarm
rate of 15% or less. One paid run, capped at USD 3, extends it to about 1,000 distinct messages (30%
without personal details, half of those with a look-alike code such as an order number). Changes from
version 1: more situations, tones and lengths; a second model call checks every message, including the
first 60; near-copies are dropped; each message is filled once, so every document is different.
Workflow `hidden-pii-extend`; version 1 stays in the private dataset; scores from versions 1 and 2 must
not be compared. The approval covers this one run only.

## D3 — Personal details first; Hindi, Hinglish and English first, more languages next (Kunal, 2026-12-23)

**Decision.** Kunal: "Goal here is to build the best model for identifying PI information in Indian languages." And, on
adding languages: "Let's continue on plan … Start in scope, and then the next target is to keep to update."

**How we read it** (told to Kunal the same day; he can correct it)
- The personal-details model is the lab's first model. This replaces the order in brief §11 (Phase 3 = reranker,
  Phase 5 = PII): Phase 3 is now the PII model.
- The reranker was first recorded here as paused. **Changed the same day:** it stays in the plan as the second model
  (see the update below).
- First release: Hindi, Hinglish and English, as `discovery/pii.md` already planned. Later releases add Indian
  languages a few at a time; each needs its own private test before training. Those tests need paid model calls, so
  Kunal gets a price first.
- "Best" means against tools of any size, not only small ones. The exact target is a Gate 1 question.

**Update (Kunal, 2026-12-23):** "I think, based on the recent results, the search model is a very important driver in this
market. We keep the plan as it is." So the reranker is not paused: both models are built. PII is trained first and
the reranker follows; its preparation (baselines, its own review, shared tools) goes on meanwhile. Kunal can swap the order.

## D4 — Search reranker first, personal details second (Kunal, 2026-12-23)

**Decision.** Asked which model to train first, Kunal answered: "Search model first". This replaces the order in D3 and
matches the brief's original order (§11 Phase 3 = reranker). The rest of D3 stands: both models are built; the personal-details
model starts with Hindi, Hinglish and English and is judged against tools of any size.

**What follows.** The reranker needs its own approval (`docs/reranker_review.md`) before any training data or training.
The personal-details review (issue 2) can be approved any time; its training waits until the first reranker is done,
because there is one free GPU quota.

## D5 — Reranker tests, goals and stop rule approved (Kunal, 2026-12-23, GitHub issue 3: "Approved.")

All four points of `docs/reranker_review.md` as recommended; the values are in `config/goals.yaml`. The public and private
reranker tests, the scorer and these goals are now frozen: changing them needs Kunal. Still ahead before real training: the
fixed safety checks and the training tools, then Kunal's review of them (Gate 2). Paid model calls still need a separate yes.
