"""Fail closed on likely credentials without printing candidate values."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import re
import sys

SKIP = {'.git', 'node_modules', '__pycache__', '.venv', 'venv', 'dist', 'build', '.ecc'}
PATTERNS = {
    'private-key': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'github-token': re.compile(r'\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b'),
    'aws-access-key': re.compile(r'\bAKIA[0-9A-Z]{16}\b'),
    'generic-secret-assignment': re.compile(
        r'(?i)\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|password|client[_-]?secret)\b'
        r'\s*[:=]\s*["\'][^"\'\n]{12,}["\']'
    ),
    'bearer-credential': re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{24,}'),
}

def scan(root: Path) -> tuple[int, list[dict[str, object]]]:
    checked = 0
    findings: list[dict[str, object]] = []
    for directory, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in SKIP]
        for filename in filenames:
            path = Path(directory) / filename
            try:
                if path.stat().st_size > 5_000_000:
                    continue
                text = path.read_text(encoding='utf-8')
            except (OSError, UnicodeError):
                continue
            checked += 1
            for line_number, line in enumerate(text.splitlines(), 1):
                for rule, pattern in PATTERNS.items():
                    if pattern.search(line):
                        findings.append({'path': str(path.relative_to(root)), 'line': line_number, 'rule': rule})
    return checked, findings

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    checked, findings = scan(root)
    for finding in findings:
        print(f"POSSIBLE_SECRET {finding['path']}:{finding['line']} rule={finding['rule']}")
    print(f'Scanned {checked} files; possible secret findings: {len(findings)}')
    return int(bool(findings))

if __name__ == '__main__':
    sys.exit(main())
