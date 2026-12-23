# Review: are these the right tests and the right goals for our search model?

**In one sentence:** the tests and the comparison with today's tools are ready, and your approval is the last step before we
prepare training examples and train our first model.

## What this is
A search engine, or a chatbot that answers from documents, first finds 20 to 100 passages that might hold the answer. Our model
reads the question and each passage and puts the best ones on top.

- **Languages:** Hindi, Bengali and Telugu, where real people have marked the right answers; Marathi, Tamil, Gujarati, Kannada
  and Malayalam with questions we write; and Hinglish (Hindi typed in English letters).
- **Size:** small enough to run on an ordinary computer (about 140 million parameters).
- **Order:** this model is trained first, the personal-details model second.

## A real example (from a public test)

> 1947 में भारत के स्वतंत्र होने के पश्चात तक हरियाणा किस प्रान्त का भाग था?
> (Which province was Haryana part of until after India became independent in 1947?)

There were 20 passages. The right one is about the history of Haryana and says it was part of Punjab province.

| Tool | Where it put the right passage |
| --- | --- |
| Plain keyword search | last, 20th of 20 (it put a passage about Bengal first) |
| mMiniLM | 2nd |
| altslate small | 1st |
| BGE | 1st |

## How good are today's tools?
Scores run from 0 to 1 and show how near the top the right passages are; higher is better.

| Tool | Size (million parameters) | Public test | Private test | Private test, Hinglish only |
| --- | --- | --- | --- | --- |
| BGE v2 m3 | 568 | **0.856** | 0.844 | 0.681 |
| gte | 306 | 0.833 | being measured | being measured |
| mMiniLM | 118 | 0.822 | 0.760 | 0.493 |
| altslate small | 141 | 0.783 | **0.863** | **0.784** |
| Horizon small | 141 | 0.757 | 0.804 | 0.654 |
| Plain keyword search | - | 0.654 | 0.580 | 0.546 |

- **No small tool is best on both tests.** A small model that is good on both is our opening.
- **altslate is a strong rival.** On the private test it scores as well as BGE, which is four times bigger.
- **Hinglish is still the weakest area.** The best score is 0.784, against 0.96 to 0.97 for the top tools in Telugu.

## Limits you should know
- **The public Hinglish test is too easy.** On average 8 of its 20 passages count as right answers, so we will not use it as
  proof. The private Hinglish test has only 119 questions, written by an AI model, so small gaps there mean little.
- **Some right answers are marked wrong.** People marked only the passages they looked at. For "which state is Sambhar Lake in?",
  altslate and BGE both put first a passage that says Rajasthan, and the test counts it as wrong. This affects every tool, so
  the comparison is still useful, but nobody can reach 1.0.
- **The private Hindi, Bengali and Telugu questions come from a public collection** that some rivals were trained on. They may
  look better than they are, which makes our job harder, not easier.
- We have no private test for the other five languages; the public test covers them.

## What needs your decision
1. **The tests and the plan** (`discovery/reranker.md`). Recommendation: approve.
2. **What we must beat.** Recommendation:
   - private test: ahead of altslate small by at least 0.02 (today that means about 0.88), compared on the same questions, with
     the likely range of the lead staying above zero;
   - public test: ahead of mMiniLM, the best small tool there, by at least 0.02 (about 0.84);
   - private Hinglish: not behind altslate small.
   This replaces the old goal "0.10 above BGE on Hinglish", because altslate already does that.
3. **What we may claim.** If we meet goal 2: "the best small search model for Indian languages on our tests". We say "best of any
   size" only if we also reach BGE's 0.856 on the public test.
4. **When to stop.** After 3 full training runs or 60 hours of free GPU time without a clear win, we stop and tell you.

**To approve all four as recommended, reply "approved" on the GitHub issue.** Or say what to change.

Training uses free GPUs only. Writing extra training questions with an AI model would cost money; you get a price first.
Nothing is trained before you approve.
