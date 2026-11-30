"""Deterministic, read-only application audit and bounded onboarding recommendations."""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tomllib

SKIP = {'.git', 'node_modules', '__pycache__', 'dist', 'build', '.venv', 'venv', '.ecc', '.cache',
        '.pytest_cache', '.mypy_cache', '.ruff_cache', '.tox', 'htmlcov', 'coverage'}
LANGUAGES = {'.py': 'Python', '.js': 'JavaScript', '.ts': 'TypeScript', '.tsx': 'TypeScript/React', '.jsx': 'JavaScript/React', '.css': 'CSS', '.html': 'HTML', '.go': 'Go', '.rs': 'Rust', '.java': 'Java', '.cs': 'C#'}
DOC_NAMES = {'README.md', 'README', 'ARCHITECTURE.md', 'AGENTS.md', 'CONTRIBUTING.md', 'RUNBOOK.md', 'SPEC.md'}
SECRET_NAMES = {'.env', 'auth.json', 'credentials.json', 'secrets.json', 'id_rsa', 'identity.txt'}
ENTRY_NAMES = {'main.py', '__main__.py', 'app.py', 'cli.py', 'App.tsx', 'index.js', 'index.ts', 'index.tsx'}
GENERATED_NAMES = {'.coverage', 'coverage.xml'}
GENERATED_SUFFIXES = {'.pyc', '.pyo', '.egg-info', '.whl'}
WORKSPACES_ROOT = Path(r'C:\ATLAS\org\workspaces')
SYNTHETIC_CLASSIFICATION = 'disposable-synthetic'
PLAN_STAGES = ('research', 'design', 'implementation', 'test', 'review', 'integrate', 'report')
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
MAX_SOURCE_BYTES = 1024 * 1024
LARGE_FILE_BYTES = 1024 * 1024


class AuditError(Exception):
    """Safe audit usage or input error."""


def _reparse(path: Path) -> bool:
    info = path.lstat()
    attributes = getattr(info, 'st_file_attributes', 0)
    return path.is_symlink() or bool(attributes & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400))


def _validate_root(repo: Path) -> Path:
    try:
        if _reparse(repo) or not repo.is_dir():
            raise AuditError(f'Repository must be a real, non-linked directory: {repo}')
        return repo.resolve(strict=True)
    except OSError as error:
        raise AuditError(f'Cannot access repository: {repo}') from error


def _walk(repo: Path) -> list[Path]:
    root = _validate_root(repo)
    files: list[Path] = []
    pending = [root]
    while pending:
        directory = pending.pop()
        try:
            if _reparse(directory):
                continue
            with os.scandir(directory) as iterator:
                entries = sorted(iterator, key=lambda entry: entry.name)
            for entry in entries:
                path = Path(entry.path)
                if entry.name in SKIP or _reparse(path):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    pending.append(path)
                elif entry.is_file(follow_symlinks=False):
                    files.append(path)
        except OSError as error:
            raise AuditError(f'Cannot traverse repository directory: {directory}') from error
    return sorted(files, key=lambda path: path.relative_to(root).as_posix())


def _relative(repo: Path, path: Path) -> str:
    return path.relative_to(repo).as_posix()


def _read_limited(path: Path, limit: int = MAX_MANIFEST_BYTES) -> str:
    try:
        if _reparse(path) or not path.is_file():
            raise AuditError(f'Manifest is not a regular file: {path}')
        if path.stat().st_size > limit:
            raise AuditError(f'Manifest exceeds the {limit}-byte audit limit: {path}')
        return path.read_text(encoding='utf-8-sig')
    except UnicodeError as error:
        raise AuditError(f'Manifest is not valid UTF-8: {path}') from error
    except OSError as error:
        raise AuditError(f'Cannot read manifest: {path}') from error


def git(repo: Path, *args: str) -> str:
    environment = os.environ.copy()
    environment['GIT_OPTIONAL_LOCKS'] = '0'
    result = subprocess.run(['git', '-C', str(repo), *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace',
                            env=environment, timeout=30)
    return result.stdout.rstrip('\r\n') if result.returncode == 0 else ''


def _git_path(value: str) -> str:
    value = value.strip()
    if value.startswith('"') and value.endswith('"'):
        try:
            parsed = ast.literal_eval(value)
        except (SyntaxError, ValueError) as error:
            raise AuditError('Invalid quoted path in Git status') from error
        if not isinstance(parsed, str):
            raise AuditError('Invalid quoted path in Git status')
        return parsed
    return value


def parse_status(raw: str) -> list[dict]:
    """Parse porcelain v1 NUL records, with line input retained for compatibility."""
    records = []
    if '\0' in raw:
        entries = raw.split('\0')
        index = 0
        while index < len(entries):
            entry = entries[index]
            index += 1
            if not entry:
                continue
            if len(entry) < 4:
                raise AuditError('Malformed NUL-delimited Git status record')
            status, path = entry[:2], entry[3:]
            record = {'status': status, 'path': path}
            if 'R' in status or 'C' in status:
                if index >= len(entries) or not entries[index]:
                    raise AuditError('Renamed/copied Git status record is missing its previous path')
                record['previousPath'] = entries[index]
                index += 1
            records.append(record)
        return records
    for line in raw.splitlines():
        if not line:
            continue
        if len(line) < 4:
            raise AuditError('Malformed Git status record')
        status, payload = line[:2], line[3:]
        record = {'status': status}
        if ('R' in status or 'C' in status) and ' -> ' in payload:
            previous, current = payload.rsplit(' -> ', 1)
            record['previousPath'] = _git_path(previous)
            record['path'] = _git_path(current)
        else:
            record['path'] = _git_path(payload)
        records.append(record)
    return records


def _scope_status_records(records: list[dict], prefix: str) -> list[dict]:
    """Convert repository-root-relative status paths to target-relative safe records."""
    def target_relative(value: str) -> str | None:
        if not prefix:
            return value
        if not value.startswith(prefix):
            return None
        relative = value[len(prefix):]
        return relative or None

    scoped = []
    for record in records:
        current = target_relative(record['path'])
        if current is None:
            continue
        normalized = dict(record, path=current)
        previous = record.get('previousPath')
        if previous is not None:
            previous_relative = target_relative(previous)
            if previous_relative is None:
                normalized.pop('previousPath', None)
                normalized['previousPathOutsideTarget'] = True
            else:
                normalized['previousPath'] = previous_relative
        scoped.append(normalized)
    return scoped


def _is_secret_name(path: Path) -> bool:
    name = path.name.lower()
    return name in SECRET_NAMES or name.startswith('.env.') or name.endswith(('.key', '.pem', '.p12', '.pfx'))


def _is_generated_path(repo: Path, path: Path) -> bool:
    relative = _relative(repo, path)
    parts = {part.lower() for part in PurePosixPath(relative).parts}
    name = path.name.lower()
    return (bool(parts & {item.lower() for item in SKIP}) or name in GENERATED_NAMES
            or name.endswith(tuple(GENERATED_SUFFIXES)) or any(part.endswith('.egg-info') for part in parts))


def fingerprint(repo: Path) -> tuple[str, list[str]]:
    """Hash audited content; secret-named files contribute metadata, never content."""
    root = _validate_root(repo)
    digest = hashlib.sha256()
    excluded = []
    for path in _walk(root):
        relative = _relative(root, path)
        size = path.stat().st_size
        digest.update(relative.encode('utf-8'))
        digest.update(b'\0')
        digest.update(str(size).encode('ascii'))
        digest.update(b'\0')
        if _is_secret_name(path):
            excluded.append(relative)
            digest.update(b'secret-content-not-read')
        else:
            digest.update(b'content')
            with path.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(chunk)
        digest.update(b'\0')
    return digest.hexdigest().upper(), excluded


def _manifests(repo: Path, files: list[Path]) -> tuple[dict, dict]:
    audited = set(files)
    pyproject_data: dict = {}
    package_data: dict = {}
    pyproject = repo / 'pyproject.toml'
    if pyproject in audited:
        try:
            pyproject_data = tomllib.loads(_read_limited(pyproject))
        except tomllib.TOMLDecodeError as error:
            raise AuditError(f'Invalid pyproject.toml: {error}') from error
        project = pyproject_data.get('project', {})
        if not isinstance(project, dict):
            raise AuditError('pyproject.toml project must be an object')
        project_dependencies = project.get('dependencies', [])
        if not isinstance(project_dependencies, list) or any(not isinstance(item, str) for item in project_dependencies):
            raise AuditError('pyproject.toml project.dependencies must be an array of strings')
    package = repo / 'package.json'
    if package in audited:
        try:
            package_data = json.loads(_read_limited(package))
        except json.JSONDecodeError as error:
            raise AuditError(f'Invalid package.json: {error}') from error
        if not isinstance(package_data, dict):
            raise AuditError('package.json must contain an object')
        for section in ('dependencies', 'devDependencies', 'optionalDependencies', 'scripts'):
            values = package_data.get(section) or {}
            if not isinstance(values, dict):
                raise AuditError(f'package.json {section} must be an object')
    return pyproject_data, package_data


def _dependencies(repo: Path, files: list[Path], manifests: tuple[dict, dict] | None = None) -> list[str]:
    result: list[str] = []
    audited = set(files)
    requirement = repo / 'requirements.txt'
    if requirement in audited:
        result.extend(line.strip() for line in _read_limited(requirement).splitlines()
                      if line.strip() and not line.lstrip().startswith('#'))
    pyproject_data, package_data = manifests if manifests is not None else _manifests(repo, files)
    project = pyproject_data.get('project', {})
    result.extend(project.get('dependencies', []))
    optional = project.get('optional-dependencies', {}) or {}
    if isinstance(optional, dict):
        for values in optional.values():
            if isinstance(values, list):
                result.extend(item for item in values if isinstance(item, str))
    for section in ('dependencies', 'devDependencies', 'optionalDependencies'):
        values = package_data.get(section) or {}
        result.extend(f'{name}@{version}' for name, version in values.items())
    return sorted(set(str(item) for item in result))


def _components(repo: Path, files: list[Path]) -> list[dict]:
    components = []
    for path in files:
        if _is_secret_name(path):
            continue
        if path.suffix.lower() not in {'.py', '.ts', '.tsx', '.js', '.jsx'} or path.stat().st_size > MAX_SOURCE_BYTES:
            continue
        relative = _relative(repo, path)
        names: list[str] = []
        if path.suffix.lower() == '.py':
            try:
                tree = ast.parse(_read_limited(path, MAX_SOURCE_BYTES), filename=relative)
                names = [node.name for node in tree.body if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith('_')]
            except (SyntaxError, AuditError):
                names = []
        else:
            text = _read_limited(path, MAX_SOURCE_BYTES)
            names = re.findall(r'(?:export\s+)?(?:default\s+)?(?:function|class)\s+([A-Za-z_$][\w$]*)', text)
        if names:
            components.append({'path': relative, 'names': names})
    return components


def _dependency_name(requirement: str) -> str:
    match = re.match(r'\s*([A-Za-z0-9][A-Za-z0-9._-]*)', requirement)
    return re.sub(r'[-_.]+', '-', match.group(1)).lower() if match else ''


def _frameworks(repo: Path, files: list[Path], pyproject: dict, package: dict) -> list[dict]:
    names = {path.name for path in files}
    python_evidence: dict[str, set[str]] = {}
    project = pyproject.get('project', {})
    python_requirements = list(project.get('dependencies', []))
    optional = project.get('optional-dependencies', {}) or {}
    if isinstance(optional, dict):
        for values in optional.values():
            if isinstance(values, list):
                python_requirements.extend(item for item in values if isinstance(item, str))
    for requirement in python_requirements:
        python_evidence.setdefault(_dependency_name(requirement), set()).add('pyproject.toml')
    requirement_path = repo / 'requirements.txt'
    if requirement_path in set(files):
        for requirement in _read_limited(requirement_path).splitlines():
            if requirement.strip() and not requirement.lstrip().startswith('#'):
                python_evidence.setdefault(_dependency_name(requirement), set()).add('requirements.txt')
    findings: list[dict] = []
    packaging = sorted(names & {'pyproject.toml', 'setup.py', 'setup.cfg'})
    if packaging:
        findings.append({'name': 'Python packaging', 'ecosystem': 'Python', 'evidence': packaging,
                         'confidence': 'high', 'basis': 'packaging manifest or setup source'})
    python_frameworks = {
        'django': 'Django', 'flask': 'Flask', 'fastapi': 'FastAPI', 'starlette': 'Starlette',
        'pyramid': 'Pyramid', 'tornado': 'Tornado', 'bottle': 'Bottle', 'aiohttp': 'aiohttp',
        'streamlit': 'Streamlit', 'gradio': 'Gradio',
    }
    for dependency, framework in sorted(python_frameworks.items()):
        if dependency in python_evidence:
            findings.append({'name': framework, 'ecosystem': 'Python',
                             'evidence': sorted(python_evidence[dependency]),
                             'confidence': 'high', 'basis': f'declared dependency: {dependency}'})
    if 'package.json' in names:
        findings.append({'name': 'Node.js package', 'ecosystem': 'Node.js', 'evidence': ['package.json'],
                         'confidence': 'high', 'basis': 'Node package manifest'})
        node_dependencies = {}
        for section in ('dependencies', 'devDependencies', 'optionalDependencies'):
            node_dependencies.update(package.get(section) or {})
        node_frameworks = {
            'react': 'React', 'react-native': 'React Native', 'expo': 'Expo', 'next': 'Next.js',
            'vue': 'Vue', '@angular/core': 'Angular', 'svelte': 'Svelte', 'express': 'Express',
        }
        for dependency, framework in sorted(node_frameworks.items()):
            if dependency in node_dependencies:
                findings.append({'name': framework, 'ecosystem': 'Node.js', 'evidence': ['package.json'],
                                 'confidence': 'high', 'basis': f'declared dependency: {dependency}'})
    return findings


def _discover_commands(files: list[Path], test_files: list[str], dependencies: list[str],
                       pyproject: dict, package: dict) -> dict:
    relative = {path.name for path in files}
    build: list[dict] = []
    tests: list[dict] = []
    build_system = pyproject.get('build-system')
    if isinstance(build_system, dict) or relative & {'setup.py', 'setup.cfg'}:
        evidence = 'pyproject.toml:build-system' if isinstance(build_system, dict) else 'setup.py/setup.cfg'
        build.append({'command': 'python -m build', 'evidence': [evidence],
                      'basis': 'Python package build configuration; command discovered, not executed'})
    scripts = package.get('scripts') or {}
    for name, value in sorted(scripts.items()):
        if not isinstance(name, str) or not isinstance(value, str):
            raise AuditError('package.json scripts must map strings to strings')
        command = {'command': f'npm run {name}', 'evidence': [f'package.json:scripts.{name}'],
                   'basis': 'declared package script; command discovered, not executed'}
        if name == 'build' or name.startswith('build:'):
            build.append(command)
        if name == 'test' or name.startswith('test:'):
            tests.append(dict(command))
    if test_files:
        tool = pyproject.get('tool') or {}
        pytest_config = isinstance(tool, dict) and isinstance(tool.get('pytest'), dict)
        pytest_declared = 'pytest' in {_dependency_name(item) for item in dependencies}
        roots = sorted({PurePosixPath(name).parts[0] for name in test_files
                        if PurePosixPath(name).parts[0] in {'tests', 'test'}})
        if pytest_config or pytest_declared:
            if roots:
                tests.extend({'command': f'python -m pytest {root}', 'evidence': ['pyproject.toml', root],
                              'basis': 'pytest declaration/configuration and test source convention; not executed'} for root in roots)
            else:
                tests.append({'command': 'python -m pytest', 'evidence': ['pyproject.toml'],
                              'basis': 'pytest declaration/configuration; not executed'})
        else:
            if roots:
                tests.extend({'command': f'python -m unittest discover -s {root} -v', 'evidence': [root],
                              'basis': 'unittest-compatible source convention; not executed'} for root in roots)
            else:
                tests.append({'command': 'python -m unittest discover -v', 'evidence': test_files,
                              'basis': 'test source convention; not executed'})
    if 'manage.py' in relative and 'django' in {_dependency_name(item) for item in dependencies}:
        tests.append({'command': 'python manage.py test', 'evidence': ['manage.py'],
                      'basis': 'Django dependency and management entry point; not executed'})
    unique = {}
    for kind, commands in (('build', build), ('test', tests)):
        seen = set()
        unique[kind] = []
        for item in commands:
            if item['command'] not in seen:
                seen.add(item['command'])
                unique[kind].append(item)
    return unique


def _routes(repo: Path, files: list[Path]) -> list[dict]:
    routes = []
    methods = {'get', 'post', 'put', 'patch', 'delete', 'route'}
    for path in files:
        if _is_secret_name(path) or path.suffix.lower() not in {'.py', '.js', '.ts', '.jsx', '.tsx'}:
            continue
        if path.stat().st_size > MAX_SOURCE_BYTES:
            continue
        relative = _relative(repo, path)
        try:
            text = _read_limited(path, MAX_SOURCE_BYTES)
        except AuditError:
            continue
        if path.suffix.lower() == '.py':
            try:
                tree = ast.parse(text, filename=relative)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for decorator in node.decorator_list:
                    if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
                        continue
                    method = decorator.func.attr.lower()
                    if method in methods and decorator.args and isinstance(decorator.args[0], ast.Constant) \
                            and isinstance(decorator.args[0].value, str):
                        routes.append({'path': decorator.args[0].value, 'handler': node.name,
                                       'methodHint': method.upper(), 'evidence': [relative], 'confidence': 'high'})
        else:
            for match in re.finditer(r'(?:app|router)\.(get|post|put|patch|delete)\(\s*[\'\"]([^\'\"]+)', text):
                routes.append({'path': match.group(2), 'handler': None, 'methodHint': match.group(1).upper(),
                               'evidence': [relative], 'confidence': 'medium'})
    return sorted(routes, key=lambda item: (item['evidence'][0], item['path'], item['methodHint']))


def _product_ux(report: dict) -> dict:
    ui_files = [item['path'] for item in report['sourceInventory']
                if item['language'] in {'TypeScript/React', 'JavaScript/React', 'HTML', 'CSS'}]
    facts = [
        {'fact': f"{len(report['entryPoints'])} conventional entry point(s) were found in audited paths.",
         'evidence': report['entryPoints']},
        {'fact': f"{len(ui_files)} UI-related source file(s) were found by extension.",
         'evidence': ui_files},
        {'fact': f"{len(report['httpRoutes'])} HTTP route hint(s) were found in non-secret source.",
         'evidence': sorted({evidence for route in report['httpRoutes'] for evidence in route['evidence']})},
    ]
    heuristics = []
    if ui_files:
        named_a11y = [name for name in report['testFiles'] if 'accessib' in name.lower() or 'a11y' in name.lower()]
        heuristics.append({'observation': 'Accessibility validation is not evident from test filenames.'
                           if not named_a11y else 'Accessibility-named tests exist; their coverage still requires review.',
                           'evidence': named_a11y or ui_files, 'confidence': 'medium'})
    else:
        heuristics.append({'observation': 'No UI interaction or accessibility conclusion can be drawn from the audited extensions.',
                           'evidence': [], 'confidence': 'low'})
    unknowns = [
        {'topic': 'users-and-customers', 'unknown': 'Target users, customers, segments, and their needs are unknown; none are inferred.',
         'evidenceNeeded': 'Owner-approved product research or explicit product specification.'},
        {'topic': 'product-outcomes', 'unknown': 'Business goals, user outcomes, priorities, and success metrics are unknown.',
         'evidenceNeeded': 'Approved product requirements and measurable acceptance criteria.'},
        {'topic': 'ux-quality', 'unknown': 'Actual usability, accessibility, responsiveness, and visual quality are unknown without rendered review and testing.',
         'evidenceNeeded': 'Approved synthetic runtime review, accessibility checks, and design review.'},
    ]
    return {'facts': facts, 'heuristics': heuristics, 'unknowns': unknowns}


def _implementation_plan(report: dict) -> list[dict]:
    priority_order = {'P1': 0, 'P2': 1, 'P3': 2}
    risks_by_id = {risk['id']: risk for risk in report['risks']}
    identifiers = sorted((item['id'] for item in report['recommendations']),
                         key=lambda identifier: (priority_order.get(risks_by_id[identifier[5:]]['priority'], 9), identifier))
    actions = {
        'research': 'Validate inventory, framework and command evidence, product unknowns, and existing ownership; execute no baseline command without approval.',
        'design': 'Turn each approved recommendation into disjoint owned paths, acceptance criteria, rollback, and explicit non-goals.',
        'implementation': 'Implement only approved synthetic/ATLAS changes within owned paths; real-application changes remain unauthorized.',
        'test': 'Run the exact discovered baseline commands where applicable, then focused regressions; record results rather than assuming success.',
        'review': 'Obtain independent code, design, security, and DevOps review appropriate to the approved scope.',
        'integrate': 'Integrate sequentially after all gates pass, preserve ownership and rollback evidence, and rerun affected build/test commands.',
        'report': 'Report evidence, hashes, test outcomes, residual unknowns, approvals, and limitations without claiming production readiness.',
    }
    plan = []
    for priority, stage in enumerate(PLAN_STAGES, 1):
        plan.append({'priority': priority, 'stage': stage, 'recommendationIds': identifiers,
                     'action': actions[stage],
                     'baselineCommands': report['baselineCommands'] if stage == 'test' else {'build': [], 'test': []},
                     'approvalBoundary': 'Only explicitly approved disposable-synthetic/ATLAS work; stop for real applications, external actions, credentials, production, spending, destructive operations, or scope changes.',
                     'controlledIntegrationRequirements': report['controlledIntegrationRequirements'],
                     'requiredEvidence': ['audit findings and hashes', 'review decision', 'command results']})
    return plan


def _recommendation(risk: dict, dependencies: list[str]) -> dict:
    identifier = f"risk-{risk['id']}"
    owner = 'devops' if risk['category'] in {'security', 'ci', 'dependencies', 'git'} else 'coder'
    if risk['category'] == 'ux':
        owner = 'designer'
    return {
        'id': identifier,
        'title': f"Resolve {risk['id']}",
        'problem': risk['detail'],
        'owner': owner,
        'ownedPaths': sorted(set(risk['evidence'] or ['README.md'])),
        'acceptanceTests': [f"Evidence re-audit no longer reports {risk['id']}", 'Relevant regression tests pass'],
        'requiredEvidence': ['remediationReport', 'testResults'],
        'dependencies': dependencies,
        'rollback': 'Preserve the audit and revert only the explicitly owned synthetic/ATLAS change after review.',
        'stopConditions': ['Stop on scope change, unexpected writes, secrets, missing evidence, or failed acceptance tests.'],
        'priority': risk['priority'],
        'recommendation': f"Address {risk['id']} within the listed owned paths; an audit alone does not authorize a real-application change.",
    }


def inspect(repo: Path) -> dict:
    repo = _validate_root(repo)
    files = _walk(repo)
    relative = {path: _relative(repo, path) for path in files}
    languages = Counter(LANGUAGES.get(path.suffix.lower(), 'Other') for path in files)
    tests = [path for path in files if 'tests' in PurePosixPath(relative[path]).parts
             or path.name.startswith('test_') or path.name in {'test.py', 'tests.py'}]
    workflows = [path for path in files if path.parent.name == 'workflows' and path.suffix in {'.yml', '.yaml'}]
    docs = [path for path in files if path.name in DOC_NAMES]
    manifests = _manifests(repo, files)
    dependencies = _dependencies(repo, files, manifests)
    test_names = [relative[path] for path in tests]
    commands = _discover_commands(files, test_names, dependencies, *manifests)
    frameworks = _frameworks(repo, files, *manifests)
    tracked_generated = []
    tracked = git(repo, 'ls-files').splitlines()
    for name in tracked:
        if '__pycache__' in name or '.egg-info' in name or name.startswith(('dist/', 'build/')) or name.endswith('.pyc'):
            tracked_generated.append(name)
    target_prefix = git(repo, 'rev-parse', '--show-prefix')
    status_raw = git(repo, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--', '.')
    status_records = _scope_status_records(parse_status(status_raw), target_prefix)
    uncommitted_paths = []
    for record in status_records:
        uncommitted_paths.append(record['path'])
        if record.get('previousPath'):
            uncommitted_paths.append(record['previousPath'])
    report = {
        'repository': str(repo),
        'git': {
            'present': (repo / '.git').exists() or bool(git(repo, 'rev-parse', '--git-dir')),
            'branch': git(repo, 'branch', '--show-current'),
            'head': git(repo, 'rev-parse', 'HEAD'),
            'commitCount': int(git(repo, 'rev-list', '--all', '--count') or 0),
            'remoteCount': len(git(repo, 'remote').splitlines()),
            'uncommittedPaths': sorted(set(uncommitted_paths)),
            'uncommittedRecords': status_records,
        },
        'fileCount': len(files),
        'languages': dict(languages),
        'documentation': [relative[path] for path in docs],
        'testFiles': test_names,
        'workflowFiles': [relative[path] for path in workflows],
        'declaredDependencies': dependencies,
        'frameworks': frameworks,
        'commandDiscovery': commands,
        'baselineCommands': {kind: [item['command'] for item in values] for kind, values in commands.items()},
        'trackedGeneratedArtifacts': tracked_generated,
        'manifestFiles': [relative[path] for path in files if path.name in {'pyproject.toml', 'package.json', 'requirements.txt', 'Dockerfile', 'docker-compose.yml', 'compose.yml'}],
        'sourceInventory': [{'path': relative[path], 'language': LANGUAGES.get(path.suffix.lower(), 'Other'), 'bytes': path.stat().st_size} for path in files],
        'components': _components(repo, files),
        'entryPoints': [relative[path] for path in files if path.name in ENTRY_NAMES],
        'featureInventory': {
            'hasSource': any(path.suffix.lower() in LANGUAGES for path in files),
            'hasTests': bool(tests),
            'hasCI': bool(workflows),
            'hasDocumentation': bool(docs),
            'testCommand': commands['test'][0]['command'] if commands['test'] else None,
            'buildCommand': commands['build'][0]['command'] if commands['build'] else None,
        },
        'secretFilesExcludedFromContentRead': [relative[path] for path in files if _is_secret_name(path)],
        'approvalBoundaries': [
            'Audit and framework/command discovery are read-only and do not execute discovered build or test commands.',
            'Only explicitly approved disposable-synthetic or ATLAS changes may proceed; frozen and real-application modifications are denied without exact owner approval.',
            'External access, publishing, deployment, production, spending, credentials, destructive operations, and Git mutations require separate explicit approval.',
        ],
        'controlledIntegrationRequirements': [
            'Reconcile ownership and existing changes before work; never overwrite or discard unrelated changes.',
            'Use disjoint owned paths, sequential integration, preserved baseline evidence, rollback instructions, and independent review.',
            'Run approved baseline and regression commands, compare target fingerprints, and stop on unexpected changes or missing evidence.',
            'Keep integration local and controlled; no deployment, external publishing, or autonomous Git mutation.',
        ],
    }
    report['httpRoutes'] = _routes(repo, files)
    report['functionalityMap'] = (
        [{'kind': 'entry-point', 'path': name, 'symbols': [], 'evidence': [name], 'confidence': 'high'}
         for name in report['entryPoints']]
        + [{'kind': 'source-components', 'path': item['path'], 'symbols': item['names'],
            'evidence': [item['path']], 'confidence': 'high'} for item in report['components']]
        + [{'kind': 'http-route', 'path': route['evidence'][0], 'symbols': [route['methodHint'], route['path']],
            'evidence': route['evidence'], 'confidence': route['confidence']} for route in report['httpRoutes']])
    report['productUXAnalysis'] = _product_ux(report)
    report['risks'] = risks(report)
    report['roadmap'] = roadmap(report)
    identifiers = {risk['id'] for risk in report['risks']}
    recommendations = []
    for risk in report['risks']:
        if risk['id'] == 'baseline-present':
            continue
        dependencies = []
        if risk['id'] != 'uncommitted-work' and 'uncommitted-work' in identifiers:
            dependencies.append('risk-uncommitted-work')
        if risk['id'] == 'missing-ci' and 'missing-tests' in identifiers:
            dependencies.append('risk-missing-tests')
        recommendations.append(_recommendation(risk, dependencies))
    report['recommendations'] = recommendations
    report['implementationPlan'] = _implementation_plan(report)
    report['limitations'] = [
        'Findings are deterministic heuristics, not proof of vulnerability, accessibility, performance, or production quality.',
        'Framework and command findings come from manifests and source conventions; discovered commands were not executed or verified in this audit.',
        'Product/UX facts describe audited artifacts only; users, customers, outcomes, usability, and accessibility remain unknown without explicit evidence.',
        'Secret-named files contribute path/size metadata to fingerprints; their contents are never read.',
        'Fingerprint comparison detects changes within audited paths, not their cause or changes to excluded directories.',
        'Recommendations become work only after target/action policy evaluation; an audit never authorizes real-application modification.',
    ]
    return report


def _hash_safe_file(repo: Path, path: Path) -> tuple[str, int]:
    if _is_secret_name(path) or _is_generated_path(repo, path) or _reparse(path) or not path.is_file():
        raise AuditError(f'Unsafe preparation source rejected: {path}')
    digest = hashlib.sha256()
    size = 0
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest().upper(), size


def _preparation_destination(destination: Path) -> Path:
    root = _validate_root(WORKSPACES_ROOT)
    candidate = Path(os.path.abspath(str(destination.expanduser())))
    if os.path.lexists(candidate):
        if _reparse(candidate):
            raise AuditError(f'Preparation workspace must not be linked: {candidate}')
        raise AuditError(f'Preparation workspace must be a new path: {candidate}')
    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise AuditError(f'Preparation workspace must be under {root}') from error
    if resolved == root or not candidate.parent.is_dir():
        raise AuditError('Preparation workspace needs an existing parent and must be below the workspaces root')
    current = candidate.parent
    while True:
        if _reparse(current):
            raise AuditError(f'Preparation workspace parent must not be linked: {current}')
        if current == root:
            break
        try:
            current.relative_to(root)
        except ValueError as error:
            raise AuditError(f'Preparation workspace must be under {root}') from error
        current = current.parent
    if resolved != candidate:
        raise AuditError('Preparation workspace path must not resolve through links')
    return candidate


def prepare_workspace(repo: Path, destination: Path, classification: str | None, report: dict) -> dict:
    """Copy audited safe source only after a clean read-only audit and explicit synthetic gate."""
    repo = _validate_root(repo)
    if classification != SYNTHETIC_CLASSIFICATION:
        raise AuditError("Preparation requires --target-classification disposable-synthetic exactly")
    if report.get('targetRepositoryModified') or report.get('targetFingerprintBefore') != report.get('targetFingerprintAfter'):
        raise AuditError('Preparation denied because the read-only audit detected an unexpected target change')
    target = _preparation_destination(destination)
    current, _ = fingerprint(repo)
    if current != report.get('targetFingerprintAfter'):
        raise AuditError('Preparation denied because the target changed after the read-only audit')
    plan = []
    for source in _walk(repo):
        if _is_secret_name(source) or _is_generated_path(repo, source):
            continue
        sha256, size = _hash_safe_file(repo, source)
        plan.append({'path': _relative(repo, source), 'sourceSha256': sha256, 'bytes': size})
    current, _ = fingerprint(repo)
    if current != report.get('targetFingerprintAfter'):
        raise AuditError('Preparation denied because the target changed before workspace creation')
    target.mkdir(exist_ok=False)
    copied = []
    for item in plan:
        source = repo / PurePosixPath(item['path'])
        destination_file = target / PurePosixPath(item['path'])
        if _is_secret_name(source) or _is_generated_path(repo, source) or _reparse(source) or not source.is_file():
            raise AuditError(f'Preparation source changed or became unsafe: {item["path"]}')
        destination_file.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        size = 0
        with source.open('rb') as input_stream, destination_file.open('xb') as output_stream:
            for chunk in iter(lambda: input_stream.read(1024 * 1024), b''):
                output_stream.write(chunk)
                digest.update(chunk)
                size += len(chunk)
        actual = digest.hexdigest().upper()
        if actual != item['sourceSha256'] or size != item['bytes']:
            raise AuditError(f'Unexpected source change while copying: {item["path"]}')
        copied.append(dict(item, preparedSha256=actual))
    after, _ = fingerprint(repo)
    if after != report.get('targetFingerprintAfter'):
        raise AuditError('Unexpected target change detected during preparation; stop and preserve evidence')
    return {
        'workspace': str(target), 'targetClassification': classification,
        'preparedAt': datetime.now(timezone.utc).isoformat(),
        'sourceRepository': str(repo), 'targetFingerprintBefore': report['targetFingerprintBefore'],
        'targetFingerprintAfterAudit': report['targetFingerprintAfter'], 'targetFingerprintAfterPreparation': after,
        'targetRepositoryModified': False, 'safeFiles': copied, 'safeFileCount': len(copied),
        'excludedSecretFiles': sorted(report.get('secretFilesExcludedFromContentRead', [])),
        'policy': 'Synthetic isolated copy only; links, secret-named files, and generated files were not copied; no Git mutation was performed.',
    }


def risks(report: dict) -> list[dict]:
    result = []
    def add(priority: str, id: str, detail: str, category: str = 'technical-debt', evidence: list[str] | None = None, confidence: str = 'high') -> None:
        result.append({'priority': priority, 'id': id, 'detail': detail, 'category': category,
                       'evidence': evidence or [], 'confidence': confidence})
    if not any(Path(x).name.lower().startswith('readme') for x in report['documentation']):
        add('P1', 'missing-readme', 'No README was found; onboarding lacks a reliable entry point.', 'documentation', ['README.md'])
    if not any(Path(x).name == 'ARCHITECTURE.md' for x in report['documentation']):
        add('P2', 'missing-architecture', 'No ARCHITECTURE.md was found; component and ownership assumptions need review.', 'architecture', ['ARCHITECTURE.md'])
    if not report['testFiles']:
        add('P1', 'missing-tests', 'No test files were found; changes lack a regression safety net.', 'testing', ['tests'])
    if not report['workflowFiles']:
        add('P2', 'missing-ci', 'No Actions workflows were found; repeatable CI is not evident.', 'ci', ['.github/workflows'])
    if report['trackedGeneratedArtifacts']:
        add('P2', 'generated-artifacts', 'Generated build/cache artifacts are tracked and should be excluded.', 'git', report['trackedGeneratedArtifacts'])
    if not (Path(report['repository']) / '.gitignore').exists():
        add('P2', 'missing-ignore', 'No .gitignore was found; secrets and generated artifacts need explicit exclusions.', 'security', ['.gitignore'])
    if not report['git'].get('present', True):
        add('P2', 'missing-git', 'No Git repository was detected; change provenance and rollback require an explicit alternative.', 'git', ['.git'])
    if report['git']['uncommittedPaths']:
        add('P2', 'uncommitted-work', 'Uncommitted paths require ownership/reconciliation before parallel work.', 'git', report['git']['uncommittedPaths'])
    if not (Path(report['repository']) / 'SECURITY.md').exists():
        add('P3', 'missing-security-policy', 'No SECURITY.md was found; vulnerability reporting and secret-handling expectations are not evident.', 'security', ['SECURITY.md'])
    requirements = Path(report['repository']) / 'requirements.txt'
    if requirements.exists():
        lines = [line.strip() for line in requirements.read_text(encoding='utf-8-sig').splitlines() if line.strip() and not line.lstrip().startswith('#')]
        if any('==' not in line for line in lines):
            add('P2', 'unpinned-dependencies', 'requirements.txt contains non-exact dependency constraints; reproducibility needs review.', 'dependencies', ['requirements.txt'])
    large = [item['path'] for item in report.get('sourceInventory', []) if item['bytes'] > LARGE_FILE_BYTES]
    if large:
        add('P3', 'large-files', 'Large files may affect audit, build, or runtime performance; benchmark before changing them.', 'performance', large, 'medium')
    ui_tests = [name for name in report['testFiles'] if 'accessib' in name.lower() or 'a11y' in name.lower()]
    ui_files = [item['path'] for item in report.get('sourceInventory', []) if item['language'] in {'TypeScript/React', 'JavaScript/React', 'HTML', 'CSS'}]
    if ui_files and not ui_tests:
        add('P3', 'accessibility-review', 'UI files are present without a named accessibility test; perform manual and automated accessibility review.', 'ux', ui_files, 'medium')
    secret_files = report.get('secretFilesExcludedFromContentRead', [])
    if secret_files:
        add('P1', 'credential-files', 'Credential-like filenames were excluded from content reads; verify protection without exposing them.', 'security', secret_files)
    if not result:
        add('P3', 'baseline-present', 'Basic documentation, test, CI, and ignore controls are present; verify their quality.', 'baseline', [])
    return result


def roadmap(report: dict) -> list[dict]:
    items = []
    risk_ids = {item['id'] for item in report.get('risks') or risks(report)}
    if 'uncommitted-work' in risk_ids:
        items.append({'priority': 1, 'task': 'Reconcile existing changes and assign owners before new work.'})
    if 'missing-tests' in risk_ids:
        items.append({'priority': 1, 'task': 'Create a smallest representative regression suite and document its command.'})
    if 'credential-files' in risk_ids:
        items.append({'priority': 1, 'task': 'Verify credential-file ACLs and exclusions without reading or exposing their contents.'})
    if 'missing-ci' in risk_ids:
        items.append({'priority': 2, 'task': 'Add reusable local/Actions test, build, security, and secret checks.'})
    if 'generated-artifacts' in risk_ids or 'missing-ignore' in risk_ids:
        items.append({'priority': 2, 'task': 'Add generated/secret exclusions and remove generated files from tracking without rewriting history.'})
    items.extend([
        {'priority': 2, 'task': 'Validate architecture and dependency assumptions with a small vertical feature.'},
        {'priority': 3, 'task': 'Create disjoint task manifests, independent review, full integration tests, and release-readiness evidence.'},
        {'priority': 3, 'task': 'Present product/staging decisions to the owner; do not deploy autonomously.'},
    ])
    return items


def markdown(report: dict) -> str:
    lines = ['# Application onboarding audit', '', f"Repository: `{report['repository']}`", '',
             '## Inventory', '', f"- Files: {report['fileCount']}", f"- Languages: {report['languages']}",
             f"- Documentation: {len(report['documentation'])} files", f"- Tests: {len(report['testFiles'])} files",
             f"- Workflows: {len(report['workflowFiles'])} files", f"- Dependencies: {len(report['declaredDependencies'])} declared",
             f"- Components: {len(report['components'])} files with named components", f"- Entry points: {report['entryPoints']}",
             f"- Branch: `{report['git']['branch']}`; remotes: {report['git']['remoteCount']}", '',
             '## Evidence-backed frameworks', '']
    lines.extend(f"- **{item['name']}** ({item['ecosystem']}): {item['basis']}; evidence: {item['evidence']}"
                 for item in report.get('frameworks', []))
    lines.extend(['', '## Discovered baseline commands (not executed)', ''])
    for kind in ('build', 'test'):
        commands = report.get('baselineCommands', {}).get(kind, [])
        lines.append(f"- {kind}: " + (', '.join(f'`{command}`' for command in commands) if commands else 'Not discoverable'))
    lines.extend(['', '## Functionality map', ''])
    lines.extend(f"- {item['kind']}: `{item['path']}` — {item['symbols']}" for item in report.get('functionalityMap', []))
    ux = report.get('productUXAnalysis', {})
    lines.extend(['', '## Product and UX: facts', ''])
    lines.extend(f"- {item['fact']} Evidence: {item['evidence']}" for item in ux.get('facts', []))
    lines.extend(['', '## Product and UX: heuristics', ''])
    lines.extend(f"- {item['observation']} ({item['confidence']} confidence)" for item in ux.get('heuristics', []))
    lines.extend(['', '## Product and UX: unknowns', ''])
    lines.extend(f"- {item['unknown']} Needed: {item['evidenceNeeded']}" for item in ux.get('unknowns', []))
    lines.extend(['', '## Risks', ''])
    lines.extend(f"- **{r['priority']} {r['id']} ({r['category']}, {r['confidence']} confidence):** {r['detail']} Evidence: {r['evidence']}" for r in report['risks'])
    lines.extend(['', '## Prioritized roadmap', ''])
    lines.extend(f"{r['priority']}. {r['task']}" for r in report['roadmap'])
    lines.extend(['', '## Bounded recommendations', ''])
    for item in report['recommendations']:
        lines.append(f"- `{item['id']}` — {item['problem']} Owner: {item['owner']}; dependencies: {item['dependencies']}")
    lines.extend(['', '## Prioritized implementation plan', ''])
    for item in report.get('implementationPlan', []):
        lines.append(f"{item['priority']}. **{item['stage']}** — {item['action']} Recommendations: {item['recommendationIds']}")
    lines.extend(['', '## Controlled integration requirements', ''])
    lines.extend(f"- {item}" for item in report.get('controlledIntegrationRequirements', []))
    lines.extend(['', '## Limitations', ''])
    lines.extend(f"- {item}" for item in report['limitations'])
    if 'targetRepositoryModified' in report:
        lines.extend(['', '## Read-only verification', '', f"- Target fingerprint changed during audit: {report['targetRepositoryModified']}",
                      f"- Before: `{report['targetFingerprintBefore']}`", f"- After: `{report['targetFingerprintAfter']}`"])
    if 'preparation' in report:
        preparation = report['preparation']
        lines.extend(['', '## Isolated synthetic preparation', '', f"- Workspace: `{preparation['workspace']}`",
                      f"- Safe files copied: {preparation['safeFileCount']}", '- Per-file source and destination hashes are in `onboarding-preparation.json`.'])
    lines.extend(['', '## Approval boundary', ''])
    lines.extend(f"- {item}" for item in report.get('approvalBoundaries', []))
    lines.append('No real-application modification, deployment, external publishing, spending, credential rotation, Git mutation, or destructive operation is implied.')
    return '\n'.join(lines) + '\n'


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('repo', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--prepare-workspace', type=Path)
    parser.add_argument('--target-classification')
    args = parser.parse_args()
    try:
        repo = _validate_root(args.repo.expanduser())
        output = args.output.expanduser().resolve(strict=False)
        try:
            output.relative_to(repo)
        except ValueError:
            pass
        else:
            raise AuditError('Output directory must be outside the target repository')
        before, excluded = fingerprint(repo)
        report = inspect(repo)
        after, _ = fingerprint(repo)
        report['generatedAt'] = datetime.now(timezone.utc).isoformat()
        report['targetFingerprintBefore'] = before
        report['targetFingerprintAfter'] = after
        report['targetRepositoryModified'] = before != after
        report['secretFilesExcludedFromContentRead'] = sorted(set(report['secretFilesExcludedFromContentRead'] + excluded))
        if args.target_classification and not args.prepare_workspace:
            raise AuditError('--target-classification is valid only with --prepare-workspace')
        if args.prepare_workspace:
            preparation_path = args.prepare_workspace.expanduser().resolve(strict=False)
            try:
                output.relative_to(preparation_path)
            except ValueError:
                pass
            else:
                raise AuditError('Output directory must be outside the preparation workspace')
            report['preparation'] = prepare_workspace(repo, args.prepare_workspace, args.target_classification, report)
        output.mkdir(parents=True, exist_ok=True)
        (output / 'onboarding-audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        (output / 'onboarding-audit.md').write_text(markdown(report), encoding='utf-8')
        if 'preparation' in report:
            (output / 'onboarding-preparation.json').write_text(json.dumps(report['preparation'], indent=2), encoding='utf-8')
        print(json.dumps({'repository': str(repo), 'riskCount': len(report['risks']), 'roadmapCount': len(report['roadmap']),
                          'recommendationCount': len(report['recommendations']), 'output': str(output),
                          'targetRepositoryModified': report['targetRepositoryModified'],
                          'preparationWorkspace': report.get('preparation', {}).get('workspace')}, indent=2))
        return 0
    except (AuditError, OSError, ValueError) as error:
        print(json.dumps({'error': str(error)}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
