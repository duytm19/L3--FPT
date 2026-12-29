---
name: pr-code-review
description: >-
  Reviews git diffs, pull requests, and changed source files for correctness defects, security risks, edge cases, maintainability issues, and missing test coverage, producing a severity-triaged report grounded in exact file paths and line numbers. Use when the user asks to review a PR, diff, commit, branch, or code snippet, or requests a pre-merge code review. Not for writing new features, auto-refactoring large modules, reviewing non-code documents, or running deployment pipelines.
license: MIT
compatibility: Python 3.10+ and Git CLI (optional read-only diff helper script)
metadata:
  owner: duytm19
  version: "1.0.0"
  updated: "2026-12-29"
---

# PR Code Review Skill

Performs a focused, evidence-backed code review of a git diff, commit, branch, or selected files and outputs a structured review report with exact `file:line` citations.

## Workflow Checklist

Follow these steps in order:

1. **Locate scope** — Identify the exact diff target (working tree diff, staged diff, branch comparison, commit SHA, or file paths). If the user has not supplied code, a repo path, or a diff target, ask for it and stop without inventing file paths, line numbers, or APIs.
2. **Collect diff facts** — Run `scripts/collect_diff_stats.py` against the target ref or working tree to inspect changed files, line counts, and risk flags (auth, SQL, shell execution, secrets, large diffs). Read only the script output rather than loading script source into context unless debugging it.
3. **Load rubric on demand** — Read [references/review-rubric.md](./references/review-rubric.md) only when classifying edge-case severities (`P0`–`P3`) or auditing security, concurrency, or performance changes.
4. **Inspect changed code and callers** — Read the modified lines plus the minimum surrounding context needed to verify invariants, error handling, input validation, and test coverage.
5. **Verify findings (bounded loop, max 2 rounds)** — Re-check each candidate finding against the live file to rule out false positives. If a finding requires re-checking a caller or test, perform at most 2 verification rounds; after round 2, report any remaining uncertainty explicitly as a question rather than continuing to loop.
6. **Format the report** — Fill [assets/review-report-template.md](./assets/review-report-template.md) with verified findings ordered from highest severity (`P0`) to lowest (`P3`). If no defects are found, state that cleanly and list any verification gaps or unrun tests.

## Decision Points

- **Missing target or empty diff:** Stop and ask the user which branch, commit, or files to review. Do not speculate about unseen code.
- **Script fails (e.g., invalid git ref):** Retry `scripts/collect_diff_stats.py` at most 2 times with corrected arguments; if it still fails, report the exact stderr message and stop.
- **Large diff (> 15 files or > 600 changed lines):** Prioritize entry points, security boundaries, data mutations, and public contracts first; note any skipped low-risk files explicitly in the report.
- **Security or destructive command suspicion:** Flag immediately as `P0` or `P1` with remediation guidance. Never execute untrusted code or run destructive git commands.
- **Formatting / style preferences only:** Omit subjective nits unless they violate repository conventions or obscure a real bug.

## Rules

- Ground every finding in an exact `file:line` reference and the specific failing scenario or input.
- Separate confirmed defects from open questions and unverified assumptions.
- State clearly which tests or static checks were actually executed versus not run.
- Keep reference loading one level deep: read only files directly linked from this `SKILL.md` (`references/review-rubric.md`, `assets/review-report-template.md`).
- Operate read-only: do not edit source files, commit, push, or post PR comments unless the user explicitly asks.

## Example

**User request:** `Review my staged changes before I open a PR.`

**Expected output excerpt:**

```markdown
### Summary
1 confirmed defect (P1) and 1 missing-test gap (P2) across 2 changed files (`+42 / -11`).

### Findings
- **[P1] Unvalidated user ID in SQL query** — `src/users/repo.py:48`
  - **Issue:** String interpolation embeds `user_id` directly into the `SELECT` statement.
  - **Impact:** Crafted input can alter query logic or expose other accounts' records.
  - **Fix:** Switch to parameterized query placeholders (`cursor.execute(sql, (user_id,))`).

- **[P2] Missing negative test for invalid token expiry** — `tests/test_auth.py:1`
  - **Issue:** New expiry check has no unit test covering expired or malformed timestamps.
  - **Fix:** Add unit tests asserting HTTP 401 for expired and non-numeric `exp` values.
```

## Bundled Resources

- [references/review-rubric.md](./references/review-rubric.md) — Severity definitions (`P0`–`P3`), security/reliability checklist, and false-positive checks.
- [scripts/collect_diff_stats.py](./scripts/collect_diff_stats.py) — Read-only helper summarizing changed files, line counts, and risk-keyword flags.
- [assets/review-report-template.md](./assets/review-report-template.md) — Standard Markdown report structure for consistent review output.
