"""Unit tests for M03 Result reconciliation."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import reconciler as rc  # noqa: E402


class M03ReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conflicts = json.loads(rc.CONFLICTS_PATH.read_text(encoding="utf-8"))

    def test_incompatible_api_proposals_resolved_by_shared_tests(self) -> None:
        res = rc.reconcile_conflict(self.conflicts[0])
        self.assertEqual(res["resolution"], "RESOLVED_BY_SHARED_TESTS")
        self.assertEqual(res["winner"], "proposal_b")

    def test_factual_disagreement_surfaces_for_named_human_decision(self) -> None:
        res = rc.reconcile_conflict(self.conflicts[1])
        self.assertEqual(res["resolution"], "NEEDS_HUMAN_DECISION")
        self.assertIsNone(res["winner"])
        self.assertEqual(res["owner"], "duytm19")

    def test_textual_merge_combines_compatible_wording(self) -> None:
        res = rc.reconcile_conflict(self.conflicts[2])
        self.assertEqual(res["resolution"], "MERGED_TEXTUALLY")
        self.assertEqual(res["winner"], "merged_both")

    def test_missing_evidence_is_rejected_by_integrator(self) -> None:
        bad = copy.deepcopy(self.conflicts[0])
        bad["proposal_a"]["evidence_ref"] = ""
        res = rc.reconcile_conflict(bad)
        self.assertEqual(res["resolution"], "ESCALATE_MISSING_EVIDENCE")


if __name__ == "__main__":
    unittest.main()
