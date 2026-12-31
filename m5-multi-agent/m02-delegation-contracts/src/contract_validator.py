"""M02 Delegation contracts validator: verifies brief completeness, provenance, budgets, and condensed outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
BRIEFS_PATH = BASE_DIR / "contracts" / "delegation_briefs.json"
RESULTS_PATH = BASE_DIR / "outputs" / "worker_results.json"

REQUIRED_BRIEF_KEYS = (
    "worker_id",
    "objective",
    "scope",
    "out_of_scope",
    "inputs",
    "allowed_tools",
    "output_format",
    "effort_budget",
    "stop_condition",
    "allow_re_delegation",
)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_contracts(briefs: list[dict[str, Any]], results: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    brief_map: dict[str, dict[str, Any]] = {}

    for brief in briefs:
        wid = brief.get("worker_id", "unknown")
        for key in REQUIRED_BRIEF_KEYS:
            if key not in brief or brief[key] in (None, "", []):
                errors.append(f"Brief '{wid}': missing required field '{key}'.")
        if brief.get("allow_re_delegation") is not False:
            errors.append(f"Brief '{wid}': workers must not re-delegate back to parent (allow_re_delegation=false).")
        brief_map[wid] = brief

    for res in results:
        wid = res.get("worker_id", "unknown")
        if wid not in brief_map:
            errors.append(f"Result for unknown worker '{wid}'.")
            continue
        budget = brief_map[wid]["effort_budget"]
        if res.get("includes_full_transcript") is True:
            errors.append(f"Result '{wid}': must return condensed result, not full transcript.")
        if res.get("turns_used", 0) > budget["max_turns"]:
            errors.append(f"Result '{wid}': turns_used exceeds budget ({budget['max_turns']}).")
        if res.get("tokens_used", 0) > budget["max_tokens"]:
            errors.append(f"Result '{wid}': tokens_used exceeds budget ({budget['max_tokens']}).")
        for f in res.get("findings", []):
            if not f.get("evidence_ref"):
                errors.append(f"Result '{wid}' finding '{f.get('id')}': missing evidence_ref (provenance required).")
    return errors


if __name__ == "__main__":
    errs = validate_contracts(load_json(BRIEFS_PATH), load_json(RESULTS_PATH))
    print(json.dumps({"valid": len(errs) == 0, "errors": errs}, indent=2))
    raise SystemExit(0 if not errs else 1)
