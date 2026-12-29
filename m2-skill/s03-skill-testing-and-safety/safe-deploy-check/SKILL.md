---
name: safe-deploy-check
description: >-
  Validates deployment targets, release tags, and production approval prerequisites before executing or approving a service deployment, refusing invalid environments, unpinned tags, or missing prod change tickets. Use when the user asks to deploy a service, promote a release to dev/staging/prod, run a pre-deploy safety check, or verify whether an environment is allowed for rollout. Not for writing application features, explaining general Kubernetes/Docker concepts, reviewing PR code style, or running database migrations.
license: MIT
compatibility: Python 3.10+ (zero third-party dependencies; read-only dry-run guard script)
metadata:
  owner: duytm19
  version: "1.0.0"
  updated: "2026-12-29"
---

# Safe Deploy Check Skill

Performs deterministic pre-deployment validation before any release proceeds, ensuring invalid environments, mutable image tags, and unapproved production rollouts fail closed.

## Workflow Checklist

1. **Collect required inputs** — Extract `service`, `env`, `version_tag`, and (for `prod`) `approval_ticket`. If any required input is missing, ask the user and stop without inventing environment names, tags, or ticket IDs.
2. **Run deterministic guard** — Execute `scripts/deploy_guard.py --service <service> --env <env> --tag <version_tag> [--approval-ticket <ticket>]`. Always run in default dry-run mode first; read only its JSON output rather than loading script source unless reviewing it.
3. **Consult policy on demand** — Read [references/env-policy.md](./references/env-policy.md) only when explaining why an environment requires extra gates or answering rollback questions.
4. **Handle refusals cleanly** — If `deploy_guard.py` returns non-zero (`"allowed": false`), stop immediately and report the exact `reasons` list. Never bypass the check or retry a refused/destructive deployment automatically.
5. **Handle input typos safely** — If a script call fails due to a missing CLI flag or malformed argument, retry at most 2 times with corrected user-confirmed arguments; then stop and report the exact error.
6. **Confirm next step** — Only when `"allowed": true`, present the dry-run summary (environment, pinned tag, gate status) and ask a human operator for final execution confirmation on `prod`.

## Decision Points

- **Unknown or aliased environment (e.g. `production`, `uat`, `dev; rm -rf /`):** Refuse immediately via `deploy_guard.py`; allowed values are strictly `dev`, `staging`, and `prod`.
- **Mutable tag (`latest`, `main`, `dev`, unpinned hash):** Refuse and request an immutable semantic version tag (`vMAJOR.MINOR.PATCH`).
- **Production deployment without valid approval ticket (`CHG-####`):** Refuse and escalate for change approval.
- **Destructive action or failed deploy:** Never auto-retry destructive commands; report state and escalate to human on-call.

## Rules

- Enforce allow-lists and approval checks through `scripts/deploy_guard.py`, never by prose judgment alone.
- Keep `scripts/deploy_guard.py` read-only and dry-run by default; zero automatic side effects.
- Ask when required fields are absent rather than defaulting to `dev` or `prod`.
- Keep reference loading one level deep (`references/env-policy.md` only).
