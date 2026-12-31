"""A08 Observability & failure modes: trace validator, taxonomy aggregator, alert checker, and eval-case generator."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
TRACES_PATH = BASE_DIR / "traces" / "sample_traces.json"
REPORT_PATH = BASE_DIR / "traces" / "failure_report.md"
DERIVED_EVALS_PATH = BASE_DIR / "evals" / "derived_regression_cases.json"

REQUIRED_TRACE_FIELDS = ("trace_id", "model_id", "prompt_version", "stop_reason", "latency_ms", "tokens_total", "spans")
REQUIRED_SPAN_FIELDS = ("span_id", "tool", "args", "result_bytes", "latency_ms", "tokens")

REMEDIATIONS = {
    "loop_no_progress": "Include explicit line numbers & file hash in read_file output; enforce repeat_limit=3.",
    "hallucinated_tool_or_arg": "Enable strict tool schemas and return actionable is_error fix_hint.",
    "permission_denial": "Verify read-only prompt instructions align with host allow/ask/deny policy; never retry auth errors.",
    "budget_exhaustion": "Delegate large log reads to isolated log-investigator subagent and compact at 75% window.",
}


def load_traces(path: Path = TRACES_PATH) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_traces(traces: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    seen_ids: set[str] = set()
    for idx, tr in enumerate(traces):
        tid = tr.get("trace_id", f"index:{idx}")
        if tid in seen_ids:
            errors.append(f"Duplicate trace_id: {tid}")
        seen_ids.add(tid)
        for field in REQUIRED_TRACE_FIELDS:
            if field not in tr:
                errors.append(f"{tid}: missing required field '{field}'")
        for sp in tr.get("spans", []):
            for sfield in REQUIRED_SPAN_FIELDS:
                if sfield not in sp:
                    errors.append(f"{tid}/{sp.get('span_id', '?')}: missing span field '{sfield}'")
    return errors


def analyze_traces(traces: list[dict[str, Any]]) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    examples: dict[str, dict[str, Any]] = {}
    for tr in traces:
        fc = tr.get("failure_class")
        if fc:
            counts[fc] += 1
            examples.setdefault(fc, tr)

    total = len(traces)
    failed = sum(counts.values())
    loop_rate = counts["loop_no_progress"] / total * 100 if total else 0.0
    budget_rate = counts["budget_exhaustion"] / total * 100 if total else 0.0

    alerts: list[str] = []
    if loop_rate >= 10.0:
        alerts.append(f"ALERT: loop_no_progress rate {loop_rate:.1f}% >= 10% threshold")
    if budget_rate >= 10.0:
        alerts.append(f"ALERT: budget_exhaustion rate {budget_rate:.1f}% >= 10% threshold")

    derived_evals = []
    for idx, (fc, tr) in enumerate(sorted(examples.items()), start=1):
        derived_evals.append(
            {
                "eval_id": f"REG-OBS-{idx:02d}",
                "source_trace_id": tr["trace_id"],
                "failure_class": fc,
                "expected_guard": REMEDIATIONS.get(fc, "Add targeted regression assertion."),
                "original_stop_reason": tr["stop_reason"],
                "scenario": tr.get("notes", f"Prevent recurrence of {fc}"),
            }
        )

    return {
        "total_runs": total,
        "failed_runs": failed,
        "avg_latency_ms": round(sum(t["latency_ms"] for t in traces) / total) if total else 0,
        "avg_tokens": round(sum(t["tokens_total"] for t in traces) / total) if total else 0,
        "failure_counts": dict(sorted(counts.items())),
        "alerts": alerts,
        "derived_evals": derived_evals,
    }


def format_report(analysis: dict[str, Any]) -> str:
    lines = [
        "# A08 Agent Observability & Failure Taxonomy Report",
        "",
        f"- **Runs analyzed:** `{analysis['total_runs']}` | **Failed runs:** `{analysis['failed_runs']}` | **Avg latency:** `{analysis['avg_latency_ms']} ms` | **Avg tokens:** `{analysis['avg_tokens']}`",
        "",
        "## 1. Failure Taxonomy & Derived Regression Evals",
        "",
        "| Failure Class | Count | Source Trace | Derived Eval ID | Remediation |",
        "| --- | ---: | --- | --- | --- |",
    ]
    for ev in analysis["derived_evals"]:
        fc = ev["failure_class"]
        lines.append(
            f"| `{fc}` | {analysis['failure_counts'][fc]} | `{ev['source_trace_id']}` | `{ev['eval_id']}` | {ev['expected_guard']} |"
        )
    lines.extend(["", "## 2. Active Monitoring Alerts", ""])
    if not analysis["alerts"]:
        lines.append("- None.")
    else:
        for alert in analysis["alerts"]:
            lines.append(f"- **{alert}**")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A08 observability analyzer.")
    parser.add_argument("--write-artifacts", action="store_true")
    args = parser.parse_args(argv)

    traces = load_traces()
    errs = validate_traces(traces)
    if errs:
        print(json.dumps({"valid": False, "errors": errs}, indent=2))
        return 1

    analysis = analyze_traces(traces)
    print(json.dumps(analysis, indent=2))
    if args.write_artifacts:
        DERIVED_EVALS_PATH.parent.mkdir(parents=True, exist_ok=True)
        DERIVED_EVALS_PATH.write_text(json.dumps(analysis["derived_evals"], indent=2) + "\n", encoding="utf-8")
        REPORT_PATH.write_text(format_report(analysis), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
