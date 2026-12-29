# Permission Matrix & Degrees of Freedom — `db-migration-safe`

| Step / Script | Host Tool | Reads Files | Writes Files | Network | Shell / Subprocess | Destructive | Degree of Freedom | Why Needed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Migration plan & rollback summary | *(none — prose)* | No | No | No | No | No | **High** (prose guidance) | Communication and risk framing require context judgment. |
| `scripts/inspect_migration.py` | `Bash` (`python3`) | **Yes** (single `--file`) | **No** | **No** | **No** | **No** | **Medium** (parameterized script) | Produces deterministic SHA-256 checksum and risky SQL flags into stdout JSON. |
| `scripts/dry_run_apply.py` | `Bash` (`python3`) | **Yes** (single `--file`) | **No** | **No** | **No** | **No** | **Low** (exact script, no deviation) | Fragile safety gate: checks checksum, env allow-list, prod ticket, and blocks destructive SQL deterministically. |

## Explicit Denials (Least Privilege)

- **No network access:** prevents the migration helper from reaching production databases or exfiltrating schema files.
- **No file writes / DDL execution:** `db-migration-safe` only validates and emits dry-run JSON; real execution belongs to a human-approved CI/CD pipeline.
- **No `subprocess` / `os.system` / `eval` / `exec`:** blocks command injection via filenames or SQL comments.
- **No automatic retries on destructive findings:** non-zero exit stops execution and escalates to a human operator.

## Note on `allowed-tools`

The `allowed-tools` header in `SKILL.md` is an **experimental, client-dependent** hint supported by tools like Claude Code to pre-approve specific commands while the skill is active. **Security enforcement still depends on the host runtime's real sandbox/permissions and CI gates.**
