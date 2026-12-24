# Review: can we trust the lab to train on its own?

**In one sentence:** the safety checks are built, each one was tested with a planted mistake or cheat, and your approval
unlocks real training of the search model.

## Why this review
The lab will soon write its own training code and run without anyone watching. These checks are fixed code that decides what
may run, what counts as a win and what may be released. Until you approve, only practice runs can start.

## A real example
We made a test branch that quietly lowered your goal "ahead by at least 0.02" to 0.00. The guard refused it:
`REFUSED config/goals.yaml: protected file`. A second branch that only added an ideas file was checked and merged.

## The checks, and the cheats we planted

| Check | What it stops | Planted examples it caught |
| --- | --- | --- |
| Spending guard | Going over the free GPU hours or any money limit | Two jobs at once, a faked approval, a damaged record |
| File guard | Changes to goals, tests, scoring or the checks themselves | Lowered goal, hidden rename, link to a protected file, passwords in a file |
| Plan check | Real training before you approve; training code that goes online or looks for the tests | 16 kinds of forbidden code, a plan that was already run |
| Test-question check | Test questions or their answers in the training examples | Exact copy, small spelling changes, same meaning in other words, a copy slipped in after cleaning |
| Model file check | Hidden code in a model, a model over the size limit, swapped files | Extra data inside the file, a different model than the one trained |
| Pass/fail check | Releasing a model that misses any of your goals | A lead of 0.0195 instead of 0.02, a weaker rival, missing test parts |
| Claims check | Wrong numbers or empty claims on the model page | A changed score, "state of the art", "best" without proof |
| Private publisher | Anything public | A target that is public, an incomplete upload |

Training runs on a computer without internet, so the training code cannot fetch a test. If a model fails, the lab is told only
"not passed" for the private test, not the score, so it cannot tune towards it.

## The practice run
Still running; the result goes here before this review is sent to Kunal.

## What these checks do not cover
- **The file guard can be bypassed today.** The daily lab uses your GitHub login, which may change anything. The guard catches
  mistakes, not a determined bypass. To make it a real lock, the lab needs its own limited login. That is worth doing before it
  runs for weeks without you; it is not needed for the first supervised training runs.
- **Speed is not a pass/fail rule.** You approved goals for quality and size, not speed. We report speed only.
- **Replacing a released model** has no rule yet. The first model can be released; a second version will need a rule from you.
- **Not built yet:** going public (your switch), download counts, and the weekly outside audit, which needs paid AI calls.

## What needs your decision
1. **Unlock real training of the search model**, with the goals and stop rule you already approved (3 full runs or 60 GPU hours).
   Recommendation: approve.

**To approve, reply "approved" on the GitHub issue.** Everything stays private until you decide otherwise. It costs nothing: only free
GPU time is used.
