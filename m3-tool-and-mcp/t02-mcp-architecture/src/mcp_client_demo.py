"""Real MCP stdio client demo exercising handshake + tools, resources, and prompts."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
SERVER_PATH = Path(__file__).resolve().parent / "issue_search_mcp_server.py"
LOG_PATH = BASE_DIR / "logs" / "client_session.log"


class StdioMCPClient:
    def __init__(self, server_script: Path) -> None:
        self.proc = subprocess.Popen(
            [sys.executable, str(server_script)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self._next_id = 1

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        payload: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            payload["params"] = params
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("MCP server closed stdout unexpectedly.")
        return json.loads(line)

    def notify(self, method: str) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n")
        self.proc.stdin.flush()

    def close(self) -> str:
        if self.proc.stdin:
            self.proc.stdin.close()
        stderr = self.proc.stderr.read().strip() if self.proc.stderr else ""
        if self.proc.stdout:
            self.proc.stdout.close()
        if self.proc.stderr:
            self.proc.stderr.close()
        self.proc.wait(timeout=5)
        return stderr


def run_session(write_log: bool = False) -> str:
    client = StdioMCPClient(SERVER_PATH)
    lines = ["=== T02 Live MCP Client <-> Server Session (JSON-RPC 2.0 over stdio) ===", ""]
    try:
        steps = [
            ("initialize", {"protocolVersion": "2025-03-26", "capabilities": {"roots": {"listChanged": False}}, "clientInfo": {"name": "aim-demo-client", "version": "1.0.0"}}),
            ("tools/list", None),
            ("tools/call", {"name": "search_issues", "arguments": {"query": "export", "project_key": "PROJ"}}),
            ("tools/call", {"name": "get_issue", "arguments": {"issue_key": "PROJ-104"}}),
            ("tools/call", {"name": "get_issue", "arguments": {"issue_key": "PROJ-999"}}),
            ("resources/list", None),
            ("resources/read", {"uri": "issue://PROJ/summary"}),
            ("prompts/list", None),
            ("prompts/get", {"name": "triage_issue_report", "arguments": {"issue_key": "PROJ-108"}}),
        ]
        for method, params in steps:
            resp = client.request(method, params)
            if method == "initialize":
                client.notify("notifications/initialized")
            lines.append(f"--> {method} {json.dumps(params or {})}")
            lines.append(f"<-- {json.dumps(resp, ensure_ascii=False)}")
            lines.append("")
    finally:
        stderr_log = client.close()

    if stderr_log:
        lines.append(f"[server stderr] {stderr_log}")

    output = "\n".join(lines) + "\n"
    if write_log:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        LOG_PATH.write_text(output, encoding="utf-8")
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run live MCP stdio client demo.")
    parser.add_argument("--write-log", action="store_true")
    args = parser.parse_args(argv)
    print(run_session(write_log=args.write_log))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
