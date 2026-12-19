# PII baselines — dev suite v1 (453f9068ebea)

Documents: indiapii 1500, indicpiidetx 1500, ylemis 1500 (seeded sample, at most 1500 per set). Exact F1 = entity-level typed micro F1 with exact character spans (primary), 95% bootstrap interval. Overlap F1 = any overlap and the same type. High-risk R = exact recall on AADHAAR, PAN, UPI_ID, PHONE, GSTIN, DATE_OF_BIRTH. Char R = share of gold characters covered by any prediction, any type. False alarm = share of no-PII documents with a counted prediction. Set and script columns are exact F1. Predicted labels with no v1 equivalent are ignored (not counted as false positives); they count only in char_redaction_recall and false_alarm_rate_any_label. Scored on a GitHub Actions CPU runner by eval/scorers/pii.py; docs/s is that runner's throughput. Incomplete models show no overall numbers.

| Model | Params | Exact F1 [95% CI] | Overlap F1 | High-risk R | Char R | False alarm | IndicPIIDetX | IndiaPII | Ylemis | Devanagari | Hinglish | English | Mixed | Docs/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `LatentAILabs/chitragupta-pii-indic` (--limit run: first N docs per shard only) | 559M | 0.930 [0.888, 0.965] | 0.957 | 0.962 | 0.969 | 0.000 | 0.970 | 0.914 | 0.902 | 0.846 | 0.791 | 0.969 | 0.750 | 1.94 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` (--limit run: first N docs per shard only) | 58M | 0.888 [0.848, 0.927] | 0.944 | 0.949 | 0.995 | 0.167 | 0.982 | 0.802 | 0.940 | 1.000 | 0.771 | 0.903 | 1.000 | 13.95 |
| `altslate/indic-pii-redactor-base` (--limit run: first N docs per shard only) | 308M | 0.874 [0.792, 0.937] | 0.922 | 0.937 | 0.903 | 0.333 | 0.729 | 0.957 | 0.895 | 1.000 | 0.944 | 0.849 | 1.000 | 3.53 |
| `altslate/indic-pii-redactor-small` (--limit run: first N docs per shard only) | 141M | 0.841 [0.735, 0.921] | 0.872 | 0.949 | 0.795 | 0.167 | 0.529 | 0.970 | 0.922 | 0.800 | 0.917 | 0.825 | 1.000 | 9.09 |
| `fastino/gliner2-privacy-filter-PII-multi` (--limit run: first N docs per shard only) | 307M | 0.841 [0.768, 0.900] | 0.869 | 0.886 | 0.801 | 0.500 | 0.824 | 0.820 | 0.913 | 0.923 | 0.833 | 0.833 | 1.000 | 2.53 |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` (--limit run: first N docs per shard only) | 17M | 0.829 [0.763, 0.893] | 0.939 | 0.924 | 0.955 | 0.000 | 0.864 | 0.769 | 0.909 | 1.000 | 0.741 | 0.832 | 1.000 | 50.0 |
| `plingampally/meridianpii-hi-v2` (--limit run: first N docs per shard only) | 57M | 0.661 [0.580, 0.736] | 0.703 | 0.329 | 0.953 | 0.833 | 0.793 | 0.624 | 0.521 | 0.560 | 0.474 | 0.710 | 0.500 | 25.0 |
| `Horizon-Labs/pii-redactor-small` (--limit run: first N docs per shard only) | 141M | 0.638 [0.535, 0.730] | 0.655 | 0.317 | 0.979 | 0.500 | 0.876 | 0.500 | 0.542 | 0.500 | 0.347 | 0.707 | 0.750 | 8.22 |
| `presidio-india` (--limit run: first N docs per shard only) | – | 0.587 [0.485, 0.693] | 0.616 | 0.785 | 0.772 | 0.667 | 0.727 | 0.428 | 0.731 | 0.696 | 0.264 | 0.661 | 0.571 | 28.57 |
| `rotalabs/sakshi-pii-in` (--limit run: first N docs per shard only) | 237M | 0.480 [0.398, 0.561] | 0.556 | 0.025 | 0.517 | 0.333 | 0.684 | 0.265 | 0.538 | 0.600 | 0.197 | 0.526 | 0.571 | 6.06 |
| `ai4privacy/llama-ai4privacy-multilingual-categorical-anonymiser-openpii` (--limit run: first N docs per shard only) | 150M | 0.106 [0.064, 0.155] | 0.375 | 0.215 | 0.316 | 0.667 | 0.073 | 0.151 | 0.056 | 0.000 | 0.261 | 0.089 | 0.000 | 3.16 |
| `urchade/gliner_multi_pii-v1` (missing: no shard returned; the job failed or was not run) | – | – | – | – | – | – | – | – | – | – | – | – | – | – |

## Exact F1 by label (complete models)

| Model | PERSON | ADDRESS | PHONE | EMAIL | AADHAAR | PAN | GSTIN | IFSC | UPI_ID | VEHICLE_REG | DATE_OF_BIRTH | BANK_ACCOUNT | VOTER_ID |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 0.825 | 0.235 | 0.941 | 1.000 | 0.947 | 0.974 | 1.000 | 1.000 | 0.889 | 0.000 | 1.000 | 1.000 | 1.000 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 0.923 | 0.429 | 0.943 | 1.000 | 0.923 | 0.974 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.966 | 1.000 |
| `Horizon-Labs/pii-redactor-small` | 0.915 | 0.702 | 0.658 | 0.600 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.176 | 0.000 |
| `LatentAILabs/chitragupta-pii-indic` | 0.933 | 0.794 | 0.963 | 1.000 | 1.000 | 0.976 | 1.000 | 0.938 | 0.875 | 1.000 | 1.000 | 0.938 | 1.000 |
| `ai4privacy/llama-ai4privacy-multilingual-categorical-anonymiser-openpii` | 0.000 | 0.028 | 0.540 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| `altslate/indic-pii-redactor-base` | 0.830 | 0.935 | 0.893 | 1.000 | 0.947 | 0.884 | 1.000 | 0.903 | 1.000 | 0.500 | 0.500 | 0.875 | 0.600 |
| `altslate/indic-pii-redactor-small` | 0.644 | 0.984 | 0.926 | 1.000 | 0.947 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.667 | 0.788 | 0.500 |
| `fastino/gliner2-privacy-filter-PII-multi` | 0.899 | 0.324 | 0.981 | 0.923 | 0.950 | 0.864 | 1.000 | 0.968 | 0.222 | 0.667 | 1.000 | 0.800 | 1.000 |
| `plingampally/meridianpii-hi-v2` | 0.805 | 0.740 | 0.800 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.757 | 0.000 |
| `presidio-india` | 0.632 | 0.000 | 0.912 | 1.000 | 0.882 | 0.528 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 |
| `rotalabs/sakshi-pii-in` | 0.750 | 0.471 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.333 | 0.000 | 0.000 |
