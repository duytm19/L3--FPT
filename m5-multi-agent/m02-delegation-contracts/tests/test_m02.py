"""Unit tests for M02 Delegation contracts."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import contract_validator as cv  # noqa: E402


class M02DelegationContractTests(unittest.TestCase):
    def test_security_and_performance_contracts_pass(self) -> None:
        errs = cv.validate_contracts(cv.load_json(cv.BRIEFS_PATH), cv.load_json(cv.RESULTS_PATH))
        self.assertEqual(errs, [])

    def test_rejects_missing_evidence_full_transcript_and_budget_overrun(self) -> None:
        briefs = cv.load_json(cv.BRIEFS_PATH)
        results = copy.deepcopy(cv.load_json(cv.RESULTS_PATH))
        results[0]["includes_full_transcript"] = True
        results[0]["tokens_used"] = 9999
        results[0]["findings"][0]["evidence_ref"] = ""
        errs = cv.validate_contracts(briefs, results)
        joined = "\n".join(errs)
        self.assertIn("full transcript", joined)
        self.assertIn("tokens_used", joined)
        self.assertIn("evidence_ref", joined)

    def test_rejects_worker_re_delegation(self) -> None:
        briefs = copy.deepcopy(cv.load_json(cv.BRIEFS_PATH))
        briefs[0]["allow_re_delegation"] = True
        errs = cv.validate_contracts(briefs, cv.load_json(cv.RESULTS_PATH))
        self.assertTrue(any("re-delegate" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
