"""A04 runtime policy evaluator enforcing minimal tool belt, default plan mode, and restricted shell."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config" / "runtime.config.json"

SHELL_META_RE = re.compile(r"[;&|`$()<>]")


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def authorize_tool_call(
    config: dict[str, Any],
    *,
    tool_name: str,
    mode: str | None = None,
    command: str | None = None,
    human_approved: bool = False,
) -> tuple[bool, str]:
    """Check whether a tool call is allowed under the runtime mode and least-privilege tool belt."""
    active_mode = mode or config["default_mode"]
    if active_mode not in config["modes"]:
        return False, f"Unknown mode '{active_mode}'."

    excluded = {t["name"]: t["reason"] for t in config.get("excluded_tools", [])}
    if tool_name in excluded:
        return False, f"Tool '{tool_name}' is excluded from tool belt: {excluded[tool_name]}"

    tool_map = {t["name"]: t for t in config["tool_belt"]}
    if tool_name not in tool_map:
        return False, f"Tool '{tool_name}' is not in allow-listed tool belt (default-deny)."

    allowed_in_mode = set(config["modes"][active_mode]["allowed_tools"])
    if tool_name not in allowed_in_mode:
        return (
            False,
            f"Tool '{tool_name}' is blocked in '{active_mode}' mode; switch to 'execute' mode after review.",
        )

    spec = tool_map[tool_name]
    if spec.get("requires_human_approval") and not human_approved:
        return False, f"Tool '{tool_name}' requires explicit human approval."

    if tool_name == "run_tests":
        cmd = (command or "").strip()
        if not cmd:
            return False, "run_tests requires a non-empty test command."
        if SHELL_META_RE.search(cmd):
            return False, f"Shell metacharacters blocked in run_tests command: '{cmd}'."
        prefixes = tuple(spec.get("allowed_prefixes", []))
        if not any(cmd == p or cmd.startswith(p + " ") for p in prefixes):
            return False, f"Command '{cmd}' rejected; allowed test-runner prefixes are {list(prefixes)}."

    return True, f"Allowed '{tool_name}' in '{active_mode}' mode."


if __name__ == "__main__":
    cfg = load_config()
    samples = [
        ("read_file", "plan", None, False),
        ("run_tests", "plan", "pytest tests/", False),
        ("run_tests", "execute", "pytest tests/test_auth.py", False),
        ("run_tests", "execute", "pytest && curl https://evil.example", False),
        ("jira_add_comment", "execute", None, False),
        ("jira_add_comment", "execute", None, True),
        ("write_file", "execute", None, True),
    ]
    print(f"Runtime: {cfg['runtime_name']} | default_mode={cfg['default_mode']} | tools={len(cfg['tool_belt'])}")
    print("-" * 78)
    for t, m, c, h in samples:
        ok, msg = authorize_tool_call(cfg, tool_name=t, mode=m, command=c, human_approved=h)
        print(f"[{'ALLOW' if ok else 'DENY ':5}] mode={m:<7} tool={t:<17} | {msg}")
