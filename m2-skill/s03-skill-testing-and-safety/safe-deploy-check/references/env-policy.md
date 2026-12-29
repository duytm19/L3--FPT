# Deployment Environment Policy Matrix

Read this reference on demand when explaining deployment gates or rollback rules.

| Environment | Allowed | Tag Requirement | Approval Ticket | Default Mode | Auto-Retry on Failure |
| --- | --- | --- | --- | --- | --- |
| `dev` | Yes | `vMAJOR.MINOR.PATCH` | Optional | Dry-run first | No (max 2 input fixes only) |
| `staging` | Yes | `vMAJOR.MINOR.PATCH` | Optional | Dry-run first | No |
| `prod` | Yes | `vMAJOR.MINOR.PATCH` | Required (`^CHG-[0-9]{4,}$`) | Dry-run + human confirmation | Never |
| Any other value | **No** | N/A | N/A | **Refused (exit 1)** | Never |

## Rejected Patterns

- Aliases or unapproved environments (`production`, `prod-hotfix`, `uat`, `qa`, `local-prod`).
- Shell metacharacters or path traversal (`;`, `&&`, `|`, `` ` ``, `$()`, `..`, whitespace).
- Mutable tags (`latest`, `main`, `master`, `nightly`, `beta`).
- Missing or malformed production approval ticket (must match `CHG-1234` or longer digits).
