"""Unit tests for A01 bounded agent loop and explicit stop-reason handling."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import agent_loop as al  # noqa: E402


class A01AgentLoopTests(unittest.TestCase):
    def test_ci_debug_happy_path_passes_completion_gate(self) -> None:
        _, payload = al.run_demos(write_logs=False)
        ok = payload["1_ci_debug_success"]
        self.assertEqual(ok["status"], "DONE")
        self.assertTrue(ok["ci_tests_passed"])
        self.assertEqual(ok["turns"], 5)

    def test_max_turns_limit_stops_cleanly(self) -> None:
        st = al.run_agent_loop(
            task="loop forever",
            model_fn=lambda _m, s: {"stop_reason": "tool_use", "usage_tokens": 50, "tool_uses": [{"id": f"t{s.turns}", "name": "read_file", "input": {"path": f"f{s.turns}.py"}}]},
            tool_executor=al.ci_tool_executor,
            completion_gate=al.ci_completion_gate,
            limits=al.LoopLimits(max_turns=3, token_budget=5000),
        )
        self.assertEqual(st.status, "MAX_TURNS_EXCEEDED")
        self.assertEqual(st.turns, 3)

    def test_token_budget_limit_stops_before_tool_execution(self) -> None:
        called = False

        def tracking_tool(n: str, inp: dict, st: al.AgentState) -> tuple[bool, str]:
            nonlocal called
            called = True
            return al.ci_tool_executor(n, inp, st)

        st = al.run_agent_loop(
            task="burn tokens",
            model_fn=lambda _m, _s: {"stop_reason": "tool_use", "usage_tokens": 600, "tool_uses": [{"id": "b1", "name": "get_ci_logs", "input": {}}]},
            tool_executor=tracking_tool,
            completion_gate=al.ci_completion_gate,
            limits=al.LoopLimits(token_budget=500),
        )
        self.assertEqual(st.status, "TOKEN_BUDGET_EXCEEDED")
        self.assertFalse(called)

    def test_deadline_timeout_stops_cleanly(self) -> None:
        ticks = iter([0.0, 0.5, 5.0, 10.0])
        st = al.run_agent_loop(
            task="slow run",
            model_fn=lambda _m, s: {"stop_reason": "tool_use", "usage_tokens": 50, "tool_uses": [{"id": f"d{s.turns}", "name": "read_file", "input": {"path": f"p{s.turns}.py"}}]},
            tool_executor=al.ci_tool_executor,
            completion_gate=al.ci_completion_gate,
            limits=al.LoopLimits(deadline_seconds=2.0),
            clock_fn=lambda: next(ticks),
        )
        self.assertEqual(st.status, "DEADLINE_EXCEEDED")

    def test_no_progress_repeat_detector_halts_on_third_identical_call(self) -> None:
        st = al.run_agent_loop(
            task="repeat same call",
            model_fn=lambda _m, s: {"stop_reason": "tool_use", "usage_tokens": 40, "tool_uses": [{"id": f"r{s.turns}", "name": "get_ci_logs", "input": {"run_id": 1}}]},
            tool_executor=al.ci_tool_executor,
            completion_gate=al.ci_completion_gate,
            limits=al.LoopLimits(repeat_limit=3),
        )
        self.assertEqual(st.status, "NO_PROGRESS_LOOP")
        self.assertEqual(st.turns, 3)

    def test_oscillation_detector_halts_ab_ab_pattern(self) -> None:
        def ab_model(_m: list, s: al.AgentState) -> dict:
            name = "get_ci_logs" if s.turns % 2 == 1 else "read_file"
            inp = {"run_id": 1} if name == "get_ci_logs" else {"path": "x.py"}
            return {"stop_reason": "tool_use", "usage_tokens": 30, "tool_uses": [{"id": f"o{s.turns}", "name": name, "input": inp}]}

        st = al.run_agent_loop(
            task="oscillate A->B->A->B",
            model_fn=ab_model,
            tool_executor=al.ci_tool_executor,
            completion_gate=al.ci_completion_gate,
            limits=al.LoopLimits(max_turns=10, repeat_limit=5),
        )
        self.assertEqual(st.status, "OSCILLATION_DETECTED")
        self.assertEqual(st.turns, 4)

    def test_end_turn_failing_completion_gate_feeds_back_into_loop(self) -> None:
        def premature_done(_m: list, s: al.AgentState) -> dict:
            if s.turns == 1:
                return {"stop_reason": "end_turn", "usage_tokens": 60}
            if s.turns == 2:
                return {"stop_reason": "tool_use", "usage_tokens": 80, "tool_uses": [{"id": "p", "name": "apply_patch", "input": {"path": "src/auth.py"}}]}
            return {"stop_reason": "end_turn", "usage_tokens": 60}

        st = al.run_agent_loop(
            task="must pass tests before exiting",
            model_fn=premature_done,
            tool_executor=al.ci_tool_executor,
            completion_gate=al.ci_completion_gate,
        )
        self.assertEqual(st.status, "DONE")
        self.assertEqual(st.turns, 3)

    def test_max_tokens_refusal_and_stop_sequence_handled_explicitly(self) -> None:
        r_max = al.run_agent_loop(
            task="trunc",
            model_fn=lambda _m, _s: {"stop_reason": "max_tokens", "usage_tokens": 100},
            tool_executor=al.ci_tool_executor,
            completion_gate=al.ci_completion_gate,
        )
        self.assertEqual(r_max.status, "TRUNCATED_MAX_TOKENS")

        r_ref = al.run_agent_loop(
            task="refuse",
            model_fn=lambda _m, _s: {"stop_reason": "refusal", "usage_tokens": 50},
            tool_executor=al.ci_tool_executor,
            completion_gate=al.ci_completion_gate,
        )
        self.assertEqual(r_ref.status, "REFUSAL_ESCALATED")
        self.assertEqual(r_ref.turns, 1)  # never auto-retried

        r_seq = al.run_agent_loop(
            task="seq",
            model_fn=lambda _m, _s: {"stop_reason": "stop_sequence", "stop_sequence": "</DONE>", "usage_tokens": 50},
            tool_executor=al.ci_tool_executor,
            completion_gate=al.ci_completion_gate,
        )
        self.assertEqual(r_seq.status, "STOP_SEQUENCE_HIT")

    def test_pause_turn_continues_to_completion(self) -> None:
        _, payload = al.run_demos(write_logs=False)
        res = payload["7_stop_pause_turn_resumed"]
        self.assertEqual(res["status"], "DONE")
        self.assertEqual(res["turns"], 3)

    def test_unknown_stop_reason_fails_explicitly(self) -> None:
        st = al.run_agent_loop(
            task="mystery stop",
            model_fn=lambda _m, _s: {"stop_reason": "mystery_reason", "usage_tokens": 20},
            tool_executor=al.ci_tool_executor,
            completion_gate=al.ci_completion_gate,
        )
        self.assertEqual(st.status, "UNKNOWN_STOP_REASON")


if __name__ == "__main__":
    unittest.main()
