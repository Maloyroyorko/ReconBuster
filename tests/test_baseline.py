"""Offline repository invariants; no network, installation or target access."""

import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OWNER = "Maloy Roy Orko"
SMOKE = "python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def gates(path):
    rows = re.findall(
        r"^\| (M\d{2}) \| [^|]+ \| (?:[^|]+ \| )?"
        r"(Planned|In progress|Blocked|Review|Complete) \|",
        read(path),
        re.MULTILINE,
    )
    return rows


class RepositoryBaseline(unittest.TestCase):
    def test_required_files(self):
        required = (
            "README.md", "LICENSE", "SECURITY.md", "CONTRIBUTING.md",
            ".gitignore", ".editorconfig", "pyproject.toml",
            "docs/charter.md", "docs/milestones.md", "docs/development.md",
            "config/README.md", "src/reconbuster/__init__.py",
            "tests/fixtures/README.md", ".github/ISSUE_TEMPLATE/bug_report.md",
            ".github/ISSUE_TEMPLATE/feature_request.md",
            ".github/pull_request_template.md", ".github/workflows/baseline.yml",
        )
        for file in required:
            with self.subTest(file=file):
                self.assertTrue((ROOT / file).is_file())
                self.assertTrue(read(file).strip())

    def test_license_and_credit(self):
        self.assertIn("MIT License", read("LICENSE"))
        self.assertIn("Copyright (c) 2026 " + OWNER, read("LICENSE"))
        for path in ("README.md", "SECURITY.md", "CONTRIBUTING.md",
                     "docs/charter.md", "docs/milestones.md"):
            with self.subTest(path=path):
                self.assertIn(OWNER, read(path))
                self.assertIn("Web Security Insights", read(path))

    def test_milestone_ledger_matches_readme(self):
        expected = [f"M{number:02}" for number in range(1, 29)]
        ledger, readme = gates("docs/milestones.md"), gates("README.md")
        self.assertEqual([gate for gate, _ in ledger], expected)
        self.assertEqual(ledger, readme)
        self.assertEqual(dict(ledger)["M01"], "Complete")
        completed = sum(status == "Complete" for _, status in ledger)
        self.assertIn(f"{completed}/28 complete", read("docs/milestones.md"))
        self.assertIn(f"{completed} of 28 milestones completed", read("README.md"))

    def test_development_metadata(self):
        project = tomllib.loads(read("pyproject.toml"))["project"]
        self.assertEqual(project["name"], "reconbuster")
        self.assertEqual(project["requires-python"], ">=3.11")
        self.assertIn(OWNER, project["authors"][0]["name"])
        self.assertEqual(project["license"]["file"], "LICENSE")
        self.assertIsInstance(project["dependencies"], list)

    def test_local_data_ignore_rules(self):
        patterns = set(read(".gitignore").splitlines())
        for pattern in ("/.venv/", "__pycache__/", ".env", ".env.*",
                        "/config/*.local.*", "/results/", "/evidence/",
                        "/logs/", "/exports/", "/reports/"):
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, patterns)

    def test_workflow_uses_documented_smoke_command(self):
        workflow = read(".github/workflows/baseline.yml")
        self.assertIn("permissions:\n  contents: read", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertRegex(workflow, r"uses: actions/checkout@[0-9a-f]{40}")
        self.assertIn("run: " + SMOKE, workflow)
        self.assertIn(SMOKE, read("docs/development.md"))
        self.assertNotIn("pull_request_target:", workflow)
        self.assertNotIn("contents: write", workflow)


if __name__ == "__main__":
    unittest.main()
