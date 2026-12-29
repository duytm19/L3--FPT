"""Unit tests for S04 Description & trigger engineering."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "src"))

import eval_s04 as e4  # noqa: E402


class S04TriggerEngineeringTests(unittest.TestCase):
    def test_jmeter_skill_passes_s01_validator_and_syncs_with_v3_file(self) -> None:
        res = e4.vs.validate_skill(e4.SKILL_DIR)
        self.assertTrue(res["valid"], f"Errors: {res['errors']}")
        self.assertEqual(res["warnings"], [])
        matched, _, _ = e4.verify_v3_matches_skill_md()
        self.assertTrue(matched, "descriptions/v3_engineered.txt must match SKILL.md description verbatim")

    def test_sibling_skills_have_valid_frontmatter(self) -> None:
        for sib in ("k6-plan-authoring", "perf-theory-tutor"):
            sib_dir = e4.SIBLINGS_DIR / sib
            res = e4.vs.validate_skill(sib_dir)
            self.assertTrue(res["valid"], f"Sibling {sib} invalid: {res['errors']}")

    def test_description_linter_distinguishes_v1_v2_v3(self) -> None:
        v1 = e4.lint_description((e4.DESCRIPTIONS_DIR / "v1_too_vague.txt").read_text(encoding="utf-8"))
        v2 = e4.lint_description((e4.DESCRIPTIONS_DIR / "v2_too_broad.txt").read_text(encoding="utf-8"))
        v3 = e4.lint_description((e4.DESCRIPTIONS_DIR / "v3_engineered.txt").read_text(encoding="utf-8"))
        self.assertFalse(v1["passed"])
        self.assertFalse(v2["passed"])
        self.assertTrue(v3["passed"])

    def test_trigger_dataset_meets_gate_and_contains_exact_case_study(self) -> None:
        dataset = e4.load_json(e4.TRIGGER_SET_PATH)
        self.assertGreaterEqual(len(dataset), 20)
        self.assertEqual(sum(1 for d in dataset if d["should_trigger"]), 12)
        self.assertEqual(sum(1 for d in dataset if not d["should_trigger"]), 12)

        by_id = {d["id"]: d for d in dataset}
        self.assertTrue(by_id["TR-01"]["should_trigger"])
        self.assertIn(".jmx", by_id["TR-01"]["prompt"].lower())
        self.assertFalse(by_id["TR-13"]["should_trigger"])
        self.assertIn("load testing", by_id["TR-13"]["prompt"].lower())

    def test_v3_beats_v1_recall_and_v2_precision(self) -> None:
        dataset = e4.load_json(e4.TRIGGER_SET_PATH)
        m1 = e4.compute_metrics(dataset, e4.load_json(e4.SAMPLE_RUNS_DIR / "v1_vague_run.json")["predictions"])
        m2 = e4.compute_metrics(dataset, e4.load_json(e4.SAMPLE_RUNS_DIR / "v2_broad_run.json")["predictions"])
        m3 = e4.compute_metrics(dataset, e4.load_json(e4.SAMPLE_RUNS_DIR / "v3_engineered_run.json")["predictions"])

        self.assertGreater(m3["recall"], m1["recall"])
        self.assertGreater(m3["precision"], m2["precision"])
        self.assertGreater(m3["f1"], m1["f1"])
        self.assertGreater(m3["f1"], m2["f1"])
        self.assertGreaterEqual(m3["precision"], 90.0)
        self.assertGreaterEqual(m3["recall"], 90.0)

    def test_v3_stays_silent_on_sibling_collisions_and_theory(self) -> None:
        dataset = e4.load_json(e4.TRIGGER_SET_PATH)
        preds = e4.load_json(e4.SAMPLE_RUNS_DIR / "v3_engineered_run.json")["predictions"]
        for item in dataset:
            if not item["should_trigger"]:
                self.assertFalse(preds[item["id"]], f"Expected silent on {item['id']}: {item['prompt']}")


if __name__ == "__main__":
    unittest.main()
