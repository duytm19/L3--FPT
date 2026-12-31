"""Unit tests for A07 Subagents."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import orchestrator as oc  # noqa: E402


class A07SubagentsTests(unittest.TestCase):
    def test_log_investigator_returns_condensed_summary_not_raw_log(self) -> None:
        res = oc.run_log_investigator(oc.RAW_LOG_TEXT, depth=1)
        self.assertEqual(res["lines_scanned"], 402)
        self.assertEqual(res["error_count"], 2)
        self.assertIn("RedisConnectionTimeout", res["root_cause"])
        self.assertLess(oc.est_tokens(str(res)), oc.est_tokens(oc.RAW_LOG_TEXT) // 10)

    def test_depth_cap_blocks_nested_subagent_spawning(self) -> None:
        with self.assertRaises(ValueError):
            oc.run_log_investigator(oc.RAW_LOG_TEXT, depth=2)
        with self.assertRaises(ValueError):
            oc.run_test_verifier(depth=2)

    def test_agent_definition_files_exist_with_narrow_tools_and_output_format(self) -> None:
        for fname in ("log-investigator.md", "test-verifier.md"):
            text = (oc.BASE_DIR / "agents" / fname).read_text(encoding="utf-8")
            self.assertIn("tools:", text)
            self.assertIn("output_format:", text)
            self.assertIn("max_depth: 1", text)

    def test_demo_verifies_parallel_summaries(self) -> None:
        out = oc.run_demo(write_log=False)
        self.assertIn("Verification: PASS", out)
        self.assertIn("log-investigator", out)
        self.assertIn("test-verifier", out)


if __name__ == "__main__":
    unittest.main()
