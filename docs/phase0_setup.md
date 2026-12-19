# Phase 0 — accounts and access (Kunal's steps)

Prepared 2026-12-19 by Claude Code in the build session. Phase 0 is Kunal's; nothing here was
created or changed by the agent. Gate 0: all secrets in GitHub Actions, none in the agent
environment.

## What exists today (checked 2026-12-19)

| Item | State |
| --- | --- |
| GitHub org `lipika-labs` | Free (no org or user by that name) |
| GitHub org `lipikalabs` | **Exists**: display name "Lipika Labs", created 2025-11-29, 0 public repos. The GitHub account the `gh` CLI on this laptop uses is not a member. Is it yours (from another account)? |
| Hugging Face org `lipika-labs` / `lipikalabs` | Both free. Claim one soon. |
| Local repo | `~/Downloads/lipika-labs`, branch `main`, one commit (starter files). No remote yet. |
| Git identity in this repo | `KunalVaidya99` (personal) |

**Identity warning.** The `gh` CLI on this laptop is signed in to your *work* GitHub account,
which belongs to your employer's org. Lipika Labs must stay separate (brief 2.1). Use your
personal GitHub account (`KunalVaidya99`) to own the org, and sign the CLI in to it before any
`gh` command touches Lipika Labs: `gh auth login` (add a second account), then
`gh auth switch -u KunalVaidya99`.

## Steps

### 1. GitHub
1. Create (or recover) the org: `lipika-labs`, fallback `lipikalabs`.
2. Create the repo `lipika-labs`, then push this local repo to it.
3. **Decide public vs private** (see "Blocker" below).
4. Protect `main`: require the `gatekeeper` status check; block force pushes and deletion;
   only the gatekeeper's merge path may write to `main`.
5. CODEOWNERS for every `[P]` path, owner = you. (File itself is written in Phase 2.)
6. Install the Claude GitHub App on the org, limited to this one repo (needed by scheduled tasks).

**Blocker: branch protection on a private repo.** GitHub only offers branch protection,
rulesets and enforced CODEOWNERS on *private* repos with a paid plan (Team, about USD 4 per
user per month). On a free org they work on *public* repos only. The whole trust model
(section 4) depends on the agent being unable to change protected paths, so one of these is
needed:

| Option | Cost | Trade-off |
| --- | --- | --- |
| A. Public repo (recommended) | Free; unlimited Actions minutes on standard runners | Journal, specs and dev metrics are public from day one. Fits an open lab; hidden splits are never in the repo anyway. |
| B. Private repo + GitHub Team | ≈ USD 4/month (a new paid service, section 9.1) | Stays private until launch; 3,000 Actions min/month. |
| C. Private repo, free | Free | No enforced protection; gatekeeper is advisory only. Not acceptable under rule 2.4. |

**Auto-merge note.** The gatekeeper merges clean `claude/*` branches into protected `main`.
The default `GITHUB_TOKEN` cannot bypass a required-review rule, so the design will use a
required *status check* (gatekeeper) rather than required reviews, plus a ruleset that lets
only the Actions bot merge. Phase 2 will set this up; nothing needed from you now.

### 2. Hugging Face
1. Create org `lipika-labs` (fallback `lipikalabs`) from your personal HF account.
2. Create a **fine-grained write token scoped to that org only**. Store it only as the GitHub
   Actions secret `HF_TOKEN`. Never paste it in chat or in the scheduled-task environment.
3. Add a billing card for HF Jobs overflow, with the lowest spend alert HF allows.

### 3. Compute
1. Kaggle: account, phone-verified, API token → secrets `KAGGLE_USERNAME`, `KAGGLE_KEY`.
2. Modal: account → secrets `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`.

### 4. Anthropic API
1. API key in a dedicated Console workspace with a monthly spend limit of USD 60 (brief 12).
2. Store only as secret `ANTHROPIC_API_KEY`.

### 5. Scheduled task environment
1. Confirm scheduled tasks (routines) are on your Max plan.
2. Create a cloud environment for this repo with **no** environment variables or secrets.
3. Allow the domains `huggingface.co`, `arxiv.org`, `github.com`, `kaggle.com`.
4. Do not create the schedule yet; that is Phase 4.

## Gate 0 check

When the steps are done, tell Claude Code. It will check, without reading any secret value:
- `gh secret list -R <org>/lipika-labs` shows `HF_TOKEN`, `KAGGLE_USERNAME`, `KAGGLE_KEY`,
  `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`, `ANTHROPIC_API_KEY`;
- branch protection or a ruleset is active on `main`;
- you confirm the scheduled-task environment holds no variables.

## Day-one questions (brief section 14)

See `docs/day_one_checks.md`.
