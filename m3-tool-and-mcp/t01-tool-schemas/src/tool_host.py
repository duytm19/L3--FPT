"""T01 Tool schemas: strict tool-use host/harness with schema validation, is_error feedback,
parallel tool_result batching, idempotency keys, loop guard, and secret redaction."""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
TOOLS_PATH = BASE_DIR / "schemas" / "tools.json"
ISSUES_PATH = BASE_DIR / "fixtures" / "mock_issues.json"
EVAL_PATH = BASE_DIR / "fixtures" / "tool_selection_eval.json"
LOGS_DIR = BASE_DIR / "logs"
LOG_TXT_PATH = LOGS_DIR / "tool_call_trace.log"
LOG_JSON_PATH = LOGS_DIR / "tool_call_trace.json"

SECRET_REDACT_RE = re.compile(
    r"(Bearer\s+[A-Za-z0-9._-]+|sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,})"
)

MAX_IDENTICAL_CALLS = 2
MAX_OUTPUT_CHARS = 2000


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def redact_secrets(text: str) -> str:
    return SECRET_REDACT_RE.sub("[REDACTED_SECRET]", text)


def select_tool_choice_mode(
    requested_mode: str,
    *,
    model_rejects_forced_choice: bool = False,
) -> dict[str, Any]:
    """Use tool_choice 'auto'/'none' with strict schemas on models rejecting forced tool choice."""
    if requested_mode not in {"auto", "none", "any", "tool"}:
        raise ValueError(f"Unsupported tool_choice mode: {requested_mode!r}")
    if model_rejects_forced_choice and requested_mode in {"any", "tool"}:
        return {"type": "auto", "downgraded_from": requested_mode, "strict": True}
    return {"type": requested_mode, "downgraded_from": None, "strict": True}


def _matches_type(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    raise ValueError(f"Unsupported schema type: {expected}")


def validate_args(args: Any, schema: dict[str, Any], path: str = "$input") -> list[str]:
    errors: list[str] = []
    expected_type = schema.get("type")
    if expected_type and not _matches_type(args, expected_type):
        return [f"{path}: expected {expected_type}, got {type(args).__name__}"]

    if isinstance(args, dict):
        required = schema.get("required", [])
        for key in required:
            if key not in args:
                errors.append(f"{path}: missing required field '{key}'")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for extra in sorted(set(args.keys()) - set(props.keys())):
                errors.append(f"{path}: unexpected field '{extra}' (additionalProperties=false)")
        for key, prop_schema in props.items():
            if key in args:
                errors.extend(validate_args(args[key], prop_schema, f"{path}.{key}"))
    elif isinstance(args, str):
        if "enum" in schema and args not in schema["enum"]:
            errors.append(f"{path}: '{args}' not in allowed values {schema['enum']}")
        if "pattern" in schema and re.search(schema["pattern"], args) is None:
            errors.append(f"{path}: '{args}' does not match pattern {schema['pattern']!r}")
        if "minLength" in schema and len(args) < schema["minLength"]:
            errors.append(f"{path}: length {len(args)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(args) > schema["maxLength"]:
            errors.append(f"{path}: length {len(args)} > maxLength {schema['maxLength']}")
    elif isinstance(args, int) and not isinstance(args, bool):
        if "minimum" in schema and args < schema["minimum"]:
            errors.append(f"{path}: {args} < minimum {schema['minimum']}")
        if "maximum" in schema and args > schema["maximum"]:
            errors.append(f"{path}: {args} > maximum {schema['maximum']}")
    return errors


class ToolHost:
    """Host harness that validates, dispatches, redacts, and guards tool calls."""

    def __init__(self, tools: list[dict[str, Any]], issues_store: dict[str, dict[str, Any]]) -> None:
        self.tools = {t["name"]: t for t in tools}
        self.issues = copy.deepcopy(issues_store)
        self.idempotency_cache: dict[str, dict[str, Any]] = {}
        self.call_counts: dict[str, int] = {}
        self.trace: list[dict[str, Any]] = []

    def _error_result(self, tool_use_id: str, code: str, message: str, hint: str) -> dict[str, Any]:
        payload = {"error_code": code, "reason": redact_secrets(message), "fix_hint": hint}
        return {
            "type": "tool_result",
            "tool_use_id": tool_use_id,
            "is_error": True,
            "content": json.dumps(payload, ensure_ascii=False),
        }

    def _ok_result(self, tool_use_id: str, data: dict[str, Any]) -> dict[str, Any]:
        raw = redact_secrets(json.dumps(data, ensure_ascii=False))
        truncated = len(raw) > MAX_OUTPUT_CHARS
        if truncated:
            raw = raw[:MAX_OUTPUT_CHARS] + "...[truncated]"
        return {
            "type": "tool_result",
            "tool_use_id": tool_use_id,
            "is_error": False,
            "content": raw,
        }

    def execute_one(self, tool_use: dict[str, Any]) -> dict[str, Any]:
        call_id = str(tool_use["id"])
        name = str(tool_use["name"])
        args = tool_use.get("input")

        # 1. Unknown tool check
        if name not in self.tools:
            res = self._error_result(
                call_id,
                "UNKNOWN_TOOL",
                f"Tool '{name}' is not registered.",
                f"Choose one of: {sorted(self.tools.keys())}.",
            )
            self._record(tool_use, res)
            return res

        # 2. Strict schema validation BEFORE execution
        errors = validate_args(args, self.tools[name]["input_schema"])
        if errors:
            res = self._error_result(
                call_id,
                "INVALID_INPUT_SCHEMA",
                "; ".join(errors),
                "Correct the listed parameter errors and retry once or twice.",
            )
            self._record(tool_use, res)
            return res

        # 3. Duplicate-call infinite-loop guard
        fingerprint = f"{name}:{json.dumps(args, sort_keys=True)}"
        self.call_counts[fingerprint] = self.call_counts.get(fingerprint, 0) + 1
        if self.call_counts[fingerprint] > MAX_IDENTICAL_CALLS:
            res = self._error_result(
                call_id,
                "DUPLICATE_CALL_BLOCKED",
                f"Identical call to '{name}' exceeded limit ({MAX_IDENTICAL_CALLS}).",
                "Stop repeating this call; use the previous tool_result or ask the user.",
            )
            self._record(tool_use, res)
            return res

        # 4. Execute tool logic
        if name == "get_issue_status":
            key = args["issue_key"]
            issue = self.issues.get(key)
            if not issue:
                res = self._error_result(
                    call_id,
                    "ISSUE_NOT_FOUND",
                    f"Issue '{key}' was not found.",
                    "Call list_project_issues with the project key to find a valid issue_key.",
                )
            else:
                out = {
                    "issue_key": issue["issue_key"],
                    "title": issue["title"],
                    "status": issue["status"],
                    "priority": issue["priority"],
                    "assignee": issue["assignee"],
                    "updated_at": issue["updated_at"],
                }
                if args["include_history"]:
                    out["history"] = issue["history"][-5:]
                res = self._ok_result(call_id, out)
        elif name == "list_project_issues":
            proj = args["project_key"]
            status_filter = args["status"]
            limit = args["limit"]
            matched = [
                {
                    "issue_key": item["issue_key"],
                    "title": item["title"],
                    "status": item["status"],
                    "priority": item["priority"],
                }
                for item in self.issues.values()
                if item["project_key"] == proj and (status_filter == "all" or item["status"] == status_filter)
            ]
            page = matched[:limit]
            res = self._ok_result(
                call_id,
                {
                    "project_key": proj,
                    "status": status_filter,
                    "total_matched": len(matched),
                    "returned": len(page),
                    "next_cursor": f"offset:{limit}" if len(matched) > limit else None,
                    "issues": page,
                },
            )
        elif name == "add_issue_comment":
            idem_key = args["idempotency_key"]
            if idem_key in self.idempotency_cache:
                cached = dict(self.idempotency_cache[idem_key])
                cached["deduplicated"] = True
                res = self._ok_result(call_id, cached)
            else:
                issue = self.issues.get(args["issue_key"])
                if not issue:
                    res = self._error_result(
                        call_id,
                        "ISSUE_NOT_FOUND",
                        f"Issue '{args['issue_key']}' was not found.",
                        "Confirm the issue key via list_project_issues before posting a comment.",
                    )
                else:
                    clean_body = redact_secrets(args["body"])
                    comment_id = f"CMT-{len(issue['comments']) + 1:02d}"
                    issue["comments"].append({"comment_id": comment_id, "body": clean_body})
                    record = {
                        "issue_key": args["issue_key"],
                        "comment_id": comment_id,
                        "body": clean_body,
                        "idempotency_key": idem_key,
                        "deduplicated": False,
                    }
                    self.idempotency_cache[idem_key] = record
                    res = self._ok_result(call_id, record)
        else:
            res = self._error_result(call_id, "UNHANDLED_TOOL", f"No handler for '{name}'.", "Report to operator.")

        self._record(tool_use, res)
        return res

    def dispatch_batch(self, tool_uses: list[dict[str, Any]]) -> dict[str, Any]:
        """Return ALL parallel tool_results together in the next user message with matching IDs."""
        results = [self.execute_one(call) for call in tool_uses]
        return {"role": "user", "content": results}

    def _record(self, tool_use: dict[str, Any], result: dict[str, Any]) -> None:
        self.trace.append(
            {
                "tool_use_id": tool_use["id"],
                "name": tool_use["name"],
                "input_redacted": json.loads(redact_secrets(json.dumps(tool_use.get("input"), ensure_ascii=False))),
                "is_error": result["is_error"],
                "content": result["content"],
            }
        )


def run_demo(write_logs: bool = False) -> tuple[str, list[dict[str, Any]]]:
    tools = load_json(TOOLS_PATH)
    issues = load_json(ISSUES_PATH)
    host = ToolHost(tools, issues)

    scenarios = [
        ("1. Valid single call (case study: get_issue_status)", [
            {"id": "toolu_01", "name": "get_issue_status", "input": {"issue_key": "PROJ-104", "include_history": True}}
        ]),
        ("2. Invalid schema input -> is_error with actionable reason", [
            {"id": "toolu_02", "name": "get_issue_status", "input": {"issue_key": "proj104", "extra_field": 1}}
        ]),
        ("3. Self-corrected parallel batch (both tool_results returned together)", [
            {"id": "toolu_03a", "name": "get_issue_status", "input": {"issue_key": "PROJ-108", "include_history": False}},
            {"id": "toolu_03b", "name": "list_project_issues", "input": {"project_key": "PROJ", "status": "all", "limit": 5}},
        ]),
        ("4. Unknown tool call -> is_error", [
            {"id": "toolu_04", "name": "delete_all_issues", "input": {"project_key": "PROJ"}}
        ]),
        ("5. Non-existent issue -> is_error with recovery hint", [
            {"id": "toolu_05", "name": "get_issue_status", "input": {"issue_key": "PROJ-999", "include_history": False}}
        ]),
        ("6. Idempotent write + secret redaction (no token leaks into trace)", [
            {"id": "toolu_06a", "name": "add_issue_comment", "input": {"issue_key": "PROJ-104", "body": "Token rotated Bearer abcdef123456", "idempotency_key": "idem_cmt_0001"}},
            {"id": "toolu_06b", "name": "add_issue_comment", "input": {"issue_key": "PROJ-104", "body": "Token rotated Bearer abcdef123456", "idempotency_key": "idem_cmt_0001"}},
        ]),
        ("7. Infinite-loop guard (3rd identical call blocked)", [
            {"id": "toolu_07a", "name": "get_issue_status", "input": {"issue_key": "AIM-12", "include_history": False}},
            {"id": "toolu_07b", "name": "get_issue_status", "input": {"issue_key": "AIM-12", "include_history": False}},
            {"id": "toolu_07c", "name": "get_issue_status", "input": {"issue_key": "AIM-12", "include_history": False}},
        ]),
    ]

    lines = ["=== T01 Tool Schemas Live Execution Trace ===", ""]
    for label, batch in scenarios:
        msg = host.dispatch_batch(batch)
        lines.append(f"[{label}]")
        for tr in msg["content"]:
            flag = "is_error=true " if tr["is_error"] else "is_error=false"
            lines.append(f"  tool_use_id={tr['tool_use_id']} | {flag} | {tr['content']}")
        lines.append("")

    # Also validate tool_selection_eval sample args
    eval_cases = load_json(EVAL_PATH)
    valid_eval = 0
    for item in eval_cases:
        if item["expected_tool"] is None:
            valid_eval += 1
        else:
            schema = host.tools[item["expected_tool"]]["input_schema"]
            if not validate_args(item["sample_args"], schema):
                valid_eval += 1
    lines.append(f"Tool selection eval schema check: {valid_eval}/{len(eval_cases)} valid")
    lines.append(f"Secret leak check in trace: {'PASS (0 leaked)' if 'abcdef123456' not in json.dumps(host.trace) else 'FAIL'}")

    log_text = "\n".join(lines) + "\n"
    if write_logs:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        LOG_TXT_PATH.write_text(log_text, encoding="utf-8")
        LOG_JSON_PATH.write_text(json.dumps(host.trace, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return log_text, host.trace


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="T01 Tool schemas host harness.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    demo_p = subparsers.add_parser("demo", help="Run live valid/error/parallel/idempotent tool calls.")
    demo_p.add_argument("--write-logs", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "demo":
        log_text, _ = run_demo(write_logs=args.write_logs)
        print(log_text)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
