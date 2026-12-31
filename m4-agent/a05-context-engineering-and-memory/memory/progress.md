# Multi-Day Migration Progress (`progress.md`)

- **Goal:** Migrate billing and reporting services from `users_v1` to `users_v2` without downtime.
- **Last completed step:** `13 / 20` (backfilled `billing_invoices` slice 1–4, git checkpoint `c92d41e`).
- **Next step:** `14 / 20` — Backfill `reporting_exports` using `scripts/backfill_exports.py --chunk 5000`.
- **Just-in-time references (load only when needed):**
  - `memory/NOTES.md` (architecture decisions)
  - `src/services/reporting.py` (target module for step 14)
  - `tests/test_reporting_backfill.py` (verification check)
