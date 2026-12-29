"""S07 Skill distribution & lifecycle: automated governance and release-gate validator."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
SKILL_DIR = BASE_DIR / "api-contract-testing"
REGISTRY_PATH = BASE_DIR / "registry" / "skills-registry.json"
EVAL_PATH = BASE_DIR / "releases" / "v1.2.0" / "eval_comparison.json"
REPORT_PATH = BASE_DIR / "releases" / "v1.2.0" / "release_report.md"

S01_SRC = BASE_DIR.parent / "s01-agent-skill-anatomy" / "src"
sys.path.insert(0, str(S01_SRC))
import validate_skill as vs  # noqa: E402

SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def compute_metrics(prompts: list[dict[str, Any]], pred_key: str) -> dict[str, Any]:
    tp = fp = tn = fn = 0
    for item in prompts:
        gold = bool(item["should_trigger"])
        pred = bool(item[pred_key])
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
    return {
        "total": len(prompts),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": precision * 100,
        "recall": recall * 100,
        "f1": f1 * 100,
    }


def check_release_gate(
    *,
    skill_dir: Path = SKILL_DIR,
    registry_path: Path = REGISTRY_PATH,
    eval_path: Path = EVAL_PATH,
    min_precision: float = 90.0,
    min_recall: float = 90.0,
) -> dict[str, Any]:
    errors: list[str] = []

    # 1. S01 skill anatomy
    s01 = vs.validate_skill(skill_dir)
    errors.extend(f"S01: {e}" for e in s01["errors"])
    if not s01["valid"]:
        return {"passed": False, "errors": errors, "s01": s01}

    fm, _ = vs.parse_frontmatter((skill_dir / "SKILL.md").read_text(encoding="utf-8"))
    meta = fm.get("metadata", {}) if isinstance(fm.get("metadata"), dict) else {}
    owner = str(meta.get("owner", "")).strip()
    version = str(meta.get("version", "")).strip()

    if not owner:
        errors.append("metadata.owner is required for governed skills.")
    if not SEMVER_RE.match(version):
        errors.append(f"metadata.version '{version}' must follow semver MAJOR.MINOR.PATCH.")

    # 2. Required governance files
    for fname in ("CHANGELOG.md", "DEPRECATION.md", "CODEOWNERS"):
        if not (skill_dir / fname).is_file():
            errors.append(f"Missing required governance file: {fname}")

    if (skill_dir / "CODEOWNERS").is_file() and owner:
        codeowners = (skill_dir / "CODEOWNERS").read_text(encoding="utf-8")
        if f"@{owner}" not in codeowners:
            errors.append(f"CODEOWNERS does not include owner '@{owner}'.")

    if (skill_dir / "CHANGELOG.md").is_file() and version:
        changelog = (skill_dir / "CHANGELOG.md").read_text(encoding="utf-8")
        if f"## [{version}]" not in changelog:
            errors.append(f"CHANGELOG.md missing section header '## [{version}]'.")

    # 3. Registry & deprecation lifecycle check
    registry = load_json(registry_path)
    if registry.get("skill_name") != fm.get("name"):
        errors.append("registry.skill_name does not match SKILL.md name.")
    if registry.get("owner") != owner:
        errors.append("registry.owner does not match metadata.owner.")

    versions = registry.get("versions", [])
    active_entries = [v for v in versions if v.get("status") == "active"]
    if len(active_entries) != 1 or active_entries[0].get("version") != version:
        errors.append(f"Registry must contain exactly one active entry matching version '{version}'.")

    for entry in versions:
        if entry.get("status") == "deprecated":
            for req_key in ("deprecated_on", "sunset_date", "replaced_by", "reason"):
                if not entry.get(req_key):
                    errors.append(f"Deprecated version {entry.get('version')} missing '{req_key}'.")
            if entry.get("sunset_date") and not DATE_RE.match(str(entry["sunset_date"])):
                errors.append(f"Deprecated version {entry.get('version')} has invalid sunset_date.")

    # 4. Release evaluation gate
    eval_data = load_json(eval_path)
    prompts = eval_data.get("prompts", [])
    if len(prompts) < 20:
        errors.append(f"Release eval set must contain at least 20 prompts, found {len(prompts)}.")
    prev_m = compute_metrics(prompts, "v1_1_pred")
    curr_m = compute_metrics(prompts, "v1_2_pred")

    if curr_m["precision"] < min_precision:
        errors.append(f"v{version} precision {curr_m['precision']:.1f}% < threshold {min_precision:.1f}%.")
    if curr_m["recall"] < min_recall:
        errors.append(f"v{version} recall {curr_m['recall']:.1f}% < threshold {min_recall:.1f}%.")
    if curr_m["precision"] <= prev_m["precision"] and curr_m["recall"] <= prev_m["recall"]:
        errors.append("New release shows no precision or recall improvement over previous version.")

    return {
        "passed": len(errors) == 0,
        "skill_name": fm.get("name"),
        "owner": owner,
        "active_version": version,
        "deprecated_versions": [v["version"] for v in versions if v.get("status") == "deprecated"],
        "previous_metrics": prev_m,
        "current_metrics": curr_m,
        "runner_mode": eval_data.get("runner_mode", "unknown"),
        "s01_warnings": s01["warnings"],
        "errors": errors,
    }


def format_release_report(gate: dict[str, Any]) -> str:
    pm = gate["previous_metrics"]
    cm = gate["current_metrics"]
    lines = [
        f"# Release Evaluation Report — `{gate['skill_name']}@{gate['active_version']}`",
        "",
        f"> **Owner:** `@{gate['owner']}` | **Gate status:** `{'PASS' if gate['passed'] else 'FAIL'}`",
        f"> **Deprecated versions:** `{', '.join(gate['deprecated_versions']) or 'none'}`",
        f"> **Runner mode:** `{gate['runner_mode']}` (illustrative offline snapshot for trigger predictions; governance gate checks run **live in Python**).",
        "",
        "## Trigger Evaluation Comparison (`20` Labelled Prompts)",
        "",
        "| Version | Precision | Recall | F1 | TP / FP / TN / FN | Status |",
        "| --- | ---: | ---: | ---: | --- | --- |",
        f"| `v1.1.0` | {pm['precision']:.1f}% | {pm['recall']:.1f}% | {pm['f1']:.1f}% | {pm['tp']} / {pm['fp']} / {pm['tn']} / {pm['fn']} | deprecated (sunset `2027-01-31`) |",
        f"| **`v{gate['active_version']}`** | **{cm['precision']:.1f}%** | **{cm['recall']:.1f}%** | **{cm['f1']:.1f}%** | {cm['tp']} / {cm['fp']} / {cm['tn']} / {cm['fn']} | **active** |",
        "",
        "## Delta",
        "",
        f"- **Precision:** `{pm['precision']:.1f}%` → **`{cm['precision']:.1f}%`** (`+{cm['precision'] - pm['precision']:.1f}%`)",
        f"- **Recall:** `{pm['recall']:.1f}%` → **`{cm['recall']:.1f}%`** (`+{cm['recall'] - pm['recall']:.1f}%`)",
        f"- **False positives eliminated:** `{pm['fp']}` → **`{cm['fp']}`**",
        "",
        "## Automated Governance Checks",
        "",
        f"- Errors: `{'None' if not gate['errors'] else '; '.join(gate['errors'])}`",
        f"- S01 anatomy warnings: `{len(gate['s01_warnings'])}`",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate S07 skill governance and release evaluation gate.")
    parser.add_argument("--write-report", action="store_true", help="Write releases/v1.2.0/release_report.md.")
    args = parser.parse_args(argv)

    gate = check_release_gate()
    print(json.dumps(gate, indent=2))
    if args.write_report and "current_metrics" in gate:
        REPORT_PATH.write_text(format_release_report(gate), encoding="utf-8")
    return 0 if gate["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
