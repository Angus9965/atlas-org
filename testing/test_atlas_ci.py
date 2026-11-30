"""Synthetic tests for the ATLAS local CI entry point; never run the full suite."""

from __future__ import annotations

from contextlib import redirect_stderr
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

import atlas_ci  # noqa: E402


class AtlasCITests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.repo = self.base / "repo"
        self.output = self.base / "evidence"
        self.actionlint = self.base / "actionlint.exe"
        self.make_repo()

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def make_repo(self) -> None:
        (self.repo / "tools").mkdir(parents=True)
        (self.repo / "testing").mkdir()
        (self.repo / "workflows" / "github").mkdir(parents=True)
        (self.repo / "docs").mkdir()
        (self.repo / "tools" / "ok.py").write_text("VALUE = 1\n", encoding="utf-8")
        (self.repo / "testing" / "test_ok.py").write_text(
            "import unittest\n\nclass Synthetic(unittest.TestCase):\n    pass\n",
            encoding="utf-8",
        )
        (self.repo / "docs" / "readme.md").write_text("clean\n", encoding="utf-8")
        self.actionlint.write_bytes(b"synthetic mock placeholder")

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

    def run_with_mocked_subprocesses(self, side_effect) -> dict:
        with patch.object(atlas_ci.subprocess, "run", side_effect=side_effect) as run:
            report = atlas_ci.run_ci(
                self.repo, self.output, actionlint=self.actionlint, timeout=1
            )
        self.run_mock = run
        return report

    def test_ast_failure_is_reported_without_source_snippet(self) -> None:
        hidden = "SOURCE_VALUE_THAT_MUST_NOT_BE_EMITTED"
        (self.repo / "tools" / "bad.py").write_text(
            f"hidden = '{hidden}'\nif (\n", encoding="utf-8"
        )
        stdout = io.StringIO()
        stderr = io.StringIO()

        details = atlas_ci.check_ast(self.repo, stdout, stderr)

        self.assertFalse(details["passed"])
        self.assertEqual(details["fileCount"], 3)
        self.assertEqual(details["failureCount"], 1)
        self.assertEqual(details["failures"][0]["path"], "tools/bad.py")
        observable = stdout.getvalue() + stderr.getvalue() + json.dumps(details)
        self.assertNotIn(hidden, observable)
        self.assertNotIn("if (", observable)
        self.assertNotIn("Traceback", observable)
        self.assertFalse(details["bytecodeWritten"])

    def test_ast_linked_tools_and_testing_roots_fail(self) -> None:
        for name in ("tools", "testing"):
            with self.subTest(root=name), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                repo = base / "repo"
                for directory_name in ("tools", "testing"):
                    directory = repo / directory_name
                    directory.mkdir(parents=True)
                    (directory / "ok.py").write_text("VALUE = 1\n", encoding="utf-8")
                target = base / "linked-target"
                (repo / name).rename(target)
                self.make_directory_link(repo / name, target)

                details = atlas_ci.check_ast(repo, io.StringIO(), io.StringIO())

                self.assertFalse(details["passed"])
                self.assertEqual(details["fileCount"], 1)
                self.assertTrue(
                    any(failure["path"] == name for failure in details["failures"])
                )

    def test_ast_nested_linked_directory_fails_without_leaving_root(self) -> None:
        outside = self.base / "outside-tools"
        outside.mkdir()
        (outside / "outside.py").write_text("if (\n", encoding="utf-8")
        self.make_directory_link(self.repo / "tools" / "nested", outside)

        details = atlas_ci.check_ast(self.repo, io.StringIO(), io.StringIO())

        self.assertFalse(details["passed"])
        self.assertEqual(details["fileCount"], 2)
        self.assertIn("tools/nested", {failure["path"] for failure in details["failures"]})

    def test_ast_linked_python_file_fails_without_being_parsed(self) -> None:
        outside = self.base / "outside.py"
        outside.write_text("if (\n", encoding="utf-8")
        self.make_file_link(self.repo / "tools" / "linked.py", outside)

        details = atlas_ci.check_ast(self.repo, io.StringIO(), io.StringIO())

        self.assertFalse(details["passed"])
        self.assertEqual(details["fileCount"], 2)
        self.assertIn("tools/linked.py", {failure["path"] for failure in details["failures"]})

    def test_secret_count_and_no_value_in_any_evidence(self) -> None:
        secret = b"AGE-SECRET-" b"KEY-1" + b"Q" * 32
        (self.repo / "docs" / "synthetic-secret.txt").write_bytes(secret)

        report = self.run_with_mocked_subprocesses(
            [
                subprocess.CompletedProcess(["unit"], 0),
                subprocess.CompletedProcess(["workflows"], 0),
            ]
        )

        secret_step = next(step for step in report["steps"] if step["name"] == "secret-scan")
        self.assertEqual(secret_step["exitCode"], 1)
        self.assertEqual(secret_step["details"]["totalFindings"], 1)
        self.assertEqual(
            secret_step["details"]["categories"]["age_secret_identity"], 1
        )
        self.assertTrue(secret_step["details"]["countOnly"])
        self.assertFalse(report["passed"])
        observable = b"".join(
            path.read_bytes() for path in self.output.rglob("*") if path.is_file()
        )
        self.assertNotIn(secret, observable)
        self.assertNotIn(b"AGE-SECRET-" b"KEY-1", observable)
        self.assertNotIn(b"Q" * 32, observable)

    def test_secret_scan_skip_boundaries_and_large_files(self) -> None:
        secret = b"AGE-SECRET-" b"KEY-1" + b"R" * 32
        skipped = (".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".ecc")
        for name in skipped:
            directory = self.repo / name
            directory.mkdir()
            (directory / "ignored.txt").write_bytes(secret)
        output_inside = self.repo / "evidence-output"
        output_inside.mkdir()
        (output_inside / "ignored.txt").write_bytes(secret)
        (self.repo / "build-safe").mkdir()
        (self.repo / "build-safe" / "included.txt").write_text("included\n", encoding="utf-8")
        (self.repo / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
        large = self.repo / "docs" / "large.bin"
        large.write_bytes(b"\0" * (1024 * 1024 + 1))
        outside = self.base / "outside.txt"
        outside.write_bytes(secret)
        try:
            os.symlink(outside, self.repo / "linked-secret.txt")
        except (NotImplementedError, OSError):
            pass
        stdout = io.StringIO()
        stderr = io.StringIO()

        details = atlas_ci.scan_secrets(self.repo, output_inside, stdout, stderr)

        self.assertTrue(details["passed"])
        self.assertEqual(details["totalFindings"], 0)
        # tools/ok.py, testing/test_ok.py, docs/readme.md, docs/large.bin,
        # build-safe/included.txt, and .gitignore are in scope.
        self.assertEqual(details["fileCount"], 6)
        self.assertGreaterEqual(details["totalBytes"], 1024 * 1024 + 1)
        self.assertFalse(details["largeFilesSkipped"])
        observable = stdout.getvalue() + stderr.getvalue() + json.dumps(details)
        self.assertNotIn(secret.decode(), observable)

    def test_output_inside_repo_and_any_existing_output_are_rejected(self) -> None:
        existing_empty = self.base / "existing-empty"
        existing_empty.mkdir()
        existing_nonempty = self.base / "existing-nonempty"
        existing_nonempty.mkdir()
        (existing_nonempty / "keep.txt").write_text("preserve", encoding="utf-8")

        with patch.object(atlas_ci.subprocess, "run") as run:
            for candidate in (self.repo / "inside", existing_empty, existing_nonempty):
                with self.subTest(candidate=candidate):
                    with self.assertRaises(atlas_ci.CIUsageError):
                        atlas_ci.run_ci(self.repo, candidate, actionlint=self.actionlint)
        run.assert_not_called()
        self.assertFalse((self.repo / "inside").exists())
        self.assertEqual((existing_nonempty / "keep.txt").read_text(encoding="utf-8"), "preserve")

    def test_run_ci_rejects_nonfinite_timeouts_before_creating_evidence(self) -> None:
        for index, timeout in enumerate((float("nan"), float("inf"), float("-inf"), 0.0)):
            output = self.base / f"invalid-timeout-{index}"
            with self.subTest(timeout=timeout), patch.object(atlas_ci.subprocess, "run") as run:
                with self.assertRaises(atlas_ci.CIUsageError):
                    atlas_ci.run_ci(
                        self.repo, output, actionlint=self.actionlint, timeout=timeout
                    )
                run.assert_not_called()
            self.assertFalse(output.exists())

    def test_cli_rejects_nonfinite_timeouts_without_running_ci(self) -> None:
        for index, timeout in enumerate(("nan", "inf", "-inf")):
            output = self.base / f"invalid-cli-timeout-{index}"
            stderr = io.StringIO()
            with self.subTest(timeout=timeout), patch.object(atlas_ci.subprocess, "run") as run:
                with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                    atlas_ci.main(
                        [
                            "--repo",
                            str(self.repo),
                            "--output",
                            str(output),
                            f"--timeout={timeout}",
                        ]
                    )
                self.assertEqual(raised.exception.code, 2)
                run.assert_not_called()
            self.assertFalse(output.exists())
            self.assertIn("finite and positive", stderr.getvalue())
            self.assertNotIn("Traceback", stderr.getvalue())

    def test_subprocess_failure_preserves_all_steps_and_final_report(self) -> None:
        report = self.run_with_mocked_subprocesses(
            [
                subprocess.CompletedProcess(["unit"], 9),
                subprocess.CompletedProcess(["workflows"], 0),
            ]
        )

        self.assertFalse(report["passed"])
        self.assertEqual(len(report["steps"]), 5)
        self.assertEqual(report["steps"][0]["exitCode"], 9)
        self.assertEqual(report["steps"][2]["exitCode"], 0)
        self.assertEqual(self.run_mock.call_count, 2)
        for step in report["steps"]:
            self.assertIn("durationSeconds", step)
            self.assertTrue((self.output / step["stdoutFile"]).is_file())
            self.assertTrue((self.output / step["stderrFile"]).is_file())
            self.assertIsInstance(step["command"], list)
        saved = json.loads((self.output / atlas_ci.REPORT_NAME).read_text(encoding="utf-8"))
        self.assertEqual(saved, report)
        self.assertFalse(saved["hostedGitHubActionsExecuted"])

    def test_timeout_is_exit_124_and_independent_steps_still_run(self) -> None:
        report = self.run_with_mocked_subprocesses(
            [
                subprocess.TimeoutExpired(cmd=["synthetic-unit"], timeout=0.01),
                subprocess.CompletedProcess(["workflows"], 0),
            ]
        )

        unit = report["steps"][0]
        self.assertEqual(unit["exitCode"], 124)
        self.assertTrue(unit["timedOut"])
        self.assertFalse(unit["passed"])
        self.assertIn("TIMEOUT", (self.output / unit["stderrFile"]).read_text(encoding="utf-8"))
        self.assertEqual(report["steps"][2]["exitCode"], 0)
        self.assertEqual(self.run_mock.call_count, 2)
        self.assertFalse(report["passed"])
        self.assertTrue((self.output / atlas_ci.REPORT_NAME).is_file())

    def test_non_git_repository_is_an_explicit_failed_gate(self) -> None:
        report = self.run_with_mocked_subprocesses(
            [
                subprocess.CompletedProcess(["unit"], 0),
                subprocess.CompletedProcess(["workflows"], 0),
            ]
        )

        git = report["steps"][-1]
        self.assertEqual(git["name"], "git-diff-check")
        self.assertEqual(git["status"], "failed")
        self.assertNotIn("skipped", git)
        self.assertFalse(git["passed"])
        self.assertNotEqual(git["exitCode"], 0)
        self.assertIn("not a Git repository", git["details"]["failureReason"])
        self.assertFalse(report["passed"])
        self.assertEqual(self.run_mock.call_count, 2)

    def test_all_required_gates_must_pass_for_overall_success(self) -> None:
        (self.repo / ".git").mkdir()
        report = self.run_with_mocked_subprocesses(
            [
                subprocess.CompletedProcess(["unit"], 0),
                subprocess.CompletedProcess(["workflows"], 0),
                subprocess.CompletedProcess(["git"], 0),
            ]
        )

        self.assertTrue(all(step["passed"] for step in report["steps"]))
        self.assertTrue(report["passed"])
        self.assertEqual(self.run_mock.call_count, 3)

    def test_missing_actionlint_fails_cleanly_without_traceback(self) -> None:
        self.actionlint.unlink()
        report = self.run_with_mocked_subprocesses(
            [subprocess.CompletedProcess(["unit"], 0)]
        )

        workflow = report["steps"][2]
        self.assertEqual(workflow["exitCode"], 127)
        self.assertFalse(workflow["details"]["actionlintAvailable"])
        self.assertFalse(report["passed"])
        observable = "\n".join(
            path.read_text(encoding="utf-8")
            for path in self.output.rglob("*.txt")
        )
        self.assertNotIn("Traceback", observable)
        self.assertIn("actionlint", observable)


if __name__ == "__main__":
    unittest.main()
