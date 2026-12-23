# PII models compared on the same 740 messages

A = `altslate/indic-pii-redactor-small`, B = `CobuildX-AI/cbx-indic-pii-extractor-58M`. Test 061da93d5554. The last column is A minus B with its 95% interval; if the interval includes 0, this test does not show a difference.

| Measure | A | B | A minus B [95% CI] |
| --- | --- | --- | --- |
| Exact F1 | 0.883 | 0.869 | +0.015 [-0.007, +0.036] |
| Overlap F1 | 0.909 | 0.902 | +0.007 [-0.008, +0.023] |
| High-risk recall | 0.992 | 0.941 | +0.051 [+0.030, +0.074] |
| Character recall | 0.975 | 0.977 | -0.002 [-0.013, +0.009] |
| False alarms (lower is better) | 0.344 | 0.287 | +0.057 [+0.000, +0.117] |
