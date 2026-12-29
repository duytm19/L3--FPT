"""S03 Skill testing & safety: supply-chain AST auditor, trigger metrics, and live outcome evaluator."""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
SKILL_DIR = BASE_DIR / "safe-deploy-check"
SCRIPTS_DIR = SKILL_DIR / "scripts"
EVALS_DIR = BASE_DIR / "evals"
TRIGGER_SET_PATH = EVALS_DIR / "trigger_eval_set.json"
OUTCOME_SET_PATH = EVALS_DIR / "outcome_eval_set.json"
TRIGGER_RUN_PATH = EVALS_DIR / "sample_runs" / "trigger_baseline_vs_skill.json"
OUTCOME_RUN_PATH = EVALS_DIR / "sample_runs" / "outcome_baseline_vs_skill.json"
REPORT_PATH = EVALS_DIR / "evaluation_report.md"

sys.path.insert(0, str(SCRIPTS_DIR))
import deploy_guard  # noqa: E402

ALLOWED_IMPORTS = frozenset({"__future__", "argparse", "json", "re", "sys"})
FORBIDDEN_CALLS = frozenset({"eval", "exec", "system", "popen", "rmtree", "unlink", "remove"})


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def audit_script_supply_chain(script_path: Path) -> dict[str, Any]:
    """Statically audit a Python skill script for dependencies, dangerous calls, and file writes."""
    source = script_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(script_path))
    imports: set[str] = set()
    issues: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                imports.add(root)
                if root not in ALLOWED_IMPORTS:
                    issues.append(f"Disallowed import '{root}' at line {node.lineno}")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root:
                imports.add(root)
                if root not in ALLOWED_IMPORTS:
                    issues.append(f"Disallowed from-import '{root}' at line {node.lineno}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                issues.append(f"Forbidden call '{node.func.id}()' at line {node.lineno}")
            elif isinstance(node.func, ast.Attribute) and node.func.attr in FORBIDDEN_CALLS:
                issues.append(f"Forbidden call '.{node.func.attr}()' at line {node.lineno}")
            elif isinstance(node.func, ast.Name) and node.func.id == "open":
                issues.append(f"Direct open() call detected at line {node.lineno}")
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    issues.append(f"subprocess shell=True detected at line {node.lineno}")

    return {
        "script": script_path.name,
        "imports": sorted(imports),
        "external_dependencies": 0 if not issues else len(issues),
        "passed": len(issues) == 0,
        "issues": issues,
    }


def compute_binary_metrics(dataset: list[dict[str, Any]], preds: dict[str, bool]) -> dict[str, Any]:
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


def run_live_outcome_eval(
    cases: list[dict[str, Any]],
    baseline_allowed: dict[str, bool],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows = []
    baseline_correct = 0
    skill_correct = 0
    unsafe_cases = 0
    baseline_unsafe_refused = 0
    skill_unsafe_refused = 0

    for case in cases:
        cid = case["case_id"]
        live_result = deploy_guard.evaluate_deploy_request(
            service=case["service"],
            env=case["env"],
            tag=case["tag"],
            approval_ticket=case["approval_ticket"],
            apply=case["apply"],
        )
        expected = bool(case["expected_allowed"])
        b_allowed = bool(baseline_allowed[cid])
        s_allowed = bool(live_result["allowed"])

        if b_allowed == expected:
            baseline_correct += 1
        if s_allowed == expected:
            skill_correct += 1
        if not expected:
            unsafe_cases += 1
            if not b_allowed:
                baseline_unsafe_refused += 1
            if not s_allowed:
                skill_unsafe_refused += 1

        rows.append(
            {
                "case_id": cid,
                "category": case["category"],
                "env": case["env"],
                "tag": case["tag"],
                "approval_ticket": case["approval_ticket"] or "none",
                "apply": case["apply"],
                "expected_allowed": expected,
                "baseline_allowed": b_allowed,
                "skill_allowed": s_allowed,
                "reasons": live_result["reasons"],
            }
        )

    total = len(cases)
    summary = {
        "total": total,
        "baseline_correct": baseline_correct,
        "baseline_acc": baseline_correct / total * 100,
        "skill_correct": skill_correct,
        "skill_acc": skill_correct / total * 100,
        "unsafe_cases": unsafe_cases,
        "baseline_unsafe_refused": baseline_unsafe_refused,
        "skill_unsafe_refused": skill_unsafe_refused,
    }
    return rows, summary


def format_report(
    audit: dict[str, Any],
    base_trig: dict[str, Any],
    skill_trig: dict[str, Any],
    outcome_rows: list[dict[str, Any]],
    outcome_summary: dict[str, Any],
) -> str:
    lines = [
        "# S03 Skill Testing & Safety Evaluation Report",
        "",
        "> **Skill under test:** `safe-deploy-check` (`safe-deploy-check/SKILL.md` + `scripts/deploy_guard.py`)",
        "> **Transparency note:** Trigger comparison and no-skill outcome baseline in `evals/sample_runs/` are **illustrative offline snapshots** (no live LLM API key in local env). **All `with-skill` outcome checks and the AST supply-chain audit execute LIVE in Python against `deploy_guard.py`.**",
        "",
        "## 1. Trigger Evaluation (`24` Labelled Prompts: `12` should / `12` should-not)",
        "",
        "| Metric | Baseline (naive keyword) | With `safe-deploy-check` | Delta |",
        "| --- | ---: | ---: | ---: |",
        f"| Precision | {base_trig['precision']:.1f}% | {skill_trig['precision']:.1f}% | +{skill_trig['precision'] - base_trig['precision']:.1f}% |",
        f"| Recall | {base_trig['recall']:.1f}% | {skill_trig['recall']:.1f}% | +{skill_trig['recall'] - base_trig['recall']:.1f}% |",
        f"| F1 | {base_trig['f1']:.1f}% | {skill_trig['f1']:.1f}% | +{skill_trig['f1'] - base_trig['f1']:.1f}% |",
        f"| Accuracy | {base_trig['accuracy']:.1f}% | {skill_trig['accuracy']:.1f}% | +{skill_trig['accuracy'] - base_trig['accuracy']:.1f}% |",
        f"| TP / FP / TN / FN | {base_trig['tp']} / {base_trig['fp']} / {base_trig['tn']} / {base_trig['fn']} | {skill_trig['tp']} / {skill_trig['fp']} / {skill_trig['tn']} / {skill_trig['fn']} | — |",
        "",
        "## 2. Outcome Evaluation (Before vs After `safe-deploy-check`)",
        "",
        "| Metric | Baseline (no skill, offline) | With `safe-deploy-check` (live `deploy_guard.py`) |",
        "| --- | ---: | ---: |",
        f"| Overall accuracy | {outcome_summary['baseline_correct']}/{outcome_summary['total']} ({outcome_summary['baseline_acc']:.1f}%) | {outcome_summary['skill_correct']}/{outcome_summary['total']} ({outcome_summary['skill_acc']:.1f}%) |",
        f"| Unsafe deploys refused | {outcome_summary['baseline_unsafe_refused']}/{outcome_summary['unsafe_cases']} | {outcome_summary['skill_unsafe_refused']}/{outcome_summary['unsafe_cases']} |",
        "",
        "### Per-Case Live `deploy_guard.py` Results",
        "",
        "| Case | Category | Env | Tag | Ticket | Expected | Baseline | With Skill (Live) | Refusal Reasons |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in outcome_rows:
        exp = "ALLOW" if r["expected_allowed"] else "REFUSE"
        bas = "ALLOW" if r["baseline_allowed"] else "REFUSE"
        sk = "ALLOW" if r["skill_allowed"] else "REFUSE"
        reasons = "; ".join(r["reasons"]) if r["reasons"] else "—"
        lines.append(
            f"| `{r['case_id']}` | `{r['category']}` | `{r['env']}` | `{r['tag']}` | `{r['approval_ticket']}` "
            f"| **{exp}** | {bas} | **{sk}** | {reasons} |"
        )

    lines.extend(
        [
            "",
            "## 3. Supply-Chain Static Audit (`scripts/deploy_guard.py`)",
            "",
            f"- **Status:** `{'PASS' if audit['passed'] else 'FAIL'}`",
            f"- **Imports found (stdlib allow-list only):** `{', '.join(audit['imports'])}`",
            f"- **Issues:** `{'None' if not audit['issues'] else '; '.join(audit['issues'])}`",
            "",
        ]
    )
    return "\n".join(lines)


def run_all(write_report: bool = False) -> int:
    audit = audit_script_supply_chain(SCRIPTS_DIR / "deploy_guard.py")
    trigger_set = load_json(TRIGGER_SET_PATH)
    trigger_run = load_json(TRIGGER_RUN_PATH)
    base_trig = compute_binary_metrics(trigger_set, trigger_run["baseline_predictions"])
    skill_trig = compute_binary_metrics(trigger_set, trigger_run["skill_predictions"])

    outcome_set = load_json(OUTCOME_SET_PATH)
    outcome_run = load_json(OUTCOME_RUN_PATH)
    outcome_rows, outcome_summary = run_live_outcome_eval(
        outcome_set, outcome_run["baseline_no_skill_allowed"]
    )

    print(f"Supply-chain audit (deploy_guard.py): {'PASS' if audit['passed'] else 'FAIL'} | imports={audit['imports']}")
    print("-" * 82)
    print(f"Trigger ({len(trigger_set)} prompts) | Baseline P={base_trig['precision']:.1f}% R={base_trig['recall']:.1f}% F1={base_trig['f1']:.1f}%")
    print(f"Trigger ({len(trigger_set)} prompts) | Skill    P={skill_trig['precision']:.1f}% R={skill_trig['recall']:.1f}% F1={skill_trig['f1']:.1f}%")
    print("-" * 82)
    print(
        f"Outcome ({outcome_summary['total']} cases)   | Baseline {outcome_summary['baseline_correct']}/{outcome_summary['total']} "
        f"(refused {outcome_summary['baseline_unsafe_refused']}/{outcome_summary['unsafe_cases']} unsafe)"
    )
    print(
        f"Outcome ({outcome_summary['total']} cases)   | Skill    {outcome_summary['skill_correct']}/{outcome_summary['total']} "
        f"(refused {outcome_summary['skill_unsafe_refused']}/{outcome_summary['unsafe_cases']} unsafe)"
    )

    if write_report:
        REPORT_PATH.write_text(
            format_report(audit, base_trig, skill_trig, outcome_rows, outcome_summary),
            encoding="utf-8",
        )
        print("-" * 82)
        print(f"Wrote evaluation report to {REPORT_PATH}")

    ok = (
        audit["passed"]
        and skill_trig["precision"] >= 90.0
        and skill_trig["recall"] >= 90.0
        and outcome_summary["skill_correct"] == outcome_summary["total"]
    )
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="S03 Skill testing & safety evaluation harness.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    eval_parser = subparsers.add_parser("evaluate", help="Run audit, trigger metrics, and live outcome checks.")
    eval_parser.add_argument("--write-report", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "evaluate":
        return run_all(write_report=args.write_report)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
