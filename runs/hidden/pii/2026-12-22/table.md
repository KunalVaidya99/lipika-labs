# PII baselines — hidden suite pii_hidden_a v2 (061da93d5554)

740 private documents (209 with no personal details). Only these numbers leave the CI runner; the documents are never printed. Columns as in the dev table: exact F1 with 95% bootstrap interval, overlap F1, high-risk recall, character recall, false alarm rate, exact F1 by script. The documents are 740 distinct messages, each filled several times with different invented details; intervals resample whole messages. Only 209 distinct messages have no personal details, so the false alarm column is a rough indication, not a test of a target. Predicted labels with no v1 equivalent are ignored (not counted as false positives); they count only in char_redaction_recall and false_alarm_rate_any_label. Scored on a GitHub Actions CPU runner.

| Model | Params | Exact F1 [95% CI] | Overlap F1 | High-risk R | Char R | False alarm | Devanagari | Hinglish | English | Mixed | Docs/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `altslate/indic-pii-redactor-small` | 141M | 0.883 [0.865, 0.900] | 0.909 | 0.992 | 0.975 | 0.344 | 0.790 | 0.901 | 0.881 | 0.875 | 30.08 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 58M | 0.869 [0.853, 0.885] | 0.902 | 0.941 | 0.977 | 0.287 | 0.816 | 0.888 | 0.892 | 0.829 | 29.64 |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 17M | 0.832 [0.811, 0.853] | 0.891 | 0.873 | 0.946 | 0.206 | 0.816 | 0.858 | 0.854 | 0.782 | 57.92 |
| `altslate/indic-pii-redactor-base` | 308M | 0.830 [0.808, 0.851] | 0.845 | 1.000 | 0.987 | 0.455 | 0.886 | 0.811 | 0.830 | 0.846 | 9.48 |
| `LatentAILabs/chitragupta-pii-indic` | 559M | 0.828 [0.807, 0.846] | 0.885 | 0.990 | 0.927 | 0.464 | 0.776 | 0.817 | 0.816 | 0.857 | 6.55 |
| `fastino/gliner2-privacy-filter-PII-multi` | 307M | 0.764 [0.743, 0.786] | 0.816 | 0.793 | 0.785 | 0.206 | 0.750 | 0.729 | 0.802 | 0.768 | 5.41 |
| `urchade/gliner_multi_pii-v1` | 289M | 0.671 [0.648, 0.693] | 0.727 | 0.711 | 0.852 | 0.416 | 0.508 | 0.670 | 0.739 | 0.600 | 5.79 |
| `presidio-india` | – | 0.372 [0.349, 0.397] | 0.398 | 0.653 | 0.743 | 0.632 | 0.339 | 0.236 | 0.553 | 0.503 | 95.86 |
| `Horizon-Labs/pii-redactor-small` | 141M | 0.353 [0.325, 0.384] | 0.400 | 0.160 | 0.967 | 0.206 | 0.105 | 0.373 | 0.415 | 0.292 | 39.15 |
| `plingampally/meridianpii-hi-v2` | 57M | 0.302 [0.278, 0.329] | 0.316 | 0.156 | 0.864 | 0.411 | 0.452 | 0.296 | 0.324 | 0.265 | 51.37 |
| `rotalabs/sakshi-pii-in` | 237M | 0.209 [0.184, 0.233] | 0.260 | 0.148 | 0.304 | 0.579 | 0.300 | 0.152 | 0.262 | 0.229 | 16.49 |
| `ai4privacy/llama-ai4privacy-multilingual-categorical-anonymiser-openpii` | 150M | 0.025 [0.015, 0.036] | 0.143 | 0.037 | 0.448 | 0.215 | 0.000 | 0.018 | 0.053 | 0.009 | 4.64 |

## Exact F1 by label (complete models)

| Model | PERSON | ADDRESS | PHONE | EMAIL | AADHAAR | PAN | GSTIN | IFSC | UPI_ID | VEHICLE_REG | DATE_OF_BIRTH | BANK_ACCOUNT | VOTER_ID |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 0.885 | 0.761 | 0.748 | 0.834 | 0.873 | 0.857 | 0.693 | 0.943 | 0.710 | 0.772 | 0.993 | 0.906 | 0.907 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 0.741 | 0.805 | 0.737 | 1.000 | 0.880 | 0.834 | 0.687 | 0.994 | 1.000 | 0.826 | 1.000 | 0.963 | 0.967 |
| `Horizon-Labs/pii-redactor-small` | 0.763 | 0.558 | 0.434 | 0.776 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.029 | 0.323 | 0.018 | 0.000 |
| `LatentAILabs/chitragupta-pii-indic` | 0.860 | 0.152 | 0.994 | 0.947 | 1.000 | 0.687 | 0.672 | 0.987 | 0.984 | 1.000 | 0.945 | 0.787 | 1.000 |
| `ai4privacy/llama-ai4privacy-multilingual-categorical-anonymiser-openpii` | 0.036 | 0.000 | 0.175 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| `altslate/indic-pii-redactor-base` | 0.860 | 0.987 | 0.994 | 1.000 | 0.774 | 0.645 | 0.656 | 0.463 | 1.000 | 0.804 | 1.000 | 0.907 | 0.832 |
| `altslate/indic-pii-redactor-small` | 0.844 | 0.867 | 0.943 | 0.983 | 0.781 | 0.761 | 0.714 | 0.878 | 1.000 | 1.000 | 0.979 | 0.952 | 0.909 |
| `fastino/gliner2-privacy-filter-PII-multi` | 0.782 | 0.000 | 0.852 | 0.717 | 0.902 | 0.825 | 0.952 | 0.922 | 0.000 | 0.706 | 1.000 | 0.731 | 0.987 |
| `plingampally/meridianpii-hi-v2` | 0.396 | 0.466 | 0.493 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.593 | 0.000 |
| `presidio-india` | 0.075 | 0.000 | 0.692 | 1.000 | 0.994 | 0.443 | 0.672 | 0.000 | 0.000 | 0.444 | 0.000 | 0.000 | 0.923 |
| `rotalabs/sakshi-pii-in` | 0.260 | 0.532 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.543 | 0.000 | 0.000 |
| `urchade/gliner_multi_pii-v1` | 0.342 | 0.634 | 0.818 | 0.680 | 0.957 | 0.753 | 0.869 | 0.969 | 0.031 | 0.571 | 0.965 | 0.618 | 0.948 |
