# PII baselines — dev suite v1 (453f9068ebea)

Documents: indiapii 1500, indicpiidetx 1500, ylemis 1500 (seeded sample, at most 1500 per set). Exact F1 = entity-level typed micro F1 with exact character spans (primary), 95% bootstrap interval. Overlap F1 = any overlap and the same type. High-risk R = exact recall on AADHAAR, PAN, UPI_ID, PHONE, GSTIN, DATE_OF_BIRTH. Char R = share of gold characters covered by any prediction, any type. False alarm = share of no-PII documents with a counted prediction. Set and script columns are exact F1. Predicted labels with no v1 equivalent are ignored (not counted as false positives); they count only in char_redaction_recall and false_alarm_rate_any_label. Scored on a GitHub Actions CPU runner by eval/scorers/pii.py; docs/s is that runner's throughput. Incomplete models show no overall numbers.

| Model | Params | Exact F1 [95% CI] | Overlap F1 | High-risk R | Char R | False alarm | IndicPIIDetX | IndiaPII | Ylemis | Devanagari | Hinglish | English | Mixed | Docs/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `LatentAILabs/chitragupta-pii-indic` | 559M | 0.897 [0.892, 0.902] | 0.948 | 0.979 | 0.936 | 0.197 | 0.864 | 0.935 | 0.849 | 0.863 | 0.852 | 0.936 | 0.799 | 1.56 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 58M | 0.874 [0.868, 0.879] | 0.938 | 0.965 | 0.971 | 0.127 | 0.876 | 0.830 | 0.975 | 0.955 | 0.833 | 0.881 | 0.865 | 15.98 |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 17M | 0.830 [0.824, 0.836] | 0.914 | 0.955 | 0.925 | 0.142 | 0.793 | 0.805 | 0.936 | 0.896 | 0.803 | 0.850 | 0.853 | 43.86 |
| `altslate/indic-pii-redactor-small` | 141M | 0.815 [0.806, 0.824] | 0.867 | 0.943 | 0.817 | 0.234 | 0.449 | 0.950 | 0.869 | 0.730 | 0.865 | 0.915 | 0.759 | 7.23 |
| `altslate/indic-pii-redactor-base` | 308M | 0.809 [0.801, 0.818] | 0.864 | 0.965 | 0.877 | 0.384 | 0.512 | 0.919 | 0.882 | 0.810 | 0.859 | 0.892 | 0.770 | 5.67 |
| `fastino/gliner2-privacy-filter-PII-multi` | 307M | 0.796 [0.788, 0.803] | 0.841 | 0.815 | 0.746 | 0.546 | 0.700 | 0.802 | 0.915 | 0.871 | 0.732 | 0.850 | 0.818 | 2.88 |
| `urchade/gliner_multi_pii-v1` | 289M | 0.700 [0.687, 0.712] | 0.737 | 0.786 | 0.835 | 0.468 | 0.382 | 0.841 | 0.883 | 0.665 | 0.673 | 0.871 | 0.507 | 2.45 |
| `plingampally/meridianpii-hi-v2` | 57M | 0.558 [0.549, 0.567] | 0.612 | 0.372 | 0.867 | 0.612 | 0.412 | 0.615 | 0.634 | 0.638 | 0.582 | 0.642 | 0.573 | 18.27 |
| `Horizon-Labs/pii-redactor-small` | 141M | 0.535 [0.523, 0.546] | 0.627 | 0.341 | 0.932 | 0.517 | 0.435 | 0.540 | 0.663 | 0.553 | 0.454 | 0.639 | 0.521 | 8.3 |
| `presidio-india` | – | 0.460 [0.450, 0.469] | 0.495 | 0.789 | 0.689 | 0.602 | 0.304 | 0.450 | 0.743 | 0.558 | 0.288 | 0.605 | 0.347 | 71.32 |
| `rotalabs/sakshi-pii-in` | 237M | 0.399 [0.391, 0.408] | 0.522 | 0.030 | 0.485 | 0.404 | 0.482 | 0.271 | 0.535 | 0.538 | 0.290 | 0.387 | 0.409 | 7.47 |
| `ai4privacy/llama-ai4privacy-multilingual-categorical-anonymiser-openpii` | 150M | 0.082 [0.078, 0.087] | 0.319 | 0.154 | 0.341 | 0.479 | 0.045 | 0.110 | 0.069 | 0.016 | 0.143 | 0.095 | 0.049 | 3.61 |

## Exact F1 by label (complete models)

| Model | PERSON | ADDRESS | PHONE | EMAIL | AADHAAR | PAN | GSTIN | IFSC | UPI_ID | VEHICLE_REG | DATE_OF_BIRTH | BANK_ACCOUNT | VOTER_ID |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 0.808 | 0.355 | 0.975 | 0.965 | 0.930 | 0.971 | 0.995 | 0.993 | 0.919 | 0.878 | 0.960 | 0.953 | 0.931 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 0.885 | 0.460 | 0.972 | 0.985 | 0.927 | 0.978 | 0.998 | 0.992 | 0.997 | 0.932 | 0.997 | 0.939 | 0.946 |
| `Horizon-Labs/pii-redactor-small` | 0.668 | 0.635 | 0.790 | 0.525 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.037 | 0.036 | 0.309 | 0.000 |
| `LatentAILabs/chitragupta-pii-indic` | 0.910 | 0.661 | 0.974 | 0.979 | 0.989 | 0.966 | 0.965 | 0.974 | 0.961 | 0.905 | 0.875 | 0.865 | 0.817 |
| `ai4privacy/llama-ai4privacy-multilingual-categorical-anonymiser-openpii` | 0.006 | 0.022 | 0.382 | 0.020 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| `altslate/indic-pii-redactor-base` | 0.643 | 0.856 | 0.957 | 0.972 | 0.854 | 0.910 | 0.959 | 0.878 | 0.954 | 0.721 | 0.715 | 0.817 | 0.612 |
| `altslate/indic-pii-redactor-small` | 0.610 | 0.773 | 0.966 | 0.919 | 0.918 | 0.967 | 0.941 | 0.998 | 0.948 | 0.938 | 0.600 | 0.865 | 0.596 |
| `fastino/gliner2-privacy-filter-PII-multi` | 0.853 | 0.370 | 0.924 | 0.807 | 0.881 | 0.823 | 0.808 | 0.903 | 0.092 | 0.820 | 0.806 | 0.904 | 0.894 |
| `plingampally/meridianpii-hi-v2` | 0.631 | 0.659 | 0.788 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.696 | 0.000 |
| `presidio-india` | 0.342 | 0.000 | 0.923 | 0.973 | 0.870 | 0.488 | 0.995 | 0.000 | 0.000 | 0.601 | 0.000 | 0.000 | 0.983 |
| `rotalabs/sakshi-pii-in` | 0.659 | 0.395 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.310 | 0.000 | 0.000 |
| `urchade/gliner_multi_pii-v1` | 0.539 | 0.713 | 0.932 | 0.630 | 0.911 | 0.793 | 0.734 | 0.965 | 0.329 | 0.839 | 0.760 | 0.851 | 0.831 |
