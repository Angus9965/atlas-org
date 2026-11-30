#!/usr/bin/env python3
"""Stream files and report counts of prohibited plaintext categories.

The scanner never includes matched text in its output. It reads regular files in
bounded chunks, retains only a small overlap for boundary-spanning matches, and
skips symbolic links and Windows reparse points during traversal.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import BinaryIO, Dict, Iterator, List, Optional, Sequence


DEFAULT_CHUNK_SIZE = 1024 * 1024
# All expressions are deliberately bounded. This overlap is larger than any
# possible match, so a match cannot be lost between consecutive read buffers.
OVERLAP_SIZE = 1024

CATEGORIES = (
    "age_secret_identity",
    "private_key_pem",
    "api_token",
    "bearer_token",
    "credential_assignment",
)

_CREDENTIAL_NAME = (
    rb"api[_-]?key|api[_-]?secret|access[_-]?token|auth[_-]?token|"
    rb"client[_-]?secret|secret(?:[_-]?key)?|password|passwd|pwd|token|"
    rb"aws[_-]?secret[_-]?access[_-]?key|private[_-]?key"
)

_QUOTED_VALUE = rb"(?:\"[^\"\r\n]{8,512}\"|'[^'\r\n]{8,512}')"
_UNQUOTED_VALUE = rb"[A-Za-z0-9_./+=:@%-]{8}"
_CREDENTIAL_KEY = rb"[A-Za-z0-9_-]{0,64}(?:" + _CREDENTIAL_NAME + rb")[A-Za-z0-9_-]{0,64}"
_UPPER_CREDENTIAL_KEY = rb"[A-Z0-9_]*(?:API_KEY|API_SECRET|ACCESS_TOKEN|AUTH_TOKEN|CLIENT_SECRET|SECRET_KEY|SECRET|PASSWORD|PASSWD|PWD|TOKEN|PRIVATE_KEY)[A-Z0-9_]*"
_LOWER_CREDENTIAL_KEY = rb"(?:api_key|api_secret|access_token|auth_token|client_secret|secret|password|passwd|pwd|token|private_key)"

_PATTERNS = {
    "age_secret_identity": re.compile(rb"AGE-SECRET-" rb"KEY-1"),
    "private_key_pem": re.compile(
        rb"-----BEGIN (?:[A-Z0-9]+ ){0,4}PRIVATE " rb"KEY-----"
    ),
    # Matching a bounded prefix is sufficient to classify a token and avoids
    # retaining or reporting the token itself.
    "api_token": re.compile(
        rb"(?<![A-Za-z0-9])(?:sk|nvapi)-[A-Za-z0-9_-]{8}"
    ),
    "bearer_token": re.compile(
        rb"(?<![A-Za-z0-9])Bearer[ \t]{1,16}[A-Za-z0-9._~+/=-]{8}",
        re.IGNORECASE,
    ),
    "credential_assignment": re.compile(
        rb"(?<![A-Za-z0-9_])(?:"
        + rb"[\"'](?i:" + _CREDENTIAL_KEY + rb")[\"'][ \t]{0,32}(?:=|:)[ \t]{0,32}" + _QUOTED_VALUE
        + rb"|(?:export[ \t]{1,16})?" + _UPPER_CREDENTIAL_KEY
        + rb"[ \t]{0,32}(?:=|:)[ \t]{0,32}(?:" + _QUOTED_VALUE + rb"|" + _UNQUOTED_VALUE + rb")"
        + rb"|" + _LOWER_CREDENTIAL_KEY + rb"[ \t]{0,32}(?:=|:)[ \t]{0,32}" + _QUOTED_VALUE
        + rb")"
    ),
}


def _safe_credential_example(match: bytes) -> bool:
    """Exclude masked references, placeholders, filenames, and env identifiers."""
    lowered = match.lower()
    if any(marker in lowered for marker in (b'<masked>', b'<redacted>', b'${', b'op://', b'...')):
        return True
    if re.search(rb"your-[a-z]+-here", lowered):
        return True
    if re.search(rb"[\"']<[^>\r\n]+>[\"']", match):
        return True
    if re.search(rb"[\"'][^\"'\r\n]+\.(?:json|ya?ml|pem|key|p12|pfx|env)[\"']", lowered):
        return True
    if re.search(rb"(?:=|:)[ \t]*[A-Z][A-Z0-9_]{7,}(?:\s|$)", match):
        return True
    return False


class ScanError(Exception):
    """A usage, traversal, or file-reading error safe to show to the user."""


def _empty_counts() -> Dict[str, int]:
    return {category: 0 for category in CATEGORIES}


def scan_stream(stream: BinaryIO, chunk_size: int = DEFAULT_CHUNK_SIZE) -> dict:
    """Scan a binary stream without reading more than chunk_size at once."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    digest = hashlib.sha256()
    counts = _empty_counts()
    size = 0
    carry = b""

    while True:
        chunk = stream.read(chunk_size)
        if not chunk:
            break
        if not isinstance(chunk, bytes):
            chunk = bytes(chunk)

        digest.update(chunk)
        size += len(chunk)
        data = carry + chunk
        carry_length = len(carry)

        for category, pattern in _PATTERNS.items():
            for match in pattern.finditer(data):
                # Matches ending in the carry were counted by the prior buffer.
                # Matches extending into this chunk have not been counted yet.
                if match.end() > carry_length:
                    if category == "credential_assignment" and _safe_credential_example(match.group(0)):
                        continue
                    counts[category] += 1

        carry = data[-OVERLAP_SIZE:]

    return {"size": size, "sha256": digest.hexdigest(), "categories": counts}


def scan_file(path: Path, chunk_size: int = DEFAULT_CHUNK_SIZE) -> dict:
    """Scan one regular file and return only metadata and category counts."""
    try:
        with path.open("rb") as stream:
            return scan_stream(stream, chunk_size)
    except OSError as exc:
        raise ScanError(f"cannot read file '{path}': {exc.strerror or exc}") from exc


def _is_link_or_reparse(entry: os.DirEntry) -> bool:
    """Return true for links, junctions, and other Windows reparse points."""
    if entry.is_symlink():
        return True
    info = entry.stat(follow_symlinks=False)
    attributes = getattr(info, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return bool(attributes & reparse_flag)


def _walk_regular_files(root: Path, report_path: Path) -> Iterator[Path]:
    """Yield regular files below root without following directory links."""
    report_absolute = Path(os.path.abspath(os.fspath(report_path)))
    report_normalized = os.path.normcase(os.fspath(report_absolute))
    pending = [root]

    while pending:
        directory = pending.pop()
        try:
            with os.scandir(directory) as iterator:
                entries = sorted(iterator, key=lambda entry: entry.name)
        except OSError as exc:
            raise ScanError(
                f"cannot read directory '{directory}': {exc.strerror or exc}"
            ) from exc

        for entry in entries:
            path = Path(entry.path)
            try:
                if _is_link_or_reparse(entry):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    pending.append(path)
                    continue
                if not entry.is_file(follow_symlinks=False):
                    continue
            except OSError as exc:
                raise ScanError(
                    f"cannot inspect path '{path}': {exc.strerror or exc}"
                ) from exc

            entry_normalized = os.path.normcase(os.path.abspath(os.fspath(path)))
            if entry_normalized == report_normalized:
                continue
            yield path


def scan_root(
    root: Path,
    report_path: Path,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> dict:
    """Recursively scan root and construct a JSON-serializable report."""
    if chunk_size <= 0:
        raise ScanError("chunk size must be positive")

    root = Path(root)
    try:
        root_info = root.lstat()
    except OSError as exc:
        raise ScanError(f"cannot access root '{root}': {exc.strerror or exc}") from exc

    attributes = getattr(root_info, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    if root.is_symlink() or (attributes & reparse_flag):
        raise ScanError("root must not be a symbolic link or reparse point")
    if not stat.S_ISDIR(root_info.st_mode):
        raise ScanError(f"root is not a directory: '{root}'")

    try:
        root = root.resolve(strict=True)
    except OSError as exc:
        raise ScanError(f"cannot resolve root '{root}': {exc.strerror or exc}") from exc

    files: List[dict] = []
    total_bytes = 0
    total_findings = 0

    for path in _walk_regular_files(root, Path(report_path)):
        result = scan_file(path, chunk_size)
        relative_path = path.relative_to(root).as_posix()
        findings = sum(result["categories"].values())
        files.append(
            {
                "path": relative_path,
                "size": result["size"],
                "sha256": result["sha256"],
                "categories": result["categories"],
            }
        )
        total_bytes += result["size"]
        total_findings += findings

    return {
        "files": files,
        "total_files": len(files),
        "total_bytes": total_bytes,
        "total_findings": total_findings,
        "passed": total_findings == 0,
    }


def write_report(report_path: Path, report: dict) -> None:
    """Write the count-only report as UTF-8 JSON."""
    try:
        with Path(report_path).open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except OSError as exc:
        raise ScanError(
            f"cannot write report '{report_path}': {exc.strerror or exc}"
        ) from exc


def _positive_integer(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return number


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Stream files and report prohibited plaintext category counts only."
    )
    parser.add_argument("root", type=Path, help="directory to scan recursively")
    parser.add_argument("report", type=Path, help="JSON report output path")
    parser.add_argument(
        "--chunk-size",
        type=_positive_integer,
        default=DEFAULT_CHUNK_SIZE,
        help=f"bytes read per operation (default: {DEFAULT_CHUNK_SIZE})",
    )
    args = parser.parse_args(argv)

    try:
        report = scan_root(args.root, args.report, args.chunk_size)
        write_report(args.report, report)
    except ScanError as exc:
        print(f"scan_ciphertext: {exc}", file=sys.stderr)
        return 2

    print(
        f"Scanned {report['total_files']} file(s), "
        f"{report['total_bytes']} byte(s); "
        f"findings: {report['total_findings']}; report: {args.report}"
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
