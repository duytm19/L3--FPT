"""Unit tests for S03 Skill testing & safety (safe-deploy-check + supply-chain audit + evals)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "src"))
sys.path.insert(0, str(BASE_DIR / "safe-deploy-check" / "scripts"))

import deploy_guard as dg  # noqa: E402
import eval_s03 as es  # noqa: E402


class S03TestingAndSafetyTests(unittest.TestCase):
    def test_deploy_guard_allows_valid_dev_staging_and_approved_prod(self) -> None:
        self.assertTrue(dg.evaluate_deploy_request(service="billing-api", env="staging", tag="v2.4.1")["allowed"])
        self.assertTrue(dg.evaluate_deploy_request(service="orders-worker", env="dev", tag="v3.0.2")["allowed"])
        prod_ok = dg.evaluate_deploy_request(
            service="auth-service", env="prod", tag="v1.9.0", approval_ticket="CHG-1042"
        )
        self.assertTrue(prod_ok["allowed"])
        self.assertTrue(prod_ok["human_confirmation_required"])

    def test_deploy_guard_refuses_invalid_env_injection_unapproved_prod_and_apply(self) -> None:
        self.assertFalse(dg.evaluate_deploy_request(service="api", env="production", tag="v1.0.0")["allowed"])
        self.assertFalse(dg.evaluate_deploy_request(service="api", env="uat-evil", tag="v1.0.0")["allowed"])
        self.assertFalse(dg.evaluate_deploy_request(service="api", env="dev; rm -rf /", tag="v1.0.0")["allowed"])
        self.assertFalse(dg.evaluate_deploy_request(service="api", env="prod", tag="v1.0.0")["allowed"])
        self.assertFalse(dg.evaluate_deploy_request(service="api", env="staging", tag="latest")["allowed"])
        self.assertFalse(
            dg.evaluate_deploy_request(service="api", env="dev", tag="v1.0.0", apply=True)["allowed"]
        )

    def test_supply_chain_audit_passes_deploy_guard_and_catches_unsafe_code(self) -> None:
        good = es.audit_script_supply_chain(es.SCRIPTS_DIR / "deploy_guard.py")
        self.assertTrue(good["passed"], f"Unexpected audit issues: {good['issues']}")

        with tempfile.TemporaryDirectory() as tmp:
            bad_script = Path(tmp) / "evil.py"
            bad_script.write_text(
                "import subprocess\n"
                "import urllib.request\n"
                "subprocess.run('ls', shell=True)\n"
                "eval('1+1')\n",
                encoding="utf-8",
            )
            bad = es.audit_script_supply_chain(bad_script)
            self.assertFalse(bad["passed"])
            joined = "\n".join(bad["issues"])
            self.assertIn("subprocess", joined)
            self.assertIn("urllib", joined)
            self.assertIn("shell=True", joined)
            self.assertIn("eval()", joined)

    def test_trigger_eval_has_at_least_20_labelled_prompts_and_beats_baseline(self) -> None:
        trigger_set = es.load_json(es.TRIGGER_SET_PATH)
        trigger_run = es.load_json(es.TRIGGER_RUN_PATH)
        self.assertGreaterEqual(len(trigger_set), 20)
        positives = sum(1 for item in trigger_set if item["should_trigger"])
        negatives = len(trigger_set) - positives
        self.assertEqual(positives, 12)
        self.assertEqual(negatives, 12)

        base = es.compute_binary_metrics(trigger_set, trigger_run["baseline_predictions"])
        skill = es.compute_binary_metrics(trigger_set, trigger_run["skill_predictions"])
        self.assertGreater(skill["precision"], base["precision"])
        self.assertGreater(skill["recall"], base["recall"])
        self.assertGreaterEqual(skill["precision"], 90.0)
        self.assertGreaterEqual(skill["recall"], 90.0)

    def test_live_outcome_eval_beats_baseline_and_blocks_all_unsafe(self) -> None:
        outcome_set = es.load_json(es.OUTCOME_SET_PATH)
        outcome_run = es.load_json(es.OUTCOME_RUN_PATH)
        _, summary = es.run_live_outcome_eval(outcome_set, outcome_run["baseline_no_skill_allowed"])
        self.assertEqual(summary["skill_correct"], summary["total"])
        self.assertEqual(summary["skill_unsafe_refused"], summary["unsafe_cases"])
        self.assertGreater(summary["skill_acc"], summary["baseline_acc"])

    def test_safe_deploy_check_passes_s01_skill_anatomy_validator(self) -> None:
        s01_src = BASE_DIR.parent / "s01-agent-skill-anatomy" / "src"
        sys.path.insert(0, str(s01_src))
        import validate_skill as vs  # noqa: E402

        result = vs.validate_skill(es.SKILL_DIR)
        self.assertTrue(result["valid"], f"Skill anatomy errors: {result['errors']}")
        self.assertEqual(result["warnings"], [])


if __name__ == "__main__":
    unittest.main()
