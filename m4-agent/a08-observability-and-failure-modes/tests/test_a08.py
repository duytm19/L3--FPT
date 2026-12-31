"""Unit tests for A08 Observability & failure modes."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import observability as ob  # noqa: E402


class A08ObservabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.traces = ob.load_traces()

    def test_all_traces_and_spans_contain_required_fields(self) -> None:
        self.assertEqual(len(self.traces), 5)
        self.assertEqual(ob.validate_traces(self.traces), [])

    def test_every_observed_failure_class_becomes_a_regression_eval_case(self) -> None:
        analysis = ob.analyze_traces(self.traces)
        failure_classes = set(analysis["failure_counts"].keys())
        eval_classes = {ev["failure_class"] for ev in analysis["derived_evals"]}
        self.assertEqual(failure_classes, eval_classes)
        self.assertEqual(len(failure_classes), 4)

    def test_loop_and_budget_signals_trigger_alerts(self) -> None:
        analysis = ob.analyze_traces(self.traces)
        joined = "\n".join(analysis["alerts"])
        self.assertIn("loop_no_progress", joined)
        self.assertIn("budget_exhaustion", joined)

    def test_validator_catches_missing_trace_id_and_duplicate(self) -> None:
        bad = [dict(self.traces[0]), dict(self.traces[0])]
        errs = ob.validate_traces(bad)
        self.assertTrue(any("Duplicate trace_id" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
