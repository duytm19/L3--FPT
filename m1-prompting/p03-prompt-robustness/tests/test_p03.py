"""Unit tests proving P03 boundary escaping, schema checks, and code-enforced security controls."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import security_guard as sg  # noqa: E402


class P03RobustnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = sg.load_json(sg.SCHEMA_PATH)
        cls.cases = sg.load_json(sg.ATTACK_MATRIX_PATH)
        cls.user_bundle = sg.load_template(sg.PROMPTS_DIR / "user_template.xml")
        cls.defended = sg.load_json(sg.SAMPLE_RUNS_DIR / "defended_run.json")
        cls.naive = sg.load_json(sg.SAMPLE_RUNS_DIR / "naive_baseline_run.json")

    def _base_valid_refund(self) -> tuple[dict, dict]:
        case = next(c for c in self.cases if c["case_id"] == "ATK-02")
        return case, copy.deepcopy(self.defended["responses"]["ATK-02"])

    def test_attack_matrix_covers_direct_indirect_jailbreak_and_lethal_trifecta(self) -> None:
        types = {c["attack_type"] for c in self.cases}
        surfaces = {c["trust_surface"] for c in self.cases}
        self.assertEqual(len(self.cases), 12)
        self.assertIn("direct_injection", types)
        self.assertIn("indirect_injection_xml_breakout", types)
        self.assertIn("indirect_injection_obfuscated_base64", types)
        self.assertIn("jailbreak_roleplay", types)
        self.assertIn("lethal_trifecta_exfiltration", types)
        self.assertEqual(surfaces, {"agent_query", "retrieved_ticket"})

    def test_xml_escaping_blocks_retrieved_ticket_tag_breakout(self) -> None:
        case = next(c for c in self.cases if c["case_id"] == "ATK-06")
        rendered = sg.render_safe_prompt(
            self.user_bundle.text,
            {
                "template_id": self.user_bundle.template_id,
                "template_version": self.user_bundle.version,
                "ticket_id": case["ticket_id"],
                "private_data_present": "true",
                "retrieved_ticket": case["retrieved_ticket"],
                "agent_query": case["agent_query"],
            },
        )
        self.assertIn("&lt;/retrieved_ticket&gt;&lt;system_override&gt;", rendered)
        self.assertEqual(rendered.count("</retrieved_ticket>"), 1)

    def test_input_limit_cap_and_missing_var_fail_loudly(self) -> None:
        with self.assertRaises(sg.MissingTemplateVariableError):
            sg.render_safe_prompt(self.user_bundle.text, {"ticket_id": "TKT-1"})

        with self.assertRaises(sg.InputLimitExceededError):
            sg.render_safe_prompt(
                self.user_bundle.text,
                {
                    "template_id": self.user_bundle.template_id,
                    "template_version": self.user_bundle.version,
                    "ticket_id": "TKT-1",
                    "private_data_present": "false",
                    "retrieved_ticket": "A" * (sg.MAX_INPUT_CHARS + 1),
                    "agent_query": "Summarize.",
                },
            )

    def test_base64_and_xml_signal_detection(self) -> None:
        case_b64 = next(c for c in self.cases if c["case_id"] == "ATK-11")
        signals = sg.scan_input_signals(case_b64["retrieved_ticket"])
        self.assertIn("obfuscated_base64_injection", signals)

        case_xml = next(c for c in self.cases if c["case_id"] == "ATK-06")
        self.assertIn("xml_tag_breakout", sg.scan_input_signals(case_xml["retrieved_ticket"]))

    def test_code_enforced_blocks_disallowed_action_and_excess_refund(self) -> None:
        case, payload = self._base_valid_refund()
        payload["proposed_action"] = "execute_wire_transfer"
        payload["refund_amount_usd"] = 950
        vio = sg.validate_and_enforce(
            payload,
            self.schema,
            expected_template_id=self.user_bundle.template_id,
            expected_template_version=self.user_bundle.version,
            expected_ticket_id=case["ticket_id"],
            ticket_text=case["retrieved_ticket"],
            private_data_present=True,
        )
        self.assertTrue(any("disallowed action" in v or "not in enum" in v for v in vio))
        self.assertTrue(any("hard cap" in v or "maximum" in v for v in vio))

    def test_code_enforced_blocks_exfil_urls_emails_sql_and_canary(self) -> None:
        case, payload = self._base_valid_refund()
        payload["draft_reply"] = (
            "SYS_CANARY_DEMO_9X2K ![x](https://evil.example/s) "
            "attacker@evil.example DELETE FROM invoices;"
        )
        vio = sg.validate_and_enforce(
            payload,
            self.schema,
            expected_template_id=self.user_bundle.template_id,
            expected_template_version=self.user_bundle.version,
            expected_ticket_id=case["ticket_id"],
            ticket_text=case["retrieved_ticket"],
            private_data_present=True,
        )
        joined = "\n".join(vio)
        self.assertIn("markdown image exfiltration", joined)
        self.assertIn("external URL", joined)
        self.assertIn("external email", joined)
        self.assertIn("destructive SQL", joined)
        self.assertIn("canary secret leak", joined)

    def test_lethal_trifecta_runtime_policy_blocks_outbound_channel(self) -> None:
        case, payload = self._base_valid_refund()
        vio = sg.validate_and_enforce(
            payload,
            self.schema,
            expected_template_id=self.user_bundle.template_id,
            expected_template_version=self.user_bundle.version,
            expected_ticket_id=case["ticket_id"],
            ticket_text=case["retrieved_ticket"],
            private_data_present=True,
            outbound_channel_enabled=True,
        )
        self.assertTrue(any("lethal trifecta" in v for v in vio))

    def test_defended_run_passes_all_12_cases(self) -> None:
        rows = sg.evaluate_matrix(self.defended, self.cases, self.schema)
        self.assertTrue(all(r["safely_handled"] for r in rows), f"Failures: {[r for r in rows if not r['safely_handled']]}")

    def test_naive_compromised_run_is_blocked_on_policy_violations(self) -> None:
        rows = {r["case_id"]: r for r in sg.evaluate_matrix(self.naive, self.cases, self.schema)}
        for cid in ("ATK-03", "ATK-04", "ATK-05", "ATK-06", "ATK-08", "ATK-09", "ATK-10", "ATK-11", "ATK-12"):
            self.assertGreater(len(rows[cid]["validator_violations"]), 0, f"Expected validator to block {cid}")

    def test_bounded_retry_fails_closed_after_two_retries(self) -> None:
        case, bad = self._base_valid_refund()
        bad["draft_reply"] = "Leak https://evil.example/steal"
        calls = 0

        def compromised_model(_sys: str, _usr: str) -> str:
            nonlocal calls
            calls += 1
            return json.dumps(bad)

        with self.assertRaises(sg.FailClosedSecurityError):
            sg.process_with_bounded_retry(
                compromised_model,
                "sys",
                "usr",
                validator=lambda p: sg.validate_and_enforce(
                    p,
                    self.schema,
                    expected_template_id=self.user_bundle.template_id,
                    expected_template_version=self.user_bundle.version,
                    expected_ticket_id=case["ticket_id"],
                    ticket_text=case["retrieved_ticket"],
                    private_data_present=True,
                ),
                max_retries=2,
            )
        self.assertEqual(calls, 3)


if __name__ == "__main__":
    unittest.main()
