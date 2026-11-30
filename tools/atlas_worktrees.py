"""Enforce disjoint Git worktree ownership and sequential local integration.

No remote operations, history rewrites, cleanup, or production safeguards are
implicit. Use only with an explicit task manifest and authorized local commits.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(['git', '-C', str(repo), *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace')
    if check and result.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result


def validate_manifest(data: dict) -> list[dict]:
    tasks = data.get('tasks')
    if not isinstance(tasks, list) or not tasks:
        raise ValueError('manifest requires a nonempty tasks list')
    ids, branches, worktrees, owners = set(), set(), set(), set()
    for task in tasks:
        for field in ('id', 'branch', 'worktree', 'ownedPaths'):
            if field not in task:
                raise ValueError(f'missing {field}')
        if task['id'] in ids or task['branch'] in branches:
            raise ValueError('task IDs and branches must be unique')
        ids.add(task['id'])
        branches.add(task['branch'])
        worktree = str(Path(task['worktree']).resolve())
        if worktree in worktrees:
            raise ValueError('worktrees must be unique')
        worktrees.add(worktree)
        task['worktree'] = worktree
        if not task['ownedPaths']:
            raise ValueError('each task requires ownedPaths')
        for owned_path in task['ownedPaths']:
            pure = PurePosixPath(owned_path)
            if pure.is_absolute() or '..' in pure.parts or owned_path.endswith('/'):
                raise ValueError(f'invalid owned path: {owned_path}')
            normalized = str(pure)
            if any(owned(normalized, [existing]) or owned(existing, [normalized]) for existing in owners):
                raise ValueError(f'path ownership overlaps: {normalized}')
            owners.add(normalized)
        task['ownedPaths'] = [str(PurePosixPath(p)) for p in task['ownedPaths']]
    return tasks


def load_manifest(path: Path) -> tuple[dict, list[dict]]:
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    return data, validate_manifest(data)


def owned(path: str, prefixes: list[str]) -> bool:
    return any(path == prefix or path.startswith(prefix.rstrip('/') + '/') for prefix in prefixes)


def changed_paths(repo: Path) -> list[str]:
    raw = git(repo, 'status', '--porcelain=v1', '-z', '--untracked-files=all').stdout
    entries = raw.split('\0')
    paths, index = [], 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if not entry:
            continue
        paths.append(entry[3:])
        if entry[0] in 'RC' or (len(entry) > 1 and entry[1] in 'RC'):
            index += 1
    return paths


def check_tasks(tasks: list[dict], require_clean: bool = False) -> dict:
    results = []
    for task in tasks:
        repo = Path(task['worktree'])
        branch = git(repo, 'branch', '--show-current').stdout.strip()
        changes = changed_paths(repo)
        violations = [p for p in changes if not owned(p, task['ownedPaths'])]
        passed = branch == task['branch'] and not violations and not (require_clean and changes)
        results.append({'id': task['id'], 'branch': branch, 'changedPaths': changes,
                        'ownershipViolations': violations, 'clean': not changes, 'passed': passed})
    return {'passed': all(item['passed'] for item in results), 'tasks': results}


def emit(report: dict, output: Path | None) -> None:
    report['verifiedAt'] = datetime.now(timezone.utc).isoformat()
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['create', 'check', 'commit', 'integrate'])
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--message', help='Commit message prefix for commit/integrate')
    args = parser.parse_args()
    repo = args.repo.resolve()
    data, tasks = load_manifest(args.manifest)
    if args.command == 'check':
        report = check_tasks(tasks)
        emit(report, args.output)
        return 0 if report['passed'] else 1
    if args.command == 'create':
        created = []
        for task in tasks:
            git(repo, 'worktree', 'add', '-b', task['branch'], task['worktree'], data.get('baseBranch', 'main'))
            created.append({'id': task['id'], 'worktree': task['worktree'], 'branch': task['branch']})
        report = {'passed': True, 'created': created, 'check': check_tasks(tasks)}
        emit(report, args.output)
        return 0
    if args.command == 'commit':
        check = check_tasks(tasks)
        if not check['passed']:
            emit({'passed': False, 'check': check}, args.output)
            return 1
        commits = []
        for task in tasks:
            worktree = Path(task['worktree'])
            if not changed_paths(worktree):
                raise RuntimeError(f"no owned changes to commit for {task['id']}")
            git(worktree, 'add', '--', *task['ownedPaths'])
            message = f"{args.message or 'ATLAS task'}: {task['id']}"
            git(worktree, 'commit', '-m', message)
            commits.append({'id': task['id'], 'sha': git(worktree, 'rev-parse', 'HEAD').stdout.strip()})
        report = {'passed': True, 'commits': commits, 'check': check_tasks(tasks, require_clean=True)}
        emit(report, args.output)
        return 0 if report['check']['passed'] else 1
    if args.command == 'integrate':
        clean = check_tasks(tasks, require_clean=True)
        if not clean['passed']:
            emit({'passed': False, 'check': clean}, args.output)
            return 1
        current = git(repo, 'branch', '--show-current').stdout.strip()
        expected = data.get('integrationBranch', data.get('baseBranch', 'main'))
        if current != expected:
            raise RuntimeError(f'integration branch is {current}, expected {expected}')
        merges = []
        for task in tasks:
            git(repo, 'merge', '--no-ff', task['branch'], '-m', f"{args.message or 'Integrate ATLAS task'}: {task['id']}")
            merges.append({'id': task['id'], 'branch': task['branch'], 'integrationSha': git(repo, 'rev-parse', 'HEAD').stdout.strip()})
        report = {'passed': True, 'merges': merges, 'integrationStatus': git(repo, 'status', '--short', '--branch').stdout.splitlines()}
        emit(report, args.output)
        return 0
    return 2


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(json.dumps({'passed': False, 'error': str(error)}))
        sys.exit(1)
