"""Tests for tools/scan_ciphertext.py using only synthetic temporary data."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ORG_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORG_ROOT / "tools"))

import scan_ciphertext  # noqa: E402


class GeneratedZeroStream:
    """A large stream that never allocates its complete synthetic contents."""

    def __init__(self, length: int) -> None:
        self.remaining = length
        self.requests = []

    def read(self, size: int = -1) -> bytes:
        self.requests.append(size)
        if size < 0:
            raise AssertionError("scanner attempted an unbounded read")
        amount = min(size, self.remaining)
        self.remaining -= amount
        return b"\x00" * amount


class CiphertextScannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.samples = {
            "age_secret_identity": b"AGE-SECRET-" b"KEY-1" + b"Q" * 32,
            "private_key_pem": b"-----BEGIN OPENSSH PRIVATE " b"KEY-----",
            "api_token": b"nvapi-" + b"A" * 24,
            "bearer_token": b"Bearer " + b"B" * 20,
            "credential_assignment": b'"api_' b'key": "' + b"C" * 20 + b'"',
        }

    def test_chunk_boundary_detection_for_every_category(self) -> None:
        for category, sample in self.samples.items():
            for chunk_size in (1, 3, 7, 16):
                with self.subTest(category=category, chunk_size=chunk_size):
                    payload = b"prefix\x00" + sample + b"\nsuffix"
                    result = scan_ciphertext.scan_stream(
                        io.BytesIO(payload), chunk_size=chunk_size
                    )
                    self.assertEqual(result["categories"][category], 1)
                    self.assertEqual(sum(result["categories"].values()), 1)

    def test_no_secret_text_in_stdout_stderr_or_report(self) -> None:
        identity = self.samples["age_secret_identity"]
        api_token = self.samples["api_token"]
        bearer_value = b"B" * 20
        credential_value = b"C" * 20
        private_header = self.samples["private_key_pem"]
        payload = b"\n".join(self.samples.values()) + b"\n"

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "synthetic.txt").write_bytes(payload)
            report_path = root / "report.json"
            stdout = io.StringIO()
            stderr = io.StringIO()

            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = scan_ciphertext.main(
                    [str(root), str(report_path), "--chunk-size", "5"]
                )

            self.assertEqual(exit_code, 1)
            report_bytes = report_path.read_bytes()
            observable = stdout.getvalue().encode() + stderr.getvalue().encode() + report_bytes
            for secret in (
                identity,
                api_token,
                bearer_value,
                credential_value,
                private_header,
            ):
                self.assertNotIn(secret, observable)

            report = json.loads(report_bytes)
            self.assertEqual(report["total_files"], 1)
            self.assertEqual(report["total_findings"], 5)
            self.assertFalse(report["passed"])
            self.assertNotIn("snippets", report)
            self.assertNotIn("values", report)

            # A report inside the root is excluded on subsequent scans.
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                second_exit = scan_ciphertext.main([str(root), str(report_path)])
            self.assertEqual(second_exit, 1)
            self.assertEqual(json.loads(report_path.read_text(encoding="utf-8"))["total_files"], 1)

    def test_empty_clean_binary(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "empty.bin").write_bytes(b"")
            report = scan_ciphertext.scan_root(root, root / "report.json")

            self.assertTrue(report["passed"])
            self.assertEqual(report["total_files"], 1)
            self.assertEqual(report["total_bytes"], 0)
            self.assertEqual(report["total_findings"], 0)
            self.assertEqual(report["files"][0]["size"], 0)
            self.assertEqual(
                report["files"][0]["sha256"], hashlib.sha256(b"").hexdigest()
            )
            self.assertTrue(
                all(count == 0 for count in report["files"][0]["categories"].values())
            )

    def test_large_file_uses_bounded_streaming_reads(self) -> None:
        length = 8 * 1024 * 1024 + 123
        chunk_size = 64 * 1024
        stream = GeneratedZeroStream(length)

        result = scan_ciphertext.scan_stream(stream, chunk_size=chunk_size)

        self.assertEqual(result["size"], length)
        self.assertGreater(len(stream.requests), 100)
        self.assertTrue(all(0 < request <= chunk_size for request in stream.requests))
        expected_hash = hashlib.sha256()
        for _ in range(length // (1024 * 1024)):
            expected_hash.update(b"\x00" * (1024 * 1024))
        expected_hash.update(b"\x00" * (length % (1024 * 1024)))
        self.assertEqual(result["sha256"], expected_hash.hexdigest())
        self.assertEqual(result["categories"], {name: 0 for name in scan_ciphertext.CATEGORIES})

    def test_masked_references_and_filename_values_do_not_trigger(self) -> None:
        payload = (
            b'api_key: "your-key-here"\n'
            b'"apiKey": "<MASKED>"\n'
            b'"apiKey": "${BIFROST_VK}"\n'
            b'OPENAI_API_KEY="op://Private/OpenAI/api key"\n'
            b'API_KEY=OP_SERVICE_ACCOUNT_TOKEN\n'
            b'SECRET_NAMES = {"auth.json"}\n'
        )
        result = scan_ciphertext.scan_stream(io.BytesIO(payload), chunk_size=11)
        self.assertEqual(result["categories"]["credential_assignment"], 0)
        self.assertEqual(sum(result["categories"].values()), 0)

    def test_private_age_identity_detection(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "synthetic-identity.txt").write_bytes(
                b"before\n" + self.samples["age_secret_identity"] + b"\nafter"
            )
            report = scan_ciphertext.scan_root(
                root, root / "report.json", chunk_size=4
            )

            self.assertEqual(report["total_findings"], 1)
            self.assertEqual(
                report["files"][0]["categories"]["age_secret_identity"], 1
            )
            self.assertFalse(report["passed"])

    def test_json_toml_and_env_credential_assignments(self) -> None:
        payload = (
            b'{"api_' b'key": "json-value-123"}\n'
            b"client_" b"sec" b"ret = 'toml-value-123'\n"
            b"export OPENAI_" b"API_K" b"EY=env-value-123\n"
        )
        result = scan_ciphertext.scan_stream(io.BytesIO(payload), chunk_size=9)
        self.assertEqual(result["categories"]["credential_assignment"], 3)
        self.assertEqual(sum(result["categories"].values()), 3)

    def test_short_and_unterminated_credential_values_do_not_trigger(self) -> None:
        payload = b"\n".join(
            (
                b"API_KEY=1234567",
                b'password = "1234567"',
                b"client_secret = '1234567'",
                b'token = "12345678',
                b"secret = '12345678",
                b"pwd=",
            )
        )
        for chunk_size in (1, 5, 64):
            with self.subTest(chunk_size=chunk_size):
                result = scan_ciphertext.scan_stream(
                    io.BytesIO(payload), chunk_size=chunk_size
                )
                self.assertEqual(result["categories"]["credential_assignment"], 0)
                self.assertEqual(sum(result["categories"].values()), 0)

    def test_eight_character_and_longer_structured_values_trigger(self) -> None:
        payload = b"\n".join(
            (
                b"API_" b"K" b"EY=12345678",
                b'pass' b'word = "12345678"',
                b"client_" b"sec" b"ret = '12345678'",
                b'access_' b'tok' b'en = "longer value!"',
                b"export OPENAI_" b"API_K" b"EY=env-value-123",
            )
        )
        for chunk_size in (1, 9, 64):
            with self.subTest(chunk_size=chunk_size):
                result = scan_ciphertext.scan_stream(
                    io.BytesIO(payload), chunk_size=chunk_size
                )
                self.assertEqual(result["categories"]["credential_assignment"], 5)
                self.assertEqual(sum(result["categories"].values()), 5)

    def test_structured_credential_values_are_not_emitted(self) -> None:
        quoted_value = b"quoted-value-123"
        unquoted_value = b"Unquoted_12345"
        payload = (
            b'pass' b'word = "' + quoted_value + b'"\n'
            b"OPENAI_" b"API_K" b"EY=" + unquoted_value + b"\n"
        )

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "credentials.txt").write_bytes(payload)
            report_path = root / "report.json"
            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = scan_ciphertext.main(
                    [str(root), str(report_path), "--chunk-size", "3"]
                )

            self.assertEqual(exit_code, 1)
            report_bytes = report_path.read_bytes()
            observable = stdout.getvalue().encode() + stderr.getvalue().encode() + report_bytes
            self.assertNotIn(quoted_value, observable)
            self.assertNotIn(unquoted_value, observable)
            report = json.loads(report_bytes)
            self.assertEqual(report["total_findings"], 2)
            self.assertEqual(
                report["files"][0]["categories"]["credential_assignment"], 2
            )

    def test_symlinked_files_and_directories_are_not_followed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            root = base / "root"
            outside = base / "outside"
            root.mkdir()
            outside.mkdir()
            (root / "clean.bin").write_bytes(b"clean")
            (outside / "secret.txt").write_bytes(self.samples["age_secret_identity"])

            try:
                os.symlink(outside, root / "linked-directory", target_is_directory=True)
                os.symlink(outside / "secret.txt", root / "linked-file")
            except (NotImplementedError, OSError) as exc:
                if os.name != "nt":
                    self.skipTest(f"symbolic links unavailable: {exc}")
                # Directory junctions do not normally require the Windows
                # symlink privilege and exercise the same reparse-point guard.
                subprocess.run(
                    ["cmd", "/c", "mklink", "/J", str(root / "linked-directory"), str(outside)],
                    check=True,
                    capture_output=True,
                    text=True,
                )

            report = scan_ciphertext.scan_root(root, root / "report.json")
            self.assertEqual(report["total_files"], 1)
            self.assertEqual(report["total_findings"], 0)
            self.assertEqual(report["files"][0]["path"], "clean.bin")

    def test_io_error_returns_two_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            missing = Path(temporary) / "missing"
            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = scan_ciphertext.main(
                    [str(missing), str(Path(temporary) / "report.json")]
                )
            self.assertEqual(exit_code, 2)
            self.assertEqual(stdout.getvalue(), "")
            self.assertNotIn("Traceback", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
