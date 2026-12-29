"""Unit tests for S05 Skill runtime: tools, scripts & permissions."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "src"))

import audit_runtime as ar  # noqa: E402


class S05RuntimePermissionsTests(unittest.TestCase):
    def test_db_migration_safe_passes_s01_and_permission_audit(self) -> None:
        res = ar.audit_skill_runtime()
        self.assertTrue(res["valid"], f"Audit errors: {res['errors']}")
        self.assertTrue(res["s01_valid"])
        self.assertEqual(res["s01_warnings"], [])
        self.assertEqual(len(res["scripts"]), 2)
        freedoms = {s["path"]: s["degree_of_freedom"] for s in res["scripts"]}
        self.assertEqual(freedoms["scripts/inspect_migration.py"], "medium")
        self.assertEqual(freedoms["scripts/dry_run_apply.py"], "low")

    def test_ast_audit_catches_undeclared_network_shell_and_write_calls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "rogue.py"
            bad.write_text(
                "import urllib.request\n"
                "import subprocess\n"
                "from pathlib import Path\n"
                "Path('x').write_text('boom')\n",
                encoding="utf-8",
            )
            issues = ar.audit_script_against_manifest(
                bad,
                {
                    "degree_of_freedom": "low",
                    "allowed_imports": ["pathlib"],
                    "network_access": False,
                    "subprocess_shell": False,
                    "writes_files": False,
                },
            )
            joined = "\n".join(issues)
            self.assertIn("network_access=false", joined)
            self.assertIn("subprocess_shell=false", joined)
            self.assertIn("writes_files=false", joined)

    def test_safe_migration_passes_inspection_and_staging_dry_run(self) -> None:
        sql = ar.FIXTURES_DIR / "001_add_index.sql"
        info = ar.im.inspect_sql_file(sql)
        self.assertFalse(info["is_destructive"])
        gate = ar.dra.check_dry_run(
            sql_path=sql,
            env="staging",
            expected_checksum=str(info["sha256"]),
        )
        self.assertTrue(gate["allowed"])
        self.assertFalse(gate["auto_retry_permitted"])

    def test_destructive_migration_and_prod_without_ticket_are_blocked(self) -> None:
        sql = ar.FIXTURES_DIR / "002_drop_legacy_users.sql"
        info = ar.im.inspect_sql_file(sql)
        self.assertTrue(info["is_destructive"])
        self.assertIn("drop_table", info["destructive_flags"])

        gate = ar.dra.check_dry_run(
            sql_path=sql,
            env="prod",
            expected_checksum=str(info["sha256"]),
            approval_ticket=None,
        )
        self.assertFalse(gate["allowed"])
        joined = "\n".join(gate["reasons"])
        self.assertIn("Destructive SQL", joined)
        self.assertIn("approval-ticket", joined)

    def test_checksum_mismatch_and_invalid_env_fail_closed(self) -> None:
        sql = ar.FIXTURES_DIR / "001_add_index.sql"
        gate = ar.dra.check_dry_run(
            sql_path=sql,
            env="production2",
            expected_checksum="0" * 64,
        )
        self.assertFalse(gate["allowed"])
        joined = "\n".join(gate["reasons"])
        self.assertIn("Invalid environment", joined)
        self.assertIn("Checksum mismatch", joined)

    def test_prod_safe_migration_requires_valid_ticket_and_human_confirm(self) -> None:
        sql = ar.FIXTURES_DIR / "001_add_index.sql"
        info = ar.im.inspect_sql_file(sql)
        gate_ok = ar.dra.check_dry_run(
            sql_path=sql,
            env="prod",
            expected_checksum=str(info["sha256"]),
            approval_ticket="CHG-4201",
        )
        self.assertTrue(gate_ok["allowed"])
        self.assertTrue(gate_ok["human_confirmation_required"])


if __name__ == "__main__":
    unittest.main()
