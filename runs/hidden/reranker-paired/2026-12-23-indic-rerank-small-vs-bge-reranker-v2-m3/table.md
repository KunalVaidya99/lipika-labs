# Rerankers compared on the same 1081 private questions

A = `altslate/indic-rerank-small`, B = `BAAI/bge-reranker-v2-m3`. Scores are nDCG@10 (0 to 1, higher is better). The last column is A minus B with its 95% interval; if the interval includes 0, this test does not show a difference.

| Questions | A | B | A minus B [95% CI] |
| --- | --- | --- | --- |
| **Average of 4** | 0.863 | 0.844 | +0.019 [+0.004, +0.033] |
| Hindi | 0.799 | 0.819 | -0.020 [-0.037, -0.003] |
| Bengali | 0.911 | 0.915 | -0.004 [-0.011, +0.003] |
| Telugu | 0.958 | 0.963 | -0.004 [-0.011, +0.002] |
| Romanised Hindi | 0.784 | 0.681 | +0.103 [+0.050, +0.157] |
