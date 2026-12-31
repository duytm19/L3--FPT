"""Unit tests for A02 Planning & state (typed plan, atomic checkpoint, idempotent resume, replanning)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import planner_state as ps  # noqa: E402


class A02PlanningAndStateTests(unittest.TestCase):
    def test_default_plan_steps_are_typed_with_checkable_done_when(self) -> None:
        steps = ps.build_default_refactor_plan()
        self.assertEqual(len(steps), 4)
        for step in steps:
            self.assertTrue(step.step_id.startswith("S"))
            self.assertTrue(step.files)
            self.assertGreater(len(step.done_when), 10)

    def test_crash_and_fresh_resume_skips_completed_steps_without_repeating_side_effects(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            plan_path = tdir / "plan.json"
            cp_path = tdir / "checkpoint.json"
            prog_path = tdir / "progress.md"
            ps.save_plan(ps.build_default_refactor_plan(), plan_path)

            call_counter: dict[str, int] = {}

            def runner(step: ps.PlanStep, _st: ps.RunState) -> tuple[bool, str]:
                call_counter[step.step_id] = call_counter.get(step.step_id, 0) + 1
                return True, "ok"

            st1, _ = ps.execute_plan_with_checkpoints(
                run_id="r-test",
                goal="refactor",
                plan_path=plan_path,
                checkpoint_path=cp_path,
                step_runner=runner,
                crash_on_step="S3",
                progress_md_path=prog_path,
            )
            self.assertEqual(st1.status, "crashed")
            self.assertEqual(st1.completed_steps, ["S1", "S2"])

            st2, ev2 = ps.execute_plan_with_checkpoints(
                run_id="r-test",
                goal="refactor",
                plan_path=plan_path,
                checkpoint_path=cp_path,
                step_runner=runner,
                progress_md_path=prog_path,
            )
            self.assertEqual(st2.status, "completed")
            self.assertEqual(st2.completed_steps, ["S1", "S2", "S3", "S4"])
            self.assertEqual(call_counter, {"S1": 1, "S2": 1, "S3": 1, "S4": 1})
            self.assertTrue(any("[SKIP] S1" in e for e in ev2))
            self.assertTrue(all(v == 1 for v in st2.side_effect_counts.values()))
            self.assertIn("- [x] **`S4`**", prog_path.read_text(encoding="utf-8"))

    def test_failed_step_triggers_replan_and_records_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            plan_path = tdir / "plan.json"
            cp_path = tdir / "checkpoint.json"
            ps.save_plan(ps.build_default_refactor_plan(), plan_path)

            def flaky_runner(step: ps.PlanStep, _st: ps.RunState) -> tuple[bool, str]:
                if step.step_id == "S3" and step.attempts == 1:
                    return False, "Legacy format failed"
                return True, "ok"

            def replan(step: ps.PlanStep, reason: str) -> ps.PlanStep:
                return ps.PlanStep(
                    step_id=step.step_id,
                    title=step.title,
                    files=step.files,
                    done_when="Both ISO and legacy formats pass",
                    status="replanned",
                    attempts=step.attempts,
                    note=f"Added fallback after: {reason}",
                )

            st, ev = ps.execute_plan_with_checkpoints(
                run_id="r-replan",
                goal="refactor",
                plan_path=plan_path,
                checkpoint_path=cp_path,
                step_runner=flaky_runner,
                replanner=replan,
            )
            self.assertEqual(st.status, "completed")
            self.assertEqual(len(st.replan_history), 1)
            self.assertEqual(st.replan_history[0]["step_id"], "S3")
            self.assertTrue(any("[REPLAN] Updated S3" in e for e in ev))

    def test_unrecoverable_step_failure_fails_visibly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            plan_path = tdir / "plan.json"
            cp_path = tdir / "checkpoint.json"
            ps.save_plan(ps.build_default_refactor_plan(), plan_path)

            st, _ = ps.execute_plan_with_checkpoints(
                run_id="r-fail",
                goal="refactor",
                plan_path=plan_path,
                checkpoint_path=cp_path,
                step_runner=lambda step, _s: (False, "hard error") if step.step_id == "S2" else (True, "ok"),
                replanner=None,
            )
            self.assertEqual(st.status, "failed")
            self.assertEqual(st.completed_steps, ["S1"])

    def test_atomic_checkpoint_roundtrip_leaves_no_tmp_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cp = Path(tmp) / "checkpoint.json"
            ps.save_checkpoint(ps.RunState(run_id="atomic", goal="test"), cp)
            loaded = ps.load_checkpoint(cp)
            self.assertEqual(loaded.run_id, "atomic")
            self.assertFalse(cp.with_suffix(".json.tmp").exists())


if __name__ == "__main__":
    unittest.main()
