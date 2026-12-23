# Public PII test split by release scope

Exact F1 (0 to 1, higher is better). First release = Hindi, Hinglish and English (3347 documents); later languages = 1153 documents, nearly all from IndicPIIDetX, which the CobuildX team made. "Names fixed" ignores predictions on 699 customer names that IndiaPII's chat logs leave unlabelled. The first-release part has 351 documents without personal details but only 73 different texts, so no false-alarm rate is shown here; use the private test for that. Lists the models whose predictions were given to the script, if complete. Made by eval/pii/scope.py.

| Model | All | First release | First release, names fixed | Later languages |
| --- | --- | --- | --- | --- |
| `LatentAILabs/chitragupta-pii-indic` | 0.897 | 0.911 | 0.935 | 0.847 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 0.874 | 0.878 | 0.901 | 0.855 |
| `altslate/indic-pii-redactor-small` | 0.815 | 0.896 | 0.896 | 0.439 |
| `altslate/indic-pii-redactor-base` | 0.809 | 0.883 | 0.884 | 0.484 |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 0.830 | 0.848 | 0.860 | 0.762 |
| `fastino/gliner2-privacy-filter-PII-multi` | 0.796 | 0.830 | 0.836 | 0.680 |

## Later languages (about 90 to 180 documents each: small, treat as a first look)

| Model | as (110) | bn (109) | gu (96) | kn (100) | ml (102) | mr (176) | or (89) | pa (90) | ta (105) | te (90) | ur (86) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `LatentAILabs/chitragupta-pii-indic` | 0.88 | 0.86 | 0.87 | 0.84 | 0.77 | 0.83 | 0.87 | 0.84 | 0.87 | 0.85 | 0.89 |
| `CobuildX-AI/cbx-indic-pii-extractor-58M` | 0.84 | 0.90 | 0.85 | 0.88 | 0.84 | 0.90 | 0.84 | 0.85 | 0.75 | 0.85 | 0.89 |
| `altslate/indic-pii-redactor-small` | 0.46 | 0.41 | 0.39 | 0.43 | 0.41 | 0.53 | 0.40 | 0.42 | 0.43 | 0.45 | 0.38 |
| `altslate/indic-pii-redactor-base` | 0.47 | 0.50 | 0.48 | 0.47 | 0.43 | 0.59 | 0.42 | 0.44 | 0.46 | 0.45 | 0.47 |
| `CobuildX-AI/cbx-indic-pii-extractor-17M` | 0.81 | 0.77 | 0.78 | 0.76 | 0.73 | 0.83 | 0.76 | 0.76 | 0.62 | 0.78 | 0.75 |
| `fastino/gliner2-privacy-filter-PII-multi` | 0.58 | 0.61 | 0.73 | 0.70 | 0.61 | 0.78 | 0.58 | 0.71 | 0.68 | 0.70 | 0.69 |
