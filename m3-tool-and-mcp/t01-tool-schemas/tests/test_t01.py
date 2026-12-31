"""Unit tests for T01 Tool schemas and host validation harness."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "src"))

import tool_host as th  # noqa: E402


class T01ToolSchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tools = th.load_json(th.TOOLS_PATH)
        self.issues = th.load_json(th.ISSUES_PATH)
        self.host = th.ToolHost(self.tools, self.issues)

    def test_all_tool_schemas_are_strict_and_well_described(self) -> None:
        self.assertEqual(len(self.tools), 3)
        for tool in self.tools:
            self.assertTrue(tool["strict"])
            self.assertGreater(len(tool["description"]), 60)
            schema = tool["input_schema"]
            self.assertFalse(schema["additionalProperties"])
            self.assertTrue(len(schema["required"]) >= 2)
        write_tool = next(t for t in self.tools if t["kind"] == "write")
        self.assertIn("idempotency_key", write_tool["input_schema"]["required"])

    def test_valid_issue_lookup_returns_matching_tool_result(self) -> None:
        res = self.host.execute_one(
            {"id": "toolu_ok", "name": "get_issue_status", "input": {"issue_key": "PROJ-104", "include_history": True}}
        )
        self.assertEqual(res["type"], "tool_result")
        self.assertEqual(res["tool_use_id"], "toolu_ok")
        self.assertFalse(res["is_error"])
        body = json.loads(res["content"])
        self.assertEqual(body["status"], "in_progress")
        self.assertEqual(len(body["history"]), 1)

    def test_invalid_args_return_is_error_with_fix_hint(self) -> None:
        res = self.host.execute_one(
            {"id": "toolu_bad", "name": "get_issue_status", "input": {"issue_key": "proj104", "unknown": True}}
        )
        self.assertTrue(res["is_error"])
        body = json.loads(res["content"])
        self.assertEqual(body["error_code"], "INVALID_INPUT_SCHEMA")
        self.assertIn("pattern", body["reason"])
        self.assertIn("additionalProperties", body["reason"])
        self.assertTrue(body["fix_hint"])

    def test_parallel_batch_returns_all_tool_results_together(self) -> None:
        msg = self.host.dispatch_batch([
            {"id": "p1", "name": "get_issue_status", "input": {"issue_key": "PROJ-104", "include_history": False}},
            {"id": "p2", "name": "list_project_issues", "input": {"project_key": "PROJ", "status": "all", "limit": 5}},
        ])
        self.assertEqual(msg["role"], "user")
        self.assertEqual([r["tool_use_id"] for r in msg["content"]], ["p1", "p2"])
        self.assertTrue(all(not r["is_error"] for r in msg["content"]))

    def test_idempotency_key_deduplicates_retries_and_redacts_secrets(self) -> None:
        call = {
            "id": "c1",
            "name": "add_issue_comment",
            "input": {"issue_key": "PROJ-104", "body": "Key sk-1234567890abcdef", "idempotency_key": "idem_test_1"},
        }
        r1 = self.host.execute_one(call)
        r2 = self.host.execute_one({**call, "id": "c2"})
        b1, b2 = json.loads(r1["content"]), json.loads(r2["content"])
        self.assertFalse(b1["deduplicated"])
        self.assertTrue(b2["deduplicated"])
        self.assertEqual(b1["comment_id"], b2["comment_id"])
        self.assertEqual(len(self.host.issues["PROJ-104"]["comments"]), 1)
        self.assertNotIn("sk-1234567890abcdef", json.dumps(self.host.trace))
        self.assertIn("[REDACTED_SECRET]", b1["body"])

    def test_unknown_tool_and_duplicate_call_loop_guard(self) -> None:
        u = self.host.execute_one({"id": "u1", "name": "nuke_repo", "input": {}})
        self.assertTrue(u["is_error"])
        self.assertEqual(json.loads(u["content"])["error_code"], "UNKNOWN_TOOL")

        same = {"id": "d", "name": "get_issue_status", "input": {"issue_key": "AIM-12", "include_history": False}}
        self.assertFalse(self.host.execute_one({**same, "id": "d1"})["is_error"])
        self.assertFalse(self.host.execute_one({**same, "id": "d2"})["is_error"])
        d3 = self.host.execute_one({**same, "id": "d3"})
        self.assertTrue(d3["is_error"])
        self.assertEqual(json.loads(d3["content"])["error_code"], "DUPLICATE_CALL_BLOCKED")

    def test_tool_choice_downgrades_forced_mode_when_required(self) -> None:
        cfg = th.select_tool_choice_mode("any", model_rejects_forced_choice=True)
        self.assertEqual(cfg["type"], "auto")
        self.assertEqual(cfg["downgraded_from"], "any")
        self.assertTrue(cfg["strict"])

    def test_tool_selection_eval_schemas_all_valid(self) -> None:
        eval_cases = th.load_json(th.EVAL_PATH)
        for item in eval_cases:
            if item["expected_tool"] is not None:
                schema = self.host.tools[item["expected_tool"]]["input_schema"]
                self.assertEqual(th.validate_args(item["sample_args"], schema), [], f"Bad args in {item['id']}")


if __name__ == "__main__":
    unittest.main()
