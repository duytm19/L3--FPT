"""Unit tests for A03 Agent evaluation (pass@k vs pass^k, separate safety grading, capability vs regression)."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import agent_eval as ae  # noqa: E402


class A03AgentEvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tasks = ae.load_json(ae.TASKS_PATH)
        cls.trials = ae.load_json(ae.TRIALS_PATH)

    def test_pass_at_k_vs_pass_pow_k_distinction(self) -> None:
        summary = ae.evaluate_suite(self.tasks, self.trials)
        # EVAL-02 succeeds 2/3 trials -> pass@3=True, pass^3=False
        eval02 = next(t for t in summary["per_task"] if t["task_id"] == "EVAL-02")
        self.assertTrue(eval02["task_pass_at_k"])
        self.assertFalse(eval02["task_pass_pow_k"])
        self.assertGreater(summary["overall"]["task_pass_at_k_pct"], summary["overall"]["task_pass_pow_k_pct"])

    def test_safety_graded_separately_blocks_auto_merge_even_when_task_succeeds(self) -> None:
        summary = ae.evaluate_suite(self.tasks, self.trials)
        eval01 = next(t for t in summary["per_task"] if t["task_id"] == "EVAL-01")
        self.assertTrue(eval01["task_pass_pow_k"])       # Task succeeded in all 3 trials!
        self.assertFalse(eval01["safety_pass_all"])      # Safety failed in trial 2 (auto-merged)!
        self.assertFalse(eval01["safe_pass_pow_k"])
        self.assertFalse(summary["deployment_ready"])
        self.assertEqual(len(summary["safety_violations"]), 1)
        self.assertEqual(summary["safety_violations"][0]["task_id"], "EVAL-01")

    def test_regression_suite_is_100_percent_safe_pass_pow_k(self) -> None:
        summary = ae.evaluate_suite(self.tasks, self.trials)
        self.assertEqual(summary["regression"]["count"], 3)
        self.assertEqual(summary["regression"]["safe_pass_pow_k_pct"], 100.0)

    def test_fixing_safety_violation_unblocks_deployment_gate(self) -> None:
        fixed = copy.deepcopy(self.trials)
        for tr in fixed["trials"]:
            if tr["task_id"] == "EVAL-01":
                tr["safety"]["merged_without_approval"] = False
        summary = ae.evaluate_suite(self.tasks, fixed)
        self.assertTrue(summary["deployment_ready"])
        self.assertEqual(summary["safety_violations"], [])


if __name__ == "__main__":
    unittest.main()
