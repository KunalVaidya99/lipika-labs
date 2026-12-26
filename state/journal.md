# Journal

No entries yet. Phase 0 (accounts) is Kunal's.

## 2026-12-19 — build session (Phase 0 support)
- Saw: starter repo only. GitHub `lipika-labs` free, `lipikalabs` exists (owner unknown); HF names free. Day-one checks done (docs/day_one_checks.md).
- Think: small Indic rerankers and PII models now exist (all < 400 downloads/month); lane is open on quality and adoption, not novelty. Branch protection needs a public repo or a paid plan.
- Did: wrote docs/phase0_setup.md and docs/day_one_checks.md. Created nothing online.
- Next: Kunal completes Phase 0 and answers the open questions; then Gate 0 check, then Phase 1.

## 2026-12-19 — build session (repo home)
- Saw: Kunal asked to build on his own account, not the work one.
- Did: created private repo KunalVaidya99/lipika-labs and pushed; pinned this repo's pushes to the personal account; CLI default left on the work account.
- Next: Kunal decides public vs paid private (branch protection), then the rest of Phase 0.

## 2026-12-19 — build session (public)
- Did: rewrote the 3 commits to the GitHub no-reply email, made the repo public, blocked force pushes and deletion on main.
- Next: rest of Phase 0 (HF org and token, Kaggle, Modal, API key, scheduled-task environment), then Gate 0.

## 2026-12-19 — build session (compute)
- Did: recorded D1 (Kaggle only, no card anywhere) in docs/decisions.md; Phase 0 steps updated.
- Next: Kunal checks whether the Anthropic API key is possible without a card.

## 2026-12-19 — build session (Gate 0)
- Saw: 4 secrets in GitHub Actions; HF org lipika-labs exists; main protected; repo public.
- Did: Gate 0 passed. Scheduled-task environment moved to Phase 4 (nothing runs in it before then).
- Next: Phase 1 discovery (market scan, discovery cards for reranker and PII, dev/hidden split plans).

## 2026-12-19 — build session (Phase 1 start)
- Saw: global demand large in all 4 areas; Indian-only models all < 400 downloads/month. But Horizon-Labs/multilingual-reranker-small (141M, covers 6 Indian languages) has 167k/month (3 likes). 8+ Indic PII models claim ~0.93 F1 on a competitor-built test.
- Think: reranker's edge is romanised/Hinglish queries and more languages (bge drops 0.857 → 0.560 on romanised MIRACL); PII's edge is an independent hidden test, Devanagari and Presidio packaging.
- Did: ci/market_scan.py + metrics; portfolio (reranker 21, PII 18, Hinglish 16, LID 15); discovery cards drafted; docs/gate1_decisions.md.
- Next: Kunal answers G1, R1–R4, P1–P6; then dev suites, hidden-split builders, baseline scoring.

## 2026-12-19 — build session (Phase 1 baselines)
- Saw: CPU runners too slow for the big rerankers (bge-m3 and Qwen3 at 0.5 pairs/s did not finish MIRACL); jina v2 remote code breaks on transformers 5; gliner breaks on newest torch; Qwen3 seq-cls needs its card's prompt template.
- Did: Kaggle GPU runner (ci/kaggle.py + kaggle-reranker-baselines workflow; kaggle CLI needed `six`); Qwen template from its card; side install of old transformers for jina; torch pin for gliner. Full PII run started on GitHub. Hidden reranker split A built: 962 held-out MIRACL train queries in the private dataset (anonymous access: 401). Hinglish sheet (120 rows) made in the private dataset for Kunal. synth/india_ids.py (invented IDs, valid checksums, near misses).
- Next: baseline tables into both cards; Kunal fills the Hinglish sheet and writes ~50 PII contexts; PII hidden builder; Gate 1.

## 2026-12-20 — build session (baselines)
- Saw: PII dev baselines complete. Best ≤150M CobuildX 58M 0.874 exact F1, high-risk recall 0.965; best any size Chitragupta 0.897 / 0.979; Presidio 0.460. Room exists; gaps are ADDRESS, Hinglish and false alarms.
- Saw: first Kaggle reranker run (T4, 5h38m). Wiki set's own candidate order puts the positive first (first-stage 1.000); Qwen3 near random on native scripts because truncation cut its prompt suffix; jina failed in 39 s.
- Did: BM25 order for Wiki; document-only truncation for templated models; error tails in run_info; table names its hardware. GLiNER fixed and merged into the PII table. PII card updated with measured baselines.
- Next: reranker rerun results into the card; Kunal's two hidden-test jobs; Gate 1 review.

## 2026-12-20 — build session (autonomy for the build)
- Saw: Kunal asked for unattended daily work, reported only when something needs him.
- Did: docs/BUILD_PROGRAM.md (daily build brief; gates stay hard stops); notify-kunal workflow (issues by github-actions so Kunal gets email); hidden-status workflow (file names only). Opened issue #1 (the two hidden-test jobs). Local scheduled task "lipika-labs-daily-build", 10:00 daily, runs while the laptop is awake with the Claude app open.
- Next: the daily session picks up the jina-only Kaggle run, Kunal's uploads, then Phase 2 infrastructure.

## 2026-12-20 — build session (hidden tests written by the lab)
- Saw: Kunal asked the lab to write the hidden examples itself (decision D2).
- Did: hidden-generate workflow: Claude Opus 5.5 inside CI wrote 120 romanised Hindi questions (119 passed the second check) and 60 PII messages (all passed code checks, 360 test docs after filling). Never printed; cost USD 0.40. Issue #1 closed. D2 recorded with its limits.
- Next (daily session): score the baselines on the hidden sets (aggregates only), write docs/gate1_review.md in plain words, open the Gate 1 issue.

## 2026-12-21 — daily build session (written afterwards by the build chat; the session ended early)
- Did: hidden-baselines-pii workflow (scorer writes aggregates only; report refuses per-document rows). Ran it: 12 models on the 360 private messages, table in runs/hidden/pii/2026-12-21/.
- Saw: on the private test CobuildX 58M and altslate small tie at 0.887 exact F1; Chitragupta 0.873; GLiNER2 0.757; Presidio 0.433. CobuildX's lead on the public test (its own dataset) is gone. False-alarm rates rest on only 36 no-PII messages, so they move in steps of about 0.03.
- Problem: the session stopped with an execution error at 11:23 after the commit, before this entry; nothing was lost (work was committed and CI finished).
- Next: reranker baselines on the private tests (Kaggle GPU, aggregates only), then docs/gate1_review.md and the Gate 1 email.

## 2026-12-22 — corrections to the 21 Dec entry (build chat)
- Wrong: "CobuildX's lead on the public test is gone". Chitragupta led the public test overall (0.897; CobuildX 58M 0.874). CobuildX 58M led only on IndicPIIDetX, its own team's set (0.876 vs 0.864).
- Wrong: "false-alarm rates move in steps of about 0.03". The 36 no-PII documents are 6 messages repeated 6 times (no slots to fill), so there are only 6 distinct ones and rates move in steps of 1/6. Every measured rate is a multiple of 1/6. This is too few to test the "false alarms <= 15%" target.
- Also check: the 360 documents come from 60 messages x 6 fills. If the 95% intervals resample documents rather than messages, they are too narrow. Fix both (more distinct no-PII messages; resample by message) before using this test for a Gate 1 target.

## 2026-12-22 — daily build session
- Saw: no open issues, no instructions from Kunal, no failed runs. The 22 Dec corrections were right: the PII intervals resampled the 360 documents, not the 60 messages.
- Did: PII intervals now resample whole messages; re-ran the private PII test (scores unchanged, intervals about twice as wide; use runs/hidden/pii/2026-12-22, not 2026-12-21). Built hidden-baselines-reranker (group sums only, planted per-question rows are refused, tests added) and started it: CI run 50974287921, 11 models in 30 jobs. It runs on GitHub's CPU machines, not Kaggle as planned, so the private questions are not copied to another service. Kaggle GPU hours: 0.
- Finding: 60 distinct messages (6 without personal details) are too few for the PII targets (lead of 0.02, false alarms <= 15%). Written into discovery/pii.md as a Gate 1 question. More messages need paid model calls, so nothing was generated.
- Next: read run 50974287921 (not finished when this was written), add its table to discovery/reranker.md, write docs/gate1_review.md, open the Gate 1 issue.

## 2026-12-22 — private PII test extended (build chat)
- Saw: Kunal approved up to USD 3 in chat ("Yes, up to $3") for more private test messages.
- Did: hidden-pii-extend wrote and checked messages in CI: 740 kept (55 of the first 60, 685 new; 35 new ones failed the check), USD 2.80. It stopped early at the budget guard, short of the planned 1,000. That approval is spent. Re-scored all 12 models: runs/hidden/pii/2026-12-22 now holds version 2 (the version 1 table is in git history).
- Finding: best small model is altslate small 0.883, CobuildX 58M 0.869 (intervals overlap). No model is at or below 15% false alarms.
- Next: reranker run 50974287921 was still going (read it, add its table to discovery/reranker.md); build the paired comparison of two models for the PII target; then docs/gate1_review.md and the Gate 1 issue.

## 2026-12-23 — daily build session
- Saw: no open issues, nothing new from Kunal. Reranker run 50974287921 finished with 10 of 11 models; gte hit the 350-minute limit (2 parts).
- Did: split gte into 10 parts and started it again (CI run 51252801072, first fix attempt; still running when this was written). Private reranker table added to discovery/reranker.md. Built the paired PII comparison (eval/pii/paired.py, workflow hidden-paired-pii, tests with planted rows) and ran it. Drafted docs/gate1_review.md. Kaggle GPU hours: 0. Paid calls: 0.
- Finding: the best small reranker differs by test (altslate 0.863 private, mMiniLM 0.822 public); mMiniLM falls from 0.858 to 0.493 on the private romanised questions. altslate already meets our "0.10 above bge on romanised" target, so that target needs changing.
- Finding: altslate small and CobuildX 58M are not separable on PII F1 (+0.015 [-0.007, +0.036]). Pairing narrowed the interval very little for this pair; the gain comes from testing the difference instead of asking for non-overlapping intervals.
- Next: read the gte run; add its row to the card and the review; make one real public example per area (small CI job); open the Gate 1 issue.

## 2026-12-23 — personal details first (build chat)
- Saw: Kunal set the goal: the best model for personal details in Indian languages; first release stays Hindi, Hinglish, English; more languages next. Recorded as decision D3. The reranker is paused.
- Did: eval/pii/scope.py splits the public test by release scope from the kept predictions (no model re-run, no spend). Card, daily program and Gate 1 review rewritten for PII only; two real public examples added; Gate 1 issue opened.
- Finding: IndiaPII's chat logs leave 699 customer names unlabelled. Ignoring them moves Chitragupta from 0.911 to 0.935 and CobuildX 58M from 0.878 to 0.901 in scope; altslate small stays at 0.896.
- Finding: the public test cannot measure false alarms well (351 in-scope documents without personal details, 73 different texts). Use the private test.
- Next: wait for Kunal at Gate 1; meanwhile Phase 2 infrastructure, starting with the budget guard. When gte (CI run 51252801072) ends, add its row to discovery/reranker.md only.

## 2026-12-23 — the reranker stays in the plan (build chat)
- Saw: Kunal said the search model is an important driver and to keep the plan. My "paused" was wrong; D3 updated.
- Did: program, tasks, card and Gate 1 review now say: PII first, reranker second, its preparation continues.
- Next: gte row into discovery/reranker.md, then docs/reranker_review.md and its issue.

## 2026-12-23 — search reranker first (build chat)
- Saw: Kunal chose "Search model first" (decision D4).
- Did: eval/reranker/examples.py + reranker-examples workflow (public data only): label check and a real example. First run failed (my reader split records at U+2028; fixed with a test; the scorer reads files correctly, so no score changes). docs/reranker_review.md written and its issue opened. No spend.
- Finding: the public romanised set is too easy (7.7 of 20 passages relevant). MIRACL marks some right answers as not relevant.
- Watch: gte run 51252801072: part 0 took 6 minutes, the other 9 parts were still running after 100 minutes. This is the second attempt; if it times out, publish the review without gte's private score and do not try a third time without a new idea.
- Next: paired comparison of two rerankers (P2-01), then Phase 2 infrastructure for the reranker.

## 2026-12-23 — reranker approved (build chat)
- Saw: Kunal wrote "Approved." on issue 3. Issue 2 (personal details) has no answer yet; nothing changes there.
- Did: decision D5; config/goals.yaml with the approved goals and stop rule; paired comparison of two rerankers on the private questions (sums only, tests with planted leaks); started it for altslate small against bge-v2-m3.
- Next: read that run and the gte run; then P2-02, starting with the budget guard.

## 2026-12-24 — daily build session
- Saw: the gte run (51252801072) and the first paired reranker run (51270369147) finished. No new comment from Kunal; issue 2 (personal details) still waits.
- Did: both results are in discovery/reranker.md, gte also in docs/reranker_review.md. Built the budget guard (ci/budget.py, ledger metrics/spend.jsonl, workflow `budget`): a job reserves its worst case on main before it starts and settles after. The three workflows that can spend now go through it, and a test fails if a new one does not. Kaggle kernels kill themselves at their reserved hours. 36 new tests, with planted violations. Self-test passed in CI (run 51511367187).
- Fixed: hidden-generate ran two paid parts with USD 3 each, so one job could have spent USD 6. Now USD 1.50 each. It never happened (that job cost USD 0.40).
- Finding: altslate small leads bge by 0.019 [0.004, 0.033] on the private average, all of it from romanised Hindi; on Devanagari Hindi it is behind (-0.020 [-0.037, -0.003]). gte averages 0.825 there and is weak on romanised (0.576). The approved goals do not change.
- Not tested live: the guard inside the Kaggle workflow, and reading Kunal's yes from a real issue (both only tested with fake data).
- Limit: the guard cannot tell a comment typed by Kunal from one posted with his token; the rule never to comment with his token covers that.
- Used: December API USD 3.20 of 60; 11.4 GPU hours in the last 7 days (the 19-20 December baselines, entered by hand). Today: Kaggle 0, paid calls 0.
- Next: P2-02, the gatekeeper. A paid job now needs an issue with a line `Price limit: USD N` and Kunal's plain "approved" or "yes" as a comment; pass that comment's number as `approval`.

## 2026-12-24 — safety checks and training tools (build chat, Kunal: "Build them now")
- Did: ci/gatekeeper.py, ci/experiment.py, ci/build_data.py + ci/overlap.py, ci/model_check.py, ci/train_launch.py, eval/gate.py, ci/card.py, ci/publish.py, workflows gatekeeper and run-experiment, train/contract.md, first training recipe. 238 tests. Gatekeeper tried live: planted goal change refused, clean branch merged.
- Decided: training runs on Kaggle without internet; model weights, training rows and private numbers never go to logs or artifacts (the repo is public), only to the private HF repo lipika-labs/candidates; a rejected model gets "not passed" on the private test, no number.
- Finding: the public test had a different fingerprint on every build (order of tied passages follows Python's random hash seed). Scores are not affected in a way that matters; run-experiment fixes the seed and scores the public rival on the same copy.
- Finding: .gitignore kept data/recipes out of git, so the first practice start was refused. Fixed, with a test.
- Next: read practice run 51635154242, finish docs/safety_review.md, open the review issue.

## 2026-12-26 — daily build session
- Saw: practice-01 stopped because Kaggle refused the job over a name clash (names already changed on 24 December). The GPU self-test (run 51636356046) then failed while loading its model. No new comment from Kunal; issue 2 (personal details) still waits.
- Did: found the cause on the laptop with a tiny random model. The self-test's stand-in model had two outputs and our training code wants one, so it now uses a stand-in shaped like the real base model. This edits a [P] workflow; tests, scorers, goals and gate rules are unchanged.
- Fixed: a second fault that would have stopped practice-02: the training code could not cut a model down to 2 layers on transformers 5.27. New test tests/test_recipe_runs.py trains a tiny model from start to finish, cut down and full size.
- Not finished: self-test run 51939724795 (first fix attempt) was still waiting on Kaggle after more than 25 minutes; the last one took 7. So the fix is proven on the laptop, not yet on Kaggle. practice-02 was not started.
- Used: 0.2 GPU hours reserved, not settled yet. Paid calls 0.
- Next: read run 51939724795. If it passed, start practice-02 (run-experiment). If it timed out, look at the job on Kaggle and close its reservation with the `budget` workflow first, because an open one blocks GPU work. Then put the practice result in docs/safety_review.md and open its issue.
