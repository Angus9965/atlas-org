"""Synthetic no-follow traversal tests for the ATLAS workflow validator."""

from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ORG_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORG_ROOT / "tools"))

import validate_workflows  # noqa: E402


class WorkflowValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.root = self.base / "workflows" / "github"
        self.root.mkdir(parents=True)
        self.output = self.base / "evidence"
        self.actionlint = self.base / "actionlint.exe"
        self.actionlint.write_bytes(b"synthetic mock placeholder")
        self.write_workflow(self.root / "python-ci.yml")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def write_workflow(self, path: Path) -> None:
        path.write_text(
            "permissions:\n"
            "on: push\n"
            "jobs:\n"
            "  test:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            f"      - uses: actions/checkout@{'a' * 40}\n",
            encoding="utf-8",
        )

    def make_directory_link(self, link: Path, target: Path) -> None:
        try:
            os.symlink(target, link, target_is_directory=True)
            return
        except (NotImplementedError, OSError) as symlink_error:
            if os.name != "nt":
                self.skipTest(f"directory symbolic links unavailable: {symlink_error}")
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            self.skipTest("Windows directory junctions unavailable")

    def make_file_link(self, link: Path, target: Path) -> None:
        try:
            os.symlink(target, link)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(f"file symbolic links unavailable: {exc}")

    def run_validator(self):
        stdout = io.StringIO()
        result = subprocess.CompletedProcess(
            ["actionlint"], 0, stdout=b"synthetic actionlint\n", stderr=b""
        )
        with patch.object(validate_workflows.subprocess, "run", return_value=result) as run:
            with redirect_stdout(stdout):
                exit_code = validate_workflows.main(
                    [
                        str(self.root),
                        "--actionlint",
                        str(self.actionlint),
                        "--output",
                        str(self.output),
                    ]
                )
        report = json.loads(
            (self.output / "workflow-validation.json").read_text(encoding="utf-8")
        )
        return exit_code, report, run

    def test_valid_workflow_preserves_static_actionlint_and_report_behavior(self) -> None:
        (self.root / "dependabot.yml").write_text("updates: []\n", encoding="utf-8")
        (self.root / "ISSUE_TEMPLATE_bug.yml").write_text("name: bug\n", encoding="utf-8")
        scripts = self.root / "scripts"
        scripts.mkdir()
        (scripts / "ignored.yml").write_text("not-a-workflow: true\n", encoding="utf-8")

        exit_code, report, run = self.run_validator()

        self.assertEqual(exit_code, 0)
        self.assertTrue(report["passed"])
        self.assertEqual(report["workflowCount"], 1)
        self.assertEqual(report["workflows"], ["python-ci.yml"])
        self.assertEqual(report["staticFindings"], [])
        self.assertEqual(report["actionlint"]["exitCode"], 0)
        self.assertFalse(report["hostedGitHubActionsExecuted"])
        run.assert_called_once()
        self.assertEqual(
            (self.output / "actionlint.stdout.txt").read_bytes(),
            b"synthetic actionlint\n",
        )

    def test_pull_request_target_event_forms_fail_despite_actionlint_success(self) -> None:
        event_forms = {
            "mapping": "on:\n  pull_request_target:\n    branches: [main]",
            "quoted-mapping": "on:\n  'pull_request_target': {}",
            "inline-list": "on: [push, \"pull_request_target\"]",
            "block-list": "on:\n  - push\n  - 'pull_request_target'",
            "double-quoted-scalar": "on: \"pull_request_target\"",
            "single-quoted-scalar": "on: 'pull_request_target'",
            "inline-mapping": "on: {push: null, pull_request_target: {branches: [main]}}",
        }
        for name, event_form in event_forms.items():
            with self.subTest(form=name):
                (self.root / "python-ci.yml").write_text(
                    f"permissions:\n{event_form}\n"
                    "jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps: []\n",
                    encoding="utf-8",
                )

                exit_code, report, run = self.run_validator()

                self.assertEqual(exit_code, 1)
                self.assertFalse(report["passed"])
                self.assertEqual(report["actionlint"]["exitCode"], 0)
                self.assertIn(
                    {"file": "python-ci.yml", "rule": "pull-request-target-forbidden"},
                    report["staticFindings"],
                )
                run.assert_called_once()

    def test_unpinned_inline_sequence_uses_fails_despite_actionlint_success(self) -> None:
        (self.root / "python-ci.yml").write_text(
            "permissions:\n"
            "on: push\n"
            "jobs:\n"
            "  test:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@main\n",
            encoding="utf-8",
        )

        exit_code, report, run = self.run_validator()

        self.assertEqual(exit_code, 1)
        self.assertFalse(report["passed"])
        self.assertEqual(report["actionlint"]["exitCode"], 0)
        self.assertIn(
            {"file": "python-ci.yml", "rule": "unpinned-action:actions/checkout@main"},
            report["staticFindings"],
        )
        run.assert_called_once()

    def test_inline_sequence_uses_preserves_pinned_local_and_docker_exemptions(self) -> None:
        (self.root / "python-ci.yml").write_text(
            "permissions:\n"
            "on: [push, pull_request]\n"
            "jobs:\n"
            "  test:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            f"      - uses: actions/checkout@{'b' * 40}\n"
            "      - uses: ./.github/actions/local\n"
            "      - uses: docker://alpine:3.20\n",
            encoding="utf-8",
        )

        exit_code, report, run = self.run_validator()

        self.assertEqual(exit_code, 0)
        self.assertTrue(report["passed"])
        self.assertEqual(report["staticFindings"], [])
        run.assert_called_once()

    def test_linked_workflows_github_root_fails_without_actionlint(self) -> None:
        target = self.base / "actual-github"
        self.root.rename(target)
        self.make_directory_link(self.root, target)

        exit_code, report, run = self.run_validator()

        self.assertEqual(exit_code, 1)
        self.assertFalse(report["passed"])
        self.assertEqual(report["workflowCount"], 0)
        self.assertEqual(report["workflows"], [])
        self.assertEqual(
            report["staticFindings"],
            [{"file": ".", "rule": "unsafe-or-unavailable-workflow-traversal"}],
        )
        run.assert_not_called()

    def test_nested_linked_directory_fails_and_is_not_traversed(self) -> None:
        outside = self.base / "outside-workflows"
        outside.mkdir()
        self.write_workflow(outside / "outside.yml")
        self.make_directory_link(self.root / "workflows", outside)

        exit_code, report, run = self.run_validator()

        self.assertEqual(exit_code, 1)
        self.assertFalse(report["passed"])
        self.assertEqual(report["workflowCount"], 1)
        self.assertEqual(report["workflows"], ["python-ci.yml"])
        self.assertIn(
            {"file": "workflows", "rule": "linked-or-reparse-path-not-traversed"},
            report["staticFindings"],
        )
        run.assert_called_once()

    def test_linked_workflow_file_fails_and_is_not_validated(self) -> None:
        outside = self.base / "outside.yml"
        self.write_workflow(outside)
        self.make_file_link(self.root / "linked.yml", outside)

        exit_code, report, run = self.run_validator()

        self.assertEqual(exit_code, 1)
        self.assertFalse(report["passed"])
        self.assertEqual(report["workflowCount"], 1)
        self.assertEqual(report["workflows"], ["python-ci.yml"])
        self.assertIn(
            {"file": "linked.yml", "rule": "linked-or-reparse-path-not-traversed"},
            report["staticFindings"],
        )
        run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
