# Reranker baselines — dev suite v1 (f9c7d581ae3d)

nDCG@10. Macro = mean over all (set, language, slice) groups. Native / Romanised = mean over groups of that query form. Scored on a GitHub Actions CPU runner by eval/scorers/reranker.py; pairs/s is that runner's throughput.

| Model | Params | Macro | Native | Romanised | MIRACL hi | MIRACL bn | MIRACL te | IndicQA (11) | Hinglish rom. | Hinglish hi | Wiki hi/bn | Pairs/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | 118M | 0.769 | 0.728 | 0.850 | 0.703 | – | – | 0.753 | 0.850 | – | – | 9.4 |
| `Alibaba-NLP/gte-multilingual-reranker-base` | 306M | 0.767 | 0.708 | 0.886 | 0.669 | – | – | 0.746 | 0.886 | – | – | 4.9 |
| `BAAI/bge-reranker-v2-m3` (incomplete: miracl) | 568M | 0.759 | 0.782 | 0.735 | – | – | – | 0.782 | 0.735 | – | – | 0.8 |
| `Horizon-Labs/multilingual-reranker-base` | 308M | 0.758 | 0.695 | 0.883 | 0.682 | – | – | 0.708 | 0.883 | – | – | 2.8 |
| `altslate/indic-rerank-small` | 141M | 0.733 | 0.683 | 0.832 | 0.598 | – | – | 0.768 | 0.832 | – | – | 5.4 |
| `Horizon-Labs/multilingual-reranker-small` | 141M | 0.722 | 0.660 | 0.847 | 0.635 | – | – | 0.685 | 0.847 | – | – | 4.3 |
| `quanfire-ai/rerank-gov-indic` | 118M | 0.627 | 0.563 | 0.755 | 0.415 | – | – | 0.711 | 0.755 | – | – | 15.2 |
| `first-stage` | – | 0.557 | 0.595 | 0.481 | 0.494 | – | – | 0.696 | 0.481 | – | – | – |
| `tomaarsen/Qwen3-Reranker-0.6B-seq-cls` (incomplete: miracl) | 596M | 0.316 | 0.191 | 0.441 | – | – | – | 0.191 | 0.441 | – | – | 0.5 |
| `cross-encoder/ms-marco-MiniLM-L6-v2` | 23M | 0.307 | 0.197 | 0.529 | 0.105 | – | – | 0.288 | 0.529 | – | – | 22.9 |
