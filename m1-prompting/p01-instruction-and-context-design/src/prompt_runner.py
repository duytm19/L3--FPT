"""P01 Instruction & context design: strict XML template renderer, validator, and bounded retry runner."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

BASE_DIR = Path(__file__).resolve().parent.parent
PROMPTS_DIR = BASE_DIR / "prompts"
SCHEMA_PATH = BASE_DIR / "schemas" / "acceptance_criteria.schema.json"
CASES_PATH = BASE_DIR / "fixtures" / "cases.json"
SAMPLE_OUTPUTS_DIR = BASE_DIR / "fixtures" / "sample_outputs"

PLACEHOLDER_RE = re.compile(r"\$\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
META_RE = re.compile(r'template_id:\s*([^\s|]+)\s*\|\s*version:\s*([^\s>]+)')
SHOUTED_RULE_RE = re.compile(r"\b(MUST|NEVER|ALWAYS|DO NOT|FORBIDDEN)\b")

DEFAULT_ESCAPE_KEYS = frozenset(
    {
        "context_ref",
        "context_documents",
        "spec_ref",
        "input_specification",
        "target_audience",
    }
)


class MissingTemplateVariableError(ValueError):
    """Raised when a required template placeholder is missing or None."""


class ValidationExhaustedError(RuntimeError):
    """Raised when model output still fails validation after max retry attempts."""


@dataclass(frozen=True)
class TemplateBundle:
    template_id: str
    version: str
    sha256: str
    text: str
    path: Path


def load_template(path: Path) -> TemplateBundle:
    """Load a versioned prompt template and compute its deterministic SHA-256 hash."""
    text = path.read_text(encoding="utf-8")
    match = META_RE.search(text)
    if not match:
        raise ValueError(f"Template metadata header missing in {path}")
    template_id, version = match.group(1), match.group(2)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return TemplateBundle(
        template_id=template_id,
        version=version,
        sha256=digest,
        text=text,
        path=path,
    )


def render_template(
    template_text: str,
    variables: dict[str, Any],
    *,
    escape_keys: frozenset[str] = DEFAULT_ESCAPE_KEYS,
) -> str:
    """Strictly render ${var} placeholders and XML-escape untrusted values."""
    required = sorted(set(PLACEHOLDER_RE.findall(template_text)))
    missing = [key for key in required if key not in variables or variables[key] is None]
    if missing:
        raise MissingTemplateVariableError(f"Missing required template variables: {', '.join(missing)}")

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        raw = str(variables[key])
        if key in escape_keys:
            return html.escape(raw, quote=True)
        return raw

    return PLACEHOLDER_RE.sub(replace, template_text)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _matches_type(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    raise ValueError(f"Unsupported schema type: {expected}")


def validate_against_schema(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate a JSON value against the subset of JSON Schema used by this task."""
    errors: list[str] = []
    expected_type = schema.get("type")
    if expected_type is not None:
        allowed_types = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(_matches_type(value, t) for t in allowed_types):
            errors.append(f"{path}: expected type {allowed_types}, got {type(value).__name__}")
            return errors

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value {value!r} not in enum {schema['enum']}")

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: length {len(value)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: length {len(value)} > maxLength {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{path}: value {value!r} does not match pattern {schema['pattern']!r}")

    if isinstance(value, list):
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: length {len(value)} > maxItems {schema['maxItems']}")
        item_schema = schema.get("items")
        if item_schema:
            for idx, item in enumerate(value):
                errors.extend(validate_against_schema(item, item_schema, f"{path}[{idx}]"))

    if isinstance(value, dict):
        required = schema.get("required", [])
        for key in required:
            if key not in value:
                errors.append(f"{path}: missing required property {key!r}")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extras = sorted(set(value.keys()) - set(properties.keys()))
            for key in extras:
                errors.append(f"{path}: unexpected property {key!r}")
        for key, prop_schema in properties.items():
            if key in value:
                errors.extend(validate_against_schema(value[key], prop_schema, f"{path}.{key}"))

    return errors


def validate_output(
    payload: Any,
    schema: dict[str, Any],
    *,
    expected_template_id: str,
    expected_template_version: str,
    source_texts: dict[str, str],
) -> list[str]:
    """Run schema validation followed by code-enforced business and grounding rules."""
    errors = validate_against_schema(payload, schema)
    if errors:
        return errors

    if payload["template_id"] != expected_template_id:
        errors.append(
            f"$.template_id: expected {expected_template_id!r}, got {payload['template_id']!r}"
        )
    if payload["template_version"] != expected_template_version:
        errors.append(
            f"$.template_version: expected {expected_template_version!r}, got {payload['template_version']!r}"
        )

    status = payload["status"]
    criteria = payload["acceptance_criteria"]
    abstention_reason = payload["abstention_reason"]

    if status in {"insufficient_evidence", "cannot_extract"}:
        if criteria:
            errors.append(f"$.acceptance_criteria: must be empty when status is {status!r}")
        if not abstention_reason or not abstention_reason.strip():
            errors.append(f"$.abstention_reason: non-empty reason required when status is {status!r}")
    else:
        if not criteria:
            errors.append(f"$.acceptance_criteria: at least 1 criterion required when status is {status!r}")
        if abstention_reason is not None:
            errors.append(f"$.abstention_reason: expected null when status is {status!r}")

    expected_ids = [f"AC-{i:02d}" for i in range(1, len(criteria) + 1)]
    actual_ids = [item["id"] for item in criteria]
    if actual_ids != expected_ids:
        errors.append(f"$.acceptance_criteria: expected sequential IDs {expected_ids}, got {actual_ids}")

    for idx, item in enumerate(criteria):
        ref = item["source_ref"]
        quote = item["evidence_quote"]
        if ref not in source_texts:
            errors.append(f"$.acceptance_criteria[{idx}].source_ref: unknown source_ref {ref!r}")
        elif quote not in source_texts[ref]:
            errors.append(
                f"$.acceptance_criteria[{idx}].evidence_quote: quote not found verbatim in {ref!r}"
            )

    return errors


def extract_with_retry(
    call_model: Callable[[str, str], str],
    system_prompt: str,
    user_prompt: str,
    *,
    validator: Callable[[Any], list[str]],
    max_retries: int = 2,
) -> tuple[dict[str, Any], int]:
    """Call model and re-prompt with exact validation errors up to max_retries times."""
    attempt_prompt = user_prompt
    last_errors: list[str] = []

    for attempt in range(1, max_retries + 2):
        raw_response = call_model(system_prompt, attempt_prompt)
        try:
            parsed = json.loads(raw_response)
        except json.JSONDecodeError as exc:
            last_errors = [f"Invalid JSON: {exc.msg} at line {exc.lineno}, column {exc.colno}"]
        else:
            last_errors = validator(parsed)
            if not last_errors:
                return parsed, attempt

        if attempt <= max_retries:
            error_block = "\n".join(f"- {err}" for err in last_errors)
            attempt_prompt = (
                f"{user_prompt}\n\n"
                "<validation_feedback>\n"
                "The previous response failed validation with these exact errors:\n"
                f"{error_block}\n"
                "Fix every listed error and return only the corrected JSON object.\n"
                "</validation_feedback>"
            )

    raise ValidationExhaustedError(
        f"Validation failed after {max_retries + 1} attempts: {'; '.join(last_errors)}"
    )


def build_prompt_for_case(case: dict[str, Any]) -> tuple[TemplateBundle, TemplateBundle, str]:
    system_bundle = load_template(PROMPTS_DIR / "system.xml")
    user_bundle = load_template(PROMPTS_DIR / "user_template.xml")
    rendered_user = render_template(
        user_bundle.text,
        {
            "template_id": system_bundle.template_id,
            "template_version": system_bundle.version,
            "target_audience": "Engineering leads, QA engineers, and automated CI schema validators",
            "max_criteria": 12,
            "context_ref": case["context_ref"],
            "context_documents": case["context_documents"],
            "spec_ref": case["spec_ref"],
            "input_specification": case["input_specification"],
        },
    )
    return system_bundle, user_bundle, rendered_user


def validate_all_samples() -> int:
    schema = load_json(SCHEMA_PATH)
    cases = load_json(CASES_PATH)
    system_bundle = load_template(PROMPTS_DIR / "system.xml")
    user_bundle = load_template(PROMPTS_DIR / "user_template.xml")

    print(
        f"Templates: {system_bundle.template_id}@{system_bundle.version} (sha256={system_bundle.sha256[:12]}), "
        f"{user_bundle.template_id}@{user_bundle.version} (sha256={user_bundle.sha256[:12]})"
    )
    print("-" * 78)

    valid_count = 0
    abstained_count = 0
    failed = False

    for case in cases:
        case_id = case["case_id"]
        sample_path = SAMPLE_OUTPUTS_DIR / f"{case_id}.json"
        if not sample_path.exists():
            print(f"[FAIL] {case_id}: missing sample output at {sample_path}")
            failed = True
            continue

        payload = load_json(sample_path)
        source_texts = {
            case["context_ref"]: case["context_documents"],
            case["spec_ref"]: case["input_specification"],
        }
        errors = validate_output(
            payload,
            schema,
            expected_template_id=system_bundle.template_id,
            expected_template_version=system_bundle.version,
            source_texts=source_texts,
        )
        if errors:
            failed = True
            print(f"[FAIL] {case_id}")
            for err in errors:
                print(f"       - {err}")
        else:
            valid_count += 1
            if payload["status"] in {"insufficient_evidence", "cannot_extract"}:
                abstained_count += 1
            print(
                f"[PASS] {case_id:<32} status={payload['status']:<21} "
                f"ac={len(payload['acceptance_criteria']):<2} "
                f"ambiguities={len(payload['ambiguities'])}"
            )

    total = len(cases)
    schema_rate = (valid_count / total * 100) if total else 0.0
    abstention_rate = (abstained_count / total * 100) if total else 0.0
    print("-" * 78)
    print(f"Schema & grounding valid: {valid_count}/{total} ({schema_rate:.1f}%)")
    print(f"Abstention rate:          {abstained_count}/{total} ({abstention_rate:.1f}%)")
    return 1 if failed else 0


def compare_prompt_versions() -> int:
    v1_text = (PROMPTS_DIR / "v1_baseline.txt").read_text(encoding="utf-8")
    v2_system = (PROMPTS_DIR / "system.xml").read_text(encoding="utf-8")
    v2_user = (PROMPTS_DIR / "user_template.xml").read_text(encoding="utf-8")
    v2_combined = v2_system + "\n" + v2_user

    checks = [
        ("XML separation tags", lambda t: "<context_documents>" in t and "<input_specification" in t),
        ("Constraint reasons (<reason>)", lambda t: "<reason>" in t),
        ("Explicit output contract", lambda t: "<output_contract>" in t),
        ("Escape hatch (insufficient_evidence)", lambda t: "insufficient_evidence" in t),
        ("Quote-first citations", lambda t: "evidence_quote" in t and "source_ref" in t),
        ("No shouted rules", lambda t: SHOUTED_RULE_RE.search(t) is None),
        (
            "Long context before question",
            lambda t: 0 <= t.find("<context_documents>") < t.find("<input_specification") < t.find("<task_question>"),
        ),
    ]

    print(f"{'Check':<38} {'v1_baseline':<13} {'v2_structured':<13}")
    print("-" * 66)
    for label, fn in checks:
        print(f"{label:<38} {'PASS' if fn(v1_text) else 'FAIL':<13} {'PASS' if fn(v2_combined) else 'FAIL':<13}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="P01 Instruction & context design helper CLI.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("validate", help="Validate all 5 sample outputs against schema and business rules.")
    subparsers.add_parser("compare", help="Compare v1 baseline vs v2 structured XML prompt checks.")

    render_parser = subparsers.add_parser("render", help="Render system + user XML prompts for a fixture case.")
    render_parser.add_argument("--case", required=True, help="Case ID from fixtures/cases.json.")

    args = parser.parse_args(argv)

    if args.command == "validate":
        return validate_all_samples()
    if args.command == "compare":
        return compare_prompt_versions()
    if args.command == "render":
        cases = load_json(CASES_PATH)
        match = next((c for c in cases if c["case_id"] == args.case), None)
        if not match:
            print(f"Unknown case_id: {args.case}", file=sys.stderr)
            return 2
        sys_b, usr_b, rendered = build_prompt_for_case(match)
        print(f"# system={sys_b.template_id}@{sys_b.version} sha256={sys_b.sha256}")
        print(f"# user={usr_b.template_id}@{usr_b.version} sha256={usr_b.sha256}")
        print(rendered)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
