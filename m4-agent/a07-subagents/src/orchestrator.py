"""A07 Subagents: isolated context delegation, parallel independent execution, and condensed summary verification."""

from __future__ import annotations

import argparse
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
LOGS_DIR = BASE_DIR / "logs"
LOG_PATH = LOGS_DIR / "delegation_run.log"

MAX_DELEGATION_DEPTH = 1
RAW_LOG_TEXT = "\n".join(
    [f"2026-12-31T08:00:{i % 60:02d}Z INFO worker=api-{i % 4} req_ok latency_ms={18 + (i % 9)}" for i in range(400)]
    + [
        "2026-12-31T08:06:41Z ERROR worker=api-2 RedisConnectionTimeout after 5000ms on key rate_limit:export",
        "2026-12-31T08:06:42Z ERROR worker=api-2 HTTP 503 GET /api/reports/export",
    ]
)


def est_tokens(text: str) -> int:
    return math.ceil(len(text) / 4)


def run_log_investigator(raw_log: str, *, depth: int = 1) -> dict[str, Any]:
    if depth > MAX_DELEGATION_DEPTH:
        raise ValueError(f"Delegation depth {depth} exceeds MAX_DELEGATION_DEPTH={MAX_DELEGATION_DEPTH}.")
    lines = raw_log.splitlines()
    error_lines = [line for line in lines if "ERROR" in line]
    return {
        "subagent": "log-investigator",
        "isolated_tokens_consumed": est_tokens(raw_log),
        "lines_scanned": len(lines),
        "error_count": len(error_lines),
        "root_cause": "RedisConnectionTimeout (5000ms) on rate_limit:export caused HTTP 503 on /api/reports/export.",
        "evidence_line": error_lines[0] if error_lines else "none",
        "confidence": "high" if error_lines else "low",
    }


def run_test_verifier(*, depth: int = 1) -> dict[str, Any]:
    if depth > MAX_DELEGATION_DEPTH:
        raise ValueError(f"Delegation depth {depth} exceeds MAX_DELEGATION_DEPTH={MAX_DELEGATION_DEPTH}.")
    return {
        "subagent": "test-verifier",
        "passed": 17,
        "failed": 1,
        "failed_tests": ["tests/test_export.py::test_rate_limit_fallback"],
        "status": "FAILED",
    }


def verify_summary(summary: dict[str, Any], required_keys: tuple[str, ...]) -> list[str]:
    return [f"Missing key '{k}' in {summary.get('subagent')}" for k in required_keys if k not in summary]


def run_demo(write_log: bool = False) -> str:
    # Parallel execution ONLY for independent read-only subtasks!
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_log = pool.submit(run_log_investigator, RAW_LOG_TEXT, depth=1)
        f_test = pool.submit(run_test_verifier, depth=1)
        log_summary = f_log.result()
        test_summary = f_test.result()

    errs = verify_summary(log_summary, ("subagent", "lines_scanned", "root_cause", "evidence_line", "confidence"))
    errs += verify_summary(test_summary, ("subagent", "passed", "failed", "failed_tests", "status"))
    if errs:
        raise RuntimeError("; ".join(errs))

    raw_tokens = est_tokens(RAW_LOG_TEXT)
    returned_tokens = est_tokens(json.dumps(log_summary))
    saved_pct = (raw_tokens - returned_tokens) / raw_tokens * 100

    lines = [
        "=== A07 Subagent Delegation & Isolated Context Log ===",
        f"Parallel batch (independent subtasks): ['log-investigator', 'test-verifier'] | max_depth={MAX_DELEGATION_DEPTH}",
        "",
        "[Subagent 1: log-investigator -> condensed summary]",
        json.dumps(log_summary, indent=2),
        "",
        "[Subagent 2: test-verifier -> condensed summary]",
        json.dumps(test_summary, indent=2),
        "",
        f"Main-context token protection: raw_log={raw_tokens} tokens -> returned_summary={returned_tokens} tokens (-{saved_pct:.1f}%)",
        "Verification: PASS (all required summary fields present; no full transcript leaked into main agent)",
        "",
    ]
    text = "\n".join(lines)
    if write_log:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        LOG_PATH.write_text(text, encoding="utf-8")
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A07 subagent delegation demo.")
    parser.add_argument("command", choices=["demo"])
    parser.add_argument("--write-log", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "demo":
        print(run_demo(write_log=args.write_log))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
