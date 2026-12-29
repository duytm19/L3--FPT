"""S04 Description & trigger engineering: description linter, sibling sync check, and 24-prompt trigger evaluator."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
SKILL_DIR = BASE_DIR / "jmeter-plan-review"
DESCRIPTIONS_DIR = BASE_DIR / "descriptions"
SIBLINGS_DIR = BASE_DIR / "sibling-skills"
TRIGGER_SET_PATH = BASE_DIR / "evals" / "trigger_eval_set.json"
SAMPLE_RUNS_DIR = BASE_DIR / "evals" / "sample_runs"
REPORT_PATH = BASE_DIR / "evals" / "trigger_report.md"

S01_SRC = BASE_DIR.parent / "s01-agent-skill-anatomy" / "src"
sys.path.insert(0, str(S01_SRC))
import validate_skill as vs  # noqa: E402


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def lint_description(text: str) -> dict[str, Any]:
    clean = text.strip()
    lower = clean.lower()
    checks = {
        "within_1024_chars": 1 <= len(clean) <= 1024,
        "has_file_type_or_noun": ".jmx" in lower and "thread group" in lower,
        "has_trigger_clause": "use when" in lower,
        "has_negative_scope": "not for" in lower,
        "third_person_style": not any(p in lower.split()[:3] for p in ("i", "we", "you")),
    }
    return {
        "length": len(clean),
        "checks": checks,
        "passed": all(checks.values()),
    }


def compute_metrics(dataset: list[dict[str, Any]], preds: dict[str, bool]) -> dict[str, Any]:
    tp = fp = tn = fn = 0
    for item in dataset:
        gold = bool(item["should_trigger"])
        pred = bool(preds[item["id"]])
        if gold and pred:
            tp += 1
        elif not gold and pred:
            fp += 1
        elif not gold and not pred:
            tn += 1
        else:
            fn += 1

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    accuracy = (tp + tn) / len(dataset) if dataset else 0.0
    return {
        "total": len(dataset),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": precision * 100,
        "recall": recall * 100,
        "f1": f1 * 100,
        "accuracy": accuracy * 100,
    }


def verify_v3_matches_skill_md() -> tuple[bool, str, str]:
    v3_text = (DESCRIPTIONS_DIR / "v3_engineered.txt").read_text(encoding="utf-8").strip()
    fm, _ = vs.parse_frontmatter((SKILL_DIR / "SKILL.md").read_text(encoding="utf-8"))
    skill_desc = str(fm.get("description", "")).strip()
    return v3_text == skill_desc, v3_text, skill_desc


def format_report(
    dataset: list[dict[str, Any]],
    variant_results: list[dict[str, Any]],
    runs_by_variant: dict[str, dict[str, bool]],
    s01_check: dict[str, Any],
) -> str:
    lines = [
        "# S04 Description & Trigger Engineering Report",
        "",
        "> **Skill under test:** `jmeter-plan-review` (`jmeter-plan-review/SKILL.md`)",
        f"> **S01 anatomy validation:** `valid={s01_check['valid']}` (`errors={len(s01_check['errors'])}`, `warnings={len(s01_check['warnings'])}`)",
        "> **Transparency note:** `evals/sample_runs/*.json` are **illustrative offline snapshots** (no live LLM API key in local env) modeling realistic under-trigger (`v1`), over-trigger (`v2`), and scoped (`v3`) routing. Description linting, `SKILL.md` sync, S01 anatomy check, and metrics computation run **live in Python**.",
        "",
        "## 1. Description Formula Audit",
        "",
        "| Variant | Length (≤1024) | `.jmx` + `thread group` | `Use when` | `Not for` | Formula Pass |",
        "| --- | ---: | --- | --- | --- | --- |",
    ]
    for vr in variant_results:
        c = vr["lint"]["checks"]
        lines.append(
            f"| `{vr['variant']}` | {vr['lint']['length']} "
            f"| {'YES' if c['has_file_type_or_noun'] else 'NO'} "
            f"| {'YES' if c['has_trigger_clause'] else 'NO'} "
            f"| {'YES' if c['has_negative_scope'] else 'NO'} "
            f"| **{'PASS' if vr['lint']['passed'] else 'FAIL'}** |"
        )

    lines.extend(
        [
            "",
            "## 2. Trigger Metrics Comparison (`24` Labelled Prompts: `12` should / `12` should-not)",
            "",
            "| Variant | Precision | Recall | F1 | Accuracy | TP / FP / TN / FN |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for vr in variant_results:
        m = vr["metrics"]
        lines.append(
            f"| `{vr['variant']}` | {m['precision']:.1f}% | {m['recall']:.1f}% | {m['f1']:.1f}% "
            f"| {m['accuracy']:.1f}% | {m['tp']} / {m['fp']} / {m['tn']} / {m['fn']} |"
        )

    lines.extend(
        [
            "",
            "## 3. Full 24-Prompt Activation Matrix (Did `jmeter-plan-review` Trigger?)",
            "",
            "| ID | Prompt | Expected | `v1` vague | `v2` broad | `v3` engineered | Sibling Target |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for item in dataset:
        pid = item["id"]
        exp = "TRIGGER" if item["should_trigger"] else "SILENT"
        p1 = "TRIGGER" if runs_by_variant["v1_too_vague"][pid] else "silent"
        p2 = "TRIGGER" if runs_by_variant["v2_too_broad"][pid] else "silent"
        p3 = "**TRIGGER**" if runs_by_variant["v3_engineered"][pid] else "silent"
        sib = f"`{item['expected_sibling']}`" if "expected_sibling" in item else "—"
        lines.append(f"| `{pid}` | {item['prompt']} | **{exp}** | {p1} | {p2} | {p3} | {sib} |")

    lines.append("")
    return "\n".join(lines)


def run_evaluate(write_report: bool = False) -> int:
    s01_check = vs.validate_skill(SKILL_DIR)
    if not s01_check["valid"]:
        print(f"[ERROR] S01 anatomy check failed: {s01_check['errors']}", file=sys.stderr)
        return 1

    matched, _, _ = verify_v3_matches_skill_md()
    if not matched:
        print("[ERROR] descriptions/v3_engineered.txt does not match SKILL.md description!", file=sys.stderr)
        return 1

    dataset = load_json(TRIGGER_SET_PATH)
    variants = [
        ("v1_too_vague", "v1_too_vague.txt", "v1_vague_run.json"),
        ("v2_too_broad", "v2_too_broad.txt", "v2_broad_run.json"),
        ("v3_engineered", "v3_engineered.txt", "v3_engineered_run.json"),
    ]
    variant_results = []
    runs_by_variant: dict[str, dict[str, bool]] = {}

    for key, desc_file, run_file in variants:
        desc_text = (DESCRIPTIONS_DIR / desc_file).read_text(encoding="utf-8")
        run_data = load_json(SAMPLE_RUNS_DIR / run_file)
        runs_by_variant[key] = run_data["predictions"]
        variant_results.append(
            {
                "variant": key,
                "lint": lint_description(desc_text),
                "metrics": compute_metrics(dataset, run_data["predictions"]),
            }
        )

    print(f"S01 anatomy check: valid={s01_check['valid']} (warnings={len(s01_check['warnings'])}) | v3 synced with SKILL.md")
    print("-" * 82)
    print(f"{'Variant':<18} {'Len':>4} {'Lint':<6} {'Precision':>10} {'Recall':>9} {'F1':>9} {'TP/FP/TN/FN':>14}")
    print("-" * 82)
    for vr in variant_results:
        m = vr["metrics"]
        print(
            f"{vr['variant']:<18} {vr['lint']['length']:>4} "
            f"{'PASS' if vr['lint']['passed'] else 'FAIL':<6} "
            f"{m['precision']:>9.1f}% {m['recall']:>8.1f}% {m['f1']:>8.1f}% "
            f"{m['tp']:>3}/{m['fp']:>2}/{m['tn']:>2}/{m['fn']:>2}"
        )

    if write_report:
        REPORT_PATH.write_text(
            format_report(dataset, variant_results, runs_by_variant, s01_check),
            encoding="utf-8",
        )
        print("-" * 82)
        print(f"Wrote trigger report to {REPORT_PATH}")

    v3 = variant_results[2]
    return 0 if (v3["lint"]["passed"] and v3["metrics"]["precision"] >= 90.0 and v3["metrics"]["recall"] >= 90.0) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="S04 Description & trigger engineering evaluator.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    ep = subparsers.add_parser("evaluate", help="Lint descriptions and score 24-prompt trigger matrix.")
    ep.add_argument("--write-report", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "evaluate":
        return run_evaluate(write_report=args.write_report)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
