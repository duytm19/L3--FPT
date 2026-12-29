# Supply-Chain & Permission Review — `safe-deploy-check`

> **Reviewed artifact:** `safe-deploy-check/scripts/deploy_guard.py`
> **Automated check:** `src/eval_s03.py` runs AST static audit (`audit_script_supply_chain`) on every evaluation run.

## 1. Dependency Inventory (Zero Third-Party Packages)

| Import | Origin | Purpose | Risk Level |
| --- | --- | --- | --- |
| `__future__` | Python stdlib | Type annotation compatibility | None |
| `argparse` | Python stdlib | CLI argument parsing | Low |
| `json` | Python stdlib | Structured JSON stdout output | None |
| `re` | Python stdlib | Strict regex allow-list validation | Low (anchored linear patterns, no catastrophic backtracking) |
| `sys` | Python stdlib | Process exit code handling | None |

External PyPI packages: **None (0)**. No `requirements.txt`, `setup.py`, or runtime installs needed.

## 2. Permission Scope & Degree of Freedom

| Script | Reads Files? | Writes Files? | Network Access? | Subprocess / Shell? | Destructive? | Degree of Freedom |
| --- | --- | --- | --- | --- | --- | --- |
| `scripts/deploy_guard.py` | No | No | No | No | No (`--apply` explicitly refused) | **Low** (deterministic allow-list validator) |

## 3. Security Review Checklist

- [x] Zero third-party dependencies to audit or pin.
- [x] Zero `subprocess`, `os.system`, `eval`, `exec`, `pickle`, `urllib`, `socket`, or file-write calls.
- [x] Strict environment allow-list (`dev`, `staging`, `prod`) instead of deny-list.
- [x] Shell/path metacharacters (`; & | \` $ ( ) < > \ /` and whitespace) rejected across all inputs.
- [x] Immutable semver tag enforced (`^v[0-9]+\.[0-9]+\.[0-9]+$`), blocking `latest` / branch tags.
- [x] Production deployment fails closed without valid `^CHG-[0-9]{4,}$` approval ticket.
- [x] `--apply` flag explicitly refused so the script stays read-only/dry-run.
- [ ] **Peer reviewer sign-off:** Pending teammate / mentor approval (`Name: ______, Date: ______`).
