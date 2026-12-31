# A05 Token Measurement Report — Before vs After Context Cleanup

| Metric | Before Cleanup | After Cleanup | Change |
| --- | ---: | ---: | ---: |
| Estimated tokens | `6860` | **`153`** | **`-6707 (97.8%)`** |
| Context window usage (window=`8000`) | `85.8%` | **`1.9%`** | Below 75% threshold |

## Checks Verified

- Compaction triggered (≥75% threshold): **`True`**
- Stale tool results cleared (replaced with path pointers): **`3`**
- Stable system + tools prefix preserved for prompt caching: **`True`**
- Goal restated after compaction: **`True`**
- Durable facts persisted in `memory/NOTES.md`, `memory/progress.md`, and `memory/memory_store.json` (scoped keys: `['tenant:fpt-l3']`).
