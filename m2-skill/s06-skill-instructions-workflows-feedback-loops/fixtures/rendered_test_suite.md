# Validated Test Suite: Password Reset API

- **Requirement source:** `fixtures/requirement.md`
- **Validation rounds used:** `3 / 3`
- **Final status:** `VALIDATED`
- **Requirements covered:** `REQ-01, REQ-02, REQ-03, REQ-04`
- **Types covered:** `boundary, negative, positive`

## Test Cases

| ID | Req Ref | Title | Type | Priority | Steps | Expected Result |
| --- | --- | --- | --- | --- | --- | --- |
| `TC-01` | `REQ-01` | Send reset request with valid registered email | `positive` | `high` | Send POST /api/auth/reset with {"email":"user@fpt.com"}. | Returns HTTP 202 with generic confirmation message. |
| `TC-02` | `REQ-02` | Reject missing or malformed email format | `negative` | `high` | Send POST /api/auth/reset with {"email":"not-an-email"}. | Returns HTTP 400 with EMAIL_INVALID. |
| `TC-03` | `REQ-03` | Accept reset token at 14m59s and reject at 15m01s | `boundary` | `high` | Issue a password reset token.; Verify token behavior at 14m59s (valid) and 15m01s (expired). | Token succeeds before 15 minutes and returns HTTP 400 TOKEN_EXPIRED after 15 minutes. |
| `TC-04` | `REQ-04` | Reject reuse of an already consumed reset token | `negative` | `high` | Consume a valid reset token once.; Submit the same reset token a second time. | Returns HTTP 400 with TOKEN_ALREADY_USED. |
