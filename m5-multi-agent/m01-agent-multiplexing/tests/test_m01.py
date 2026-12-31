"""Unit tests for M01 Agent multiplexing."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import verify_multiplexing as vm  # noqa: E402


class M01MultiplexingTests(unittest.TestCase):
    def test_three_sessions_have_zero_overlapping_files_and_unique_branches(self) -> None:
        manifest = vm.load_manifest()
        res = vm.check_disjoint_ownership(manifest)
        self.assertTrue(res["valid"], f"Errors: {res['errors']}")
        self.assertEqual(res["session_count"], 3)
        self.assertEqual(res["overlaps"], [])

    def test_overlap_detector_catches_two_sessions_editing_same_file(self) -> None:
        manifest = copy.deepcopy(vm.load_manifest())
        manifest["sessions"][1]["owned_files"].append("outputs/tests/orders_api_test_cases.json")
        res = vm.check_disjoint_ownership(manifest)
        self.assertFalse(res["valid"])
        self.assertEqual(len(res["overlaps"]), 1)

    def test_duplicate_branch_is_rejected(self) -> None:
        manifest = copy.deepcopy(vm.load_manifest())
        manifest["sessions"][2]["branch"] = manifest["sessions"][0]["branch"]
        res = vm.check_disjoint_ownership(manifest)
        self.assertFalse(res["valid"])
        self.assertTrue(any("Duplicate branch" in e for e in res["errors"]))


if __name__ == "__main__":
    unittest.main()
