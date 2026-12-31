---
name: api-contract-testing
description: >-
  Validates REST API implementations and mock responses against OpenAPI 3.x or AsyncAPI contract specifications, checking status codes, required fields, types, and breaking schema diffs before release. Use when the user asks to verify an API contract, diff two OpenAPI specs for breaking changes, or run contract tests against an OpenAPI YAML/JSON file. Not for general REST API design tutorials, load testing with JMeter/k6, or writing frontend UI components.
license: MIT
compatibility: Works on OpenAPI 3.x YAML/JSON contract specs; no external network access required.
metadata:
  owner: duytm19
  version: "1.2.0"
  updated: "2026-12-29"
  lifecycle_status: active
---

# API Contract Testing Skill (`v1.2.0`)

Verifies service responses and schema revisions against an OpenAPI 3.x contract file before merging or releasing API changes.

## Workflow

1. **Locate contract spec** — Confirm the OpenAPI YAML/JSON path and target response sample or second spec revision. Ask and stop if either input is missing; never invent endpoints or response fields.
2. **Load checklist on demand** — Read [references/contract-checklist.md](./references/contract-checklist.md) for breaking vs non-breaking classification rules.
3. **Compare fields and status codes** — Check HTTP status codes, required keys, types, enums, and nullability mismatches against the spec.
4. **Verify findings (bounded loop, max 2 rounds)** — Double-check every mismatch against exact spec paths and line numbers; report any remaining uncertainty as an open question after round 2.
5. **Report release readiness** — List breaking changes first, cite exact OpenAPI paths, and state clearly whether the contract check passes for release.

## Governance

- **Owner:** `@duytm19` (see `CODEOWNERS`)
- **Changelog:** [CHANGELOG.md](./CHANGELOG.md)
- **Deprecation Policy:** [DEPRECATION.md](./DEPRECATION.md) (`v1.1.0` deprecated; sunset `2027-01-31`)
