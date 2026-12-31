# Release Evaluation Report — `api-contract-testing@1.2.0`

> **Owner:** `@duytm19` | **Gate status:** `PASS`
> **Deprecated versions:** `1.1.0`
> **Runner mode:** `illustrative_offline_snapshot` (illustrative offline snapshot for trigger predictions; governance gate checks run **live in Python**).

## Trigger Evaluation Comparison (`20` Labelled Prompts)

| Version | Precision | Recall | F1 | TP / FP / TN / FN | Status |
| --- | ---: | ---: | ---: | --- | --- |
| `v1.1.0` | 71.4% | 100.0% | 83.3% | 10 / 4 / 6 / 0 | deprecated (sunset `2027-01-31`) |
| **`v1.2.0`** | **100.0%** | **100.0%** | **100.0%** | 10 / 0 / 10 / 0 | **active** |

## Delta

- **Precision:** `71.4%` → **`100.0%`** (`+28.6%`)
- **Recall:** `100.0%` → **`100.0%`** (`+0.0%`)
- **False positives eliminated:** `4` → **`0`**

## Automated Governance Checks

- Errors: `None`
- S01 anatomy warnings: `0`
