# Feature Specification: Password Reset API

- **REQ-01:** Submitting `POST /api/auth/reset` with a valid email returns HTTP 202 and sends a generic confirmation message without leaking account existence.
- **REQ-02:** Submitting `POST /api/auth/reset` with a missing or malformed email returns HTTP 400 with error code `EMAIL_INVALID`.
- **REQ-03:** A password reset token expires exactly 15 minutes after issuance; requests using an expired token return HTTP 400 with error code `TOKEN_EXPIRED`.
- **REQ-04:** Each reset token can be consumed at most once; reusing a consumed token returns HTTP 400 with error code `TOKEN_ALREADY_USED`.
