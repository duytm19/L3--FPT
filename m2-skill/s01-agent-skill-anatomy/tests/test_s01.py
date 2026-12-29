"""Unit tests for S01 Agent Skill anatomy (pr-code-review + spec validator + helper script)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "src"))
sys.path.insert(0, str(BASE_DIR / "pr-code-review" / "scripts"))

import collect_diff_stats as cds  # noqa: E402
import validate_skill as vs  # noqa: E402


class S01SkillAnatomyTests(unittest.TestCase):
    def test_pr_code_review_skill_is_spec_valid(self) -> None:
        result = vs.validate_skill(vs.DEFAULT_SKILL_DIR)
        self.assertTrue(result["valid"], f"Errors: {result['errors']}")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["name"], "pr-code-review")
        self.assertLessEqual(result["description_length"], 1024)
        self.assertLessEqual(result["skill_md_lines"], 500)
        self.assertIn("review-rubric.md", result["resources"]["references"])
        self.assertIn("collect_diff_stats.py", result["resources"]["scripts"])
        self.assertIn("review-report-template.md", result["resources"]["assets"])

    def test_validator_rejects_folder_name_mismatch_and_bad_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_dir = Path(tmp) / "Bad--Name-"
            bad_dir.mkdir()
            (bad_dir / "SKILL.md").write_text(
                "---\nname: other-name\ndescription: Reviews code. Use when reviewing.\n---\n# Body\n",
                encoding="utf-8",
            )
            res = vs.validate_skill(bad_dir)
            self.assertFalse(res["valid"])
            self.assertTrue(any("must equal folder name" in e for e in res["errors"]))

            bad_name_dir = Path(tmp) / "bad--name"
            bad_name_dir.mkdir()
            (bad_name_dir / "SKILL.md").write_text(
                "---\nname: bad--name\ndescription: Reviews code. Use when reviewing.\n---\n# Body\n",
                encoding="utf-8",
            )
            res2 = vs.validate_skill(bad_name_dir)
            self.assertFalse(res2["valid"])
            self.assertTrue(any("violates pattern" in e for e in res2["errors"]))

    def test_validator_rejects_description_over_1024_chars(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = Path(tmp) / "long-desc"
            skill_dir.mkdir()
            (skill_dir / "SKILL.md").write_text(
                f"---\nname: long-desc\ndescription: {'a' * 1025}\n---\n# Body\n",
                encoding="utf-8",
            )
            res = vs.validate_skill(skill_dir)
            self.assertFalse(res["valid"])
            self.assertTrue(any("1024" in e for e in res["errors"]))

    def test_validator_rejects_broken_links_and_nested_reference_chains(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = Path(tmp) / "chain-skill"
            (skill_dir / "references").mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text(
                "---\n"
                "name: chain-skill\n"
                "description: Checks links. Use when testing. Not for production.\n"
                "---\n"
                "See [missing](./references/missing.md) and retry at most 2 times.\n",
                encoding="utf-8",
            )
            (skill_dir / "references" / "a.md").write_text(
                "Read [next](./b.md) for more.\n",
                encoding="utf-8",
            )
            (skill_dir / "references" / "b.md").write_text("Leaf doc.\n", encoding="utf-8")

            res = vs.validate_skill(skill_dir)
            self.assertFalse(res["valid"])
            joined = "\n".join(res["errors"])
            self.assertIn("Broken relative link", joined)
            self.assertIn("Nested reference chain", joined)

    def test_diff_helper_parses_numstat_and_flags_risks(self) -> None:
        sample_numstat = "12\t3\tsrc/auth.py\n-\t-\tassets/logo.png\n"
        parsed = cds.parse_numstat(sample_numstat)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0], {"path": "src/auth.py", "added": 12, "deleted": 3})
        self.assertEqual(parsed[1], {"path": "assets/logo.png", "added": None, "deleted": None})

        sample_diff = (
            "+++ b/src/auth.py\n"
            "+sql = f'SELECT * FROM users WHERE id={uid}'\n"
            "+subprocess.run(['ls'])\n"
        )
        flags = cds.detect_risk_flags(sample_diff)
        self.assertIn("sql_query", flags)
        self.assertIn("shell_exec", flags)


if __name__ == "__main__":
    unittest.main()
