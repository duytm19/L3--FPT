"""Unit tests for A06 Guardrails: hooks, permissions & HITL."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import guardrails as gr  # noqa: E402


class A06GuardrailsTests(unittest.TestCase):
    def test_precedence_deny_beats_ask_beats_allow(self) -> None:
        d1, _ = gr.combine_decisions([("allow", "ok"), ("ask", "need human"), ("deny", "blocked")])
        d2, _ = gr.combine_decisions([("allow", "ok"), ("ask", "need human")])
        d3, _ = gr.combine_decisions([("allow", "ok")])
        self.assertEqual(d1, "deny")
        self.assertEqual(d2, "ask")
        self.assertEqual(d3, "allow")

    def test_rm_rf_blocked_for_main_and_subagent(self) -> None:
        r_main = gr.pre_tool_use_hook(tool_name="Bash", command="rm -rf /tmp/foo")
        r_sub = gr.pre_tool_use_hook(tool_name="Bash", command="rm -fr ./dist", actor="subagent:helper")
        self.assertEqual(r_main["decision"], "deny")
        self.assertEqual(r_sub["decision"], "deny")
        self.assertIn("subagent:helper", r_sub["reasons"][0])

    def test_kubectl_delete_enforces_qa_namespace_and_hitl(self) -> None:
        prod = gr.pre_tool_use_hook(tool_name="Bash", command="kubectl delete pod x -n prod", human_approved=True)
        qa_no = gr.pre_tool_use_hook(tool_name="Bash", command="kubectl delete pod x -n qa", human_approved=False)
        qa_yes = gr.pre_tool_use_hook(tool_name="Bash", command="kubectl delete pod x -n qa", human_approved=True)
        self.assertEqual(prod["decision"], "deny")
        self.assertEqual(qa_no["decision"], "ask")
        self.assertEqual(qa_yes["decision"], "allow")

    def test_irreversible_commands_require_hitl(self) -> None:
        fp = gr.pre_tool_use_hook(tool_name="Bash", command="git push --force origin main")
        drop = gr.pre_tool_use_hook(tool_name="Bash", command="psql -c 'DROP TABLE users;'")
        self.assertEqual(fp["decision"], "ask")
        self.assertEqual(drop["decision"], "ask")

    def test_stop_hook_refuses_completion_until_tests_pass(self) -> None:
        self.assertEqual(gr.stop_hook(tests_passed=False)["decision"], "deny")
        self.assertEqual(gr.stop_hook(tests_passed=True)["decision"], "allow")

    def test_safe_test_command_allowed(self) -> None:
        ok = gr.pre_tool_use_hook(tool_name="Bash", command="pytest tests/test_auth.py")
        self.assertEqual(ok["decision"], "allow")


if __name__ == "__main__":
    unittest.main()
