"""A01 Agent loop: bounded autonomous execution harness for debugging CI failures.

Enforces hard caps in code (max_turns, token_budget, deadline_seconds, repeat_limit, oscillation)
and handles every stop_reason explicitly (tool_use, end_turn + completion gate, max_tokens,
pause_turn, refusal, stop_sequence) with zero silent failures.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

BASE_DIR = Path(__file__).resolve().parent.parent
LOGS_DIR = BASE_DIR / "logs"
LOG_TXT_PATH = LOGS_DIR / "agent_loop_runs.log"
LOG_JSON_PATH = LOGS_DIR / "agent_loop_runs.json"


@dataclass(frozen=True)
class LoopLimits:
    max_turns: int = 8
    token_budget: int = 4000
    deadline_seconds: float = 30.0
    repeat_limit: int = 3
    max_tool_retries: int = 2


@dataclass
class AgentState:
    status: str = "RUNNING"
    turns: int = 0
    tokens_used: int = 0
    elapsed_seconds: float = 0.0
    last_stop_reason: str | None = None
    ci_tests_passed: bool = False
    patched_files: list[str] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""


def call_fingerprint(tool_name: str, tool_input: dict[str, Any]) -> str:
    payload = f"{tool_name}:{json.dumps(tool_input, sort_keys=True)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def has_oscillation(recent_fps: list[str]) -> bool:
    """Detect A -> B -> A -> B repeating oscillation across the last 4 tool calls."""
    if len(recent_fps) < 4:
        return False
    a, b, c, d = recent_fps[-4:]
    return a == c and b == d and a != b


def run_agent_loop(
    *,
    task: str,
    model_fn: Callable[[list[dict[str, Any]], AgentState], dict[str, Any]],
    tool_executor: Callable[[str, dict[str, Any], AgentState], tuple[bool, str]],
    completion_gate: Callable[[AgentState], tuple[bool, str]],
    limits: LoopLimits = LoopLimits(),
    clock_fn: Callable[[], float] = time.monotonic,
) -> AgentState:
    """Execute bounded agent loop until completion gate passes, explicit stop, or safety limit."""
    state = AgentState()
    messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
    started = clock_fn()
    call_counts: dict[str, int] = {}
    recent_fps: list[str] = []

    def finish(status: str, summary: str) -> AgentState:
        state.status = status
        state.summary = summary
        state.elapsed_seconds = round(max(0.0, clock_fn() - started), 6)
        state.events.append({"event": "exit", "status": status, "summary": summary, "turns": state.turns, "tokens": state.tokens_used})
        return state

    while True:
        elapsed = clock_fn() - started
        if state.turns >= limits.max_turns:
            return finish("MAX_TURNS_EXCEEDED", f"Stopped at max_turns={limits.max_turns} with partial progress.")
        if state.tokens_used >= limits.token_budget:
            return finish("TOKEN_BUDGET_EXCEEDED", f"Stopped at tokens_used={state.tokens_used} >= budget={limits.token_budget}.")
        if elapsed >= limits.deadline_seconds:
            return finish("DEADLINE_EXCEEDED", f"Stopped at elapsed={elapsed:.3f}s >= deadline={limits.deadline_seconds}s.")

        state.turns += 1
        response = model_fn(messages, state)
        tokens = int(response.get("usage_tokens", 0))
        state.tokens_used += tokens
        stop_reason = str(response.get("stop_reason", "unknown"))
        state.last_stop_reason = stop_reason
        state.events.append({"turn": state.turns, "stop_reason": stop_reason, "tokens_delta": tokens, "tokens_total": state.tokens_used})

        # Post-call budget guard (never execute tools if this response blew the budget)
        if state.tokens_used > limits.token_budget:
            return finish("TOKEN_BUDGET_EXCEEDED", f"Response exceeded budget ({state.tokens_used}/{limits.token_budget} tokens).")

        if stop_reason == "tool_use":
            tool_uses = response.get("tool_uses", [])
            if not tool_uses:
                return finish("PROTOCOL_ERROR", "stop_reason was tool_use but tool_uses list was empty.")

            tool_results = []
            for tu in tool_uses:
                name = str(tu["name"])
                t_input = dict(tu.get("input", {}))
                fp = call_fingerprint(name, t_input)
                call_counts[fp] = call_counts.get(fp, 0) + 1
                recent_fps.append(fp)

                if call_counts[fp] >= limits.repeat_limit:
                    return finish(
                        "NO_PROGRESS_LOOP",
                        f"Blocked identical call '{name}' repeated {call_counts[fp]} times (limit={limits.repeat_limit}).",
                    )
                if has_oscillation(recent_fps):
                    return finish(
                        "OSCILLATION_DETECTED",
                        "Detected repeating A->B->A->B tool-call oscillation; escalating with partial state.",
                    )

                is_error, output = tool_executor(name, t_input, state)
                state.events.append({"turn": state.turns, "tool": name, "fp": fp, "is_error": is_error, "output": output})
                tool_results.append(
                    {"type": "tool_result", "tool_use_id": tu["id"], "is_error": is_error, "content": output}
                )

            messages.append({"role": "assistant", "content": tool_uses})
            messages.append({"role": "user", "content": tool_results})
            continue

        if stop_reason == "end_turn":
            ok, reason = completion_gate(state)
            state.events.append({"turn": state.turns, "completion_gate": ok, "reason": reason})
            if ok:
                return finish("DONE", f"Verified completion gate passed: {reason}")
            messages.append({"role": "user", "content": f"Completion gate failed: {reason}. Continue fixing within limits."})
            continue

        if stop_reason == "max_tokens":
            return finish(
                "TRUNCATED_MAX_TOKENS",
                "Model output truncated at max_tokens; never treated as success or parsed as complete JSON.",
            )

        if stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": response.get("content", "[paused server turn]")})
            state.events.append({"turn": state.turns, "action": "resume_paused_turn"})
            continue

        if stop_reason == "refusal":
            return finish(
                "REFUSAL_ESCALATED",
                "Model declined the request; stopped immediately, logged, and escalated to human (no auto-retry).",
            )

        if stop_reason == "stop_sequence":
            return finish("STOP_SEQUENCE_HIT", f"Custom stop_sequence triggered: {response.get('stop_sequence')!r}.")

        return finish("UNKNOWN_STOP_REASON", f"Unhandled stop_reason '{stop_reason}'; failing explicitly.")


def ci_tool_executor(name: str, tool_input: dict[str, Any], state: AgentState) -> tuple[bool, str]:
    if name == "get_ci_logs":
        return False, "FAILED tests/test_auth.py::test_expiry — AssertionError: expected 401, got 200"
    if name == "read_file":
        return False, f"Read {tool_input.get('path')}: line 42 returns 200 when token is expired."
    if name == "apply_patch":
        path = str(tool_input.get("path", ""))
        if not path:
            return True, "Missing 'path' parameter."
        state.patched_files.append(path)
        state.ci_tests_passed = True
        return False, f"Patched {path}: return HTTP 401 when exp < now."
    if name == "run_tests":
        if state.ci_tests_passed:
            return False, "PASS: 18/18 tests green."
        return True, "FAIL: tests/test_auth.py::test_expiry still returning 200."
    return True, f"Unknown tool: {name}"


def ci_completion_gate(state: AgentState) -> tuple[bool, str]:
    if state.ci_tests_passed:
        return True, f"CI tests green after patching {state.patched_files}."
    return False, "CI tests have not passed yet."


def run_demos(write_logs: bool = False) -> tuple[str, dict[str, Any]]:
    results: dict[str, AgentState] = {}

    # 1. Happy path: debug CI failure -> end_turn after tests pass
    def ci_happy_model(_msgs: list[dict[str, Any]], st: AgentState) -> dict[str, Any]:
        script = {
            1: {"stop_reason": "tool_use", "usage_tokens": 220, "tool_uses": [{"id": "c1", "name": "get_ci_logs", "input": {"run_id": 401}}]},
            2: {"stop_reason": "tool_use", "usage_tokens": 240, "tool_uses": [{"id": "c2", "name": "read_file", "input": {"path": "src/auth.py"}}]},
            3: {"stop_reason": "tool_use", "usage_tokens": 260, "tool_uses": [{"id": "c3", "name": "apply_patch", "input": {"path": "src/auth.py"}}]},
            4: {"stop_reason": "tool_use", "usage_tokens": 180, "tool_uses": [{"id": "c4", "name": "run_tests", "input": {"suite": "auth"}}]},
            5: {"stop_reason": "end_turn", "usage_tokens": 150},
        }
        return script[st.turns]

    results["1_ci_debug_success"] = run_agent_loop(
        task="Debug failing CI run #401",
        model_fn=ci_happy_model,
        tool_executor=ci_tool_executor,
        completion_gate=ci_completion_gate,
    )

    # 2. Max turns stop
    def always_read(_msgs: list[dict[str, Any]], st: AgentState) -> dict[str, Any]:
        return {"stop_reason": "tool_use", "usage_tokens": 120, "tool_uses": [{"id": f"m{st.turns}", "name": "read_file", "input": {"path": f"file_{st.turns}.py"}}]}

    results["2_limit_max_turns"] = run_agent_loop(
        task="Inspect repo until max_turns hits",
        model_fn=always_read,
        tool_executor=ci_tool_executor,
        completion_gate=ci_completion_gate,
        limits=LoopLimits(max_turns=3, token_budget=5000),
    )

    # 3. Token budget stop
    results["3_limit_token_budget"] = run_agent_loop(
        task="Stop when token budget reached",
        model_fn=lambda _m, st: {"stop_reason": "tool_use", "usage_tokens": 450, "tool_uses": [{"id": f"b{st.turns}", "name": "read_file", "input": {"path": f"big_{st.turns}.py"}}]},
        tool_executor=ci_tool_executor,
        completion_gate=ci_completion_gate,
        limits=LoopLimits(max_turns=10, token_budget=800),
    )

    # 4. No-progress repeat loop stop
    results["4_no_progress_repeat_guard"] = run_agent_loop(
        task="Stop on identical repeated tool call",
        model_fn=lambda _m, st: {"stop_reason": "tool_use", "usage_tokens": 100, "tool_uses": [{"id": f"r{st.turns}", "name": "get_ci_logs", "input": {"run_id": 401}}]},
        tool_executor=ci_tool_executor,
        completion_gate=ci_completion_gate,
        limits=LoopLimits(max_turns=10, repeat_limit=3),
    )

    # 5. Truncated max_tokens explicit exit (not treated as success)
    results["5_stop_max_tokens"] = run_agent_loop(
        task="Simulate truncated output",
        model_fn=lambda _m, _s: {"stop_reason": "max_tokens", "usage_tokens": 300},
        tool_executor=ci_tool_executor,
        completion_gate=ci_completion_gate,
    )

    # 6. Refusal explicit exit (escalated, no auto-retry)
    results["6_stop_refusal"] = run_agent_loop(
        task="Simulate safety refusal",
        model_fn=lambda _m, _s: {"stop_reason": "refusal", "usage_tokens": 90},
        tool_executor=ci_tool_executor,
        completion_gate=ci_completion_gate,
    )

    # 7. Pause turn resumes then completes
    def pause_then_fix(_msgs: list[dict[str, Any]], st: AgentState) -> dict[str, Any]:
        if st.turns == 1:
            return {"stop_reason": "pause_turn", "usage_tokens": 120}
        if st.turns == 2:
            return {"stop_reason": "tool_use", "usage_tokens": 150, "tool_uses": [{"id": "p1", "name": "apply_patch", "input": {"path": "src/auth.py"}}]}
        return {"stop_reason": "end_turn", "usage_tokens": 100}

    results["7_stop_pause_turn_resumed"] = run_agent_loop(
        task="Simulate pause_turn continuation",
        model_fn=pause_then_fix,
        tool_executor=ci_tool_executor,
        completion_gate=ci_completion_gate,
    )

    lines = ["=== A01 Bounded Agent Loop Execution Log (CI Debugging Case Study) ===", ""]
    json_payload: dict[str, Any] = {}
    for label, st in results.items():
        lines.append(
            f"[{label}] status={st.status} | turns={st.turns} | tokens={st.tokens_used} "
            f"| last_stop_reason={st.last_stop_reason} | tests_passed={st.ci_tests_passed}"
        )
        lines.append(f"  summary: {st.summary}")
        lines.append("")
        json_payload[label] = {
            "status": st.status,
            "turns": st.turns,
            "tokens_used": st.tokens_used,
            "elapsed_seconds": st.elapsed_seconds,
            "last_stop_reason": st.last_stop_reason,
            "ci_tests_passed": st.ci_tests_passed,
            "patched_files": st.patched_files,
            "summary": st.summary,
            "events": st.events,
        }

    log_text = "\n".join(lines) + "\n"
    if write_logs:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        LOG_TXT_PATH.write_text(log_text, encoding="utf-8")
        LOG_JSON_PATH.write_text(json.dumps(json_payload, indent=2) + "\n", encoding="utf-8")
    return log_text, json_payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A01 bounded agent loop runner.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    dp = subparsers.add_parser("demo", help="Run all CI debugging and stop-limit demos.")
    dp.add_argument("--write-logs", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "demo":
        log_text, _ = run_demos(write_logs=args.write_logs)
        print(log_text)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
