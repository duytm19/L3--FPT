"""Unit tests for T03 MCP permissions (host allow/ask/deny + server scope/audience + redaction)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import permission_gateway as pg  # noqa: E402


class T03MCPPermissionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = pg.load_policy()
        self.gw = pg.MCPPermissionGateway(self.policy)
        self.ro_token = pg.DelegatedToken(
            subject="user:duytm19",
            audience="mcp://issue-connector.internal",
            scopes=frozenset({"issues:read"}),
            raw_secret="tok_super_secret_ABC123",
        )

    def test_read_tool_allowed_with_matching_audience_and_scope(self) -> None:
        res = self.gw.call_tool(
            tool_use_id="t1", tool_name="get_issue", arguments={"issue_key": "PROJ-104"}, token=self.ro_token
        )
        self.assertFalse(res["is_error"])
        self.assertEqual(res["code"], "AUTHORIZED")

    def test_host_ask_blocks_until_human_approval(self) -> None:
        blocked = self.gw.call_tool(
            tool_use_id="t2",
            tool_name="export_issue_report",
            arguments={"project_key": "PROJ"},
            token=self.ro_token,
            human_approved=False,
        )
        self.assertTrue(blocked["is_error"])
        self.assertEqual(blocked["error_code"], "HOST_PERMISSION_ASK_REQUIRED")
        self.assertFalse(blocked["retryable"])

    def test_host_denies_delete_issue_on_readonly_connector(self) -> None:
        res = self.gw.call_tool(
            tool_use_id="t3", tool_name="delete_issue", arguments={"issue_key": "PROJ-104"}, token=self.ro_token
        )
        self.assertTrue(res["is_error"])
        self.assertEqual(res["decision_layer"], "host")
        self.assertEqual(res["error_code"], "HOST_PERMISSION_DENIED")
        self.assertFalse(res["retryable"])

    def test_server_independently_denies_delete_even_when_host_bypassed(self) -> None:
        res = self.gw.call_tool(
            tool_use_id="t4",
            tool_name="delete_issue",
            arguments={"issue_key": "PROJ-104"},
            token=self.ro_token,
            bypass_host_for_test=True,
        )
        self.assertTrue(res["is_error"])
        self.assertEqual(res["decision_layer"], "server")
        self.assertEqual(res["error_code"], "INSUFFICIENT_SCOPE")
        self.assertFalse(res["retryable"])

    def test_wrong_audience_token_is_rejected(self) -> None:
        bad_aud = pg.DelegatedToken(
            subject="user:duytm19",
            audience="https://unrelated.example",
            scopes=frozenset({"issues:read"}),
            raw_secret="tok_bad_aud_SECRET_789",
        )
        res = self.gw.call_tool(
            tool_use_id="t5", tool_name="get_issue", arguments={"issue_key": "PROJ-104"}, token=bad_aud
        )
        self.assertTrue(res["is_error"])
        self.assertEqual(res["error_code"], "TOKEN_AUDIENCE_MISMATCH")

    def test_token_passthrough_is_rejected_even_with_delete_scope(self) -> None:
        passthrough = pg.DelegatedToken(
            subject="user:duytm19",
            audience="mcp://issue-connector.internal",
            scopes=frozenset({"issues:read", "issues:delete"}),
            raw_secret="tok_pass_SECRET_456",
            passthrough_from_upstream=True,
        )
        res = self.gw.call_tool(
            tool_use_id="t6",
            tool_name="delete_issue",
            arguments={"issue_key": "PROJ-104"},
            token=passthrough,
            bypass_host_for_test=True,
        )
        self.assertTrue(res["is_error"])
        self.assertEqual(res["error_code"], "TOKEN_PASSTHROUGH_REJECTED")

    def test_unknown_tool_is_default_denied(self) -> None:
        res = self.gw.call_tool(
            tool_use_id="t7", tool_name="mystery_admin_tool", arguments={}, token=self.ro_token
        )
        self.assertTrue(res["is_error"])
        self.assertEqual(res["error_code"], "HOST_PERMISSION_DENIED")

    def test_zero_credentials_appear_in_audit_trail(self) -> None:
        self.gw.call_tool(
            tool_use_id="t8",
            tool_name="delete_issue",
            arguments={"note": f"Bearer {self.ro_token.raw_secret}"},
            token=self.ro_token,
        )
        serialized = json.dumps(self.gw.audit_events)
        self.assertNotIn(self.ro_token.raw_secret, serialized)
        self.assertIn("[REDACTED_TOKEN]", serialized)


if __name__ == "__main__":
    unittest.main()
