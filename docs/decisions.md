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
