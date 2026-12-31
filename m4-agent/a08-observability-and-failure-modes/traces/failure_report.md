# A08 Agent Observability & Failure Taxonomy Report

- **Runs analyzed:** `5` | **Failed runs:** `4` | **Avg latency:** `8256 ms` | **Avg tokens:** `2900`

## 1. Failure Taxonomy & Derived Regression Evals

| Failure Class | Count | Source Trace | Derived Eval ID | Remediation |
| --- | ---: | --- | --- | --- |
| `budget_exhaustion` | 1 | `tr-20261231-005` | `REG-OBS-01` | Delegate large log reads to isolated log-investigator subagent and compact at 75% window. |
| `hallucinated_tool_or_arg` | 1 | `tr-20261231-003` | `REG-OBS-02` | Enable strict tool schemas and return actionable is_error fix_hint. |
| `loop_no_progress` | 1 | `tr-20261231-002` | `REG-OBS-03` | Include explicit line numbers & file hash in read_file output; enforce repeat_limit=3. |
| `permission_denial` | 1 | `tr-20261231-004` | `REG-OBS-04` | Verify read-only prompt instructions align with host allow/ask/deny policy; never retry auth errors. |

## 2. Active Monitoring Alerts

- **ALERT: loop_no_progress rate 20.0% >= 10% threshold**
- **ALERT: budget_exhaustion rate 20.0% >= 10% threshold**
