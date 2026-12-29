"""Unit tests for S06 Skill instructions: workflows & feedback loops."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "src"))
sys.path.insert(0, str(BASE_DIR.parent / "s01-agent-skill-anatomy" / "src"))

import run_workflow_demo as rwd  # noqa: E402
import validate_skill as vs  # noqa: E402


class S06WorkflowAndLoopsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.req_text = rwd.REQ_PATH.read_text(encoding="utf-8")
        cls.r1 = json.loads((rwd.DRAFTS_DIR / "round1_invalid.json").read_text(encoding="utf-8"))
        cls.r2 = json.loads((rwd.DRAFTS_DIR / "round2_partial_fix.json").read_text(encoding="utf-8"))
        cls.r3 = json.loads((rwd.DRAFTS_DIR / "round3_valid.json").read_text(encoding="utf-8"))

    def test_skill_passes_s01_anatomy_and_has_checklist_and_cap(self) -> None:
        res = vs.validate_skill(rwd.SKILL_DIR)
        self.assertTrue(res["valid"], f"Errors: {res['errors']}")
        self.assertEqual(res["warnings"], [])
        skill_text = (rwd.SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] Step 1:", skill_text)
        self.assertIn("max 3 rounds", skill_text.lower())
        self.assertIn("NEEDS_HUMAN_REVIEW", skill_text)

    def test_validator_catches_round1_and_round2_defects(self) -> None:
        res1 = rwd.vtc.validate_cases(self.req_text, self.r1)
        self.assertFalse(res1["valid"])
        joined1 = "\n".join(res1["errors"])
        self.assertIn("duplicate test case ID", joined1)
        self.assertIn("REQ-99", joined1)
        self.assertIn("urgent", joined1)
        self.assertIn("boundary", joined1)

        res2 = rwd.vtc.validate_cases(self.req_text, self.r2)
        self.assertFalse(res2["valid"])
        joined2 = "\n".join(res2["errors"])
        self.assertIn("REQ-03", joined2)
        self.assertIn("boundary", joined2)

    def test_validator_passes_round3(self) -> None:
        res3 = rwd.vtc.validate_cases(self.req_text, self.r3)
        self.assertTrue(res3["valid"], f"Unexpected errors: {res3['errors']}")
        self.assertEqual(res3["covered_reqs"], ["REQ-01", "REQ-02", "REQ-03", "REQ-04"])
        self.assertEqual(res3["types_covered"], ["boundary", "negative", "positive"])

    def test_three_round_feedback_loop_succeeds_and_renders_template(self) -> None:
        trace = rwd.run_feedback_loop(
            self.req_text,
            [("r1", self.r1), ("r2", self.r2), ("r3", self.r3)],
            max_rounds=3,
        )
        self.assertEqual(trace["final_status"], "VALIDATED")
        self.assertEqual(trace["rounds_used"], 3)
        self.assertFalse(trace["history"][0]["valid"])
        self.assertFalse(trace["history"][1]["valid"])
        self.assertTrue(trace["history"][2]["valid"])

        rendered = rwd.render_suite(trace, feature_name="Password Reset API", req_source="fixtures/requirement.md")
        self.assertIn("TC-04", rendered)
        self.assertIn("3 / 3", rendered)
        self.assertIn("VALIDATED", rendered)

    def test_loop_stops_cleanly_at_max_rounds_cap(self) -> None:
        trace = rwd.run_feedback_loop(
            self.req_text,
            [(f"bad_{i}", self.r1) for i in range(1, 6)],
            max_rounds=3,
        )
        self.assertEqual(trace["rounds_used"], 3)
        self.assertTrue(trace["cap_reached_unresolved"])
        self.assertEqual(trace["final_status"], "NEEDS_HUMAN_REVIEW")
        self.assertGreater(len(trace["unresolved_errors"]), 0)

    def test_empty_requirement_spec_fails_loudly(self) -> None:
        res = rwd.vtc.validate_cases("No requirement IDs here.", self.r3)
        self.assertFalse(res["valid"])
        self.assertIn("no REQ-##", res["errors"][0])


if __name__ == "__main__":
    unittest.main()
