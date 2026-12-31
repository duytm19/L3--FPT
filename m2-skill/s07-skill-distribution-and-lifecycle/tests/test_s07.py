"""Unit tests for S07 Skill distribution & lifecycle release gate."""

from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "src"))

import release_gate as rg  # noqa: E402


class S07LifecycleTests(unittest.TestCase):
    def test_api_contract_testing_v1_2_passes_release_gate(self) -> None:
        gate = rg.check_release_gate()
        self.assertTrue(gate["passed"], f"Gate errors: {gate['errors']}")
        self.assertEqual(gate["active_version"], "1.2.0")
        self.assertEqual(gate["deprecated_versions"], ["1.1.0"])
        self.assertEqual(gate["s01_warnings"], [])
        self.assertAlmostEqual(gate["previous_metrics"]["precision"], 10 / 14 * 100, places=1)
        self.assertEqual(gate["current_metrics"]["precision"], 100.0)
        self.assertEqual(gate["current_metrics"]["recall"], 100.0)

    def test_gate_blocks_missing_changelog_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp) / "api-contract-testing"
            shutil.copytree(rg.SKILL_DIR, tmp_dir)
            (tmp_dir / "CHANGELOG.md").write_text("# Changelog\n\n## [1.1.0] - 2026-12-10\n", encoding="utf-8")
            gate = rg.check_release_gate(skill_dir=tmp_dir)
            self.assertFalse(gate["passed"])
            self.assertTrue(any("CHANGELOG.md missing section" in e for e in gate["errors"]))

    def test_gate_blocks_missing_owner_in_codeowners(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp) / "api-contract-testing"
            shutil.copytree(rg.SKILL_DIR, tmp_dir)
            (tmp_dir / "CODEOWNERS").write_text("* @someone-else\n", encoding="utf-8")
            gate = rg.check_release_gate(skill_dir=tmp_dir)
            self.assertFalse(gate["passed"])
            self.assertTrue(any("CODEOWNERS" in e for e in gate["errors"]))

    def test_gate_blocks_deprecated_version_missing_sunset_date(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            reg_path = Path(tmp) / "registry.json"
            reg = copy.deepcopy(rg.load_json(rg.REGISTRY_PATH))
            for item in reg["versions"]:
                if item["status"] == "deprecated":
                    del item["sunset_date"]
            reg_path.write_text(json.dumps(reg), encoding="utf-8")
            gate = rg.check_release_gate(registry_path=reg_path)
            self.assertFalse(gate["passed"])
            self.assertTrue(any("sunset_date" in e for e in gate["errors"]))

    def test_gate_blocks_regressed_release_eval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eval_path = Path(tmp) / "eval.json"
            data = copy.deepcopy(rg.load_json(rg.EVAL_PATH))
            for item in data["prompts"]:
                if not item["should_trigger"]:
                    item["v1_2_pred"] = True  # terrible false positives
            eval_path.write_text(json.dumps(data), encoding="utf-8")
            gate = rg.check_release_gate(eval_path=eval_path)
            self.assertFalse(gate["passed"])
            self.assertTrue(any("precision" in e for e in gate["errors"]))

    def test_registry_lists_all_three_distribution_channels(self) -> None:
        reg = rg.load_json(rg.REGISTRY_PATH)
        channels = {c["channel"] for c in reg["distribution_channels"]}
        self.assertEqual(channels, {"project_repo", "personal_local", "plugin_bundle"})


if __name__ == "__main__":
    unittest.main()
