# Review 1: are these the right tests and targets? (DRAFT, not ready for Kunal)

**In one sentence:** the test sets and the comparison with existing models are nearly done, and your
approval is the last step before we start building training data and our own models.

## What this is
Lipika Labs wants to publish two small, free models for Indian-language text:
1. **A search re-ranker.** A search engine finds 20 to 100 passages; this model puts the best ones first.
   It should work when people type Hindi in Roman letters ("kiraya receipt kaise banaye").
2. **A personal-detail finder.** It marks names, phone numbers, Aadhaar, PAN, UPI IDs and similar in a
   message so they can be hidden.

Before building, we measured the free models that already exist. Each was scored on public tests and on a
private test that the building agent never sees.

## A real example
_To add: one public question with what three models ranked first, and one public message with what three
detectors found. Never from a private test._

## What we found: search re-ranker
Score: 0 to 1 for how well the right passage is ranked near the top; higher is better.

| Model | Size (million parameters) | Public test | Private test | Private, Roman-letter Hindi only |
| --- | --- | --- | --- | --- |
| altslate small | 141 | 0.783 | 0.863 | 0.784 |
| mMiniLM | 118 | 0.822 | 0.760 | 0.493 |
| Horizon small | 141 | 0.757 | 0.804 | 0.654 |
| BGE v2 m3 (four times larger) | 568 | 0.856 | 0.844 | 0.681 |

- No small model is best on both tests. A model that is good on both is the opening for us.
- altslate is already strong on Roman-letter Hindi. We cannot claim that as new.
- _Pending: the gte model (306 million) on the private test._

## What we found: personal-detail finder
Accuracy: 0 to 1; a detail counts only if its type and its exact start and end are right. False alarms: share of messages
without personal details where the model still marks something.

| Model | Size (million parameters) | Public accuracy | Private accuracy | Private false alarms |
| --- | --- | --- | --- | --- |
| altslate small | 141 | 0.815 | 0.883 | 34% |
| CobuildX 58M | 58 | 0.874 | 0.869 | 29% |
| Chitragupta (large) | 559 | 0.897 | 0.828 | 46% |

- The two best small models cannot be separated on accuracy: compared on the same 740 messages, the gap is 0.015 and
  could be anything from -0.007 to +0.036.
- altslate finds more of the sensitive numbers (99% against 94%).
- False alarms are the clearest weakness of every accurate model. Our test is hard on purpose: about half of its
  messages without personal details contain a look-alike code such as an order number.

## Limits you should know
- An AI model wrote the private messages and the Roman-letter questions. Real typing is messier.
- The other private search questions come from a public collection that some existing models were trained on,
  so those models may look better than they are.
- Only 119 private questions are in Roman letters, so small gaps there mean little.

## What needs your decision
1. **The two test sets and the two plans** (`discovery/reranker.md`, `discovery/pii.md`). Recommendation: approve.
2. **How we prove a win on personal details.** The current rule needs a lead of about 0.035 on this test. Recommendation:
   compare both models on the same messages and ask for a lead of at least 0.02 whose likely range stays above zero.
   In practice that needs a lead of about 0.022 or more.
3. **The false alarm target (15% or less).** No existing model meets it on the private test. Recommendation: keep 15% as
   the goal for the public test, and on the private test ask for clearly fewer false alarms than the best small model.
4. **The search target.** Recommendation: beat the best small model on each test by 0.02 (altslate on the private one,
   mMiniLM on the public one), and drop the target "0.10 above BGE on Roman-letter questions", because
   altslate already meets it.

Nothing is trained and no training data is built before you approve.
