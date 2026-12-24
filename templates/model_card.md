---
license: apache-2.0
language: [{{languages}}]
library_name: sentence-transformers
pipeline_tag: text-ranking
base_model: {{base}}
---
# {{name}}

{{status}}

A small search reranker for Indian languages: it reads a question and a passage and gives one score, so the best passages
can be put on top.

## Results

{{results}}

## How to use

```python
from sentence_transformers import CrossEncoder

model = CrossEncoder("lipika-labs/{{name}}", max_length=512)
print(model.rank("your question", ["first passage", "second passage"]))
```

## What it is for, and what it is not for

- For: ordering 20 to 100 candidate passages for a question, in {{covered}}.
- Not for: finding candidates in a large collection, judging whether a passage is true, or other languages. The public test
  also covers languages this model was not trained on; their scores are in the table.

## Training data

{{sources}}

{{rows}} training rows, {{ai_rows}} of them written by an AI model.

## Check for test questions in the training data

{{overlap}}

## Limits

- Private test: Hindi, Bengali and Telugu questions come from the public MIRACL collection, so other models may have been
  trained on them. The romanised Hindi questions were written by an AI model, not by people.
- People did not mark every right passage in these tests, so no model can reach a perfect score.

## Notes from the lab

{{notes}}

## Reproduce

Scores come from `eval/scorers/reranker.py`, run `{{run}}`, in https://github.com/KunalVaidya99/lipika-labs.
Weights sha256 `{{sha256}}`. Licence: Apache-2.0. Base model: `{{base}}` (MIT).
