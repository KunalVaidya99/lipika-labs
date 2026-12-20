# Reranker baselines — dev suite v1 (4fc4b6c3cd8a)

nDCG@10. Macro = mean over all (set, language, slice) groups. Native / Romanised = mean over groups of that query form. Scored on a Kaggle Tesla T4 GPU by eval/scorers/reranker.py; pairs/s is throughput on that hardware.

| Model | Params | Macro | Native | Romanised | MIRACL hi | MIRACL bn | MIRACL te | IndicQA (11) | Hinglish rom. | Hinglish hi | Wiki hi/bn | Pairs/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `jinaai/jina-reranker-v2-base-multilingual` | 278M | 0.841 | 0.853 | 0.646 | 0.705 | 0.842 | 0.930 | 0.848 | 0.646 | 0.869 | 0.914 | 110.1 |
