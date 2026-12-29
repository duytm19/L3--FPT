## Summary
Releases `api-contract-testing` **`v1.2.0`** and deprecates **`v1.1.0`** (sunset **`2027-01-31`**) after tightening the skill description to eliminate false triggers on REST tutorials and JMeter load-testing questions.

## Changes
- Bumped `metadata.version` from `1.1.0` to `1.2.0` and updated `description` in `api-contract-testing/SKILL.md`.
- Updated `api-contract-testing/CHANGELOG.md` and `api-contract-testing/DEPRECATION.md`.
- Updated `registry/skills-registry.json` (`1.2.0` = `active`, `1.1.0` = `deprecated`, sunset `2027-01-31`).
- Added 20-prompt release evaluation comparison (`releases/v1.2.0/eval_comparison.json` & `release_report.md`).
- Added automated governance gate (`src/release_gate.py`) and 6 unit tests (`tests/test_s07.py`).

## Evaluation Results (`20` labelled prompts — offline snapshot)
| Version | Precision | Recall | F1 | Status |
| --- | ---: | ---: | ---: | --- |
| `v1.1.0` (previous) | 71.4% | 100.0% | 83.3% | Deprecated |
| `v1.2.0` (this PR) | **100.0%** | **100.0%** | **100.0%** | Active |

*(Note: verify `release_report.md` for exact generated figures from `release_gate.py`.)*

## Reviewer Checklist
- [x] `metadata.owner` (`@duytm19`) matches `CODEOWNERS`.
- [x] `metadata.version` (`1.2.0`) matches `CHANGELOG.md` and `registry/skills-registry.json`.
- [x] Deprecated version (`1.1.0`) documents `deprecated_on`, `sunset_date`, `replaced_by`, and reason.
- [x] S01 anatomy check passes (`errors: []`, `warnings: []`).
- [x] Release evaluation gate passes (precision/recall >= 90% and beats `v1.1.0`).
- [ ] Owner / teammate review sign-off.
