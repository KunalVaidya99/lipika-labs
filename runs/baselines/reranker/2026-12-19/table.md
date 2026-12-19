# Reranker baselines — dev suite v1 (f9c7d581ae3d)

nDCG@10. Macro = mean over all (set, language, slice) groups. Native / Romanised = mean over groups of that query form. Scored on a GitHub Actions CPU runner by eval/scorers/reranker.py; pairs/s is that runner's throughput.

| Model | Params | Macro | Native | Romanised | MIRACL hi | MIRACL bn | MIRACL te | IndicQA (11) | Hinglish rom. | Hinglish hi | Wiki hi/bn | Pairs/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `BAAI/bge-reranker-v2-m3` | 568M | 0.856 | 0.863 | 0.738 | 0.757 | 0.861 | 0.957 | 0.853 | 0.738 | 0.865 | 0.919 | 62.1 |
| `Alibaba-NLP/gte-multilingual-reranker-base` | 306M | 0.833 | 0.831 | 0.862 | 0.714 | 0.823 | 0.912 | 0.822 | 0.862 | 0.858 | 0.894 | 119.9 |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | 118M | 0.822 | 0.820 | 0.858 | 0.678 | 0.758 | 0.897 | 0.810 | 0.858 | 0.867 | 0.915 | 356.1 |
| `altslate/indic-rerank-small` | 141M | 0.783 | 0.781 | 0.812 | 0.696 | 0.820 | 0.926 | 0.759 | 0.812 | 0.682 | 0.900 | 151.5 |
| `Horizon-Labs/multilingual-reranker-base` | 308M | 0.773 | 0.768 | 0.859 | 0.725 | 0.807 | 0.894 | 0.722 | 0.859 | 0.833 | 0.926 | 80.2 |
| `Horizon-Labs/multilingual-reranker-small` | 141M | 0.757 | 0.753 | 0.831 | 0.695 | 0.771 | 0.862 | 0.716 | 0.831 | 0.751 | 0.922 | 152.1 |
| `quanfire-ai/rerank-gov-indic` | 118M | 0.724 | 0.724 | 0.727 | 0.459 | 0.485 | 0.633 | 0.748 | 0.727 | 0.809 | 0.848 | 350.1 |
| `first-stage` | – | 0.665 | 0.676 | 0.479 | 0.514 | 0.547 | 0.625 | 0.681 | 0.479 | 0.318 | 1.000 | 1581230.0 |
| `tomaarsen/Qwen3-Reranker-0.6B-seq-cls` | 596M | 0.396 | 0.370 | 0.847 | 0.351 | 0.252 | 0.255 | 0.278 | 0.847 | 0.833 | 0.772 | 14.8 |
| `cross-encoder/ms-marco-MiniLM-L6-v2` | 23M | 0.325 | 0.315 | 0.494 | 0.178 | 0.110 | 0.155 | 0.320 | 0.494 | 0.267 | 0.563 | 520.5 |
