"""MEDIUM-freedom read-only SQL migration inspector.

Reads a single .sql file, computes SHA-256 checksum, and flags risky statements.
Never writes files, opens network connections, or runs subprocesses.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DESTRUCTIVE_PATTERNS = {
    "drop_table": re.compile(r"\bDROP\s+TABLE\b", re.IGNORECASE),
    "drop_column": re.compile(r"\bDROP\s+COLUMN\b", re.IGNORECASE),
    "truncate_table": re.compile(r"\bTRUNCATE\s+TABLE\b", re.IGNORECASE),
    "delete_without_where": re.compile(r"\bDELETE\s+FROM\s+[a-zA-Z0-9_.]+\s*;", re.IGNORECASE),
}

CAUTION_PATTERNS = {
    "alter_table": re.compile(r"\bALTER\s+TABLE\b", re.IGNORECASE),
    "create_index": re.compile(r"\bCREATE\s+INDEX\b", re.IGNORECASE),
}


def inspect_sql_file(sql_path: Path) -> dict[str, object]:
    if not sql_path.is_file():
        raise FileNotFoundError(f"Migration file not found: {sql_path}")
    if sql_path.suffix.lower() != ".sql":
        raise ValueError(f"Expected a .sql file, got: {sql_path.name}")

    raw_bytes = sql_path.read_bytes()
    text = raw_bytes.decode("utf-8")
    digest = hashlib.sha256(raw_bytes).hexdigest()

    destructive_flags = sorted(name for name, pat in DESTRUCTIVE_PATTERNS.items() if pat.search(text))
    caution_flags = sorted(name for name, pat in CAUTION_PATTERNS.items() if pat.search(text))

    return {
        "file": sql_path.name,
        "sha256": digest,
        "line_count": len(text.splitlines()),
        "destructive_flags": destructive_flags,
        "caution_flags": caution_flags,
        "is_destructive": len(destructive_flags) > 0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect a SQL migration file (read-only).")
    parser.add_argument("--file", required=True, type=Path, help="Path to a .sql migration file.")
    args = parser.parse_args(argv)

    try:
        report = inspect_sql_file(args.file)
    except (FileNotFoundError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
