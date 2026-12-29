---
name: db-migration-safe
description: >-
  Plans, inspects, and runs dry-run safety verification for SQL database migrations using fixed scripts with explicit least-privilege permissions, refusing destructive DDL or unapproved production runs. Use when the user asks to check, dry-run, or plan a SQL migration file before applying it to dev, staging, or prod. Not for writing ORM models, explaining SQL syntax basics, tuning query indexes, or executing live production migrations without human approval.
license: MIT
compatibility: Python 3.10+ (zero external dependencies; local file read-only scripts, no network access)
allowed-tools: Read Bash(python3 scripts/inspect_migration.py *) Bash(python3 scripts/dry_run_apply.py *)
metadata:
  owner: duytm19
  version: "1.0.0"
  updated: "2026-12-29"
---

# Safe Database Migration Skill

Separates judgment work (planning migration order and rollback notes) from fragile verification steps (SQL risk scanning and checksum-verified dry-run checks) executed via fixed local scripts.

## Runtime & Permission Summary

- A skill never executes on its own: the host agent invokes the scripts below through its existing shell tool, and **only stdout/stderr** enters context.
- `allowed-tools` in frontmatter is **experimental / client-dependent** and pre-approves only reading files and running the two exact helper scripts.
- Full permission justification and degrees of freedom live in [references/permission-matrix.md](./references/permission-matrix.md) and `permissions.manifest.json`.

## Workflow (Matched to Degree of Freedom)

1. **[HIGH freedom — prose judgment]** Confirm target environment (`dev`, `staging`, or `prod`), migration file path, and rollback owner with the user. If any required input is missing, ask and stop without inventing file names or ticket IDs.
2. **[MEDIUM freedom — parameterized read-only script]** Run `scripts/inspect_migration.py --file <path>` to analyze SQL statements, flag destructive operations (`DROP`, `TRUNCATE`, `DELETE`), and compute the exact SHA-256 checksum. Read only the JSON stdout summary.
3. **[LOW freedom — exact script, no deviation]** Run `scripts/dry_run_apply.py --file <path> --env <env> --expected-checksum <sha256> [--approval-ticket <CHG-####>]`. Do not modify flags, skip checksum verification, or run raw SQL directly through shell tools.
4. **[Fail-closed stop]** If `dry_run_apply.py` exits non-zero (`"allowed": false`), stop immediately and report the exact `reasons` list. Never retry destructive migrations automatically; retry argument typos at most 2 times with user-confirmed input.
5. **[HIGH freedom — prose communication]** Summarize the inspection JSON, rollback considerations, and human-approval requirement cleanly before handing off to a DBA or CI pipeline.

## Rules

- Keep both scripts read-only and offline (zero network access, zero database credentials, zero file writes).
- Never bypass `dry_run_apply.py` with ad-hoc inline Python or shell commands.
- Keep reference loading one level deep (`references/permission-matrix.md` only).
