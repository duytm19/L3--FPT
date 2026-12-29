"""Automated validator for Agent Skill folder anatomy and SKILL.md specification (S01)."""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\((\./[^)#]+)(?:#[^)]+)?\)")
REF_CROSS_LINK_RE = re.compile(r"\[[^\]]+\]\((?:\./|\.\./references/)?([^)#]+\.md)(?:#[^)]+)?\)")
MAX_NAME_LEN = 64
MAX_DESCRIPTION_LEN = 1024
MAX_SKILL_LINES = 500

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SKILL_DIR = BASE_DIR / "pr-code-review"


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Parse minimal portable YAML frontmatter from SKILL.md without external packages."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with YAML frontmatter delimiter '---'")

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("SKILL.md frontmatter is missing closing '---'")

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])
    data: dict[str, Any] = {}
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if ":" not in line or line.startswith(" "):
            raise ValueError(f"Unsupported or malformed frontmatter line: {line!r}")

        key, raw_val = line.split(":", 1)
        key = key.strip()
        val = raw_val.strip()

        if val in {">", ">-", "|", "|-"}:
            block: list[str] = []
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith(" ") or not fm_lines[i].strip()):
                block.append(fm_lines[i].strip())
                i += 1
            joiner = " " if val.startswith(">") else "\n"
            data[key] = joiner.join(part for part in block if part).strip()
            continue

        if val == "":
            nested: dict[str, str] = {}
            i += 1
            while i < len(fm_lines) and fm_lines[i].startswith(" "):
                sub = fm_lines[i].strip()
                if sub and not sub.startswith("#") and ":" in sub:
                    sk, sv = sub.split(":", 1)
                    nested[sk.strip()] = sv.strip().strip('"').strip("'")
                i += 1
            data[key] = nested
            continue

        data[key] = val.strip('"').strip("'")
        i += 1

    return data, body


def validate_skill(skill_dir: Path) -> dict[str, Any]:
    """Validate an Agent Skill directory against S01 spec and hygiene rules."""
    errors: list[str] = []
    warnings: list[str] = []
    skill_md = skill_dir / "SKILL.md"

    if not skill_dir.is_dir():
        return {"valid": False, "errors": [f"Skill directory does not exist: {skill_dir}"], "warnings": []}
    if not skill_md.is_file():
        return {"valid": False, "errors": [f"Missing required SKILL.md in {skill_dir}"], "warnings": []}

    raw_text = skill_md.read_text(encoding="utf-8")
    try:
        frontmatter, body = parse_frontmatter(raw_text)
    except ValueError as exc:
        return {"valid": False, "errors": [str(exc)], "warnings": []}

    # 1. name rules
    name = frontmatter.get("name")
    if not isinstance(name, str) or not name:
        errors.append("Frontmatter 'name' is required and must be a non-empty string.")
    else:
        if len(name) > MAX_NAME_LEN:
            errors.append(f"name length {len(name)} exceeds max {MAX_NAME_LEN}.")
        if not NAME_RE.match(name):
            errors.append(
                f"name {name!r} violates pattern (lowercase a-z, 0-9, single hyphens only; no leading/trailing hyphens)."
            )
        if name != skill_dir.name:
            errors.append(f"name {name!r} must equal folder name {skill_dir.name!r}.")

    # 2. description rules
    description = frontmatter.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("Frontmatter 'description' is required and must be non-empty.")
    else:
        desc_len = len(description)
        if desc_len > MAX_DESCRIPTION_LEN:
            errors.append(f"description length {desc_len} exceeds max {MAX_DESCRIPTION_LEN}.")
        desc_lower = description.lower()
        if "use when" not in desc_lower and "when the user" not in desc_lower:
            warnings.append("description should explicitly state when to trigger the skill (e.g. 'Use when ...').")
        if "not for" not in desc_lower:
            warnings.append("description omits negative scope ('Not for ...') which improves trigger precision.")

    # 3. Body size & structure checks
    total_lines = len(raw_text.splitlines())
    if total_lines > MAX_SKILL_LINES:
        errors.append(f"SKILL.md has {total_lines} lines (exceeds recommended {MAX_SKILL_LINES}-line cap).")
    if not re.search(r"\b(at most|max)\s+\d+", body, re.IGNORECASE):
        warnings.append("SKILL.md body should state explicit bounded loop/retry caps (e.g. 'at most 2 rounds').")

    # 4. Relative link resolution inside SKILL.md
    for rel_target in MD_LINK_RE.findall(body):
        resolved = (skill_dir / rel_target).resolve()
        try:
            resolved.relative_to(skill_dir.resolve())
        except ValueError:
            errors.append(f"Link {rel_target!r} escapes skill directory.")
            continue
        if not resolved.exists():
            errors.append(f"Broken relative link in SKILL.md: {rel_target!r}")

    # 5. One-level-deep references check (no reference chains)
    refs_dir = skill_dir / "references"
    if refs_dir.is_dir():
        for ref_file in sorted(refs_dir.glob("*.md")):
            ref_text = ref_file.read_text(encoding="utf-8")
            for linked_md in REF_CROSS_LINK_RE.findall(ref_text):
                if linked_md != ref_file.name:
                    errors.append(
                        f"Nested reference chain detected in references/{ref_file.name} -> {linked_md} (keep references 1 level deep)."
                    )

    # 6. Helper script syntax check
    scripts_dir = skill_dir / "scripts"
    py_scripts = sorted(scripts_dir.glob("*.py")) if scripts_dir.is_dir() else []
    for script in py_scripts:
        try:
            ast.parse(script.read_text(encoding="utf-8"), filename=str(script))
        except SyntaxError as exc:
            errors.append(f"Syntax error in scripts/{script.name}: {exc.msg} (line {exc.lineno})")

    return {
        "valid": len(errors) == 0,
        "skill_dir": str(skill_dir),
        "name": name,
        "description_length": len(description) if isinstance(description, str) else 0,
        "skill_md_lines": total_lines,
        "metadata": frontmatter.get("metadata", {}),
        "resources": {
            "references": sorted(p.name for p in refs_dir.glob("*")) if refs_dir.is_dir() else [],
            "scripts": sorted(p.name for p in scripts_dir.glob("*")) if scripts_dir.is_dir() else [],
            "assets": sorted(p.name for p in (skill_dir / "assets").glob("*")) if (skill_dir / "assets").is_dir() else [],
        },
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate an Agent Skill folder against S01 spec.")
    parser.add_argument("skill_dir", nargs="?", type=Path, default=DEFAULT_SKILL_DIR)
    args = parser.parse_args(argv)

    result = validate_skill(args.skill_dir.resolve())
    print(json.dumps(result, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
