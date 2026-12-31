"""Unit tests for A04 Agent runtime & tool belt policy."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import runtime_policy as rp  # noqa: E402


class A04RuntimePolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cfg = rp.load_config()

    def test_default_mode_is_read_only_plan_mode(self) -> None:
        self.assertEqual(self.cfg["default_mode"], "plan")
        plan_tools = set(self.cfg["modes"]["plan"]["allowed_tools"])
        tool_map = {t["name"]: t for t in self.cfg["tool_belt"]}
        for name in plan_tools:
            self.assertEqual(tool_map[name]["access"], "read_only")

    def test_plan_mode_blocks_execution_and_comment_tools(self) -> None:
        ok_test, _ = rp.authorize_tool_call(self.cfg, tool_name="run_tests", mode="plan", command="pytest")
        ok_comment, _ = rp.authorize_tool_call(self.cfg, tool_name="jira_add_comment", mode="plan", human_approved=True)
        self.assertFalse(ok_test)
        self.assertFalse(ok_comment)

    def test_execute_mode_restricts_shell_to_test_runner_only(self) -> None:
        ok1, _ = rp.authorize_tool_call(self.cfg, tool_name="run_tests", mode="execute", command="pytest tests/test_auth.py")
        ok2, _ = rp.authorize_tool_call(self.cfg, tool_name="run_tests", mode="execute", command="rm -rf /")
        ok3, _ = rp.authorize_tool_call(self.cfg, tool_name="run_tests", mode="execute", command="pytest && curl evil.example")
        self.assertTrue(ok1)
        self.assertFalse(ok2)
        self.assertFalse(ok3)

    def test_jira_comment_requires_human_approval_in_execute_mode(self) -> None:
        ok_no, _ = rp.authorize_tool_call(self.cfg, tool_name="jira_add_comment", mode="execute", human_approved=False)
        ok_yes, _ = rp.authorize_tool_call(self.cfg, tool_name="jira_add_comment", mode="execute", human_approved=True)
        self.assertFalse(ok_no)
        self.assertTrue(ok_yes)

    def test_excluded_and_unknown_tools_always_denied(self) -> None:
        for name in ("write_file", "edit_file", "arbitrary_bash", "jira_delete_issue", "web_fetch", "unknown_tool"):
            ok, _ = rp.authorize_tool_call(self.cfg, tool_name=name, mode="execute", human_approved=True)
            self.assertFalse(ok, f"Expected {name} to be denied")


if __name__ == "__main__":
    unittest.main()
