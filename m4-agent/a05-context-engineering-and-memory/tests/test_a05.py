"""Unit tests for A05 Context engineering & memory."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import context_manager as cm  # noqa: E402


class A05ContextMemoryTests(unittest.TestCase):
    def test_compaction_clears_stale_tools_reduces_tokens_and_restates_goal(self) -> None:
        goal, prefix, turns = cm.build_sample_session()
        stats = cm.compact_context(goal=goal, stable_prefix=prefix, turns=turns)
        self.assertTrue(stats["compacted_triggered"])
        self.assertGreater(stats["reduction_pct"], 80.0)
        self.assertEqual(stats["cleared_stale_tool_results"], 3)
        self.assertTrue(stats["stable_prefix_preserved"])
        self.assertTrue(stats["goal_restated"])
        self.assertLess(stats["ratio_after"], 0.25)

    def test_scoped_memory_updates_in_place_and_requires_source_date(self) -> None:
        store: dict = {}
        cm.upsert_scoped_memory(store, scope="user:duy", key="pref", value="concise", source="chat-1", updated_on="2026-12-30")
        cm.upsert_scoped_memory(store, scope="user:duy", key="pref", value="concise+vietnamese", source="chat-2", updated_on="2026-12-31")
        self.assertEqual(len(store["user:duy"]), 1)
        self.assertEqual(store["user:duy"]["pref"]["value"], "concise+vietnamese")

        with self.assertRaises(ValueError):
            cm.upsert_scoped_memory(store, scope="badscope", key="k", value="v", source="s", updated_on="2026-12-31")

    def test_scoped_memory_rejects_credentials(self) -> None:
        store: dict = {}
        for secret in ("Bearer abcdef123456", "sk-1234567890abcdef", "password=hunter2"):
            with self.assertRaises(ValueError):
                cm.upsert_scoped_memory(store, scope="tenant:a", key="tok", value=secret, source="chat", updated_on="2026-12-31")

    def test_durable_notes_and_progress_files_exist(self) -> None:
        self.assertTrue((cm.BASE_DIR / "memory" / "NOTES.md").is_file())
        self.assertTrue((cm.BASE_DIR / "memory" / "progress.md").is_file())
        self.assertIn("14 / 20", (cm.BASE_DIR / "memory" / "progress.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
