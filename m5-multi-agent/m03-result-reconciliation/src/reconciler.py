"""M03 Result reconciliation: resolves parallel worker conflicts using tests, evidence quality, or human decision."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
CONFLICTS_PATH = BASE_DIR / "fixtures" / "conflicts.json"
REPORT_PATH = BASE_DIR / "logs" / "reconciliation_log.md"

EVIDENCE_RANK = {"high": 3, "medium": 2, "low": 1, "none": 0}


def reconcile_conflict(item: dict[str, Any]) -> dict[str, Any]:
    a, b = item["proposal_a"], item["proposal_b"]
    if not a.get("evidence_ref") or not b.get("evidence_ref"):
        return {
            "conflict_id": item["conflict_id"],
            "conflict_type": item["conflict_type"],
            "resolution": "ESCALATE_MISSING_EVIDENCE",
            "winner": None,
            "owner": item["integration_owner"],
            "reason": "Integrator rejects claims without evidence_ref.",
        }

    # 1. Resolve by shared tests first when test results differ
    if a.get("shared_tests_pass") is True and b.get("shared_tests_pass") is False:
        return _decision(item, "proposal_a", "RESOLVED_BY_SHARED_TESTS", f"{a['worker']} passes shared contract tests.")
    if b.get("shared_tests_pass") is True and a.get("shared_tests_pass") is False:
        return _decision(item, "proposal_b", "RESOLVED_BY_SHARED_TESTS", f"{b['worker']} passes shared contract tests.")

    # 2. Resolve by evidence quality when strictly higher
    ra, rb = EVIDENCE_RANK.get(a["evidence_quality"], 0), EVIDENCE_RANK.get(b["evidence_quality"], 0)
    if ra != rb:
        winner = "proposal_a" if ra > rb else "proposal_b"
        return _decision(item, winner, "RESOLVED_BY_EVIDENCE_QUALITY", f"{winner} has stronger evidence quality.")

    # 3. Textual merge can combine both compatible edits safely
    if item["conflict_type"] == "textual_merge":
        return _decision(item, "merged_both", "MERGED_TEXTUALLY", "Compatible prose combined by integration owner.")

    # 4. Otherwise surface contradiction explicitly for a named human decision
    return _decision(
        item,
        None,
        "NEEDS_HUMAN_DECISION",
        f"Contradiction surfaced for @{item['integration_owner']} — not silently merged away.",
    )


def _decision(item: dict[str, Any], winner: str | None, method: str, reason: str) -> dict[str, Any]:
    return {
        "conflict_id": item["conflict_id"],
        "conflict_type": item["conflict_type"],
        "topic": item["topic"],
        "resolution": method,
        "winner": winner,
        "owner": item["integration_owner"],
        "reason": reason,
    }


def main() -> int:
    conflicts = json.loads(CONFLICTS_PATH.read_text(encoding="utf-8"))
    decisions = [reconcile_conflict(c) for c in conflicts]
    print(json.dumps(decisions, indent=2))
    lines = [
        "# M03 Conflict Reconciliation Decision Log",
        "",
        "| Conflict | Type | Topic | Resolution | Winner | Owner | Reason |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for d in decisions:
        lines.append(
            f"| `{d['conflict_id']}` | `{d['conflict_type']}` | {d['topic']} | **`{d['resolution']}`** "
            f"| `{d['winner'] or 'human_pending'}` | `@{d['owner']}` | {d['reason']} |"
        )
    lines.append("")
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
