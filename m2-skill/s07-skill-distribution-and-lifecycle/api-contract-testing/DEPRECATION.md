# Deprecation & Retirement Policy — `api-contract-testing`

## Active & Deprecated Versions

| Version | Status | Deprecated On | Sunset Date | Replacement | Reason |
| --- | --- | --- | --- | --- | --- |
| `1.2.0` | **active** | — | — | — | Current recommended release (trigger precision 100.0%, recall 100.0%). |
| `1.1.0` | **deprecated** | `2026-12-29` | `2027-01-31` | `1.2.0` | Over-broad description caused false triggers on REST tutorials and load-testing prompts (precision 71.4%). |
| `1.0.0` | **retired** | `2026-12-10` | `2026-12-28` | `1.2.0` | Superseded; lacked breaking-change checklist and bounded loop cap. |

## Lifecycle Rules

1. Every release requires a semver bump in `SKILL.md` (`metadata.version`), a matching `CHANGELOG.md` entry, an updated `registry/skills-registry.json`, and an attached release evaluation report.
2. Changes merge only via **Pull Request review** approved by the owner listed in `CODEOWNERS`.
3. Deprecated versions remain readable during a minimum 30-day grace window before retirement; consumers pinning `1.1.0` should upgrade to `1.2.0` before `2027-01-31`.
4. After the sunset date, deprecated entries move to `retired` in `registry/skills-registry.json` and are removed from default team bundles/plugins.
