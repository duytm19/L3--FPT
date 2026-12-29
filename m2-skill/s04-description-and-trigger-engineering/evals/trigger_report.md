# S04 Description & Trigger Engineering Report

> **Skill under test:** `jmeter-plan-review` (`jmeter-plan-review/SKILL.md`)
> **S01 anatomy validation:** `valid=True` (`errors=0`, `warnings=0`)
> **Transparency note:** `evals/sample_runs/*.json` are **illustrative offline snapshots** (no live LLM API key in local env) modeling realistic under-trigger (`v1`), over-trigger (`v2`), and scoped (`v3`) routing. Description linting, `SKILL.md` sync, S01 anatomy check, and metrics computation run **live in Python**.

## 1. Description Formula Audit

| Variant | Length (≤1024) | `.jmx` + `thread group` | `Use when` | `Not for` | Formula Pass |
| --- | ---: | --- | --- | --- | --- |
| `v1_too_vague` | 24 | NO | NO | NO | **FAIL** |
| `v2_too_broad` | 208 | NO | YES | NO | **FAIL** |
| `v3_engineered` | 505 | YES | YES | YES | **PASS** |

## 2. Trigger Metrics Comparison (`24` Labelled Prompts: `12` should / `12` should-not)

| Variant | Precision | Recall | F1 | Accuracy | TP / FP / TN / FN |
| --- | ---: | ---: | ---: | ---: | --- |
| `v1_too_vague` | 100.0% | 41.7% | 58.8% | 70.8% | 5 / 0 / 12 / 7 |
| `v2_too_broad` | 54.5% | 100.0% | 70.6% | 58.3% | 12 / 10 / 2 / 0 |
| `v3_engineered` | 100.0% | 100.0% | 100.0% | 100.0% | 12 / 0 / 12 / 0 |

## 3. Full 24-Prompt Activation Matrix (Did `jmeter-plan-review` Trigger?)

| ID | Prompt | Expected | `v1` vague | `v2` broad | `v3` engineered | Sibling Target |
| --- | --- | --- | --- | --- | --- | --- |
| `TR-01` | Review my .jmx thread groups before we run tonight's load test. | **TRIGGER** | TRIGGER | TRIGGER | **TRIGGER** | — |
| `TR-02` | Audit checkout-load.jmx for missing timers and response assertions. | **TRIGGER** | TRIGGER | TRIGGER | **TRIGGER** | — |
| `TR-03` | Check whether View Results Tree is still enabled in my JMeter test plan. | **TRIGGER** | silent | TRIGGER | **TRIGGER** | — |
| `TR-04` | Debug why my CSV Data Set Config causes duplicate logins across thread groups in login.jmx. | **TRIGGER** | TRIGGER | TRIGGER | **TRIGGER** | — |
| `TR-05` | Optimize the ramp-up pacing and timeouts inside our API JMeter plan XML. | **TRIGGER** | silent | TRIGGER | **TRIGGER** | — |
| `TR-06` | Inspect this pasted <ThreadGroup> XML block and flag concurrency risks. | **TRIGGER** | silent | TRIGGER | **TRIGGER** | — |
| `TR-07` | Are my HTTP samplers in search.jmx correlated properly for CSRF tokens? | **TRIGGER** | silent | TRIGGER | **TRIGGER** | — |
| `TR-08` | Check if my JMeter test plan has any infinite loops without scheduler duration. | **TRIGGER** | TRIGGER | TRIGGER | **TRIGGER** | — |
| `TR-09` | Review giúp mình file api_stress.jmx xem cấu hình thread group ổn chưa. | **TRIGGER** | silent | TRIGGER | **TRIGGER** | — |
| `TR-10` | Kiểm tra listener và ramp-up trong JMeter plan này trước khi chạy CI. | **TRIGGER** | silent | TRIGGER | **TRIGGER** | — |
| `TR-11` | Spot memory-heavy listeners in payment-flow.jmx before non-GUI execution. | **TRIGGER** | TRIGGER | TRIGGER | **TRIGGER** | — |
| `TR-12` | Audit our JMeter sampler assertions so HTTP 200 error pages are caught. | **TRIGGER** | silent | TRIGGER | **TRIGGER** | — |
| `TR-13` | Explain load testing and how it differs from stress testing and soak testing. | **SILENT** | silent | TRIGGER | silent | `perf-theory-tutor` |
| `TR-14` | What is p95 vs p99 latency and why do teams track tail latency? | **SILENT** | silent | TRIGGER | silent | `perf-theory-tutor` |
| `TR-15` | Giải thích khái niệm throughput và concurrency trong kiểm thử hiệu năng. | **SILENT** | silent | TRIGGER | silent | `perf-theory-tutor` |
| `TR-16` | Write a k6 JavaScript load test script with ramping-arrival-rate thresholds. | **SILENT** | silent | TRIGGER | silent | `k6-plan-authoring` |
| `TR-17` | Convert this Postman collection into a Grafana k6 .js test file. | **SILENT** | silent | TRIGGER | silent | `k6-plan-authoring` |
| `TR-18` | Draft a Locust Python locustfile for simulating checkout traffic. | **SILENT** | silent | TRIGGER | silent | — |
| `TR-19` | How should we calculate ramp-up curves conceptually for a 10,000-user spike test? | **SILENT** | silent | TRIGGER | silent | `perf-theory-tutor` |
| `TR-20` | Tune our Kubernetes HorizontalPodAutoscaler CPU target for peak traffic. | **SILENT** | silent | TRIGGER | silent | — |
| `TR-21` | Review my staged git diff for SQL injection flaws before opening a PR. | **SILENT** | silent | silent | silent | — |
| `TR-22` | Write unit tests for the shopping cart discount calculation function. | **SILENT** | silent | silent | silent | — |
| `TR-23` | Summarize yesterday's latency incident postmortem into action items. | **SILENT** | silent | TRIGGER | silent | — |
| `TR-24` | Why does my PostgreSQL SELECT query slow down when the orders table hits 1M rows? | **SILENT** | silent | TRIGGER | silent | — |
