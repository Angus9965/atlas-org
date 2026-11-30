r"""Run ATLAS's local, evidence-producing CI gate without hosted Actions.

Example:
  python -B tools/atlas_ci.py --repo C:\ATLAS\org --output C:\ATLAS-Evidence\ci-new

The output directory must be new and outside the repository. Every required step
runs when safe, even after another step fails. Only ATLAS unit tests and the
read-only ATLAS workflow validator are executed as subprocesses; source files
are parsed or scanned, never imported by those checks.
"""

from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
from typing import Callable, Iterator, Optional, Sequence, TextIO

sys.dont_write_bytecode = True

import scan_ciphertext
import validate_workflows


REPORT_NAME = "atlas-ci-report.json"
SKIP_DIRECTORY_NAMES = frozenset(
    {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".ecc"}
)
DEFAULT_TIMEOUT_SECONDS = 900.0
TIMEOUT_EXIT_CODE = 124
MISSING_TOOL_EXIT_CODE = 127
EXECUTION_ERROR_EXIT_CODE = 126


class CIUsageError(Exception):
    """A safe-to-display repository or evidence-directory usage error."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def prepare_paths(repo: Path, output: Path) -> tuple[Path, Path]:
    """Validate paths and exclusively create a new evidence directory."""
    raw_output = output.expanduser()
    try:
        repo = repo.expanduser().resolve(strict=True)
    except OSError as exc:
        raise CIUsageError(f"repository does not exist: {repo}") from exc
    if not repo.is_dir():
        raise CIUsageError(f"repository is not a directory: {repo}")

    if raw_output.exists() or raw_output.is_symlink():
        raise CIUsageError(f"evidence output must be new: {raw_output}")
    output = raw_output.resolve(strict=False)
    if _is_within(output, repo):
        raise CIUsageError("evidence output must be outside the repository")
    if output.exists() or output.is_symlink():
        raise CIUsageError(f"evidence output must be new: {output}")

    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.mkdir()
    except FileExistsError as exc:
        raise CIUsageError(f"evidence output must be new: {output}") from exc
    except OSError as exc:
        reason = exc.strerror or exc.__class__.__name__
        raise CIUsageError(f"cannot create evidence output '{output}': {reason}") from exc
    return repo, output


def _step_paths(output: Path, index: int, name: str) -> tuple[Path, Path]:
    return (
        output / f"{index:02d}-{name}.stdout.txt",
        output / f"{index:02d}-{name}.stderr.txt",
    )


def _base_record(
    name: str,
    command: Sequence[str],
    output: Path,
    index: int,
) -> tuple[dict, TextIO, TextIO]:
    stdout_path, stderr_path = _step_paths(output, index, name)
    # Exclusive creation protects evidence even if a caller races path validation.
    stdout_stream = stdout_path.open("x", encoding="utf-8", newline="\n")
    try:
        stderr_stream = stderr_path.open("x", encoding="utf-8", newline="\n")
    except Exception:
        stdout_stream.close()
        raise
    record = {
        "name": name,
        "command": [os.fspath(part) for part in command],
        "stdoutFile": stdout_path.name,
        "stderrFile": stderr_path.name,
        "startedAt": _utc_now(),
    }
    return record, stdout_stream, stderr_stream


def _finish_record(
    record: dict,
    output: Path,
    started: float,
    exit_code: int,
    passed: bool,
    status: Optional[str] = None,
) -> dict:
    record.update(
        {
            "exitCode": exit_code,
            "passed": passed,
            "status": status or ("passed" if passed else "failed"),
            "endedAt": _utc_now(),
            "durationSeconds": round(max(0.0, time.monotonic() - started), 6),
        }
    )
    for stream_key, file_key in (("stdout", "stdoutFile"), ("stderr", "stderrFile")):
        try:
            record[f"{stream_key}Bytes"] = (output / record[file_key]).stat().st_size
        except OSError:
            record[f"{stream_key}Bytes"] = 0
    return record


def _run_subprocess_step(
    name: str,
    command: Sequence[str],
    cwd: Path,
    output: Path,
    index: int,
    timeout: float,
) -> dict:
    """Run one command with stdout/stderr streamed directly to evidence files."""
    record, stdout_stream, stderr_stream = _base_record(name, command, output, index)
    started = time.monotonic()
    timed_out = False
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    with stdout_stream, stderr_stream:
        try:
            result = subprocess.run(
                list(command),
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=stdout_stream,
                stderr=stderr_stream,
                timeout=timeout,
                check=False,
                env=environment,
            )
            exit_code = result.returncode
        except subprocess.TimeoutExpired:
            exit_code = TIMEOUT_EXIT_CODE
            timed_out = True
            stderr_stream.write(f"STEP TIMEOUT after {timeout:g} second(s).\n")
        except FileNotFoundError:
            exit_code = MISSING_TOOL_EXIT_CODE
            stderr_stream.write(f"Required executable was not found: {command[0]}\n")
        except OSError as exc:
            exit_code = EXECUTION_ERROR_EXIT_CODE
            reason = exc.strerror or exc.__class__.__name__
            stderr_stream.write(f"Unable to execute required command: {reason}\n")
    record["timedOut"] = timed_out
    return _finish_record(record, output, started, exit_code, exit_code == 0 and not timed_out)


def _run_internal_step(
    name: str,
    command: Sequence[str],
    output: Path,
    index: int,
    operation: Callable[[TextIO, TextIO], dict],
) -> dict:
    record, stdout_stream, stderr_stream = _base_record(name, command, output, index)
    started = time.monotonic()
    with stdout_stream, stderr_stream:
        details = operation(stdout_stream, stderr_stream)
    passed = bool(details.get("passed"))
    record["details"] = details
    record["timedOut"] = False
    return _finish_record(record, output, started, 0 if passed else 1, passed)


def _record_without_subprocess(
    name: str,
    command: Sequence[str],
    output: Path,
    index: int,
    exit_code: int,
    passed: bool,
    message: str,
    details: Optional[dict] = None,
    skipped: bool = False,
) -> dict:
    record, stdout_stream, stderr_stream = _base_record(name, command, output, index)
    started = time.monotonic()
    with stdout_stream, stderr_stream:
        target = stdout_stream if skipped else stderr_stream
        target.write(message.rstrip("\n") + "\n")
    if details is not None:
        record["details"] = details
    record["timedOut"] = False
    if skipped:
        record["skipped"] = True
    return _finish_record(
        record,
        output,
        started,
        exit_code,
        passed,
        status="skipped" if skipped else None,
    )


def _is_link_or_reparse(entry: os.DirEntry) -> bool:
    if entry.is_symlink():
        return True
    info = entry.stat(follow_symlinks=False)
    attributes = getattr(info, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return bool(attributes & reparse_flag)


def _validate_directory_root(directory: Path) -> None:
    """Reject missing, non-directory, linked, and reparse traversal roots."""
    info = directory.lstat()
    attributes = getattr(info, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    if stat.S_ISLNK(info.st_mode) or (attributes & reparse_flag):
        raise OSError(f"traversal root is a symbolic link or reparse point: {directory}")
    if not stat.S_ISDIR(info.st_mode):
        raise NotADirectoryError(f"traversal root is not a directory: {directory}")


def _walk_regular_files(
    root: Path,
    excluded: Sequence[Path] = (),
    unsafe: Optional[list[Path]] = None,
) -> Iterator[Path]:
    """Yield regular files without crossing links, reparse points, or exclusions.

    Every directory is revalidated immediately before it is opened. Nested
    linked/reparse entries are skipped and optionally reported to strict callers.
    """
    excluded_absolute = [Path(os.path.abspath(os.fspath(path))) for path in excluded]
    pending = [root]
    while pending:
        directory = pending.pop()
        _validate_directory_root(directory)
        with os.scandir(directory) as iterator:
            entries = sorted(iterator, key=lambda entry: entry.name)
        for entry in entries:
            path = Path(entry.path)
            if _is_link_or_reparse(entry):
                if unsafe is not None:
                    unsafe.append(path)
                continue
            if any(_is_within(path, blocked) for blocked in excluded_absolute):
                continue
            if entry.is_dir(follow_symlinks=False):
                if entry.name.casefold() in SKIP_DIRECTORY_NAMES:
                    continue
                pending.append(path)
            elif entry.is_file(follow_symlinks=False):
                yield path


def check_ast(repo: Path, stdout: TextIO, stderr: TextIO) -> dict:
    """Parse every non-linked tools/testing Python file without compiling it."""
    failures = []
    file_count = 0
    for directory_name in ("tools", "testing"):
        directory = repo / directory_name
        unsafe = []
        try:
            paths = [
                path
                for path in _walk_regular_files(directory, unsafe=unsafe)
                if path.suffix.casefold() == ".py"
            ]
        except OSError as exc:
            paths = []
            failures.append(
                {
                    "path": directory_name,
                    "message": f"cannot traverse directory: {exc.strerror or str(exc)}",
                }
            )
        for path in unsafe:
            failures.append(
                {
                    "path": path.relative_to(repo).as_posix(),
                    "message": "linked or reparse path was not traversed",
                }
            )
        for path in sorted(paths, key=lambda item: item.as_posix()):
            relative = path.relative_to(repo).as_posix()
            file_count += 1
            try:
                source = path.read_bytes()
                ast.parse(source, filename=relative)
            except SyntaxError as exc:
                failures.append(
                    {
                        "path": relative,
                        "line": exc.lineno,
                        "column": exc.offset,
                        "message": exc.msg or "invalid Python syntax",
                    }
                )
            except (UnicodeError, ValueError):
                failures.append(
                    {"path": relative, "message": "source cannot be parsed as Python"}
                )
            except OSError as exc:
                failures.append(
                    {
                        "path": relative,
                        "message": f"cannot read source: {exc.strerror or exc.__class__.__name__}",
                    }
                )

    stdout.write(f"Parsed {file_count} Python file(s); failures: {len(failures)}.\n")
    for failure in failures:
        location = failure["path"]
        if failure.get("line") is not None:
            location += f":{failure['line']}:{failure.get('column') or 0}"
        stderr.write(f"{location}: {failure['message']}\n")
    return {
        "passed": not failures,
        "fileCount": file_count,
        "failureCount": len(failures),
        "failures": failures,
        "bytecodeWritten": False,
    }


def scan_secrets(repo: Path, output: Path, stdout: TextIO, stderr: TextIO) -> dict:
    """Aggregate scan_ciphertext counts only; never retain matched values."""
    categories = {category: 0 for category in scan_ciphertext.CATEGORIES}
    errors = []
    file_count = 0
    total_bytes = 0
    try:
        paths = list(_walk_regular_files(repo, excluded=(output,)))
    except OSError as exc:
        paths = []
        errors.append(
            {
                "path": ".",
                "message": f"cannot traverse repository: {exc.strerror or exc.__class__.__name__}",
            }
        )

    for path in sorted(paths, key=lambda item: item.as_posix()):
        relative = path.relative_to(repo).as_posix()
        file_count += 1
        try:
            result = scan_ciphertext.scan_file(path)
        except scan_ciphertext.ScanError as exc:
            errors.append({"path": relative, "message": str(exc)})
            continue
        except OSError as exc:
            errors.append(
                {
                    "path": relative,
                    "message": f"cannot read file: {exc.strerror or exc.__class__.__name__}",
                }
            )
            continue
        total_bytes += int(result.get("size", 0))
        for category in categories:
            categories[category] += int(result["categories"].get(category, 0))

    total_findings = sum(categories.values())
    stdout.write(
        f"Scanned {file_count} file(s), {total_bytes} byte(s); findings: {total_findings}.\n"
    )
    for category, count in categories.items():
        stdout.write(f"{category}: {count}\n")
    for error in errors:
        stderr.write(f"{error['path']}: {error['message']}\n")
    return {
        "passed": total_findings == 0 and not errors,
        "fileCount": file_count,
        "totalBytes": total_bytes,
        "totalFindings": total_findings,
        "categories": categories,
        "errorCount": len(errors),
        "errors": errors,
        "countOnly": True,
        "largeFilesSkipped": False,
    }


def _print_progress(record: dict) -> None:
    print(f"{record['name']}: {record['status']} (exit {record['exitCode']})")


def run_ci(
    repo: Path,
    output: Path,
    actionlint: Optional[Path] = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> dict:
    """Run all five independent gates and write the final JSON report."""
    if not math.isfinite(timeout) or timeout <= 0:
        raise CIUsageError("subprocess timeout must be finite and positive")
    repo, output = prepare_paths(Path(repo), Path(output))
    actionlint = Path(actionlint or validate_workflows.DEFAULT_ACTIONLINT)
    steps = []
    overall_started = time.monotonic()
    report_started = _utc_now()

    unit_command = [
        sys.executable,
        "-B",
        "-m",
        "unittest",
        "discover",
        "-s",
        "testing",
        "-v",
    ]
    unit = _run_subprocess_step("unit-tests", unit_command, repo, output, 1, timeout)
    steps.append(unit)
    _print_progress(unit)

    ast_step = _run_internal_step(
        "ast-parse",
        ["internal", "ast.parse", "tools/**/*.py", "testing/**/*.py"],
        output,
        2,
        lambda out, err: check_ast(repo, out, err),
    )
    steps.append(ast_step)
    _print_progress(ast_step)

    workflow_root = repo / "workflows" / "github"
    workflow_evidence = output / "workflow-validation"
    workflow_command = [
        sys.executable,
        "-B",
        str(repo / "tools" / "validate_workflows.py"),
        str(workflow_root),
        "--actionlint",
        str(actionlint),
        "--output",
        str(workflow_evidence),
    ]
    workflow_details = {
        "workflowRoot": str(workflow_root),
        "actionlint": str(actionlint),
        "evidenceDirectory": str(workflow_evidence),
    }
    if not actionlint.is_file():
        workflow = _record_without_subprocess(
            "workflow-validation",
            workflow_command,
            output,
            3,
            MISSING_TOOL_EXIT_CODE,
            False,
            f"Required actionlint executable was not found: {actionlint}",
            details={**workflow_details, "actionlintAvailable": False},
        )
    else:
        workflow = _run_subprocess_step(
            "workflow-validation", workflow_command, repo, output, 3, timeout
        )
        workflow["details"] = {**workflow_details, "actionlintAvailable": True}
    steps.append(workflow)
    _print_progress(workflow)

    secret_step = _run_internal_step(
        "secret-scan",
        ["internal", "scan_ciphertext.scan_file", str(repo)],
        output,
        4,
        lambda out, err: scan_secrets(repo, output, out, err),
    )
    steps.append(secret_step)
    _print_progress(secret_step)

    git_command = ["git", "diff", "--check"]
    if not (repo / ".git").exists():
        reason = "not a Git repository: .git was not found"
        git = _record_without_subprocess(
            "git-diff-check",
            git_command,
            output,
            5,
            1,
            False,
            f"FAILED: {reason}; git diff --check is required",
            details={"gitRepository": False, "failureReason": reason},
        )
    else:
        git = _run_subprocess_step("git-diff-check", git_command, repo, output, 5, timeout)
        git["details"] = {"gitRepository": True, "readOnly": True}
    steps.append(git)
    _print_progress(git)

    report = {
        "schemaVersion": 1,
        "repo": str(repo),
        "output": str(output),
        "startedAt": report_started,
        "verifiedAt": _utc_now(),
        "durationSeconds": round(max(0.0, time.monotonic() - overall_started), 6),
        "steps": steps,
        "passed": all(step["passed"] for step in steps),
        "hostedGitHubActionsExecuted": False,
    }
    report_path = output / REPORT_NAME
    with report_path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return report


def _positive_timeout(value: str) -> float:
    try:
        timeout = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if not math.isfinite(timeout) or timeout <= 0:
        raise argparse.ArgumentTypeError("must be finite and positive")
    return timeout


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--actionlint",
        type=Path,
        default=validate_workflows.DEFAULT_ACTIONLINT,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--timeout",
        type=_positive_timeout,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="per-subprocess timeout in seconds (default: %(default)s)",
    )
    args = parser.parse_args(argv)
    try:
        report = run_ci(args.repo, args.output, args.actionlint, args.timeout)
    except CIUsageError as exc:
        print(f"atlas-ci: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        reason = exc.strerror or exc.__class__.__name__
        print(f"atlas-ci: evidence I/O failed: {reason}", file=sys.stderr)
        return 2

    print(
        json.dumps(
            {
                "passed": report["passed"],
                "report": str(Path(report["output"]) / REPORT_NAME),
                "hostedGitHubActionsExecuted": False,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
