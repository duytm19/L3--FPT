---
name: jmeter-plan-review
description: >-
  Audits Apache JMeter (.jmx) test plans for thread group sizing, ramp-up pacing, timers, assertions, CSV parameterization, correlation, and memory-heavy listeners, returning prioritized fixes grounded in XML elements. Use when the user asks to review, audit, debug, or optimize a .jmx file, JMeter test plan, thread group, sampler, or listener configuration. Not for explaining general load-testing theory, authoring k6 or Locust scripts, tuning Kubernetes autoscalers, or analyzing unrelated backend code.
license: MIT
compatibility: Works on any text-readable .jmx XML file; no external dependencies required.
metadata:
  owner: duytm19
  version: "1.0.0"
  updated: "2026-12-29"
---

# JMeter Test Plan Review Skill

Reviews Apache JMeter `.jmx` XML test plans and surfaces concurrency, realism, assertion, and memory-overhead issues before a load test runs.

## Workflow Checklist

1. **Confirm input target** — Locate the `.jmx` file path or pasted XML snippet. If no `.jmx` plan or JMeter configuration is provided, ask for it and stop without inventing thread counts, samplers, or element names.
2. **Load checklist on demand** — Read [references/jmx-review-checklist.md](./references/jmx-review-checklist.md) when evaluating thread groups, timers, assertions, or listener impact.
3. **Inspect core elements** — Check Thread Groups (threads, ramp-up, loop/duration), HTTP Request Defaults, Connection/Response timeouts, CSV Data Set Config sharing modes, Extractors/Correlation, Assertions, Timers, and active Listeners.
4. **Verify findings (bounded loop, max 2 rounds)** — Confirm every reported issue against an exact element name or XML line in the supplied `.jmx` file. Stop after at most 2 verification rounds and flag anything missing as an open question.
5. **Report prioritized findings** — Group issues from `P0` (will crash generator or distort results severely) to `P3` (minor hygiene), including concrete recommended values and why each matters.

## Rules

- Ground every finding in the exact `.jmx` element name (`testname`) or line number.
- Stay silent for conceptual load-testing questions, k6/Locust authoring, or general performance theory (defer to sibling skills).
- Keep reference loading one level deep (`references/jmx-review-checklist.md` only).
- Operate read-only: suggest edits instead of overwriting `.jmx` files unless explicitly requested.
