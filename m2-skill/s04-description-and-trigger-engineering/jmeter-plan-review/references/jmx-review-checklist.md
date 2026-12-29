# JMeter `.jmx` Review Checklist

Load on demand when auditing an Apache JMeter test plan.

## Thread Groups & Load Shape
- Verify `num_threads`, `ramp_time`, and `scheduler` / `duration` match the stated target load without causing instant cold-start spikes.
- Flag `continue_forever` with no duration cap (`duration` missing or `0`).

## Realism & Pacing
- Check for Timers (e.g., Constant Throughput Timer, Uniform Random Timer) so virtual users do not hammer endpoints unrealistically.
- Confirm dynamic IDs, CSRF tokens, and session cookies are correlated (JSON/Regex Extractor) instead of hardcoded.
- Check `CSVDataSet` `shareMode` (`all` vs `group` vs `thread`) and `recycle` settings for test-data exhaustion or duplicate-login collisions.

## Reliability & Assertions
- Ensure HTTP samplers configure connect and response timeouts so stuck sockets cannot hang the load generator indefinitely.
- Flag samplers lacking Response Assertions (HTTP 200 error pages silently inflate throughput!).

## Generator Safety & Memory
- Flag heavy GUI listeners (`View Results Tree`, `View Results in Table`, `Graph Results`) left enabled in non-GUI/CI runs (`enabled="true"`).
- Prefer writing compact CSV/JTL metrics with `-l` during load execution.
