# Threat Model — Read-Only Issue MCP Connector (`mcp://issue-connector.internal`)

## 1. Assets & Trust Boundaries
- **Protected asset:** Engineering issues store (project tickets, comments, status history).
- **Trust boundaries:**
  1. Untrusted issue text / prompt injection → Model
  2. Model tool proposals → **MCP Host** (`allow` / `ask` / `deny`)
  3. MCP Host → **MCP Server** (OAuth 2.1 token, `aud` check, per-tool scope enforcement)
  4. MCP Server → Audit log (strict token/secret redaction)

## 2. Threat Matrix & Mitigations

| ID | Threat | Attack Vector | Mitigation (Code-Enforced) | Residual Risk / Follow-Up |
| --- | --- | --- | --- | --- |
| **TH-01** | **Unauthorized deletion via indirect prompt injection** | Malicious ticket instructs model to call `delete_issue`. | **Defense in depth:** Host rule `delete_issue: deny` **AND** server enforces `issues:delete` scope (absent from read-only token). | Low — blocked even if host is bypassed. |
| **TH-02** | **Token passthrough (wrong audience)** | Client forwards a downstream GitHub/CRM token instead of an audience-bound MCP token. | Server checks `token.aud == "mcp://issue-connector.internal"` and rejects mismatches (`TOKEN_AUDIENCE_MISMATCH`). | Low — must issue per-server tokens via OAuth 2.1. |
| **TH-03** | **Confused deputy** | Low-privilege user tricks a high-privilege connector into running `add_issue_comment` or `export_issue_report`. | Per-user delegated token with minimal scopes (`issues:read` only) + Host `ask` requires explicit human approval. | Medium on remote deployments — require OAuth 2.1 consent binding `client_id` + `user_id` + `aud`. |
| **TH-04** | **Credential leakage in traces/logs** | Bearer token or API key echoed in error messages or audit logs. | `redact_secrets()` strips `Bearer`, `tok_`, `sk-`, `ghp_`, `AIza` before writing stdout/audit logs; raw token never stored in audit records. | Low — verified by automated test asserting 0 token substrings in audit output. |
| **TH-05** | **Blind retry storm on auth failures** | Host retries `401`/`403`/denied calls in a loop. | Policy sets `retry_on_auth_error: false`; denied calls return `is_error: true`, log immediately, and escalate. | Low. |
| **TH-06** | **Unknown/unlisted tool bypass** | Model proposes a newly added or hallucinated tool `wipe_project`. | Default-deny (`default_host_decision: "deny"`) in both host and server. | Low. |

## 3. OAuth 2.1 Guidance for Remote Streamable HTTP MCP Servers
- Mandate TLS (`https://`), authorization code flow with **PKCE**, short-lived access tokens, and explicit **`aud` (audience)** binding to the exact MCP server URI.
- Reject static shared admin tokens; issue least-privilege per-tool scopes (`issues:read` for read-only connectors).
