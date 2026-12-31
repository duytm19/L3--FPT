"""A02 Planning & state: typed multi-file refactor plan, atomic checkpoints, idempotent resume, and replanning."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"
LOGS_DIR = BASE_DIR / "logs"
PLAN_PATH = STATE_DIR / "plan.json"
CHECKPOINT_PATH = STATE_DIR / "checkpoint.json"
PROGRESS_MD_PATH = STATE_DIR / "progress.md"
LOG_TXT_PATH = LOGS_DIR / "crash_and_resume.log"
LOG_JSON_PATH = LOGS_DIR / "crash_and_resume.json"


@dataclass
class PlanStep:
    step_id: str
    title: str
    files: list[str]
    done_when: str
    status: str = "pending"  # pending | completed | failed | replanned
    attempts: int = 0
    note: str = ""


@dataclass
class RunState:
    run_id: str
    goal: str
    status: str = "in_progress"  # in_progress | crashed | completed | failed
    completed_steps: list[str] = field(default_factory=list)
    executed_idempotency_keys: list[str] = field(default_factory=list)
    side_effect_counts: dict[str, int] = field(default_factory=dict)
    replan_history: list[dict[str, str]] = field(default_factory=list)
    last_step_id: str | None = None
    compact_context_summary: str = ""


def idempotency_key(run_id: str, step_id: str) -> str:
    return f"{run_id}:{step_id}"


def atomic_write_json(path: Path, data: Any) -> None:
    """Persist JSON atomically via temp file + rename so crashes never corrupt checkpoints."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def save_plan(steps: list[PlanStep], path: Path = PLAN_PATH) -> None:
    atomic_write_json(path, [asdict(step) for step in steps])


def load_plan(path: Path = PLAN_PATH) -> list[PlanStep]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [PlanStep(**item) for item in raw]


def save_checkpoint(state: RunState, path: Path = CHECKPOINT_PATH) -> None:
    atomic_write_json(path, asdict(state))


def load_checkpoint(path: Path = CHECKPOINT_PATH) -> RunState:
    return RunState(**json.loads(path.read_text(encoding="utf-8")))


def render_progress_md(steps: list[PlanStep], state: RunState) -> str:
    lines = [
        f"# Refactor Progress — `{state.run_id}`",
        "",
        f"- **Goal:** {state.goal}",
        f"- **Status:** `{state.status}`",
        f"- **Completed steps:** `{len(state.completed_steps)}/{len(steps)}`",
        f"- **Idempotency keys recorded:** `{len(state.executed_idempotency_keys)}`",
        "",
        "## Steps",
        "",
    ]
    for step in steps:
        box = "x" if step.status == "completed" else " "
        lines.append(
            f"- [{box}] **`{step.step_id}`** {step.title} — status=`{step.status}`, "
            f"done_when=`{step.done_when}`, files=`{', '.join(step.files)}`"
        )
        if step.note:
            lines.append(f"  - Note: {step.note}")
    if state.replan_history:
        lines.extend(["", "## Replan History", ""])
        for rp in state.replan_history:
            lines.append(f"- Step `{rp['step_id']}`: {rp['reason']} → {rp['updated_strategy']}")
    lines.append("")
    return "\n".join(lines)


def build_default_refactor_plan() -> list[PlanStep]:
    return [
        PlanStep(
            step_id="S1",
            title="Extract shared DateParser helper",
            files=["src/utils/date_parser.py"],
            done_when="date_parser.py defines parse_iso_utc() and passes unit check",
        ),
        PlanStep(
            step_id="S2",
            title="Update billing service to use DateParser",
            files=["src/services/billing.py"],
            done_when="No direct datetime.strptime calls remain in billing.py",
        ),
        PlanStep(
            step_id="S3",
            title="Update reporting service to use DateParser",
            files=["src/services/reporting.py"],
            done_when="All reporting timestamps parse timezone-aware UTC and tests pass",
        ),
        PlanStep(
            step_id="S4",
            title="Run full regression tests and finalize handoff note",
            files=["tests/test_dates.py"],
            done_when="Full test suite exits 0 across billing and reporting",
        ),
    ]


class SimulatedCrash(RuntimeError):
    """Raised intentionally in demo/tests to simulate process interruption mid-run."""


def execute_plan_with_checkpoints(
    *,
    run_id: str,
    goal: str,
    plan_path: Path,
    checkpoint_path: Path,
    step_runner: Callable[[PlanStep, RunState], tuple[bool, str]],
    replanner: Callable[[PlanStep, str], PlanStep] | None = None,
    crash_on_step: str | None = None,
    progress_md_path: Path | None = None,
) -> tuple[RunState, list[str]]:
    """Run or resume a typed plan from disk, skipping already-completed idempotent steps."""
    steps = load_plan(plan_path)
    if checkpoint_path.exists():
        state = load_checkpoint(checkpoint_path)
        events = [f"[RESUME] Loaded checkpoint run_id={state.run_id} completed={state.completed_steps}"]
    else:
        state = RunState(run_id=run_id, goal=goal)
        save_checkpoint(state, checkpoint_path)
        events = [f"[START] Initialized fresh run_id={state.run_id} with {len(steps)} steps"]

    state.status = "in_progress"
    idx = 0
    while idx < len(steps):
        step = steps[idx]
        idem = idempotency_key(state.run_id, step.step_id)

        if idem in state.executed_idempotency_keys or step.status == "completed":
            events.append(f"[SKIP] {step.step_id} already completed (idempotency_key={idem})")
            idx += 1
            continue

        if crash_on_step == step.step_id:
            state.status = "crashed"
            state.last_step_id = step.step_id
            state.compact_context_summary = (
                f"Interrupted before {step.step_id}. Completed: {state.completed_steps}. "
                f"Resume safely using idempotency keys."
            )
            save_plan(steps, plan_path)
            save_checkpoint(state, checkpoint_path)
            if progress_md_path:
                progress_md_path.write_text(render_progress_md(steps, state), encoding="utf-8")
            events.append(f"[CRASH] Simulated interruption before {step.step_id}; checkpoint saved.")
            return state, events

        step.attempts += 1
        ok, message = step_runner(step, state)
        if ok:
            step.status = "completed"
            step.note = message
            state.completed_steps.append(step.step_id)
            state.executed_idempotency_keys.append(idem)
            state.side_effect_counts[idem] = state.side_effect_counts.get(idem, 0) + 1
            state.last_step_id = step.step_id
            state.compact_context_summary = f"Completed {state.completed_steps}/{len(steps)} steps."
            save_plan(steps, plan_path)
            save_checkpoint(state, checkpoint_path)
            if progress_md_path:
                progress_md_path.write_text(render_progress_md(steps, state), encoding="utf-8")
            events.append(f"[DONE] {step.step_id} (attempt={step.attempts}, idem={idem}): {message}")
            idx += 1
            continue

        # Step failed: replan once if replanner is provided, else fail visibly
        step.status = "failed"
        step.note = message
        events.append(f"[FAIL] {step.step_id} (attempt={step.attempts}): {message}")
        if replanner and step.attempts == 1:
            updated = replanner(step, message)
            state.replan_history.append(
                {
                    "step_id": step.step_id,
                    "reason": message,
                    "updated_strategy": updated.done_when,
                }
            )
            steps[idx] = updated
            save_plan(steps, plan_path)
            save_checkpoint(state, checkpoint_path)
            events.append(f"[REPLAN] Updated {updated.step_id}: {updated.note}")
            continue

        state.status = "failed"
        save_plan(steps, plan_path)
        save_checkpoint(state, checkpoint_path)
        if progress_md_path:
            progress_md_path.write_text(render_progress_md(steps, state), encoding="utf-8")
        return state, events

    state.status = "completed"
    state.compact_context_summary = f"All {len(steps)} steps completed with zero duplicate side effects."
    save_plan(steps, plan_path)
    save_checkpoint(state, checkpoint_path)
    if progress_md_path:
        progress_md_path.write_text(render_progress_md(steps, state), encoding="utf-8")
    events.append(f"[COMPLETE] All {len(steps)} steps finished; side_effect_counts={state.side_effect_counts}")
    return state, events


def run_demo(write_artifacts: bool = False) -> tuple[str, dict[str, Any]]:
    state_dir = STATE_DIR
    plan_path = state_dir / "plan.json"
    cp_path = state_dir / "checkpoint.json"
    prog_path = state_dir / "progress.md"

    # Clean start for reproducible demo
    if cp_path.exists():
        cp_path.unlink()
    save_plan(build_default_refactor_plan(), plan_path)

    run_id = "refactor-2026-12-31"
    goal = "Unify timezone-aware UTC date parsing across billing and reporting services."

    def runner_phase1(step: PlanStep, _st: RunState) -> tuple[bool, str]:
        return True, f"Updated {', '.join(step.files)} and verified check."

    # Run 1: crashes before S3
    st1, ev1 = execute_plan_with_checkpoints(
        run_id=run_id,
        goal=goal,
        plan_path=plan_path,
        checkpoint_path=cp_path,
        step_runner=runner_phase1,
        crash_on_step="S3",
        progress_md_path=prog_path,
    )

    # Run 2: fresh context resumes from checkpoint, fails S3 once (naive regex), replans S3, completes S3 & S4
    def runner_phase2(step: PlanStep, _st: RunState) -> tuple[bool, str]:
        if step.step_id == "S3" and step.attempts == 1:
            return False, "Legacy naive timestamp format '%d/%m/%Y' raised ValueError in reporting.py."
        return True, f"Verified {', '.join(step.files)} against done_when."

    def replanner_s3(step: PlanStep, reason: str) -> PlanStep:
        return PlanStep(
            step_id=step.step_id,
            title=step.title,
            files=[*step.files, "src/utils/date_parser.py"],
            done_when="ISO UTC and legacy '%d/%m/%Y' timestamps both parse cleanly in reporting.py",
            status="replanned",
            attempts=step.attempts,
            note=f"Replanned after failure ({reason}): add explicit legacy format fallback.",
        )

    st2, ev2 = execute_plan_with_checkpoints(
        run_id=run_id,
        goal=goal,
        plan_path=plan_path,
        checkpoint_path=cp_path,
        step_runner=runner_phase2,
        replanner=replanner_s3,
        progress_md_path=prog_path,
    )

    lines = [
        "=== A02 Planning & State: Crash, Fresh-Context Resume & Replan Log ===",
        "",
        "--- Phase 1: Initial Run (interrupted before S3) ---",
        *ev1,
        f"Checkpoint saved on disk: status={st1.status}, completed={st1.completed_steps}",
        "",
        "--- Phase 2: Fresh Context Resume from Disk Checkpoint ---",
        *ev2,
        f"Final status: {st2.status} | Completed: {st2.completed_steps}",
        f"Max side effects per idempotency key: {max(st2.side_effect_counts.values())} (expected 1)",
        "",
    ]
    log_text = "\n".join(lines)
    payload = {"phase1_events": ev1, "phase2_events": ev2, "final_state": asdict(st2)}

    if write_artifacts:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        LOG_TXT_PATH.write_text(log_text, encoding="utf-8")
        LOG_JSON_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return log_text, payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A02 Planning & state demo runner.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    dp = subparsers.add_parser("demo", help="Run crash -> resume -> replan demo and write state/logs.")
    dp.add_argument("--write-artifacts", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "demo":
        log_text, _ = run_demo(write_artifacts=args.write_artifacts)
        print(log_text)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
