# Reranker baselines — private test

nDCG@10: a 0-to-1 score for how well the right passages are ranked near the top; higher is better. Private questions: 178 Hindi, 260 Bengali and 524 Telugu (held-out MIRACL training questions) and 119 romanised Hindi questions written by an AI model, not by people. "Same questions in Devanagari" is the score on the Hindi originals of those romanised questions (not part of the average). MIRACL's training questions are public, so existing models may have been trained on the three native-script sets; this was not checked. `first-stage` is keyword search (BM25) order. Only sums leave the CI runner; questions and passages are never printed. Scored on GitHub Actions CPU runners by eval/scorers/reranker.py.

| Model | Params | Average of 4 [95% CI] | Hindi | Bengali | Telugu | Romanised Hindi | Same questions in Devanagari | Pairs/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `Alibaba-NLP/gte-multilingual-reranker-base` | 306M | 0.825 [0.809, 0.841] | 0.856 | 0.901 | 0.966 | 0.576 | 0.849 | 0.3 |
