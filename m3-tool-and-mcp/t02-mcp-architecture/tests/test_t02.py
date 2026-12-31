"""Integration tests exercising issue_search_mcp_server.py over real stdio JSON-RPC 2.0 pipes."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import mcp_client_demo as demo  # noqa: E402


class T02MCPArchitectureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = demo.StdioMCPClient(demo.SERVER_PATH)
        self.init_resp = self.client.request(
            "initialize",
            {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "pytest", "version": "1.0"}},
        )
        self.client.notify("notifications/initialized")

    def tearDown(self) -> None:
        self.client.close()

    def test_initialize_negotiates_all_three_server_primitives(self) -> None:
        caps = self.init_resp["result"]["capabilities"]
        self.assertIn("tools", caps)
        self.assertIn("resources", caps)
        self.assertIn("prompts", caps)
        self.assertEqual(self.init_resp["result"]["serverInfo"]["name"], "issue-search-mcp")

    def test_tools_list_and_search_issues_call(self) -> None:
        listed = self.client.request("tools/list")
        names = {t["name"] for t in listed["result"]["tools"]}
        self.assertEqual(names, {"search_issues", "get_issue"})

        call = self.client.request(
            "tools/call",
            {"name": "search_issues", "arguments": {"query": "export", "project_key": "PROJ"}},
        )
        self.assertFalse(call["result"]["isError"])
        data = json.loads(call["result"]["content"][0]["text"])
        self.assertEqual(data["count"], 2)
        self.assertEqual({i["issue_key"] for i in data["issues"]}, {"PROJ-108", "PROJ-112"})

    def test_tool_call_returns_is_error_for_missing_issue(self) -> None:
        call = self.client.request("tools/call", {"name": "get_issue", "arguments": {"issue_key": "PROJ-999"}})
        self.assertTrue(call["result"]["isError"])
        self.assertIn("not found", call["result"]["content"][0]["text"])

    def test_resources_list_and_read(self) -> None:
        listed = self.client.request("resources/list")
        uris = {r["uri"] for r in listed["result"]["resources"]}
        self.assertEqual(uris, {"issue://AIM/summary", "issue://PROJ/summary"})

        read = self.client.request("resources/read", {"uri": "issue://PROJ/summary"})
        payload = json.loads(read["result"]["contents"][0]["text"])
        self.assertEqual(payload["project_key"], "PROJ")
        self.assertEqual(payload["total"], 3)

    def test_prompts_list_and_get(self) -> None:
        listed = self.client.request("prompts/list")
        self.assertEqual([p["name"] for p in listed["result"]["prompts"]], ["triage_issue_report"])

        fetched = self.client.request(
            "prompts/get", {"name": "triage_issue_report", "arguments": {"issue_key": "PROJ-108"}}
        )
        self.assertIn("PROJ-108", fetched["result"]["messages"][0]["content"]["text"])

    def test_unknown_jsonrpc_method_returns_minus_32601(self) -> None:
        resp = self.client.request("nonexistent/method")
        self.assertEqual(resp["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
