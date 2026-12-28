# P02 Holdout Evaluation Comparison Report

> **Holdout lock SHA-256:** `3fb9bd97e7027d3aacd0fcaa99442b6daa2683166c3afb7b11afb728c7b3614b` (12 unchanged holdout cases)
> **Runner mode:** `illustrative_offline_snapshot`
> **Transparency note:** Because no live LLM API key is configured in the local environment, the bundled `evals/sample_runs/*.json` files are **illustrative offline snapshots** demonstrating typical zero-shot vs few-shot failure modes. Re-run `eval_runner.py compare --runs <your_live_dir>` with real model outputs to measure live production accuracy.

## Version Comparison

| Version | Shots | Schema & Grounding Valid | Category Acc | Severity Acc | Full Exact Match | Macro-F1 | Abstention Recall (`needs_triage`) | Est. Input Tokens/Call |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `p02-bug-triage-v0-zero-shot@1.0.0` (`d762d377d0e0`) | 0 | 11/12 (91.7%) | 5/12 (41.7%) | 5/12 (41.7%) | 4/12 (33.3%) | 30.2% | 0/2 (0.0%) | ~1536 |
| `p02-bug-triage-v1-few-shot-3@1.1.0` (`019781b0b2d7`) | 3 | 12/12 (100.0%) | 10/12 (83.3%) | 11/12 (91.7%) | 10/12 (83.3%) | 83.3% | 1/2 (50.0%) | ~2170 |
| `p02-bug-triage-v2-few-shot-5@2.0.0` (`e1cc06d5262a`) | 5 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) | 100.0% | 2/2 (100.0%) | ~2603 |

## Validation & Format Errors

### `p02-bug-triage-v0-zero-shot@1.0.0`
- HO-09: JSON parse failed (Expecting value)

### `p02-bug-triage-v1-few-shot-3@1.1.0`
- None (100% strict JSON, schema, business-rule, and quote-grounding valid).

### `p02-bug-triage-v2-few-shot-5@2.0.0`
- None (100% strict JSON, schema, business-rule, and quote-grounding valid).

## Category Confusion Matrices (rows = gold, cols = predicted)

### `p02-bug-triage-v0-zero-shot@1.0.0` (0 shots)

| Gold \\ Pred | `backend_crash` | `security` | `ui_ux` | `performance` | `data_integrity` | `needs_triage` | `INVALID` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `backend_crash` | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| `security` | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `ui_ux` | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| `performance` | 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| `data_integrity` | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| `needs_triage` | 0 | 0 | 2 | 0 | 0 | 0 | 0 |

### `p02-bug-triage-v1-few-shot-3@1.1.0` (3 shots)

| Gold \\ Pred | `backend_crash` | `security` | `ui_ux` | `performance` | `data_integrity` | `needs_triage` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `backend_crash` | 2 | 0 | 0 | 0 | 0 | 0 |
| `security` | 0 | 2 | 0 | 0 | 0 | 0 |
| `ui_ux` | 0 | 0 | 2 | 0 | 0 | 0 |
| `performance` | 0 | 0 | 1 | 1 | 0 | 0 |
| `data_integrity` | 0 | 0 | 0 | 0 | 2 | 0 |
| `needs_triage` | 0 | 0 | 1 | 0 | 0 | 1 |

### `p02-bug-triage-v2-few-shot-5@2.0.0` (5 shots)

| Gold \\ Pred | `backend_crash` | `security` | `ui_ux` | `performance` | `data_integrity` | `needs_triage` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `backend_crash` | 2 | 0 | 0 | 0 | 0 | 0 |
| `security` | 0 | 2 | 0 | 0 | 0 | 0 |
| `ui_ux` | 0 | 0 | 2 | 0 | 0 | 0 |
| `performance` | 0 | 0 | 0 | 2 | 0 | 0 |
| `data_integrity` | 0 | 0 | 0 | 0 | 2 | 0 |
| `needs_triage` | 0 | 0 | 0 | 0 | 0 | 2 |
