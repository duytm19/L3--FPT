"""Read-only git diff summary helper for the pr-code-review skill.

Outputs compact JSON stats and risk-keyword flags so only the output enters context.
Never modifies repository files, git index, or branches.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

RISK_PATTERNS = {
    "shell_exec": re.compile(r"\b(subprocess|os\.system|execSync|child_process|eval\(|exec\()"),
    "sql_query": re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE\s+FROM|DROP\s+TABLE)\b", re.IGNORECASE),
    "secret_like": re.compile(r"\b(api[_-]?key|secret|password|token|sk-[A-Za-z0-9]{12,})\b", re.IGNORECASE),
    "auth_boundary": re.compile(r"\b(auth|login|oauth|jwt|permission|rbac|admin|session)\b", re.IGNORECASE),
    "xml_html": re.compile(r"(innerHTML|dangerouslySetInnerHTML|<script|html\.escape)"),
}


def run_git(args: list[str], cwd: Path) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed with code {proc.returncode}")
    return proc.stdout


def parse_numstat(output: str) -> list[dict[str, object]]:
    files: list[dict[str, object]] = []
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        added_raw, deleted_raw, path = parts
        added = None if added_raw == "-" else int(added_raw)
        deleted = None if deleted_raw == "-" else int(deleted_raw)
        files.append({"path": path, "added": added, "deleted": deleted})
    return files


def detect_risk_flags(diff_text: str) -> list[str]:
    added_lines = "\n".join(
        line[1:] for line in diff_text.splitlines() if line.startswith("+") and not line.startswith("+++")
    )
    return sorted(name for name, pat in RISK_PATTERNS.items() if pat.search(added_lines))


def build_summary(cwd: Path, mode: str, base_ref: str | None) -> dict[str, object]:
    if mode == "staged":
        diff_args = ["diff", "--cached"]
    elif mode == "branch":
        if not base_ref:
            raise ValueError("--base is required when --mode branch")
        diff_args = ["diff", f"{base_ref}...HEAD"]
    else:
        diff_args = ["diff"]

    numstat = run_git([*diff_args, "--numstat"], cwd)
    patch = run_git([*diff_args, "--unified=0"], cwd)
    files = parse_numstat(numstat)
    total_added = sum(int(f["added"]) for f in files if isinstance(f["added"], int))
    total_deleted = sum(int(f["deleted"]) for f in files if isinstance(f["deleted"], int))

    return {
        "mode": mode,
        "base_ref": base_ref,
        "file_count": len(files),
        "total_added": total_added,
        "total_deleted": total_deleted,
        "large_diff": len(files) > 15 or (total_added + total_deleted) > 600,
        "risk_flags": detect_risk_flags(patch),
        "files": files,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect read-only git diff stats for code review.")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Git repository path.")
    parser.add_argument("--mode", choices=["working", "staged", "branch"], default="working")
    parser.add_argument("--base", default=None, help="Base git ref for --mode branch (e.g. main).")
    args = parser.parse_args(argv)

    try:
        summary = build_summary(args.repo.resolve(), args.mode, args.base)
    except (RuntimeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
