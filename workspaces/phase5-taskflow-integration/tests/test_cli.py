from contextlib import contextmanager, redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from inspection_queue.cli import main
from inspection_queue.models import Inspection
from inspection_queue.storage import save_inspections


class _TrackedStream:
    def __init__(self, stream, events):
        self.stream = stream
        self.events = events

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception, traceback):
        try:
            return self.stream.__exit__(exception_type, exception, traceback)
        finally:
            self.events.append("close")

    def flush(self):
        self.events.append("flush")
        return self.stream.flush()

    def __getattr__(self, name):
        return getattr(self.stream, name)


class _FaultStream:
    def __init__(self, stream, fault):
        self.stream = stream
        self.fault = fault

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception, traceback):
        if self.fault == "close":
            self.stream.close()
            raise OSError("close boom")
        return self.stream.__exit__(exception_type, exception, traceback)

    def write(self, value):
        if self.fault == "write":
            raise OSError("write boom")
        return self.stream.write(value)

    def flush(self):
        if self.fault == "flush":
            raise OSError("flush boom")
        return self.stream.flush()

    def close(self):
        if self.fault == "close":
            self.stream.close()
            raise OSError("close boom")
        return self.stream.close()

    def __getattr__(self, name):
        return getattr(self.stream, name)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            Inspection("I1", "Medium open", "medium", "open", "Zoë 東京 🚀"),
            Inspection("I2", "Critical closed", "critical", "closed"),
            Inspection("I3", "High open", "high", "open"),
            Inspection("I4", "Low closed", "low", "closed"),
            Inspection("I5", "Critical open", "critical", "open"),
            Inspection("I6", "Medium closed", "medium", "closed"),
        ]

    def invoke(self, arguments):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(arguments)
        return result, stdout.getvalue(), stderr.getvalue()

    def save_records(self, path, records=None):
        save_inspections(path, self.records if records is None else records)

    def output_ids(self, output):
        return [json.loads(line)["id"] for line in output.splitlines()]

    def test_add_and_list(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["--file", str(path), "add", "a", "Alpha", "--severity", "high"]), 0)
                self.assertEqual(main(["--file", str(path), "list"]), 0)
            lines = output.getvalue().strip().splitlines()
            self.assertEqual(json.loads(lines[0])["id"], "a")
            self.assertEqual(json.loads(lines[1])["severity"], "high")

    def test_existing_records_list(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            save_inspections(path, [Inspection("b", "Beta", "critical", "closed")])
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["--file", str(path), "list"]), 0)
            self.assertEqual(json.loads(output.getvalue())["status"], "closed")

    def test_list_no_filters_jsonl_and_source_unchanged(self):
        """T01: baseline order is exact and the source bytes are unchanged."""
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            self.save_records(path)
            before = path.read_bytes()

            result, output, errors = self.invoke(["--file", str(path), "list"])

            self.assertEqual(result, 0)
            self.assertEqual(errors, "")
            self.assertEqual(self.output_ids(output), ["I1", "I2", "I3", "I4", "I5", "I6"])
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(
                output.splitlines()[0],
                json.dumps(
                    self.records[0].to_dict(),
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
            )

    def test_list_all_minimum_severities(self):
        """T02-T05: thresholds are inclusive and filtered ties are stable."""
        cases = (
            ("critical", ["I2", "I5"]),
            ("high", ["I2", "I5", "I3"]),
            ("medium", ["I2", "I5", "I3", "I1", "I6"]),
            ("low", ["I2", "I5", "I3", "I1", "I6", "I4"]),
        )
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            self.save_records(path)
            for severity, expected in cases:
                with self.subTest(severity=severity):
                    result, output, errors = self.invoke(
                        ["--file", str(path), "list", "--min-severity", severity]
                    )
                    self.assertEqual((result, errors), (0, ""))
                    self.assertEqual(self.output_ids(output), expected)

    def test_list_status_and_combined_filters(self):
        """T06-T08: status is exact and combines with severity using AND."""
        cases = (
            (["--status", "open"], ["I5", "I3", "I1"]),
            (["--status", "closed"], ["I2", "I6", "I4"]),
            (["--min-severity", "high", "--status", "open"], ["I5", "I3"]),
        )
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            self.save_records(path)
            for filters, expected in cases:
                with self.subTest(filters=filters):
                    result, output, errors = self.invoke(
                        ["--file", str(path), "list", *filters]
                    )
                    self.assertEqual((result, errors), (0, ""))
                    self.assertEqual(self.output_ids(output), expected)

    def test_empty_list_summary_and_export(self):
        """T09: every command represents the same empty population."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "records.json"
            destination = root / "empty.json"
            self.save_records(source, [Inspection("E1", "No match", "low", "open")])
            filters = ["--min-severity", "critical", "--status", "closed"]
            expected_summary = (
                '{"total":0,"severity":{"critical":0,"high":0,"medium":0,"low":0},'
                '"status":{"open":0,"closed":0}}\n'
            )

            list_result = self.invoke(["--file", str(source), "list", *filters])
            summary_result = self.invoke(["--file", str(source), "summary", *filters])
            export_result = self.invoke(
                ["--file", str(source), "export", "--output", str(destination), *filters]
            )

            self.assertEqual(list_result, (0, "", ""))
            self.assertEqual(summary_result, (0, expected_summary, ""))
            self.assertEqual(export_result, (0, "", ""))
            self.assertEqual(destination.read_bytes(), b"[]\n")

    def test_summary_high_open_exact_bytes(self):
        """T10: high/open counts and serialized key order are exact."""
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            self.save_records(path)
            result, output, errors = self.invoke(
                [
                    "--file",
                    str(path),
                    "summary",
                    "--min-severity",
                    "high",
                    "--status",
                    "open",
                ]
            )
            self.assertEqual(result, 0)
            self.assertEqual(errors, "")
            self.assertEqual(
                output,
                '{"total":2,"severity":{"critical":1,"high":1,"medium":0,"low":0},'
                '"status":{"open":2,"closed":0}}\n',
            )

    def test_summary_unfiltered_counts_and_group_order(self):
        """T11: unfiltered totals and all fixed groups reconcile."""
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            self.save_records(path)
            result, output, errors = self.invoke(["--file", str(path), "summary"])
            self.assertEqual((result, errors), (0, ""))
            self.assertEqual(
                output,
                '{"total":6,"severity":{"critical":2,"high":1,"medium":2,"low":1},'
                '"status":{"open":3,"closed":3}}\n',
            )

    def test_export_reconciles_with_list_and_summary(self):
        """T12: export has the high/open population, order, and trailing LF."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "records.json"
            destination = root / "export.json"
            self.save_records(source)
            filters = ["--min-severity", "high", "--status", "open"]

            list_result = self.invoke(["--file", str(source), "list", *filters])
            summary_result = self.invoke(["--file", str(source), "summary", *filters])
            export_result = self.invoke(
                ["--file", str(source), "export", "--output", str(destination), *filters]
            )

            self.assertEqual(export_result, (0, "", ""))
            payload = destination.read_bytes()
            self.assertTrue(payload.endswith(b"\n"))
            exported = json.loads(payload.decode("utf-8"))
            listed = [json.loads(line) for line in list_result[1].splitlines()]
            self.assertEqual(exported, listed)
            self.assertEqual([record["id"] for record in exported], ["I5", "I3"])
            self.assertEqual(json.loads(summary_result[1])["total"], len(exported))

    def test_unicode_export_is_literal_strict_utf8_without_bom(self):
        """T13: Unicode round-trips literally without a BOM or ASCII escapes."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "records.json"
            destination = root / "unicode.json"
            self.save_records(source)

            result, output, errors = self.invoke(
                ["--file", str(source), "export", "--output", str(destination)]
            )

            self.assertEqual((result, output, errors), (0, "", ""))
            payload = destination.read_bytes()
            self.assertFalse(payload.startswith(b"\xef\xbb\xbf"))
            text = payload.decode("utf-8", errors="strict")
            self.assertIn("Zoë 東京 🚀", text)
            self.assertNotIn("\\u", text)
            self.assertEqual(json.loads(text), [record.to_dict() for record in self.records])

    def test_export_creates_nested_parent_without_temporary_leftovers(self):
        """T14: nested parents and one complete destination are created."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "records.json"
            parent = root / "nested" / "exports"
            destination = parent / "queue.json"
            self.save_records(source)

            result, output, errors = self.invoke(
                ["--file", str(source), "export", "--output", str(destination)]
            )

            self.assertEqual((result, output, errors), (0, "", ""))
            self.assertEqual(list(parent.iterdir()), [destination])
            self.assertEqual(len(json.loads(destination.read_text(encoding="utf-8"))), 6)

    def test_existing_destination_remains_until_replacement(self):
        """T15: old bytes remain at replacement and new bytes are complete."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "records.json"
            destination = root / "queue.json"
            self.save_records(source)
            old_bytes = b"old destination bytes\n"
            destination.write_bytes(old_bytes)
            observed = {}
            real_replace = os.replace

            def checked_replace(temporary_path, target):
                observed["before"] = destination.read_bytes()
                observed["temporary_parent"] = Path(temporary_path).parent
                observed["target"] = Path(target)
                return real_replace(temporary_path, target)

            with mock.patch("inspection_queue.cli.os.replace", side_effect=checked_replace) as replace:
                result, output, errors = self.invoke(
                    ["--file", str(source), "export", "--output", str(destination)]
                )

            self.assertEqual((result, output, errors), (0, "", ""))
            replace.assert_called_once()
            self.assertEqual(observed["before"], old_bytes)
            self.assertEqual(observed["temporary_parent"], destination.parent)
            self.assertEqual(observed["target"], destination)
            self.assertEqual(len(json.loads(destination.read_text(encoding="utf-8"))), 6)
            self.assertEqual(set(root.iterdir()), {source, destination})

    def test_export_same_parent_operation_order(self):
        """T16: same-parent write, flush, file fsync, close precede replace."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "records.json"
            destination = root / "queue.json"
            self.save_records(source)
            events = []
            temporary_parents = []
            real_mkstemp = tempfile.mkstemp
            real_fdopen = os.fdopen
            real_fsync = os.fsync
            real_replace = os.replace
            real_dump = json.dump

            def tracked_mkstemp(*args, **kwargs):
                events.append("mkstemp")
                temporary_parents.append(Path(kwargs["dir"]))
                return real_mkstemp(*args, **kwargs)

            def tracked_fdopen(*args, **kwargs):
                events.append("fdopen")
                return _TrackedStream(real_fdopen(*args, **kwargs), events)

            def tracked_dump(*args, **kwargs):
                events.append("dump")
                return real_dump(*args, **kwargs)

            def tracked_fsync(descriptor):
                events.append("fsync")
                return real_fsync(descriptor)

            def tracked_replace(*args):
                events.append("replace")
                return real_replace(*args)

            with (
                mock.patch("inspection_queue.cli.tempfile.mkstemp", side_effect=tracked_mkstemp),
                mock.patch("inspection_queue.cli.os.fdopen", side_effect=tracked_fdopen),
                mock.patch("inspection_queue.cli.json.dump", side_effect=tracked_dump),
                mock.patch("inspection_queue.cli.os.fsync", side_effect=tracked_fsync),
                mock.patch("inspection_queue.cli.os.replace", side_effect=tracked_replace),
            ):
                result, output, errors = self.invoke(
                    ["--file", str(source), "export", "--output", str(destination)]
                )

            self.assertEqual((result, output, errors), (0, "", ""))
            self.assertEqual(temporary_parents, [destination.parent])
            self.assertEqual(
                events,
                ["mkstemp", "fdopen", "dump", "flush", "fsync", "close", "replace"],
            )

    @contextmanager
    def export_fault(self, fault):
        if fault == "serialization":
            with mock.patch(
                "inspection_queue.cli.json.dump",
                side_effect=ValueError("serialization boom"),
            ):
                yield
            return
        if fault in {"write", "flush", "close"}:
            real_fdopen = os.fdopen

            def faulty_fdopen(*args, **kwargs):
                return _FaultStream(real_fdopen(*args, **kwargs), fault)

            with mock.patch("inspection_queue.cli.os.fdopen", side_effect=faulty_fdopen):
                yield
            return
        target = "inspection_queue.cli.os.fsync" if fault == "fsync" else "inspection_queue.cli.os.replace"
        with mock.patch(target, side_effect=OSError(f"{fault} boom")):
            yield

    def test_export_faults_preserve_destination_and_clean_temporary_files(self):
        """T17: every injected export fault returns 2 without partial output."""
        for fault in ("serialization", "write", "flush", "fsync", "close", "replace"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "records.json"
                destination = root / "queue.json"
                self.save_records(source)
                old_bytes = b"old destination bytes\n"
                destination.write_bytes(old_bytes)

                with self.export_fault(fault):
                    result, output, errors = self.invoke(
                        ["--file", str(source), "export", "--output", str(destination)]
                    )

                self.assertEqual(result, 2)
                self.assertEqual(output, "")
                self.assertTrue(errors.startswith("error: export "))
                self.assertEqual(errors.count("\n"), 1)
                self.assertEqual(destination.read_bytes(), old_bytes)
                self.assertEqual(set(root.iterdir()), {source, destination})

    def test_export_rejects_source_output_collisions_before_loading(self):
        for alias_kind in ("same-path", "resolved", "hardlink"):
            with self.subTest(alias_kind=alias_kind), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "records.json"
                self.save_records(source)
                before = source.read_bytes()
                if alias_kind == "same-path":
                    destination = source
                elif alias_kind == "resolved":
                    destination = root / "missing" / ".." / "records.json"
                else:
                    destination = root / "alias.json"
                    os.link(source, destination)

                with (
                    mock.patch("inspection_queue.cli.load_inspections") as load,
                    mock.patch("inspection_queue.cli.tempfile.mkstemp") as make_temporary,
                ):
                    result, output, errors = self.invoke(
                        [
                            "--file",
                            str(source),
                            "export",
                            "--output",
                            str(destination),
                            "--min-severity",
                            "critical",
                        ]
                    )

                self.assertEqual(result, 2)
                self.assertEqual(output, "")
                self.assertEqual(errors, "error: export --output must differ from --file\n")
                load.assert_not_called()
                make_temporary.assert_not_called()
                self.assertEqual(source.read_bytes(), before)
                if alias_kind == "hardlink":
                    self.assertEqual(destination.read_bytes(), before)
                self.assertEqual(list(root.rglob("*.tmp")), [])

    def test_argument_errors_are_exact_and_do_not_read_or_mutate(self):
        """T18: argument failures are concise and precede all I/O."""
        cases = (
            (["--file", "{source}", "list", "--min-severity", "urgent"], "invalid --min-severity 'urgent'; expected critical, high, medium, or low"),
            (["--file", "{source}", "list", "--status", "pending"], "invalid --status 'pending'; expected open or closed"),
            (["--file", "{source}", "export"], "export requires --output PATH"),
            ([], "a command is required: list, summary, or export"),
            (["--file", "{source}", "list", "--status", "open", "--status", "closed"], "--status may be supplied only once"),
            (["--file", "{source}", "export", "--output", "{destination}", "--output", "{other}"], "--output may be supplied only once"),
            (["--file", "{source}", "list", "--unknown"], "unrecognized arguments: --unknown"),
            (["--file", "{source}", "inspect"], "unknown command: inspect"),
            (["--file", "{source}", "export", "--output"], "--output requires a value"),
            (["--file", "{source}", "list", "--min-s", "critical"], "unrecognized arguments: --min-s critical"),
            (["--file", "{source}", "summary", "--stat", "open"], "unrecognized arguments: --stat open"),
            (["--file", "{source}", "export", "--output", "{destination}", "--out", "literal"], "unrecognized arguments: --out literal"),
            (["--fi=missing.json", "list"], "unrecognized arguments: --fi=missing.json"),
            (["--file", "{source}", "add", "A", "Alpha", "--severity", "high", "--sev", "high"], "unrecognized arguments: --sev high"),
            (["--file", "{source}", "list", "--unknown", "first", "--other", "second"], "unrecognized arguments: --unknown first --other second"),
            (["--file", "{source}", "export", "--output", ""], "--output PATH must not be empty"),
            (["--file", "{source}", "list", "--unknown\r\ninjected"], "unrecognized arguments: --unknown  injected"),
        )
        for arguments, message in cases:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "records.json"
                destination = root / "queue.json"
                other = root / "other.json"
                self.save_records(source)
                destination.write_bytes(b"old destination bytes\n")
                source_before = source.read_bytes()
                destination_before = destination.read_bytes()
                entries_before = sorted(path.name for path in root.iterdir())
                resolved = [
                    argument.format(source=source, destination=destination, other=other)
                    for argument in arguments
                ]

                with mock.patch("inspection_queue.cli.load_inspections") as load:
                    result, output, errors = self.invoke(resolved)

                self.assertEqual(result, 2)
                self.assertEqual(output, "")
                self.assertEqual(errors, f"error: {message}\n")
                load.assert_not_called()
                self.assertEqual(source.read_bytes(), source_before)
                self.assertEqual(destination.read_bytes(), destination_before)
                self.assertFalse(other.exists())
                self.assertEqual(sorted(path.name for path in root.iterdir()), entries_before)

    def test_duplicate_ids_fail_list_summary_and_export_without_mutation(self):
        """T19: duplicates never produce partial output or destination changes."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "records.json"
            destination = root / "queue.json"
            duplicates = [
                Inspection("D1", "Duplicate one", "low", "open"),
                Inspection("D1", "Duplicate two", "critical", "closed"),
            ]
            self.save_records(source, duplicates)
            destination.write_bytes(b"old destination bytes\n")
            source_before = source.read_bytes()
            destination_before = destination.read_bytes()
            commands = (
                ["--file", str(source), "list"],
                ["--file", str(source), "summary"],
                ["--file", str(source), "export", "--output", str(destination)],
            )

            for arguments in commands:
                with self.subTest(command=arguments[2]):
                    result, output, errors = self.invoke(arguments)
                    self.assertEqual(result, 2)
                    self.assertEqual(output, "")
                    self.assertEqual(errors, "error: duplicate inspection id: D1\n")
                    self.assertEqual(source.read_bytes(), source_before)
                    self.assertEqual(destination.read_bytes(), destination_before)
                    self.assertEqual(sorted(path.name for path in root.iterdir()), ["queue.json", "records.json"])

    def test_duplicate_error_sanitizes_embedded_crlf(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "records.json"
            identifier = "D\r\nINJECT"
            self.save_records(
                source,
                [
                    Inspection(identifier, "Duplicate one", "low", "open"),
                    Inspection(identifier, "Duplicate two", "high", "closed"),
                ],
            )
            before = source.read_bytes()

            result, output, errors = self.invoke(["--file", str(source), "list"])

            self.assertEqual(result, 2)
            self.assertEqual(output, "")
            self.assertEqual(errors, "error: duplicate inspection id: D  INJECT\n")
            self.assertEqual(errors.count("\n"), 1)
            self.assertNotIn("\r", errors)
            self.assertEqual(source.read_bytes(), before)

    def test_global_and_subcommand_help_are_accessible_without_side_effects(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "records.json"
            destination = root / "queue.json"
            cases = (
                ["--file", str(source), "--help"],
                ["--file", str(source), "add", "--help"],
                ["--file", str(source), "list", "--help"],
                ["--file", str(source), "summary", "--help"],
                ["--file", str(source), "export", "--output", str(destination), "--help"],
            )
            required_text = (
                "inclusive",
                "AND",
                "JSON Lines",
                "one JSON object",
                "one JSON array",
                "0 for success or help",
                "2 for argument",
            )

            for arguments in cases:
                with self.subTest(arguments=arguments):
                    stdout = io.StringIO()
                    stderr = io.StringIO()
                    with (
                        mock.patch("inspection_queue.cli.load_inspections") as load,
                        mock.patch("inspection_queue.cli.save_inspections") as save,
                        mock.patch("inspection_queue.cli.write_export") as export,
                        redirect_stdout(stdout),
                        redirect_stderr(stderr),
                        self.assertRaises(SystemExit) as raised,
                    ):
                        main(arguments)

                    self.assertEqual(raised.exception.code, 0)
                    self.assertEqual(stderr.getvalue(), "")
                    help_text = stdout.getvalue()
                    for text in required_text:
                        self.assertIn(text, help_text)
                    self.assertNotIn("\x1b", help_text)
                    load.assert_not_called()
                    save.assert_not_called()
                    export.assert_not_called()
                    self.assertFalse(source.exists())
                    self.assertFalse(destination.exists())

    def test_real_entrypoint_emits_unicode_utf8_lf(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "records.json"
            self.save_records(source)
            before = source.read_bytes()
            project_root = Path(__file__).resolve().parents[1]
            environment = os.environ.copy()
            environment.update(
                {
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": str(project_root / "src"),
                    "PYTHONIOENCODING": "ascii",
                }
            )

            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "inspection_queue.cli",
                    "--file",
                    str(source),
                    "list",
                ],
                cwd=project_root,
                env=environment,
                capture_output=True,
                check=False,
            )

            self.assertEqual(
                completed.returncode,
                0,
                completed.stderr.decode("utf-8", errors="replace"),
            )
            self.assertEqual(completed.stderr, b"")
            self.assertFalse(completed.stdout.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r\n", completed.stdout)
            self.assertIn("Zoë 東京 🚀".encode("utf-8"), completed.stdout)
            decoded = completed.stdout.decode("utf-8", errors="strict")
            self.assertEqual(
                [json.loads(line)["id"] for line in decoded.splitlines()],
                ["I1", "I2", "I3", "I4", "I5", "I6"],
            )
            self.assertEqual(source.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
