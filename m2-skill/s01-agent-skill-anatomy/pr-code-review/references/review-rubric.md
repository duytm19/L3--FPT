# PR Code Review Rubric

Load this file on demand when calibrating finding severity or auditing high-risk changes.

## Severity Levels

| Level | Meaning | Merge Guidance |
| --- | --- | --- |
| **P0 (Critical)** | Exploitable vulnerability, secret leak, data loss/corruption, or deterministic crash on core path. | Block merge immediately. |
| **P1 (High)** | Functional bug on common inputs, broken auth/validation boundary, race condition, or unhandled failure mode. | Fix before merge. |
| **P2 (Medium)** | Edge-case bug, poor error signaling, measurable performance regression, or missing test for new logic. | Fix before merge or track explicitly. |
| **P3 (Low)** | Minor maintainability issue, duplicated logic hurting clarity, or small contract/doc mismatch. | Optional follow-up. |

## Focused Audit Checklist

### Correctness & Edge Cases
- Off-by-one bounds, empty collections, `None`/`null` inputs, zero/negative numbers, timezone or encoding mismatches.
- Partial failure handling: transactions rolled back, resources closed, no swallowed exceptions.
- API / schema contract changes reflected in callers, serializers, and docs.

### Security & Trust Boundaries
- Untrusted input validated and escaped before SQL, shell commands, HTML/XML templates, or file paths.
- Authentication and authorization enforced server-side on every mutated or private resource.
- No hardcoded API keys, tokens, credentials, or sensitive fields written to logs or error responses.

### Performance & Reliability
- Unbounded loops, retries without max cap, missing timeouts on network calls, or N+1 queries inside loops.
- Blocking calls inside async event loops or unnecessary full-file loads for large inputs.

### Tests & Verification
- New branches and bug fixes have targeted regression tests covering both happy and failure paths.
- Assertions check real behavior and outputs rather than mocks mirroring implementation details.

## False-Positive Checks

Before reporting a finding, confirm:
1. The code path is actually reachable in production or tests.
2. An upstream caller or framework middleware does not already enforce the missing guard.
3. The cited line number and symbol match the live file content.
