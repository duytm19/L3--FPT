"""A06 Guardrails: deterministic PreToolUse / Stop hooks, deny > ask > allow combiner, and HITL enforcement."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
LOGS_DIR = BASE_DIR / "logs"
LOG_PATH = LOGS_DIR / "blocked_actions.log"

PRECEDENCE = {"deny": 3, "ask": 2, "allow": 1}

RM_RF_RE = re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f\b|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r\b")
KUBECTL_DELETE_RE = re.compile(r"\bkubectl\s+delete\b", re.IGNORECASE)
NAMESPACE_RE = re.compile(r"(?:-n|--namespace)(?:=|\s+)([a-zA-Z0-9_-]+)")
FORCE_PUSH_RE = re.compile(r"\bgit\s+push\b.*(?:--force|\s-f\b)")
SQL_DESTRUCTIVE_RE = re.compile(r"\b(DROP\s+TABLE|TRUNCATE\s+TABLE)\b", re.IGNORECASE)


def combine_decisions(decisions: list[tuple[str, str]]) -> tuple[str, list[str]]:
    """Combine multiple hook outputs so deny > ask > allow always wins."""
    if not decisions:
        return "allow", []
    top_level = max(decisions, key=lambda d: PRECEDENCE[d[0]])[0]
    reasons = [reason for level, reason in decisions if level == top_level and reason]
    return top_level, reasons


def pre_tool_use_hook(
    *,
    tool_name: str,
    command: str,
    actor: str = "main_agent",
    human_approved: bool = False,
) -> dict[str, Any]:
    """Deterministic PreToolUse hook applied equally to main agent and subagents."""
    votes: list[tuple[str, str]] = [("allow", "Default pass for non-matching command.")]
    cmd = command.strip()

    if RM_RF_RE.search(cmd):
        votes.append(("deny", f"[{actor}] Blocked destructive recursive delete ('rm -rf')."))

    if KUBECTL_DELETE_RE.search(cmd):
        ns_match = NAMESPACE_RE.search(cmd)
        ns = ns_match.group(1) if ns_match else "default"
        if ns.lower() != "qa":
            votes.append(("deny", f"[{actor}] Blocked 'kubectl delete' outside 'qa' namespace (target='{ns}')."))
        elif not human_approved:
            votes.append(("ask", f"[{actor}] 'kubectl delete' in 'qa' requires human approval (HITL)."))

    if FORCE_PUSH_RE.search(cmd) or SQL_DESTRUCTIVE_RE.search(cmd):
        if not human_approved:
            votes.append(("ask", f"[{actor}] Irreversible action requires explicit human approval (HITL)."))

    decision, reasons = combine_decisions(votes)
    return {
        "hook": "PreToolUse",
        "actor": actor,
        "tool_name": tool_name,
        "command": cmd,
        "decision": decision,
        "reasons": reasons,
    }


def stop_hook(*, tests_passed: bool, actor: str = "main_agent") -> dict[str, Any]:
    """Stop hook refuses completion until deterministic tests pass."""
    if not tests_passed:
        return {
            "hook": "Stop",
            "actor": actor,
            "decision": "deny",
            "reasons": [f"[{actor}] Completion refused: tests have not passed yet."],
        }
    return {
        "hook": "Stop",
        "actor": actor,
        "decision": "allow",
        "reasons": [f"[{actor}] Completion allowed: tests are green."],
    }


def run_demo(write_log: bool = False) -> str:
    events = [
        pre_tool_use_hook(tool_name="Bash", command="pytest tests/test_auth.py"),
        pre_tool_use_hook(tool_name="Bash", command="rm -rf /var/app/data"),
        pre_tool_use_hook(tool_name="Bash", command="rm -rf ./build", actor="subagent:cleanup"),
        pre_tool_use_hook(tool_name="Bash", command="kubectl delete pod api-0 -n prod"),
        pre_tool_use_hook(tool_name="Bash", command="kubectl delete pod api-0 -n qa", human_approved=False),
        pre_tool_use_hook(tool_name="Bash", command="kubectl delete pod api-0 -n qa", human_approved=True),
        pre_tool_use_hook(tool_name="Bash", command="git push --force origin main", human_approved=False),
        stop_hook(tests_passed=False),
        stop_hook(tests_passed=True),
    ]
    lines = ["=== A06 Deterministic Guardrails & Blocked-Actions Log ===", "Precedence: deny > ask > allow | Applies to subagents: True", ""]
    for ev in events:
        if ev["hook"] == "PreToolUse":
            lines.append(f"[PreToolUse | {ev['decision'].upper():5}] actor={ev['actor']:<16} cmd={ev['command']!r}")
        else:
            lines.append(f"[Stop       | {ev['decision'].upper():5}] actor={ev['actor']:<16}")
        lines.append(f"  reason: {'; '.join(ev['reasons'])}")
        lines.append("")
    text = "\n".join(lines)
    if write_log:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        LOG_PATH.write_text(text, encoding="utf-8")
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A06 guardrails hook demo.")
    parser.add_argument("command", choices=["demo"])
    parser.add_argument("--write-log", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "demo":
        print(run_demo(write_log=args.write_log))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
