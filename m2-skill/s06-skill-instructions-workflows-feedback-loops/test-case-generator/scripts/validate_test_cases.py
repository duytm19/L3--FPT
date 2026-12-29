"""Deterministic validator for generated QA test cases (schema + traceability + coverage)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQ_ID_RE = re.compile(r"\bREQ-[0-9]{2}\b")
TC_ID_RE = re.compile(r"^TC-[0-9]{2}$")
ALLOWED_TYPES = frozenset({"positive", "negative", "boundary"})
ALLOWED_PRIORITIES = frozenset({"high", "medium", "low"})
REQUIRED_FIELDS = ("id", "req_ref", "title", "type", "priority", "steps", "expected_result")


def extract_req_ids(req_text: str) -> list[str]:
    return sorted(set(REQ_ID_RE.findall(req_text)))


def validate_cases(req_text: str, cases: Any) -> dict[str, Any]:
    """Validate draft test cases against requirement IDs and coverage rules."""
    errors: list[str] = []
    req_ids = extract_req_ids(req_text)
    if not req_ids:
        return {
            "valid": False,
            "req_ids": [],
            "case_count": 0,
            "errors": ["Specification contains no REQ-## identifiers to trace against."],
        }

    if not isinstance(cases, list) or not cases:
        return {
            "valid": False,
            "req_ids": req_ids,
            "case_count": 0,
            "errors": ["Test cases payload must be a non-empty JSON array."],
        }

    seen_ids: set[str] = set()
    covered_reqs: set[str] = set()
    seen_types: set[str] = set()

    for idx, item in enumerate(cases):
        prefix = f"cases[{idx}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix}: expected object, got {type(item).__name__}")
            continue

        for field in REQUIRED_FIELDS:
            if field not in item or item[field] in (None, "", []):
                errors.append(f"{prefix}.{field}: missing or empty required field")

        tc_id = item.get("id")
        if isinstance(tc_id, str):
            if not TC_ID_RE.match(tc_id):
                errors.append(f"{prefix}.id: '{tc_id}' must match TC-##")
            if tc_id in seen_ids:
                errors.append(f"{prefix}.id: duplicate test case ID '{tc_id}'")
            seen_ids.add(tc_id)

        req_ref = item.get("req_ref")
        if isinstance(req_ref, str):
            if req_ref not in req_ids:
                errors.append(f"{prefix}.req_ref: unknown requirement '{req_ref}' (allowed: {req_ids})")
            else:
                covered_reqs.add(req_ref)

        tc_type = item.get("type")
        if isinstance(tc_type, str):
            if tc_type not in ALLOWED_TYPES:
                errors.append(f"{prefix}.type: invalid '{tc_type}' (allowed: {sorted(ALLOWED_TYPES)})")
            else:
                seen_types.add(tc_type)

        priority = item.get("priority")
        if isinstance(priority, str) and priority not in ALLOWED_PRIORITIES:
            errors.append(f"{prefix}.priority: invalid '{priority}' (allowed: {sorted(ALLOWED_PRIORITIES)})")

        steps = item.get("steps")
        if steps is not None and (not isinstance(steps, list) or not all(isinstance(s, str) and s.strip() for s in steps)):
            errors.append(f"{prefix}.steps: must be a non-empty array of step strings")

    missing_reqs = sorted(set(req_ids) - covered_reqs)
    if missing_reqs:
        errors.append(f"Coverage gap: requirements missing test cases: {missing_reqs}")

    missing_types = sorted(ALLOWED_TYPES - seen_types)
    if missing_types:
        errors.append(f"Coverage gap: missing test case types: {missing_types}")

    return {
        "valid": len(errors) == 0,
        "req_ids": req_ids,
        "covered_reqs": sorted(covered_reqs),
        "types_covered": sorted(seen_types),
        "case_count": len(cases),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate generated QA test cases against a requirement spec.")
    parser.add_argument("--req", required=True, type=Path, help="Path to requirement Markdown file.")
    parser.add_argument("--cases", required=True, type=Path, help="Path to draft test cases JSON file.")
    args = parser.parse_args(argv)

    req_text = args.req.read_text(encoding="utf-8")
    try:
        cases = json.loads(args.cases.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(json.dumps({"valid": False, "errors": [f"Invalid JSON: {exc.msg}"]}, indent=2))
        return 1

    result = validate_cases(req_text, cases)
    print(json.dumps(result, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
