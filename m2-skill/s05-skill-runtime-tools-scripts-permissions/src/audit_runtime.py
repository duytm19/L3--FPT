"""S05 Skill runtime auditor: verifies manifest coverage, AST permission boundaries, and live dry-run execution."""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
SKILL_DIR = BASE_DIR / "db-migration-safe"
MANIFEST_PATH = SKILL_DIR / "permissions.manifest.json"
SCRIPTS_DIR = SKILL_DIR / "scripts"
FIXTURES_DIR = BASE_DIR / "fixtures" / "migrations"

S01_SRC = BASE_DIR.parent / "s01-agent-skill-anatomy" / "src"
sys.path.insert(0, str(S01_SRC))
sys.path.insert(0, str(SCRIPTS_DIR))

import dry_run_apply as dra  # noqa: E402
import inspect_migration as im  # noqa: E402
import validate_skill as vs  # noqa: E402

NETWORK_IMPORTS = frozenset({"urllib", "http", "socket", "requests", "httpx", "ftplib"})
SHELL_IMPORTS = frozenset({"subprocess", "pty"})
WRITE_ATTRS = frozenset({"write_text", "write_bytes", "unlink", "rmdir", "mkdir", "rename", "replace"})
VALID_FREEDOMS = frozenset({"high", "medium", "low"})


def audit_script_against_manifest(script_path: Path, entry: dict[str, Any]) -> list[str]:
    """Verify a script's AST stays strictly within its declared permission manifest."""
    issues: list[str] = []
    allowed_imports = set(entry.get("allowed_imports", []))
    tree = ast.parse(script_path.read_text(encoding="utf-8"), filename=str(script_path))

    if entry.get("degree_of_freedom") not in VALID_FREEDOMS:
        issues.append(f"Invalid degree_of_freedom: {entry.get('degree_of_freedom')!r}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root not in allowed_imports:
                    issues.append(f"Undeclared import '{root}' at line {node.lineno}")
                if not entry.get("network_access") and root in NETWORK_IMPORTS:
                    issues.append(f"Network import '{root}' violates network_access=false")
                if not entry.get("subprocess_shell") and root in SHELL_IMPORTS:
                    issues.append(f"Shell import '{root}' violates subprocess_shell=false")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root and root not in allowed_imports:
                issues.append(f"Undeclared from-import '{root}' at line {node.lineno}")
            if not entry.get("network_access") and root in NETWORK_IMPORTS:
                issues.append(f"Network from-import '{root}' violates network_access=false")
            if not entry.get("subprocess_shell") and root in SHELL_IMPORTS:
                issues.append(f"Shell from-import '{root}' violates subprocess_shell=false")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
                issues.append(f"Forbidden dynamic execution '{node.func.id}()' at line {node.lineno}")
            if not entry.get("writes_files"):
                if isinstance(node.func, ast.Attribute) and node.func.attr in WRITE_ATTRS:
                    issues.append(f"File write '.{node.func.attr}()' violates writes_files=false")
                if isinstance(node.func, ast.Name) and node.func.id == "open":
                    issues.append(f"Direct open() disallowed when writes_files=false (line {node.lineno})")
    return issues


def audit_skill_runtime(skill_dir: Path = SKILL_DIR) -> dict[str, Any]:
    s01 = vs.validate_skill(skill_dir)
    manifest = json.loads((skill_dir / "permissions.manifest.json").read_text(encoding="utf-8"))
    declared = {item["path"]: item for item in manifest.get("scripts", [])}
    actual_scripts = {f"scripts/{p.name}": p for p in sorted((skill_dir / "scripts").glob("*.py"))}

    errors: list[str] = list(s01["errors"])
    script_reports: list[dict[str, Any]] = []

    for rel in sorted(set(actual_scripts) - set(declared)):
        errors.append(f"Undocumented script not in permissions.manifest.json: {rel}")
    for rel in sorted(set(declared) - set(actual_scripts)):
        errors.append(f"Manifest entry points to missing script: {rel}")

    for rel, script_path in actual_scripts.items():
        if rel not in declared:
            continue
        entry = declared[rel]
        issues = audit_script_against_manifest(script_path, entry)
        errors.extend(f"{rel}: {i}" for i in issues)
        script_reports.append(
            {
                "path": rel,
                "degree_of_freedom": entry["degree_of_freedom"],
                "host_tool": entry["host_tool"],
                "passed": len(issues) == 0,
                "issues": issues,
            }
        )

    return {
        "valid": len(errors) == 0,
        "s01_valid": s01["valid"],
        "s01_warnings": s01["warnings"],
        "scripts": script_reports,
        "errors": errors,
    }


def run_demo() -> dict[str, Any]:
    safe_sql = FIXTURES_DIR / "001_add_index.sql"
    bad_sql = FIXTURES_DIR / "002_drop_legacy_users.sql"

    safe_info = im.inspect_sql_file(safe_sql)
    safe_gate = dra.check_dry_run(
        sql_path=safe_sql,
        env="staging",
        expected_checksum=str(safe_info["sha256"]),
    )

    bad_info = im.inspect_sql_file(bad_sql)
    bad_gate = dra.check_dry_run(
        sql_path=bad_sql,
        env="prod",
        expected_checksum=str(bad_info["sha256"]),
        approval_ticket=None,
    )

    return {
        "safe_staging": {"inspect": safe_info, "gate": safe_gate},
        "destructive_prod": {"inspect": bad_info, "gate": bad_gate},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit S05 skill runtime permissions and run fixture demo.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("audit", help="Validate S01 anatomy, manifest coverage, and AST permissions.")
    subparsers.add_parser("demo", help="Run both scripts live on safe and destructive SQL fixtures.")
    args = parser.parse_args(argv)

    if args.command == "audit":
        res = audit_skill_runtime()
        print(json.dumps(res, indent=2))
        return 0 if res["valid"] else 1
    if args.command == "demo":
        print(json.dumps(run_demo(), indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
