# Durable Migration Decisions (`NOTES.md`)

- **[2026-12-28 | source: ADR-004]** Target database schema stays PostgreSQL 16; legacy `users_v1` columns remain read-only until step 18 cutover.
- **[2026-12-29 | source: commit `a8f12c`]** All service timestamps standardize on timezone-aware UTC (`DateParser.parse_iso_utc`).
- **[2026-12-30 | source: review-note-12]** Batch backfill chunk size capped at `5,000` rows to stay under replica lag SLO (< 2s).
- **[Security rule]** Never store API keys, passwords, or access tokens in `NOTES.md` or `memory_store.json`.
