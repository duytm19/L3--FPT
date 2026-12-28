"""P02 Few-shot examples: strict XML prompt loader, holdout lock & leakage checker, and evaluation harness."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
PROMPTS_DIR = BASE_DIR / "prompts"
SCHEMA_PATH = BASE_DIR / "schemas" / "bug_triage.schema.json"
EXAMPLES_PATH = BASE_DIR / "fixtures" / "examples.json"
HOLDOUT_PATH = BASE_DIR / "fixtures" / "holdout.json"
HOLDOUT_LOCK_PATH = BASE_DIR / "fixtures" / "holdout.lock.json"
SAMPLE_RUNS_DIR = BASE_DIR / "evals" / "sample_runs"
REPORT_PATH = BASE_DIR / "evals" / "comparison_report.md"

PLACEHOLDER_RE = re.compile(r"\$\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
META_RE = re.compile(r"template_id:\s*([^\s|]+)\s*\|\s*version:\s*([^\s>]+)")
EXAMPLE_BLOCK_RE = re.compile(
    r'<example id="([^"]+)" focus="([^"]+)">\s*'
    r'<input ref="([^"]+)">(.*?)</input>\s*'
    r"<output>(.*?)</output>\s*</example>",
    re.DOTALL,
)

CATEGORIES = [
    "backend_crash",
    "security",
    "ui_ux",
    "performance",
    "data_integrity",
    "needs_triage",
]

CATEGORY_TO_TEAM = {
    "backend_crash": "platform-backend",
    "security": "security-ops",
    "ui_ux": "frontend-ui",
    "performance": "performance-sre",
    "data_integrity": "data-eng",
    "needs_triage": "product-triage",
}

DEFAULT_ESCAPE_KEYS = frozenset({"report_id", "bug_report"})


class MissingTemplateVariableError(ValueError):
    """Raised when a required placeholder variable is missing or None."""


@dataclass(frozen=True)
class TemplateBundle:
    template_id: str
    version: str
    sha256: str
    text: str
    path: Path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_template(path: Path) -> TemplateBundle:
    text = path.read_text(encoding="utf-8")
    match = META_RE.search(text)
    if not match:
        raise ValueError(f"Template metadata header missing in {path}")
    return TemplateBundle(
        template_id=match.group(1),
        version=match.group(2),
        sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        text=text,
        path=path,
    )


def render_template(
    template_text: str,
    variables: dict[str, Any],
    *,
    escape_keys: frozenset[str] = DEFAULT_ESCAPE_KEYS,
) -> str:
    required = sorted(set(PLACEHOLDER_RE.findall(template_text)))
    missing = [key for key in required if key not in variables or variables[key] is None]
    if missing:
        raise MissingTemplateVariableError(f"Missing required template variables: {', '.join(missing)}")

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        raw = str(variables[key])
        return html.escape(raw, quote=True) if key in escape_keys else raw

    return PLACEHOLDER_RE.sub(replace, template_text)


def extract_examples_from_template(template_text: str) -> list[dict[str, str]]:
    items = []
    for match in EXAMPLE_BLOCK_RE.finditer(template_text):
        items.append(
            {
                "example_id": match.group(1),
                "focus": match.group(2),
                "report_id": match.group(3),
                "input": match.group(4).strip(),
                "output_raw": match.group(5).strip(),
            }
        )
    return items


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
    errors: list[str] = []
    expected_type = schema.get("type")
    if expected_type is not None:
        allowed = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(_matches_type(value, t) for t in allowed):
            errors.append(f"{path}: expected type {allowed}, got {type(value).__name__}")
            return errors

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value {value!r} not in enum {schema['enum']}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")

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
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required property {key!r}")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in sorted(set(value.keys()) - set(properties.keys())):
                errors.append(f"{path}: unexpected property {key!r}")
        for key, prop_schema in properties.items():
            if key in value:
                errors.extend(validate_against_schema(value[key], prop_schema, f"{path}.{key}"))

    return errors


def validate_prediction(
    payload: Any,
    schema: dict[str, Any],
    *,
    expected_template_id: str,
    expected_template_version: str,
    expected_report_id: str,
    source_text: str,
) -> list[str]:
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
    if payload["report_id"] != expected_report_id:
        errors.append(
            f"$.report_id: expected {expected_report_id!r}, got {payload['report_id']!r}"
        )

    category = payload["category"]
    expected_team = CATEGORY_TO_TEAM[category]
    if payload["triage_team"] != expected_team:
        errors.append(
            f"$.triage_team: category {category!r} must route to {expected_team!r}, got {payload['triage_team']!r}"
        )

    if category == "needs_triage":
        if payload["severity"] != "unknown":
            errors.append("$.severity: must be 'unknown' when category is 'needs_triage'")
        if not payload["missing_information"]:
            errors.append("$.missing_information: must be non-empty when category is 'needs_triage'")

    if payload["evidence_quote"] not in source_text:
        errors.append("$.evidence_quote: quote not found verbatim in bug_report")

    return errors


def write_holdout_lock() -> dict[str, Any]:
    holdout = load_json(HOLDOUT_PATH)
    lock = {
        "holdout_file": "fixtures/holdout.json",
        "sha256": sha256_file(HOLDOUT_PATH),
        "case_count": len(holdout),
        "report_ids": [item["report_id"] for item in holdout],
    }
    HOLDOUT_LOCK_PATH.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    return lock


def verify_holdout_lock() -> list[str]:
    if not HOLDOUT_LOCK_PATH.exists():
        return [f"Missing holdout lock file: {HOLDOUT_LOCK_PATH}"]
    lock = load_json(HOLDOUT_LOCK_PATH)
    actual_hash = sha256_file(HOLDOUT_PATH)
    errors: list[str] = []
    if actual_hash != lock.get("sha256"):
        errors.append(
            f"Holdout hash mismatch! lock={lock.get('sha256')}, actual={actual_hash}"
        )
    return errors


def check_no_leakage(examples: list[dict[str, Any]], holdout: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    example_texts = {item["input"].strip().lower() for item in examples}
    example_ids = {item["report_id"] for item in examples}
    for case in holdout:
        if case["report_id"] in example_ids:
            errors.append(f"Leakage: report_id {case['report_id']} appears in both examples and holdout")
        if case["text"].strip().lower() in example_texts:
            errors.append(f"Leakage: holdout text {case['report_id']} duplicates a few-shot example")
    return errors


def validate_embedded_examples(template_path: Path, schema: dict[str, Any]) -> list[str]:
    bundle = load_template(template_path)
    examples = extract_examples_from_template(bundle.text)
    errors: list[str] = []
    for ex in examples:
        try:
            parsed = json.loads(ex["output_raw"])
        except json.JSONDecodeError as exc:
            errors.append(f"{template_path.name} {ex['example_id']}: invalid JSON ({exc.msg})")
            continue
        errs = validate_prediction(
            parsed,
            schema,
            expected_template_id=bundle.template_id,
            expected_template_version=bundle.version,
            expected_report_id=ex["report_id"],
            source_text=ex["input"],
        )
        for err in errs:
            errors.append(f"{template_path.name} {ex['example_id']}: {err}")
    return errors


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / 4)


def compute_macro_f1(pairs: list[tuple[str, str]]) -> float:
    gold_labels = sorted({gold for gold, _ in pairs})
    if not gold_labels:
        return 0.0
    f1s: list[float] = []
    for label in gold_labels:
        tp = sum(1 for g, p in pairs if g == label and p == label)
        fp = sum(1 for g, p in pairs if g != label and p == label)
        fn = sum(1 for g, p in pairs if g == label and p != label)
        denom = (2 * tp) + fp + fn
        f1s.append((2 * tp / denom) if denom else 0.0)
    return sum(f1s) / len(f1s)


def evaluate_run(
    run_data: dict[str, Any],
    *,
    template_bundle: TemplateBundle,
    system_bundle: TemplateBundle,
    holdout: list[dict[str, Any]],
    schema: dict[str, Any],
) -> dict[str, Any]:
    by_id = {item["report_id"]: item for item in run_data["predictions"]}
    total = len(holdout)
    schema_valid = 0
    cat_correct = 0
    sev_correct = 0
    exact_match = 0
    abstention_gold = 0
    abstention_correct = 0
    pairs: list[tuple[str, str]] = []
    confusion: dict[str, Counter[str]] = {c: Counter() for c in CATEGORIES}
    failures: list[str] = []
    token_estimates: list[int] = []

    for case in holdout:
        rid = case["report_id"]
        rendered_user = render_template(
            template_bundle.text,
            {
                "template_id": template_bundle.template_id,
                "template_version": template_bundle.version,
                "report_id": rid,
                "bug_report": case["text"],
            },
        )
        token_estimates.append(estimate_tokens(system_bundle.text + "\n" + rendered_user))

        pred_entry = by_id.get(rid)
        if not pred_entry:
            failures.append(f"{rid}: missing prediction")
            pairs.append((case["gold_category"], "INVALID"))
            confusion[case["gold_category"]]["INVALID"] += 1
            continue

        raw = pred_entry["raw"]
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            failures.append(f"{rid}: JSON parse failed ({exc.msg})")
            pairs.append((case["gold_category"], "INVALID"))
            confusion[case["gold_category"]]["INVALID"] += 1
            continue

        errs = validate_prediction(
            parsed,
            schema,
            expected_template_id=template_bundle.template_id,
            expected_template_version=template_bundle.version,
            expected_report_id=rid,
            source_text=case["text"],
        )
        if errs:
            failures.append(f"{rid}: {'; '.join(errs)}")
        else:
            schema_valid += 1

        pred_cat = parsed.get("category", "INVALID")
        pred_sev = parsed.get("severity", "INVALID")
        pred_team = parsed.get("triage_team", "INVALID")
        pairs.append((case["gold_category"], pred_cat))
        confusion[case["gold_category"]][pred_cat] += 1

        c_ok = pred_cat == case["gold_category"]
        s_ok = pred_sev == case["gold_severity"]
        t_ok = pred_team == case["gold_triage_team"]
        if c_ok:
            cat_correct += 1
        if s_ok:
            sev_correct += 1
        if c_ok and s_ok and t_ok:
            exact_match += 1

        if case["gold_category"] == "needs_triage":
            abstention_gold += 1
            if pred_cat == "needs_triage":
                abstention_correct += 1

    return {
        "template_id": template_bundle.template_id,
        "version": template_bundle.version,
        "sha256_short": template_bundle.sha256[:12],
        "shot_count": len(extract_examples_from_template(template_bundle.text)),
        "runner_mode": run_data.get("runner_mode", "unknown"),
        "model": run_data.get("model", "unknown"),
        "total": total,
        "schema_valid": schema_valid,
        "schema_valid_rate": schema_valid / total * 100,
        "cat_correct": cat_correct,
        "category_accuracy": cat_correct / total * 100,
        "sev_correct": sev_correct,
        "severity_accuracy": sev_correct / total * 100,
        "exact_match": exact_match,
        "exact_match_rate": exact_match / total * 100,
        "macro_f1": compute_macro_f1(pairs) * 100,
        "abstention_correct": abstention_correct,
        "abstention_gold": abstention_gold,
        "abstention_recall": (abstention_correct / abstention_gold * 100) if abstention_gold else 0.0,
        "avg_input_tokens_est": round(sum(token_estimates) / len(token_estimates)),
        "confusion": confusion,
        "failures": failures,
    }


def format_markdown_report(results: list[dict[str, Any]], holdout_hash: str) -> str:
    runner_modes = sorted({r["runner_mode"] for r in results})
    lines = [
        "# P02 Holdout Evaluation Comparison Report",
        "",
        f"> **Holdout lock SHA-256:** `{holdout_hash}` ({results[0]['total']} unchanged holdout cases)",
        f"> **Runner mode:** `{', '.join(runner_modes)}`",
        "> **Transparency note:** Because no live LLM API key is configured in the local environment, the bundled `evals/sample_runs/*.json` files are **illustrative offline snapshots** demonstrating typical zero-shot vs few-shot failure modes. Re-run `eval_runner.py compare --runs <your_live_dir>` with real model outputs to measure live production accuracy.",
        "",
        "## Version Comparison",
        "",
        "| Version | Shots | Schema & Grounding Valid | Category Acc | Severity Acc | Full Exact Match | Macro-F1 | Abstention Recall (`needs_triage`) | Est. Input Tokens/Call |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in results:
        lines.append(
            f"| `{r['template_id']}@{r['version']}` (`{r['sha256_short']}`) "
            f"| {r['shot_count']} "
            f"| {r['schema_valid']}/{r['total']} ({r['schema_valid_rate']:.1f}%) "
            f"| {r['cat_correct']}/{r['total']} ({r['category_accuracy']:.1f}%) "
            f"| {r['sev_correct']}/{r['total']} ({r['severity_accuracy']:.1f}%) "
            f"| {r['exact_match']}/{r['total']} ({r['exact_match_rate']:.1f}%) "
            f"| {r['macro_f1']:.1f}% "
            f"| {r['abstention_correct']}/{r['abstention_gold']} ({r['abstention_recall']:.1f}%) "
            f"| ~{r['avg_input_tokens_est']} |"
        )

    lines.extend(["", "## Validation & Format Errors", ""])
    for r in results:
        lines.append(f"### `{r['template_id']}@{r['version']}`")
        if not r["failures"]:
            lines.append("- None (100% strict JSON, schema, business-rule, and quote-grounding valid).")
        else:
            for item in r["failures"]:
                lines.append(f"- {item}")
        lines.append("")

    lines.append("## Category Confusion Matrices (rows = gold, cols = predicted)")
    for r in results:
        all_cols = CATEGORIES + (
            ["INVALID"] if any(r["confusion"][g]["INVALID"] > 0 for g in CATEGORIES) else []
        )
        lines.extend(
            [
                "",
                f"### `{r['template_id']}@{r['version']}` ({r['shot_count']} shots)",
                "",
                "| Gold \\\\ Pred | " + " | ".join(f"`{c}`" for c in all_cols) + " |",
                "| --- | " + " | ".join("---:" for _ in all_cols) + " |",
            ]
        )
        for gold in CATEGORIES:
            counts = [str(r["confusion"][gold][col]) for col in all_cols]
            lines.append(f"| `{gold}` | " + " | ".join(counts) + " |")

    lines.append("")
    return "\n".join(lines)


def run_compare(runs_dir: Path, write_report: bool = False) -> int:
    schema = load_json(SCHEMA_PATH)
    examples = load_json(EXAMPLES_PATH)
    holdout = load_json(HOLDOUT_PATH)
    system_bundle = load_template(PROMPTS_DIR / "system.xml")

    lock_errors = verify_holdout_lock()
    leakage_errors = check_no_leakage(examples, holdout)
    if lock_errors or leakage_errors:
        for err in lock_errors + leakage_errors:
            print(f"[ERROR] {err}", file=sys.stderr)
        return 1

    variants = [
        ("v0_zero_shot.xml", "v0_zero_shot.json"),
        ("v1_few_shot_3.xml", "v1_few_shot_3.json"),
        ("v2_few_shot_5.xml", "v2_few_shot_5.json"),
    ]
    results = []
    for template_file, run_file in variants:
        template_path = PROMPTS_DIR / template_file
        ex_errors = validate_embedded_examples(template_path, schema)
        if ex_errors:
            for err in ex_errors:
                print(f"[ERROR] {err}", file=sys.stderr)
            return 1
        tpl = load_template(template_path)
        run_data = load_json(runs_dir / run_file)
        results.append(
            evaluate_run(
                run_data,
                template_bundle=tpl,
                system_bundle=system_bundle,
                holdout=holdout,
                schema=schema,
            )
        )

    holdout_hash = sha256_file(HOLDOUT_PATH)
    print(f"Holdout SHA-256 verified: {holdout_hash[:12]} ({len(holdout)} cases, 0 leakage)")
    print("-" * 92)
    print(
        f"{'Version':<36} {'Shots':>5} {'Valid':>10} {'CatAcc':>9} {'SevAcc':>9} {'Exact':>9} {'~Tok':>6}"
    )
    print("-" * 92)
    for r in results:
        print(
            f"{r['template_id'] + '@' + r['version']:<36} "
            f"{r['shot_count']:>5} "
            f"{r['schema_valid_rate']:>9.1f}% "
            f"{r['category_accuracy']:>8.1f}% "
            f"{r['severity_accuracy']:>8.1f}% "
            f"{r['exact_match_rate']:>8.1f}% "
            f"{r['avg_input_tokens_est']:>6}"
        )

    if write_report:
        REPORT_PATH.write_text(format_markdown_report(results, holdout_hash), encoding="utf-8")
        print("-" * 92)
        print(f"Wrote comparison report to {REPORT_PATH}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="P02 Few-shot examples evaluation harness.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("lock-holdout", help="Write SHA-256 lock file for fixtures/holdout.json.")

    cmp_parser = subparsers.add_parser("compare", help="Verify examples/holdout and compare prompt versions.")
    cmp_parser.add_argument("--runs", type=Path, default=SAMPLE_RUNS_DIR, help="Directory with run JSON files.")
    cmp_parser.add_argument("--write-report", action="store_true", help="Write evals/comparison_report.md.")

    render_parser = subparsers.add_parser("render", help="Render a prompt version for a holdout case.")
    render_parser.add_argument(
        "--variant",
        choices=["v0_zero_shot", "v1_few_shot_3", "v2_few_shot_5"],
        default="v2_few_shot_5",
    )
    render_parser.add_argument("--report-id", required=True)

    args = parser.parse_args(argv)
    if args.command == "lock-holdout":
        lock = write_holdout_lock()
        print(f"Locked {lock['holdout_file']} ({lock['case_count']} cases): {lock['sha256']}")
        return 0
    if args.command == "compare":
        return run_compare(args.runs, write_report=args.write_report)
    if args.command == "render":
        holdout = load_json(HOLDOUT_PATH)
        case = next((c for c in holdout if c["report_id"] == args.report_id), None)
        if not case:
            print(f"Unknown report_id: {args.report_id}", file=sys.stderr)
            return 2
        tpl = load_template(PROMPTS_DIR / f"{args.variant}.xml")
        rendered = render_template(
            tpl.text,
            {
                "template_id": tpl.template_id,
                "template_version": tpl.version,
                "report_id": case["report_id"],
                "bug_report": case["text"],
            },
        )
        print(f"# template={tpl.template_id}@{tpl.version} sha256={tpl.sha256}")
        print(rendered)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
