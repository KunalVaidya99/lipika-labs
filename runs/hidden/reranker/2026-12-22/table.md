# Reranker baselines — private test

nDCG@10: a 0-to-1 score for how well the right passages are ranked near the top; higher is better. Private questions: 178 Hindi, 260 Bengali and 524 Telugu (held-out MIRACL training questions) and 119 romanised Hindi questions written by an AI model, not by people. "Same questions in Devanagari" is the score on the Hindi originals of those romanised questions (not part of the average). MIRACL's training questions are public, so existing models may have been trained on the three native-script sets; this was not checked. `first-stage` is keyword search (BM25) order. Only sums leave the CI runner; questions and passages are never printed. Scored on GitHub Actions CPU runners by eval/scorers/reranker.py.

| Model | Params | Average of 4 [95% CI] | Hindi | Bengali | Telugu | Romanised Hindi | Same questions in Devanagari | Pairs/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `altslate/indic-rerank-small` | 141M | 0.863 [0.847, 0.879] | 0.799 | 0.911 | 0.958 | 0.784 | 0.798 | 3.0 |
| `BAAI/bge-reranker-v2-m3` | 568M | 0.844 [0.827, 0.861] | 0.819 | 0.915 | 0.963 | 0.681 | 0.818 | 0.7 |
| `jinaai/jina-reranker-v2-base-multilingual` | 278M | 0.844 [0.826, 0.862] | 0.872 | 0.958 | 0.973 | 0.573 | 0.880 | 1.9 |
| `Horizon-Labs/multilingual-reranker-base` | 308M | 0.828 [0.810, 0.845] | 0.806 | 0.880 | 0.922 | 0.701 | 0.806 | 1.2 |
| `Horizon-Labs/multilingual-reranker-small` | 141M | 0.804 [0.786, 0.822] | 0.802 | 0.849 | 0.911 | 0.654 | 0.792 | 3.1 |
| `tomaarsen/Qwen3-Reranker-0.6B-seq-cls` | 596M | 0.773 [0.754, 0.792] | 0.737 | 0.801 | 0.891 | 0.662 | 0.730 | 0.3 |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | 118M | 0.760 [0.742, 0.779] | 0.767 | 0.862 | 0.920 | 0.493 | 0.768 | 5.8 |
| `quanfire-ai/rerank-gov-indic` | 118M | 0.657 [0.637, 0.677] | 0.638 | 0.660 | 0.812 | 0.519 | 0.641 | 11.0 |
| `first-stage` | – | 0.580 [0.557, 0.603] | 0.538 | 0.548 | 0.688 | 0.546 | 0.546 | – |
| `cross-encoder/ms-marco-MiniLM-L6-v2` | 23M | 0.262 [0.243, 0.281] | 0.322 | 0.209 | 0.302 | 0.215 | 0.300 | 14.3 |
| `Alibaba-NLP/gte-multilingual-reranker-base` (missing: no result returned) | – | – | – | – | – | – | – | – |
