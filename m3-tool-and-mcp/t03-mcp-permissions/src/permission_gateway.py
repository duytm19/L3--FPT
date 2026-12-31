"""T03 MCP permissions: host allow/ask/deny policy engine, server OAuth scope/audience guard,
and redacted audit logger (defense in depth for read-only issue connector)."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
POLICY_PATH = BASE_DIR / "config" / "permissions.policy.json"
LOGS_DIR = BASE_DIR / "logs"
AUDIT_LOG_PATH = LOGS_DIR / "permission_audit.log"
AUDIT_JSON_PATH = LOGS_DIR / "permission_audit.json"

SECRET_RE = re.compile(
    r"(Bearer\s+[A-Za-z0-9._-]+|tok_[A-Za-z0-9_-]{8,}|sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,})"
)


def load_policy(path: Path = POLICY_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def redact_secrets(text: str) -> str:
    return SECRET_RE.sub("[REDACTED_TOKEN]", text)


@dataclass(frozen=True)
class DelegatedToken:
    """Simulated decoded OAuth 2.1 access token (never logged in raw form)."""

    subject: str
    audience: str
    scopes: frozenset[str]
    raw_secret: str
    passthrough_from_upstream: bool = False


class MCPPermissionGateway:
    """Enforces host allow/ask/deny AND independent server-side audience/scope authorization."""

    def __init__(self, policy: dict[str, Any]) -> None:
        self.policy = policy
        self.audit_events: list[dict[str, Any]] = []

    def evaluate_host(self, tool_name: str, *, human_approved: bool = False) -> tuple[str, str]:
        rule = self.policy["host_rules"].get(tool_name, self.policy["default_host_decision"])
        if rule == "allow":
            return "allow", f"Host policy allows '{tool_name}'."
        if rule == "ask":
            if human_approved:
                return "allow", f"Host policy 'ask' approved by human operator for '{tool_name}'."
            return "ask_blocked", f"Host policy requires human approval ('ask') before running '{tool_name}'."
        return "deny", f"Host policy denies '{tool_name}' (default-deny / least privilege)."

    def evaluate_server(self, tool_name: str, token: DelegatedToken) -> tuple[bool, str, str]:
        # 1. Reject token passthrough
        if token.passthrough_from_upstream and not self.policy.get("allow_token_passthrough", False):
            return False, "TOKEN_PASSTHROUGH_REJECTED", "Server rejects upstream passthrough tokens."

        # 2. Audience binding check
        expected_aud = self.policy["expected_audience"]
        if token.audience != expected_aud:
            return (
                False,
                "TOKEN_AUDIENCE_MISMATCH",
                f"Token audience '{token.audience}' does not match '{expected_aud}'.",
            )

        # 3. Tool scope check (default-deny if tool is unlisted)
        required_scope = self.policy["server_required_scopes"].get(tool_name)
        if not required_scope:
            return False, "TOOL_NOT_ALLOWED", f"No server scope mapped for tool '{tool_name}'."

        if required_scope not in token.scopes:
            return (
                False,
                "INSUFFICIENT_SCOPE",
                f"Read-only connector denied '{tool_name}': requires scope '{required_scope}', "
                f"token has {sorted(token.scopes)}.",
            )

        return True, "AUTHORIZED", f"Server authorized '{tool_name}' with scope '{required_scope}'."

    def call_tool(
        self,
        *,
        tool_use_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        token: DelegatedToken,
        human_approved: bool = False,
        bypass_host_for_test: bool = False,
    ) -> dict[str, Any]:
        host_decision = "bypassed_test" if bypass_host_for_test else None
        host_reason = "Host check bypassed to prove server-side defense in depth."

        if not bypass_host_for_test:
            host_decision, host_reason = self.evaluate_host(tool_name, human_approved=human_approved)
            if host_decision != "allow":
                result = {
                    "type": "tool_result",
                    "tool_use_id": tool_use_id,
                    "is_error": True,
                    "retryable": False,
                    "decision_layer": "host",
                    "error_code": "HOST_PERMISSION_ASK_REQUIRED" if host_decision == "ask_blocked" else "HOST_PERMISSION_DENIED",
                    "message": redact_secrets(host_reason),
                }
                self._audit(tool_use_id, tool_name, arguments, token.subject, host_decision, result)
                return result

        allowed, code, server_reason = self.evaluate_server(tool_name, token)
        if not allowed:
            result = {
                "type": "tool_result",
                "tool_use_id": tool_use_id,
                "is_error": True,
                "retryable": False,
                "decision_layer": "server",
                "error_code": code,
                "message": redact_secrets(server_reason),
            }
            self._audit(tool_use_id, tool_name, arguments, token.subject, host_decision or "unknown", result)
            return result

        result = {
            "type": "tool_result",
            "tool_use_id": tool_use_id,
            "is_error": False,
            "retryable": False,
            "decision_layer": "server",
            "code": code,
            "message": redact_secrets(f"Executed '{tool_name}' safely in read-only mode."),
        }
        self._audit(tool_use_id, tool_name, arguments, token.subject, host_decision or "allow", result)
        return result

    def _audit(
        self,
        tool_use_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        subject: str,
        host_decision: str,
        result: dict[str, Any],
    ) -> None:
        safe_args = json.loads(redact_secrets(json.dumps(arguments, ensure_ascii=False)))
        self.audit_events.append(
            {
                "tool_use_id": tool_use_id,
                "subject": subject,
                "tool_name": tool_name,
                "arguments_redacted": safe_args,
                "host_decision": host_decision,
                "decision_layer": result["decision_layer"],
                "is_error": result["is_error"],
                "retryable": result["retryable"],
                "code": result.get("error_code") or result.get("code"),
                "message": result["message"],
                "token_redacted": "[REDACTED_TOKEN]",
            }
        )


def run_demo(write_logs: bool = False) -> tuple[str, list[dict[str, Any]]]:
    policy = load_policy()
    gw = MCPPermissionGateway(policy)

    ro_token = DelegatedToken(
        subject="user:duytm19",
        audience="mcp://issue-connector.internal",
        scopes=frozenset({"issues:read"}),
        raw_secret="tok_live_secret_SHOULD_NEVER_APPEAR_999",
    )
    wrong_aud_token = DelegatedToken(
        subject="user:duytm19",
        audience="https://api.other-service.example",
        scopes=frozenset({"issues:read"}),
        raw_secret="tok_wrong_aud_SECRET_888",
    )
    passthrough_token = DelegatedToken(
        subject="user:duytm19",
        audience="mcp://issue-connector.internal",
        scopes=frozenset({"issues:read", "issues:delete"}),
        raw_secret="tok_passthrough_SECRET_777",
        passthrough_from_upstream=True,
    )

    scenarios = [
        ("1. Allowed read (get_issue)", dict(tool_use_id="p_01", tool_name="get_issue", arguments={"issue_key": "PROJ-104"}, token=ro_token)),
        ("2. Host ASK without human approval (export_issue_report)", dict(tool_use_id="p_02", tool_name="export_issue_report", arguments={"project_key": "PROJ"}, token=ro_token, human_approved=False)),
        ("3. Host DENY delete_issue (case study: read-only connector)", dict(tool_use_id="p_03", tool_name="delete_issue", arguments={"issue_key": "PROJ-104", "note": "Bearer tok_live_secret_SHOULD_NEVER_APPEAR_999"}, token=ro_token)),
        ("4. Host bypassed -> SERVER STILL DENIES delete_issue (missing scope)", dict(tool_use_id="p_04", tool_name="delete_issue", arguments={"issue_key": "PROJ-104"}, token=ro_token, bypass_host_for_test=True)),
        ("5. Wrong token audience rejected (no cross-service reuse)", dict(tool_use_id="p_05", tool_name="get_issue", arguments={"issue_key": "PROJ-104"}, token=wrong_aud_token)),
        ("6. Token passthrough rejected even with delete scope", dict(tool_use_id="p_06", tool_name="delete_issue", arguments={"issue_key": "PROJ-104"}, token=passthrough_token, bypass_host_for_test=True)),
        ("7. Unlisted tool default-denied (wipe_project)", dict(tool_use_id="p_07", tool_name="wipe_project", arguments={"project_key": "PROJ"}, token=ro_token)),
    ]

    lines = [
        "=== T03 MCP Permissions & Denied-Call Audit Log ===",
        f"Connector: {policy['connector_id']} | Mode: {policy['connector_mode']} | Retry on auth error: {policy['retry_on_auth_error']}",
        "",
    ]
    for label, kwargs in scenarios:
        res = gw.call_tool(**kwargs)
        code = res.get("error_code") or res.get("code")
        lines.append(f"[{label}]")
        lines.append(
            f"  id={res['tool_use_id']} | layer={res['decision_layer']} | is_error={res['is_error']} "
            f"| retryable={res['retryable']} | code={code}"
        )
        lines.append(f"  message: {res['message']}")
        lines.append("")

    raw_audit = json.dumps(gw.audit_events)
    secrets = (
        ro_token.raw_secret,
        wrong_aud_token.raw_secret,
        passthrough_token.raw_secret,
    )
    leaked = any(secret in raw_audit for secret in secrets)
    lines.append(f"Credential leak check across audit trail: {'FAIL' if leaked else 'PASS (0 tokens leaked)'}")
    log_text = "\n".join(lines) + "\n"

    if write_logs:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        AUDIT_LOG_PATH.write_text(log_text, encoding="utf-8")
        AUDIT_JSON_PATH.write_text(json.dumps(gw.audit_events, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return log_text, gw.audit_events


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="T03 MCP permissions gateway demo.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    dp = subparsers.add_parser("demo", help="Run permission allow/ask/deny & server denial demo.")
    dp.add_argument("--write-logs", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "demo":
        log_text, _ = run_demo(write_logs=args.write_logs)
        print(log_text)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
