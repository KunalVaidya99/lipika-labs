# Review: are these the right test and the right goals for our personal-details model?

**In one sentence:** the test and the comparison with existing tools are done, and your approval is the last step
before this model can be trained. It is our second model; the search model goes first.

## What this is
The goal you set on 23 December 2026: build the best model for finding personal details in Indian languages.
It marks names, addresses, phone numbers, Aadhaar, PAN, UPI IDs and similar in a message, so they can be hidden
before the message is stored or shared.

- **First release:** Hindi, Hinglish (Hindi typed in English letters) and English.
- **Next releases:** more Indian languages, a few at a time.
- **Order:** the search model is trained first and has its own review (`docs/reranker_review.md`).

## Real examples (from public tests; the details in them are invented)

**1. A false alarm.** This message has no personal details:

> ऑर्डर संख्या 5566778 भेज दिया गया; चालान 99120, बॉक्स 14 में पैक किया गया।
> (Order number 5566778 has been sent; challan 99120, packed in box 14.)

| Tool | What it marked |
| --- | --- |
| Chitragupta | nothing (correct) |
| CobuildX 58M | nothing (correct) |
| altslate small | "99" from the challan number, as an address (wrong) |

**2. A messy record.** It holds a name, an Aadhaar number and a phone number (digits hidden here):

> {{"customer":"Sneha Das","aadhaar":"XXXX XXXX 5655","phone":"+91 XXXXX 94638"}}

| Tool | What it marked |
| --- | --- |
| Chitragupta | all three, exactly right |
| CobuildX 58M | one long piece from the name to the phone number, called a phone number (wrong) |
| altslate small | the name and Aadhaar right; the phone number with stray punctuation (counted as wrong) |

## How good are today's tools?
Accuracy runs from 0 to 1. A detail counts only if its type and its exact start and end are right. False alarms are the
share of messages without personal details where the tool still marks something; lower is better.

| Tool | Size (million parameters) | Public test | Private test | False alarms, private test |
| --- | --- | --- | --- | --- |
| Chitragupta | 559 | **0.935** | 0.828 | 46% |
| CobuildX 58M | 58 | 0.901 | 0.869 | 29% |
| altslate small | 141 | 0.896 | **0.883** | 34% |

- **No tool is best on both tests.** That is our opening.
- **All of them raise too many false alarms.** About half of the private messages without personal details contain a
  look-alike, such as an order number, so everyday rates are probably lower.
- **altslate and CobuildX are too close to separate** on the private test.
- The public column covers Hindi, Hinglish and English only, and corrects a gap in one public set: its chat logs do not
  label the customer's name, so tools that rightly marked it lost points. Without the correction the scores are 0.911,
  0.878 and 0.896.

## Limits you should know
- An AI model wrote the private messages, and another call to it checked them. Real typing is messier.
- Only 61 of the 740 private messages are fully in Hindi script, so the Hindi-script score is rough.
- The public test cannot tell us much about false alarms: its messages without personal details are only 73 different texts.
- We have no private test yet for the later languages. Making one needs paid AI calls, so you will get a price first.

## What needs your decision
1. **The test and the plan** (`discovery/pii.md`). Recommendation: approve.
2. **What "best" means.** Recommendation, on Hindi, Hinglish and English:
   - private test: ahead of the best tool of any size by at least 0.02 (today that means about 0.90), with both tools
     compared on the same messages and the likely range of the lead staying above zero;
   - public test: at least level with the best tool of any size (today 0.935).
   This is hard: the public leader is four times bigger than the model we plan. If we reach only the first, we say
   exactly that and do not claim "best".
3. **False alarms.** The plan says 15% or less, and no tool is near that on the private test. Recommendation: keep 15% as
   the goal, and require clearly fewer than the best rival (CobuildX 17M and GLiNER2 are lowest among usable tools, at 21%,
   but they are less accurate) before we publish.

**To approve all three as recommended, reply "approved" on the GitHub issue.** Or say what to change.

Nothing is trained and no training examples are written before you approve.
