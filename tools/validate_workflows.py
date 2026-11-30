"""Validate GitHub Actions syntax and ATLAS workflow security invariants."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from typing import Iterator, Optional, Sequence

DEFAULT_ACTIONLINT = Path(r'C:\ATLAS\tools\actionlint\v1.7.12\actionlint.exe')
SKIP_DIRECTORY_NAMES = frozenset({'.git', 'node_modules', 'dist', 'build'})


def is_workflow(path: Path) -> bool:
    """Match Actions workflow files, not Dependabot or issue/PR templates."""
    if path.name == 'dependabot.yml' or path.name.startswith('ISSUE_TEMPLATE'):
        return False
    return path.suffix in {'.yml', '.yaml'} and (
        path.parent.name == 'workflows'
        or (path.parent.name == 'github' and path.parent.parent.name == 'workflows')
    )


def _strip_yaml_comment(value: str) -> str:
    """Strip a YAML comment without treating # inside quotes as a comment."""
    quote = None
    escaped = False
    for index, character in enumerate(value):
        if escaped:
            escaped = False
            continue
        if quote == '"' and character == '\\':
            escaped = True
            continue
        if character in {'"', "'"}:
            if quote is None:
                quote = character
            elif quote == character:
                quote = None
            continue
        if character == '#' and quote is None and (
            index == 0 or value[index - 1] in {' ', '\t'}
        ):
            return value[:index]
    return value


def _event_scalar(value: str) -> str:
    value = _strip_yaml_comment(value).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        quote = value[0]
        value = value[1:-1]
        if quote == "'":
            value = value.replace("''", "'")
    return value.strip()


def _split_flow_items(value: str) -> list[str]:
    """Split flow YAML at top-level commas while respecting quotes/nesting."""
    items = []
    start = 0
    depth = 0
    quote = None
    escaped = False
    for index, character in enumerate(value):
        if escaped:
            escaped = False
            continue
        if quote == '"' and character == '\\':
            escaped = True
            continue
        if character in {'"', "'"}:
            if quote is None:
                quote = character
            elif quote == character:
                quote = None
            continue
        if quote is not None:
            continue
        if character in '[{':
            depth += 1
        elif character in ']}':
            depth = max(0, depth - 1)
        elif character == ',' and depth == 0:
            items.append(value[start:index])
            start = index + 1
    items.append(value[start:])
    return items


def _flow_mapping_key(value: str) -> Optional[str]:
    """Read a plain or quoted mapping key without parsing YAML 1.1 booleans."""
    depth = 0
    quote = None
    escaped = False
    for index, character in enumerate(value):
        if escaped:
            escaped = False
            continue
        if quote == '"' and character == '\\':
            escaped = True
            continue
        if character in {'"', "'"}:
            if quote is None:
                quote = character
            elif quote == character:
                quote = None
            continue
        if quote is not None:
            continue
        if character in '[{':
            depth += 1
        elif character in ']}':
            depth = max(0, depth - 1)
        elif character == ':' and depth == 0:
            return _event_scalar(value[:index])
    return None


def _inline_events(value: str) -> set[str]:
    value = _strip_yaml_comment(value).strip()
    if len(value) >= 2 and value[0] == '[' and value[-1] == ']':
        return {
            event
            for item in _split_flow_items(value[1:-1])
            if (event := _event_scalar(item))
        }
    if len(value) >= 2 and value[0] == '{' and value[-1] == '}':
        events = set()
        for item in _split_flow_items(value[1:-1]):
            event = _flow_mapping_key(item)
            if event:
                events.add(event)
        return events
    event = _event_scalar(value)
    return {event} if event else set()


def _workflow_events(text: str) -> set[str]:
    """Extract root on: events from common GitHub Actions YAML forms."""
    lines = text.splitlines()
    events: set[str] = set()
    index = 0
    root_on = re.compile(r'^(?:on|"on"|\'on\')[ \t]*:[ \t]*(.*)$')
    while index < len(lines):
        match = root_on.match(lines[index])
        if match is None:
            index += 1
            continue
        inline = _strip_yaml_comment(match.group(1)).strip()
        index += 1
        if inline:
            events.update(_inline_events(inline))
            continue

        event_indent = None
        while index < len(lines):
            raw = lines[index]
            if not raw.strip() or raw.lstrip().startswith('#'):
                index += 1
                continue
            indentation = len(raw) - len(raw.lstrip(' \t'))
            content = _strip_yaml_comment(raw.strip()).strip()
            if not content:
                index += 1
                continue
            is_sequence_item = content == '-' or (
                content.startswith('-') and len(content) > 1 and content[1] in {' ', '\t'}
            )
            # YAML permits an indentation-less sequence as a mapping value.
            if indentation == 0 and not is_sequence_item:
                break
            if event_indent is None:
                event_indent = indentation
            if indentation < event_indent:
                break
            if indentation == event_indent:
                if is_sequence_item:
                    event = _event_scalar(content[1:])
                else:
                    event = _flow_mapping_key(content)
                if event:
                    events.add(event)
            index += 1
    return events


def _attributes_are_reparse(info: os.stat_result) -> bool:
    attributes = getattr(info, 'st_file_attributes', 0)
    reparse_flag = getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)
    return bool(attributes & reparse_flag)


def _validate_directory(directory: Path) -> None:
    """Reject linked/reparse and non-directory traversal roots without resolving."""
    info = directory.lstat()
    if stat.S_ISLNK(info.st_mode) or _attributes_are_reparse(info):
        raise OSError(f'linked or reparse traversal root: {directory}')
    if not stat.S_ISDIR(info.st_mode):
        raise NotADirectoryError(f'not a directory: {directory}')


def _entry_is_link_or_reparse(entry: os.DirEntry) -> bool:
    if entry.is_symlink():
        return True
    return _attributes_are_reparse(entry.stat(follow_symlinks=False))


def _walk_regular_files(root: Path, unsafe: list[Path]) -> Iterator[Path]:
    """Traverse only real directories and report every skipped link/reparse entry."""
    pending = [root]
    while pending:
        directory = pending.pop()
        _validate_directory(directory)
        with os.scandir(directory) as iterator:
            entries = sorted(iterator, key=lambda entry: entry.name)
        for entry in entries:
            path = Path(entry.path)
            if _entry_is_link_or_reparse(entry):
                unsafe.append(path)
                continue
            if entry.is_dir(follow_symlinks=False):
                if entry.name.casefold() not in SKIP_DIRECTORY_NAMES:
                    pending.append(path)
            elif entry.is_file(follow_symlinks=False):
                yield path


def discover_workflows(root: Path) -> tuple[list[Path], list[dict[str, str]]]:
    """Discover candidates without following links; any unsafe traversal fails."""
    findings: list[dict[str, str]] = []
    unsafe: list[Path] = []
    try:
        _validate_directory(root)
        candidates = [
            path for path in _walk_regular_files(root, unsafe) if is_workflow(path)
        ]
    except OSError:
        # A missing, linked, reparse, unreadable, or raced root/branch is never
        # treated as an empty successful workflow set.
        return [], [{'file': '.', 'rule': 'unsafe-or-unavailable-workflow-traversal'}]

    for path in unsafe:
        findings.append({
            'file': str(path.relative_to(root)),
            'rule': 'linked-or-reparse-path-not-traversed',
        })
    return sorted(candidates, key=lambda path: str(path)), findings


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--actionlint', type=Path, default=DEFAULT_ACTIONLINT)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    # abspath normalizes without resolving a linked final root to its target.
    root = Path(os.path.abspath(os.fspath(args.root)))
    candidates, findings = discover_workflows(root)
    for path in candidates:
        relative = str(path.relative_to(root))
        try:
            text = path.read_text(encoding='utf-8-sig')
        except (OSError, UnicodeError):
            findings.append({'file': relative, 'rule': 'workflow-read-failed'})
            continue
        if not re.search(r'(?m)^permissions:\s*$', text):
            findings.append({'file': relative, 'rule': 'explicit-top-level-permissions-required'})
        if 'pull_request_target' in _workflow_events(text):
            findings.append({'file': relative, 'rule': 'pull-request-target-forbidden'})
        for match in re.finditer(r'(?m)^[ \t]*(?:-[ \t]+)?uses:[ \t]*([^\s#]+)', text):
            target = match.group(1)
            if target.startswith('./') or target.startswith('docker://'):
                continue
            if '@' not in target or not re.fullmatch(r'[0-9a-f]{40}', target.rsplit('@', 1)[1]):
                findings.append({'file': relative, 'rule': f'unpinned-action:{target}'})
    actionlint = {'exitCode': None, 'stdoutBytes': 0, 'stderrBytes': 0}
    if candidates:
        result = subprocess.run([str(args.actionlint), *map(str, candidates)], cwd=root,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
        actionlint = {'exitCode': result.returncode, 'stdoutBytes': len(result.stdout),
                      'stderrBytes': len(result.stderr)}
        if args.output:
            args.output.mkdir(parents=True, exist_ok=True)
            (args.output / 'actionlint.stdout.txt').write_bytes(result.stdout)
            (args.output / 'actionlint.stderr.txt').write_bytes(result.stderr)
    passed = not findings and bool(candidates) and actionlint['exitCode'] == 0
    report = {
        'verifiedAt': datetime.now(timezone.utc).isoformat(),
        'root': str(root),
        'workflowCount': len(candidates),
        'workflows': [str(p.relative_to(root)) for p in candidates],
        'staticFindings': findings,
        'actionlint': actionlint,
        'passed': passed,
        'hostedGitHubActionsExecuted': False,
    }
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / 'workflow-validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
