"""M01 Agent multiplexing verifier: checks disjoint file ownership, output presence, and merge readiness."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
MANIFEST_PATH = BASE_DIR / "config" / "sessions.manifest.json"
LOGS_DIR = BASE_DIR / "logs"
REPORT_PATH = LOGS_DIR / "merge_verification.md"


def load_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def check_disjoint_ownership(manifest: dict[str, Any]) -> dict[str, Any]:
    sessions = manifest["sessions"]
    if not (2 <= len(sessions) <= 4):
        return {"valid": False, "errors": [f"Expected 2-4 parallel sessions, found {len(sessions)}."], "overlaps": []}

    seen_branches: set[str] = set()
    file_to_owner: dict[str, str] = {}
    overlaps: list[str] = []
    errors: list[str] = []

    for s in sessions:
        sid = s["session_id"]
        branch = s["branch"]
        if branch in seen_branches:
            errors.append(f"Duplicate branch '{branch}' across sessions.")
        seen_branches.add(branch)

        for rel_file in s["owned_files"]:
            norm = str(Path(rel_file).as_posix())
            if norm in file_to_owner:
                overlaps.append(f"File '{norm}' edited by BOTH '{file_to_owner[norm]}' and '{sid}'.")
            else:
                file_to_owner[norm] = sid
            if not (BASE_DIR / norm).is_file():
                errors.append(f"Missing output file '{norm}' for session '{sid}'.")

    errors.extend(overlaps)
    return {
        "valid": len(errors) == 0,
        "session_count": len(sessions),
        "unique_files": len(file_to_owner),
        "overlaps": overlaps,
        "errors": errors,
    }


def compare_vs_single_agent() -> dict[str, Any]:
    return {
        "runner_mode": "illustrative_offline_snapshot",
        "single_agent": {"wall_clock_min": 18, "tokens": 6200, "defects_caught": 2},
        "parallel_3_sessions": {"wall_clock_min": 7, "tokens": 13000, "defects_caught": 3},
        "speedup_x": round(18 / 7, 2),
        "token_multiple": round(13000 / 6200, 2),
    }


def main() -> int:
    manifest = load_manifest()
    check = check_disjoint_ownership(manifest)
    cmp_stats = compare_vs_single_agent()
    print(json.dumps({"ownership_check": check, "cost_vs_speed": cmp_stats}, indent=2))
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    report = "\n".join(
        [
            "# M01 Parallel Sessions Merge Verification Report",
            "",
            f"- **Sessions:** `{check['session_count']}` (separate branch & worktree each)",
            f"- **Overlapping files:** **`{len(check['overlaps'])}`**",
            f"- **Integration owner:** `@{manifest['integration_owner']}`",
            f"- **Topology:** `{manifest['topology']}`",
            f"- **Ownership & file presence check:** **`{'PASS' if check['valid'] else 'FAIL'}`**",
            "",
            "## Parallel 3 Sessions vs Single-Agent Baseline *(illustrative offline snapshot)*",
            "",
            "| Metric | Single Agent | 3 Parallel Sessions | Delta |",
            "| --- | ---: | ---: | ---: |",
            f"| Wall-clock time | {cmp_stats['single_agent']['wall_clock_min']} min | **{cmp_stats['parallel_3_sessions']['wall_clock_min']} min** | **{cmp_stats['speedup_x']}x faster** |",
            f"| Total tokens | {cmp_stats['single_agent']['tokens']} | {cmp_stats['parallel_3_sessions']['tokens']} | **{cmp_stats['token_multiple']}x tokens** |",
            f"| Review defects caught | {cmp_stats['single_agent']['defects_caught']} | **{cmp_stats['parallel_3_sessions']['defects_caught']}** | +1 defect |",
            "",
        ]
    )
    REPORT_PATH.write_text(report, encoding="utf-8")
    return 0 if check["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
