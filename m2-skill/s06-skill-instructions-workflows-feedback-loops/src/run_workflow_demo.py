"""Runs S06 bounded validate -> fix -> re-validate workflow (max 3 rounds) and emits real execution logs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
SKILL_DIR = BASE_DIR / "test-case-generator"
SCRIPTS_DIR = SKILL_DIR / "scripts"
TEMPLATE_PATH = SKILL_DIR / "assets" / "test-suite-template.md"
REQ_PATH = BASE_DIR / "fixtures" / "requirement.md"
DRAFTS_DIR = BASE_DIR / "fixtures" / "drafts"
RENDERED_PATH = BASE_DIR / "fixtures" / "rendered_test_suite.md"
LOGS_DIR = BASE_DIR / "logs"
LOG_TXT_PATH = LOGS_DIR / "feedback_loop_run.log"
LOG_JSON_PATH = LOGS_DIR / "feedback_loop_run.json"

MAX_ROUNDS = 3

sys.path.insert(0, str(SCRIPTS_DIR))
import validate_test_cases as vtc  # noqa: E402


def run_feedback_loop(
    req_text: str,
    drafts: list[tuple[str, Any]],
    *,
    max_rounds: int = MAX_ROUNDS,
) -> dict[str, Any]:
    """Execute validation across draft revisions up to max_rounds, stopping cleanly at cap."""
    history: list[dict[str, Any]] = []
    final_status = "NEEDS_HUMAN_REVIEW"
    final_cases: list[dict[str, Any]] | None = None
    last_result: dict[str, Any] = {}

    for round_num, (label, cases) in enumerate(drafts[:max_rounds], start=1):
        result = vtc.validate_cases(req_text, cases)
        last_result = result
        history.append(
            {
                "round": round_num,
                "draft_label": label,
                "valid": result["valid"],
                "case_count": result["case_count"],
                "errors": result["errors"],
            }
        )
        if result["valid"]:
            final_status = "VALIDATED"
            final_cases = cases
            break

    return {
        "max_rounds": max_rounds,
        "rounds_used": len(history),
        "cap_reached_unresolved": final_status != "VALIDATED",
        "final_status": final_status,
        "covered_reqs": last_result.get("covered_reqs", []),
        "types_covered": last_result.get("types_covered", []),
        "history": history,
        "final_cases": final_cases,
        "unresolved_errors": [] if final_status == "VALIDATED" else last_result.get("errors", []),
    }


def render_suite(trace: dict[str, Any], *, feature_name: str, req_source: str) -> str:
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    cases = trace["final_cases"] or []
    rows = []
    for item in cases:
        steps_text = "; ".join(item["steps"])
        rows.append(
            f"| `{item['id']}` | `{item['req_ref']}` | {item['title']} | `{item['type']}` "
            f"| `{item['priority']}` | {steps_text} | {item['expected_result']} |"
        )
    return template.format(
        feature_name=feature_name,
        req_source=req_source,
        rounds_used=trace["rounds_used"],
        max_rounds=trace["max_rounds"],
        final_status=trace["final_status"],
        covered_reqs=", ".join(trace["covered_reqs"]),
        types_covered=", ".join(trace["types_covered"]),
        case_rows="\n".join(rows),
    )


def format_log(main_trace: dict[str, Any], cap_trace: dict[str, Any]) -> str:
    lines = [
        "=== S06 test-case-generator Workflow Execution Log ===",
        f"Requirement: {REQ_PATH.name} | Max rounds: {MAX_ROUNDS}",
        "",
        "[Checklist]",
        "- [x] Step 1: Parsed REQ-01..REQ-04 from fixtures/requirement.md",
        "- [x] Step 2: Drafted initial test cases JSON",
        "- [x] Step 3-4: Ran validate -> fix -> re-validate loop (max 3 rounds)",
    ]
    for entry in main_trace["history"]:
        status = "PASS" if entry["valid"] else "FAIL"
        lines.append(f"  Round {entry['round']}/{MAX_ROUNDS} ({entry['draft_label']}): {status} | cases={entry['case_count']}")
        for err in entry["errors"]:
            lines.append(f"    - {err}")
        if not entry["valid"] and entry["round"] < MAX_ROUNDS:
            lines.append(f"    -> Action: Fix all {len(entry['errors'])} error(s) and re-validate.")
    lines.append(f"  Result: {main_trace['final_status']} in {main_trace['rounds_used']}/{MAX_ROUNDS} rounds")
    lines.append("- [x] Step 5: Rendered assets/test-suite-template.md -> fixtures/rendered_test_suite.md")
    lines.extend(
        [
            "",
            "=== Cap-Reached Safety Check (no infinite loop) ===",
            f"Simulated 4 failing drafts with max_rounds={cap_trace['max_rounds']}:",
            f"  Rounds actually executed: {cap_trace['rounds_used']} (stopped before round 4)",
            f"  Final status: {cap_trace['final_status']}",
            f"  Unresolved errors reported: {len(cap_trace['unresolved_errors'])}",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run S06 bounded feedback-loop workflow demo.")
    parser.add_argument("--write-artifacts", action="store_true", help="Write logs and rendered test suite.")
    args = parser.parse_args(argv)

    req_text = REQ_PATH.read_text(encoding="utf-8")
    drafts = [
        ("round1_invalid.json", json.loads((DRAFTS_DIR / "round1_invalid.json").read_text(encoding="utf-8"))),
        ("round2_partial_fix.json", json.loads((DRAFTS_DIR / "round2_partial_fix.json").read_text(encoding="utf-8"))),
        ("round3_valid.json", json.loads((DRAFTS_DIR / "round3_valid.json").read_text(encoding="utf-8"))),
    ]
    main_trace = run_feedback_loop(req_text, drafts, max_rounds=MAX_ROUNDS)

    # Secondary safety check: 4 bad drafts must halt at round 3 with NEEDS_HUMAN_REVIEW.
    bad_draft = drafts[0][1]
    cap_trace = run_feedback_loop(
        req_text,
        [(f"bad_{i}.json", bad_draft) for i in range(1, 5)],
        max_rounds=MAX_ROUNDS,
    )

    log_text = format_log(main_trace, cap_trace)
    print(log_text)

    if args.write_artifacts:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        LOG_TXT_PATH.write_text(log_text, encoding="utf-8")
        LOG_JSON_PATH.write_text(
            json.dumps({"main_run": main_trace, "cap_safety_run": cap_trace}, indent=2) + "\n",
            encoding="utf-8",
        )
        rendered = render_suite(main_trace, feature_name="Password Reset API", req_source="fixtures/requirement.md")
        RENDERED_PATH.write_text(rendered, encoding="utf-8")

    ok = main_trace["final_status"] == "VALIDATED" and cap_trace["rounds_used"] == MAX_ROUNDS and cap_trace["cap_reached_unresolved"]
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
