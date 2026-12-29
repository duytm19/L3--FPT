"""LOW-freedom deterministic dry-run migration gate (exact script, no deviation).

Enforces checksum match, strict environment allow-list, prod approval ticket,
and blocks destructive SQL statements. Read-only and offline (no network, no writes).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ALLOWED_ENVS = frozenset({"dev", "staging", "prod"})
TICKET_RE = re.compile(r"^CHG-[0-9]{4,}$")
CHECKSUM_RE = re.compile(r"^[0-9a-f]{64}$")
DESTRUCTIVE_RE = re.compile(
    r"\b(DROP\s+TABLE|DROP\s+COLUMN|TRUNCATE\s+TABLE|DELETE\s+FROM\s+[a-zA-Z0-9_.]+\s*;)\b",
    re.IGNORECASE,
)


def check_dry_run(
    *,
    sql_path: Path,
    env: str,
    expected_checksum: str,
    approval_ticket: str | None = None,
) -> dict[str, object]:
    reasons: list[str] = []

    if env not in ALLOWED_ENVS:
        reasons.append(f"Invalid environment '{env}'; allowed values are {sorted(ALLOWED_ENVS)}.")

    if not CHECKSUM_RE.match(expected_checksum):
        reasons.append("expected_checksum must be a 64-character lowercase SHA-256 hex string.")

    actual_checksum: str | None = None
    if not sql_path.is_file():
        reasons.append(f"Migration file not found: {sql_path}")
    elif sql_path.suffix.lower() != ".sql":
        reasons.append(f"Expected a .sql file, got: {sql_path.name}")
    else:
        raw = sql_path.read_bytes()
        actual_checksum = hashlib.sha256(raw).hexdigest()
        if CHECKSUM_RE.match(expected_checksum) and actual_checksum != expected_checksum:
            reasons.append("Checksum mismatch: migration file changed since inspection.")
        if DESTRUCTIVE_RE.search(raw.decode("utf-8")):
            reasons.append("Destructive SQL detected (DROP/TRUNCATE/unbounded DELETE); blocked by policy.")

    if env == "prod":
        ticket = (approval_ticket or "").strip()
        if not TICKET_RE.match(ticket):
            reasons.append("Production dry-run requires --approval-ticket matching ^CHG-[0-9]{4,}$.")

    allowed = len(reasons) == 0
    return {
        "allowed": allowed,
        "mode": "dry_run",
        "file": sql_path.name,
        "env": env,
        "actual_checksum": actual_checksum,
        "human_confirmation_required": env == "prod" and allowed,
        "auto_retry_permitted": False,
        "reasons": reasons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic dry-run gate for SQL migrations.")
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--env", required=True)
    parser.add_argument("--expected-checksum", required=True)
    parser.add_argument("--approval-ticket", default=None)
    args = parser.parse_args(argv)

    result = check_dry_run(
        sql_path=args.file,
        env=args.env,
        expected_checksum=args.expected_checksum,
        approval_ticket=args.approval_ticket,
    )
    print(json.dumps(result, indent=2))
    return 0 if result["allowed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
