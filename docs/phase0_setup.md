# Phase 0 — accounts and access (Kunal's steps)

Prepared 2026-12-19 by Claude Code in the build session. Phase 0 is Kunal's. The only thing the agent
created is the private GitHub repo, on Kunal's instruction (2026-12-19). Gate 0: all secrets in GitHub Actions, none in the agent
environment.

## What exists today (checked 2026-12-19)

| Item | State |
| --- | --- |
| GitHub org `lipika-labs` | Free (no org or user by that name) |
| GitHub org `lipikalabs` | **Exists**: display name "Lipika Labs", created 2025-11-29, 0 public repos. Neither your personal nor your work account is a member, so treat the name as taken. |
| Hugging Face org `lipika-labs` / `lipikalabs` | Both free. Claim one soon. |
| Local repo | `~/Downloads/lipika-labs`, branch `main` |
| GitHub repo | **`KunalVaidya99/lipika-labs`**, **public** since 2026-12-19, under your personal account. Not in an org yet. `main` blocks force pushes and deletion. Commits use the GitHub no-reply email. |
| Git identity and pushes | Commits as `KunalVaidya99`. This repo's git config fetches the `KunalVaidya99` token from the `gh` CLI at push time, so pushes use the personal account even while the CLI's active account is the work one. |

**Identity rule.** The `gh` CLI on this laptop defaults to your work account. For any `gh`
command on Lipika Labs, pass `GH_TOKEN="$(gh auth token -u KunalVaidya99)"` or run
`gh auth switch -u KunalVaidya99` first and switch back after.

## Steps

### 1. GitHub
1. ~~Create the repo and push~~ done: `KunalVaidya99/lipika-labs` (private).
2. Optional later: create the org `lipika-labs` (`lipikalabs` is taken by someone else's or an
   old account) and transfer the repo into it. A personal-account repo works for now.
3. ~~Decide public vs private~~ done: public (option A below), 2026-12-19.
4. Protect `main`: force pushes and deletion are already blocked. Phase 2 adds the required
   `gatekeeper` status check and limits who can write to `main`.
5. CODEOWNERS for every `[P]` path, owner = you. (File itself is written in Phase 2.)
6. Install the Claude GitHub App on your personal account, limited to this one repo (needed by scheduled tasks).

**Resolved (public chosen): branch protection on a private repo.** GitHub only offers branch protection,
rulesets and enforced CODEOWNERS on *private* repos with a paid plan (Team, about USD 4 per
user per month). On a free org they work on *public* repos only. The whole trust model
(section 4) depends on the agent being unable to change protected paths, so one of these is
needed:

| Option | Cost | Trade-off |
| --- | --- | --- |
| A. Public repo (recommended) | Free; unlimited Actions minutes on standard runners | Journal, specs and dev metrics are public from day one. Fits an open lab; hidden splits are never in the repo anyway. |
| B. Private repo + GitHub Pro (or Team in an org) | ≈ USD 4/month (a new paid service, section 9.1) | Stays private until launch; 3,000 Actions min/month. |
| C. Private repo, free | Free | No enforced protection; gatekeeper is advisory only. Not acceptable under rule 2.4. |

**Auto-merge note.** The gatekeeper merges clean `claude/*` branches into protected `main`.
The default `GITHUB_TOKEN` cannot bypass a required-review rule, so the design will use a
required *status check* (gatekeeper) rather than required reviews, plus a ruleset that lets
only the Actions bot merge. Phase 2 will set this up; nothing needed from you now.

### 2. Hugging Face
1. Create org `lipika-labs` (fallback `lipikalabs`) from your personal HF account.
2. Create a **fine-grained write token scoped to that org only**. Store it only as the GitHub
   Actions secret `HF_TOKEN`. Never paste it in chat or in the scheduled-task environment.
3. ~~Billing card for HF Jobs~~ dropped: no card anywhere (decision D1).

### 3. Compute: Kaggle only (decision D1)
1. Kaggle: one personal account, phone-verified (Settings → Phone verification).
2. Settings → API → Create New Token → downloads `kaggle.json`. Copy `username` → secret
   `KAGGLE_USERNAME`, `key` → secret `KAGGLE_KEY`. Delete the file.
3. ~~Modal~~ and ~~HF Jobs~~ dropped: both need a card.

### 4. Anthropic API
1. Uses the existing credits in your personal Console organisation (no card; confirmed
   2026-12-19). Check the organisation at the top left is the personal one.
2. Create a workspace `lipika-labs` and set its monthly spend limit to USD 60 (brief 12).
3. Create a key inside that workspace, named `lipika-ci`. Store only as secret
   `ANTHROPIC_API_KEY`.

### 5. Scheduled task environment — moved to Phase 4 (2026-12-19)
Not needed until the daily agent is switched on. Set up then, with Claude Code's help.
1. Confirm scheduled tasks (routines) are on your Max plan.
2. Create a cloud environment for this repo with **no** environment variables or secrets.
3. Allow the domains `huggingface.co`, `arxiv.org`, `github.com`, `kaggle.com`.
4. Do not create the schedule yet; that is Phase 4.

## Gate 0 check

When the steps are done, tell Claude Code. It will check, without reading any secret value:
- `gh secret list -R KunalVaidya99/lipika-labs` shows `HF_TOKEN`, `KAGGLE_USERNAME`,
  `KAGGLE_KEY`, `ANTHROPIC_API_KEY`;
- branch protection or a ruleset is active on `main`;
- you confirm the scheduled-task environment holds no variables.

## Day-one questions (brief section 14)

See `docs/day_one_checks.md`.

## Gate 0 result — 2026-12-19: PASSED

| Check | Result |
| --- | --- |
| GitHub secrets | `ANTHROPIC_API_KEY`, `HF_TOKEN`, `KAGGLE_KEY`, `KAGGLE_USERNAME` present (names only checked) |
| Repo | `KunalVaidya99/lipika-labs`, public; `main` blocks force pushes and deletion |
| Hugging Face org | `lipika-labs` exists |
| Agent environment | Not created yet (Phase 4), so it holds no secrets |
| Not verifiable by the agent | HF token is fine-grained to the org; Anthropic key is a Console API key (`sk-ant-api…`). Both are tested by the first CI job in Phase 2. |
