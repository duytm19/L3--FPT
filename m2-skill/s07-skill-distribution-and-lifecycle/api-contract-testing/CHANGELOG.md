# Changelog — `api-contract-testing`

All notable changes to this skill are documented in this file using [Semantic Versioning](https://semver.org/).

## [1.2.0] - 2026-12-29
### Changed
- Tightened `description` trigger scope with explicit OpenAPI 3.x / AsyncAPI file nouns and a `"Not for ..."` exclusion clause for REST tutorials, JMeter/k6 load tests, and frontend UI tasks.
- Trigger precision improved from **71.4%** (`v1.1.0`) to **100.0%** (`v1.2.0`) on the 20-prompt release evaluation set while maintaining **100.0%** recall.
### Deprecated
- `1.1.0` is deprecated due to false-positive triggers on general API tutorials and load-testing questions. Sunset date: **2027-01-31** (see `DEPRECATION.md`).

## [1.1.0] - 2026-12-10
### Added
- Added `references/contract-checklist.md` detailing breaking vs non-breaking schema diffs.
### Changed
- Expanded body workflow to cap verification loops at 2 rounds.

## [1.0.0] - 2026-11-20
### Added
- Initial release of `api-contract-testing` skill with `SKILL.md` and basic OpenAPI validation steps.
