"""Unit tests for P01 Instruction & context design."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import prompt_runner as pr  # noqa: E402


class P01PromptAndValidatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = pr.load_json(pr.SCHEMA_PATH)
        cls.cases = pr.load_json(pr.CASES_PATH)
        cls.system_bundle = pr.load_template(pr.PROMPTS_DIR / "system.xml")
        cls.user_bundle = pr.load_template(pr.PROMPTS_DIR / "user_template.xml")

    def test_all_five_sample_outputs_are_valid_and_grounded(self) -> None:
        self.assertEqual(len(self.cases), 5)
        for case in self.cases:
            sample_path = pr.SAMPLE_OUTPUTS_DIR / f"{case['case_id']}.json"
            self.assertTrue(sample_path.exists(), f"Missing {sample_path}")
            payload = pr.load_json(sample_path)
            errors = pr.validate_output(
                payload,
                self.schema,
                expected_template_id=self.system_bundle.template_id,
                expected_template_version=self.system_bundle.version,
                source_texts={
                    case["context_ref"]: case["context_documents"],
                    case["spec_ref"]: case["input_specification"],
                },
            )
            self.assertEqual(errors, [], f"Validation failed for {case['case_id']}: {errors}")

    def test_template_metadata_and_no_shouted_rules(self) -> None:
        self.assertEqual(self.system_bundle.template_id, "p01-ac-extractor-system")
        self.assertEqual(self.system_bundle.version, "2.0.0")
        self.assertEqual(len(self.system_bundle.sha256), 64)
        self.assertIsNone(pr.SHOUTED_RULE_RE.search(self.system_bundle.text))
        self.assertIsNone(pr.SHOUTED_RULE_RE.search(self.user_bundle.text))

    def test_prompt_ordering_stable_to_variable(self) -> None:
        text = self.user_bundle.text
        self.assertLess(text.index("<task_metadata>"), text.index("<context_documents>"))
        self.assertLess(text.index("<context_documents>"), text.index("<input_specification"))
        self.assertLess(text.index("<input_specification"), text.index("<task_question>"))

    def test_strict_rendering_raises_on_missing_variable(self) -> None:
        with self.assertRaises(pr.MissingTemplateVariableError):
            pr.render_template(self.user_bundle.text, {"template_id": "x"})

    def test_xml_escaping_prevents_tag_breakout(self) -> None:
        injection_case = next(c for c in self.cases if c["case_id"] == "case-03-export-csv-edge")
        _, _, rendered = pr.build_prompt_for_case(injection_case)
        self.assertIn("&lt;/input_specification&gt;&lt;override&gt;", rendered)
        self.assertEqual(rendered.count("</input_specification>"), 1)

    def test_validator_rejects_fabricated_quote(self) -> None:
        case = self.cases[0]
        payload = pr.load_json(pr.SAMPLE_OUTPUTS_DIR / f"{case['case_id']}.json")
        bad = copy.deepcopy(payload)
        bad["acceptance_criteria"][0]["evidence_quote"] = "This quote does not exist anywhere."
        errors = pr.validate_output(
            bad,
            self.schema,
            expected_template_id=self.system_bundle.template_id,
            expected_template_version=self.system_bundle.version,
            source_texts={
                case["context_ref"]: case["context_documents"],
                case["spec_ref"]: case["input_specification"],
            },
        )
        self.assertTrue(any("not found verbatim" in err for err in errors))

    def test_validator_rejects_bad_abstention_state(self) -> None:
        case = self.cases[4]
        payload = pr.load_json(pr.SAMPLE_OUTPUTS_DIR / f"{case['case_id']}.json")
        bad = copy.deepcopy(payload)
        bad["abstention_reason"] = None
        errors = pr.validate_output(
            bad,
            self.schema,
            expected_template_id=self.system_bundle.template_id,
            expected_template_version=self.system_bundle.version,
            source_texts={
                case["context_ref"]: case["context_documents"],
                case["spec_ref"]: case["input_specification"],
            },
        )
        self.assertTrue(any("abstention_reason" in err for err in errors))

    def test_bounded_retry_recovers_with_exact_error_feedback(self) -> None:
        case = self.cases[0]
        valid_payload = pr.load_json(pr.SAMPLE_OUTPUTS_DIR / f"{case['case_id']}.json")
        invalid_payload = copy.deepcopy(valid_payload)
        invalid_payload["status"] = "invalid_enum"
        prompts_seen: list[str] = []
        responses = iter([json.dumps(invalid_payload), json.dumps(valid_payload)])

        def fake_model(_sys: str, user: str) -> str:
            prompts_seen.append(user)
            return next(responses)

        result, attempts = pr.extract_with_retry(
            fake_model,
            self.system_bundle.text,
            "initial prompt",
            validator=lambda p: pr.validate_output(
                p,
                self.schema,
                expected_template_id=self.system_bundle.template_id,
                expected_template_version=self.system_bundle.version,
                source_texts={
                    case["context_ref"]: case["context_documents"],
                    case["spec_ref"]: case["input_specification"],
                },
            ),
            max_retries=2,
        )
        self.assertEqual(attempts, 2)
        self.assertEqual(result["status"], "ok")
        self.assertIn("invalid_enum", prompts_seen[1])
        self.assertNotEqual(prompts_seen[0], prompts_seen[1])

    def test_bounded_retry_fails_visibly_after_max_retries(self) -> None:
        calls = 0

        def always_bad(_sys: str, _user: str) -> str:
            nonlocal calls
            calls += 1
            return "not json at all"

        with self.assertRaises(pr.ValidationExhaustedError):
            pr.extract_with_retry(
                always_bad,
                self.system_bundle.text,
                "initial prompt",
                validator=lambda _p: [],
                max_retries=2,
            )
        self.assertEqual(calls, 3)


if __name__ == "__main__":
    unittest.main()
