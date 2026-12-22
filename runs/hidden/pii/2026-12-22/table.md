# PII baselines — hidden suite pii_hidden_a v1 (9ea17b3d1b9f)

360 private documents (36 with no personal details). Only these numbers leave the CI runner; the documents are never printed. Columns as in the dev table: exact F1 with 95% bootstrap interval, overlap F1, high-risk recall, character recall, false alarm rate, exact F1 by script. The documents are 60 distinct messages, each filled several times with different invented details; intervals resample whole messages. Only 6 distinct messages have no personal details, so the false alarm column is a rough indication, not a test of a target. Predicted labels with no v1 equivalent are ignored (not counted as false positives); they count only in char_redaction_recall and false_alarm_rate_any_label. Scored on a GitHub Actions CPU runner.

| Model | Params | Exact F1 [95% CI] | Overlap F1 | High-risk R | Char R | False alarm | Devanagari | Hinglish | English | Mixed | Docs/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 58M | 0.887 [0.848, 0.923] | 0.919 | 0.942 | 0.974 | 0.167 | 0.923 | 0.884 | 0.934 | 0.849 | 29.36 |
| `altslate/indic-pii-redactor-small` | 141M | 0.887 [0.833, 0.931] | 0.924 | 0.981 | 0.978 | 0.167 | 0.750 | 0.886 | 0.926 | 0.857 | 50.72 |
| `LatentAILabs/chitragupta-pii-indic` | 559M | 0.873 [0.817, 0.922] | 0.926 | 0.978 | 0.946 | 0.000 | 0.800 | 0.845 | 0.873 | 0.902 | 6.03 |
| `altslate/indic-pii-redactor-base` | 308M | 0.868 [0.820, 0.913] | 0.890 | 1.000 | 0.985 | 0.167 | 0.923 | 0.801 | 0.878 | 0.925 | 13.76 |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 17M | 0.798 [0.747, 0.851] | 0.883 | 0.849 | 0.936 | 0.167 | 0.667 | 0.784 | 0.879 | 0.741 | 62.7 |
| `fastino/gliner2-privacy-filter-PII-multi` | 307M | 0.757 [0.697, 0.813] | 0.806 | 0.785 | 0.791 | 0.667 | 0.111 | 0.755 | 0.757 | 0.783 | 4.05 |
| `urchade/gliner_multi_pii-v1` | 289M | 0.668 [0.604, 0.728] | 0.705 | 0.724 | 0.871 | 0.667 | 0.200 | 0.709 | 0.752 | 0.535 | 3.65 |
| `presidio-india` | – | 0.433 [0.366, 0.509] | 0.456 | 0.683 | 0.753 | 0.667 | 0.000 | 0.296 | 0.530 | 0.580 | 151.08 |
| `Horizon-Labs/pii-redactor-small` | 141M | 0.338 [0.261, 0.417] | 0.395 | 0.112 | 0.972 | 0.167 | 0.000 | 0.511 | 0.275 | 0.258 | 31.39 |
| `plingampally/meridianpii-hi-v2` | 57M | 0.314 [0.242, 0.393] | 0.329 | 0.144 | 0.852 | 0.333 | 0.632 | 0.305 | 0.368 | 0.258 | 72.81 |
| `rotalabs/sakshi-pii-in` | 237M | 0.208 [0.141, 0.274] | 0.238 | 0.115 | 0.260 | 0.833 | 0.000 | 0.190 | 0.229 | 0.226 | 36.42 |
| `ai4privacy/llama-ai4privacy-multilingual-categorical-anonymiser-openpii` | 150M | 0.030 [0.008, 0.056] | 0.132 | 0.045 | 0.436 | 0.000 | 0.000 | 0.015 | 0.078 | 0.000 | 8.37 |

## Exact F1 by label (complete models)

| Model | PERSON | ADDRESS | PHONE | EMAIL | AADHAAR | PAN | GSTIN | IFSC | UPI_ID | VEHICLE_REG | DATE_OF_BIRTH | BANK_ACCOUNT | VOTER_ID |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 0.726 | 0.624 | 0.753 | 0.804 | 0.906 | 0.850 | 0.784 | 0.905 | 0.594 | 0.820 | 0.960 | 0.902 | 0.826 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 0.727 | 0.809 | 0.759 | 1.000 | 0.881 | 0.957 | 0.789 | 0.976 | 1.000 | 0.831 | 1.000 | 0.961 | 0.894 |
| `Horizon-Labs/pii-redactor-small` | 0.811 | 0.581 | 0.403 | 0.815 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.233 | 0.000 | 0.000 |
| `LatentAILabs/chitragupta-pii-indic` | 0.906 | 0.158 | 0.946 | 0.970 | 0.970 | 0.880 | 0.800 | 1.000 | 0.981 | 1.000 | 0.972 | 0.908 | 1.000 |
| `ai4privacy/llama-ai4privacy-multilingual-categorical-anonymiser-openpii` | 0.000 | 0.000 | 0.250 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| `altslate/indic-pii-redactor-base` | 0.719 | 1.000 | 1.000 | 1.000 | 0.889 | 0.852 | 0.784 | 0.419 | 1.000 | 0.868 | 1.000 | 0.955 | 0.706 |
| `altslate/indic-pii-redactor-small` | 0.769 | 1.000 | 0.887 | 0.884 | 0.873 | 0.861 | 0.800 | 0.854 | 1.000 | 0.966 | 1.000 | 0.909 | 0.679 |
| `fastino/gliner2-privacy-filter-PII-multi` | 0.576 | 0.000 | 0.765 | 0.830 | 0.950 | 0.947 | 0.839 | 1.000 | 0.000 | 0.778 | 1.000 | 0.703 | 1.000 |
| `plingampally/meridianpii-hi-v2` | 0.362 | 0.532 | 0.529 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.701 | 0.000 |
| `presidio-india` | 0.070 | 0.000 | 0.713 | 1.000 | 0.970 | 0.605 | 0.800 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 | 0.909 |
| `rotalabs/sakshi-pii-in` | 0.265 | 0.729 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.699 | 0.000 | 0.000 |
| `urchade/gliner_multi_pii-v1` | 0.297 | 0.708 | 0.741 | 0.802 | 0.941 | 0.848 | 0.864 | 1.000 | 0.140 | 0.455 | 0.927 | 0.579 | 0.889 |
