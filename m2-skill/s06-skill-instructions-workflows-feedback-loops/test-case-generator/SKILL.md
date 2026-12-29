---
name: test-case-generator
description: >-
  Generates structured, requirement-traceable QA test cases from a feature specification using a copyable default workflow, deterministic validation script, and bounded validate-fix loop (max 3 rounds) before rendering a standard Markdown test suite. Use when the user asks to generate, draft, or derive test cases, QA checklists, or acceptance tests from a requirement or user story. Not for writing automated Playwright/pytest code directly, reviewing pull requests, or answering general QA theory.
license: MIT
compatibility: Python 3.10+ (zero external dependencies; local read-only validation script)
metadata:
  owner: duytm19
  version: "1.0.0"
  updated: "2026-12-29"
---

# Test-Case Generator Skill

Converts a feature specification into validated, traceable QA test cases using one default workflow and a hard-capped `validate → fix → re-validate` loop.

## Default Workflow Checklist

Copy this checklist into your working response and tick each step as it completes:

```markdown
- [ ] Step 1: Parse requirement IDs and testable rules (ask if spec is missing; never invent requirements)
- [ ] Step 2: Draft test cases as JSON covering positive, negative, and boundary paths
- [ ] Step 3: Run scripts/validate_test_cases.py against the draft and requirement file
- [ ] Step 4: Fix reported errors and re-validate (max 3 rounds total)
- [ ] Step 5: Render the validated cases into assets/test-suite-template.md
```

## Step-by-Step Procedure

1. **Parse requirement** — List every explicit requirement ID (`REQ-##`), limit, status code, and error message from the supplied specification. If the specification is missing or contains no testable behavior, stop and ask the user for it.
2. **Draft test cases** — Produce a JSON array where every case includes `id` (`TC-01`, `TC-02`, ...), `req_ref`, `title`, `type` (`positive`, `negative`, or `boundary`), `priority` (`high`, `medium`, or `low`), `steps`, and `expected_result`. Cover every `REQ-##` at least once, and include at least one `positive`, one `negative`, and one `boundary` case when numeric/time limits exist.
3. **Validate** — Run `scripts/validate_test_cases.py --req <spec_path> --cases <draft_json>`. Read only its structured JSON output (`valid`, `round_summary`, `errors`) instead of loading script source.
4. **Fix loop (hard cap: max 3 rounds)** — If `valid` is `false`:
   - Fix **every** listed error in the draft JSON without weakening assertions or deleting requirement coverage.
   - Re-run `scripts/validate_test_cases.py` and increment the round counter.
   - After **round 3**, stop immediately even if errors remain. Do not enter round 4; report the last validation errors and mark the suite `NEEDS_HUMAN_REVIEW`.
5. **Render final suite** — Once `valid` is `true`, fill [assets/test-suite-template.md](./assets/test-suite-template.md) with the validated test cases, traceability table, and final round count.

## Decision Points

- **Missing or ambiguous specification:** Ask targeted clarifying questions before drafting. Do not invent endpoints, status codes, or numeric thresholds.
- **Script invocation fails (bad path or CLI flag):** Retry at most 2 times with corrected arguments; if it still fails, stop and report stderr verbatim.
- **Validation fails after round 3:** Stop the loop, emit the unresolved `errors` list, and avoid presenting unvalidated cases as ready for execution.
- **Scope choice:** Use the JSON-first checklist above as the single default workflow rather than offering multiple ad-hoc formats.

## Example

**Requirement excerpt:** `REQ-01: Requests with missing email return HTTP 400 EMAIL_REQUIRED.`

**Valid case JSON:**

```json
{
  "id": "TC-01",
  "req_ref": "REQ-01",
  "title": "Reject password reset request with missing email",
  "type": "negative",
  "priority": "high",
  "steps": ["Send POST /api/auth/reset with an empty JSON body {}."],
  "expected_result": "Response returns HTTP 400 with error code EMAIL_REQUIRED."
}
```

## Bundled Resources

- [scripts/validate_test_cases.py](./scripts/validate_test_cases.py) — Read-only validator checking schema, unique sequential IDs, allowed enums, `REQ-##` traceability, and `positive`/`negative`/`boundary` coverage.
- [assets/test-suite-template.md](./assets/test-suite-template.md) — Fixed Markdown output template for the final validated test suite.
