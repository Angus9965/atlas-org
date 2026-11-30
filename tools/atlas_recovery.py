"""Isolated, integrity-verified ATLAS recovery without overwriting active state."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tarfile
import tomllib
import zipfile

import atlas_backup

COMPONENTS = set(atlas_backup.BUILDERS)
DATABASE_SUFFIXES = {'.db', '.sqlite', '.sqlite3'}


class RecoveryError(Exception):
    """Safe recovery validation or execution failure."""


def _safe_name(name: str) -> PurePosixPath:
    if not name or '\\' in name or '\x00' in name:
        raise RecoveryError('Unsafe archive path')
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or re.match(r'^[A-Za-z]:', name):
        raise RecoveryError(f'Unsafe archive path: {name}')
    return path


def _zip_infos(archive: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    bad_crc = archive.testzip()
    if bad_crc:
        raise RecoveryError(f'ZIP CRC failure: {bad_crc}')
    seen = set()
    infos = list(archive.infolist())
    for info in infos:
        normalized = str(_safe_name(info.filename))
        if normalized in seen:
            raise RecoveryError(f'Duplicate archive path: {normalized}')
        seen.add(normalized)
        mode = (info.external_attr >> 16) & 0o170000
        if mode == 0o120000:
            raise RecoveryError(f'Symbolic link archive entry rejected: {normalized}')
    return infos


def extract_zip(archive: Path, destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        infos = _zip_infos(bundle)
        for info in infos:
            if info.is_dir():
                continue
            relative = _safe_name(info.filename)
            target = destination.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(info, 'r') as source, target.open('wb') as output:
                shutil.copyfileobj(source, output, length=1024 * 1024)
    return sum(not info.is_dir() for info in infos)


def validate_databases(root: Path) -> list[dict]:
    results = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in DATABASE_SUFFIXES:
            continue
        relative = path.relative_to(root).as_posix()
        database = None
        try:
            database = sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True)
            integrity = database.execute('PRAGMA integrity_check').fetchone()[0]
            violations = len(database.execute('PRAGMA foreign_key_check').fetchall())
        except sqlite3.Error as error:
            raise RecoveryError(f'SQLite validation failed: {relative}: {type(error).__name__}') from error
        finally:
            if database is not None:
                database.close()
        if integrity != 'ok' or violations:
            raise RecoveryError(f'SQLite integrity failure: {relative}')
        results.append({'path': relative, 'integrity': integrity, 'foreignKeyViolations': violations, 'passed': True})
    return results


def _json(path: Path) -> None:
    try:
        json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise RecoveryError(f'Invalid JSON configuration: {path.name}') from error


def _jsonc(path: Path) -> None:
    try:
        text = path.read_text(encoding='utf-8-sig')
    except (OSError, UnicodeError) as error:
        raise RecoveryError(f'Invalid JSONC configuration: {path.name}') from error
    output = []
    index = 0
    quoted = False
    escaped = False
    while index < len(text):
        char = text[index]
        if quoted:
            output.append(char)
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                quoted = False
            index += 1
            continue
        if char == '"':
            quoted = True
            output.append(char)
            index += 1
            continue
        if text.startswith('//', index):
            end = text.find('\n', index)
            index = len(text) if end < 0 else end
            continue
        if text.startswith('/*', index):
            end = text.find('*/', index + 2)
            if end < 0:
                raise RecoveryError(f'Unterminated JSONC comment: {path.name}')
            index = end + 2
            continue
        output.append(char)
        index += 1
    try:
        json.loads(re.sub(r',\s*([}\]])', r'\1', ''.join(output)))
    except json.JSONDecodeError as error:
        raise RecoveryError(f'Invalid JSONC configuration: {path.name}') from error


def _toml(path: Path) -> None:
    try:
        tomllib.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise RecoveryError(f'Invalid TOML configuration: {path.name}') from error


def _required(root: Path, relative: str) -> Path:
    path = root.joinpath(*PurePosixPath(relative).parts)
    if not path.is_file() or path.is_symlink():
        raise RecoveryError(f'Missing required recovery file: {relative}')
    return path


def _required_dir(root: Path, relative: str) -> Path:
    path = root.joinpath(*PurePosixPath(relative).parts)
    if not path.is_dir() or path.is_symlink():
        raise RecoveryError(f'Missing required recovery directory: {relative}')
    return path


def _bundle(path: Path) -> dict:
    result = subprocess.run([str(atlas_backup.GIT_CLI), 'bundle', 'verify', str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RecoveryError(f'Git bundle verification failed: {path.name}')
    return {'path': path.name, 'passed': True}


def extract_bifrost_tar(archive: Path, destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, 'r:gz') as bundle:
        members = bundle.getmembers()
        seen = set()
        for member in members:
            normalized = str(_safe_name(member.name))
            if normalized in seen:
                raise RecoveryError(f'Duplicate tar path: {normalized}')
            seen.add(normalized)
            if member.issym() or member.islnk() or member.isdev():
                raise RecoveryError(f'Unsafe tar entry: {normalized}')
        bundle.extractall(destination, filter='data')
    return len([member for member in members if member.isfile()])


def validate_component(name: str, root: Path) -> dict:
    result = {'structure': [], 'configuration': [], 'bundles': []}
    if name == 'openclaw':
        _json(_required(root, 'config/openclaw.json'))
        _json(_required(root, 'config/openclaw.plugin.json'))
        _json(_required(root, 'config/package.json'))
        _required(root, 'state/openclaw.sqlite')
        for role in ('pablo', 'researcher', 'writer', 'reviewer', 'coder', 'tester', 'designer', 'devops'):
            _required(root, f'agents/{role}/AGENTS.md')
        result['structure'].append({'requirement': 'OpenClaw config/state/eight agents', 'passed': True})
    elif name == 'hermes':
        for database in ('state.db', 'kanban.db', 'projects.db'):
            if not list(root.rglob(database)):
                raise RecoveryError(f'Missing Hermes database: {database}')
        for directory in ('memories', 'skills'):
            if not any(path.is_dir() and path.name == directory for path in root.rglob('*')):
                raise RecoveryError(f'Missing Hermes directory: {directory}')
        result['structure'].append({'requirement': 'Hermes databases/memories/skills', 'passed': True})
    elif name == 'codex':
        config = root / 'codex' / 'config.toml'
        if config.exists():
            _toml(config)
        if not list(root.rglob('*.sqlite')):
            raise RecoveryError('Missing Codex SQLite snapshots')
        result['structure'].append({'requirement': 'Codex config and SQLite snapshots', 'passed': True})
    elif name == 'opencode':
        _jsonc(_required(root, 'opencode.jsonc'))
        _required(root, 'opencode.db')
        result['structure'].append({'requirement': 'OpenCode config/database', 'passed': True})
    elif name == 'bifrost':
        config = root / 'bifrost-config.json'
        if config.exists():
            _json(config)
        archive = _required(root, 'bifrost-data.tar.gz')
        count = extract_bifrost_tar(archive, root / 'bifrost-volume')
        result['structure'].append({'requirement': 'Bifrost volume safely extracted', 'passed': True, 'files': count})
    elif name == 'ecc':
        result['bundles'].append(_bundle(_required(root, 'ecc.bundle')))
        _required_dir(root, 'memory-vault')
        result['structure'].append({'requirement': 'ECC bundle/Memory Vault', 'passed': True})
    elif name == 'org':
        result['bundles'].append(_bundle(_required(root, 'org.bundle')))
        _required(root, 'org/docs/ARCHITECTURE.md')
        _required(root, 'org/tools/atlas_ci.py')
        result['structure'].append({'requirement': 'Org bundle/source/docs/tools', 'passed': True})
    elif name == 'applications':
        result['structure'].append({'requirement': 'Application archive CRC only; not extracted', 'passed': True})
    result['databases'] = validate_databases(root)
    return result


def _decrypt(name: str, source: Path, destination: Path, identity: Path) -> None:
    atlas_backup.run([str(atlas_backup.AGE), '--decrypt', '-i', str(identity), '-o', str(destination), str(source)])


def recover(backup: Path, output: Path, key_home: Path, run_tests: bool = False) -> dict:
    backup = backup.resolve()
    output = output.resolve()
    if output.exists():
        raise RecoveryError(f'Recovery output must be new: {output}')
    manifest_path = backup / 'backup-manifest.json'
    if not manifest_path.is_file():
        raise RecoveryError('Backup manifest is missing')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    components = manifest.get('components')
    if not isinstance(components, dict) or not components or any(name not in COMPONENTS for name in components):
        raise RecoveryError('Invalid backup component manifest')
    identity, _ = atlas_backup.ensure_identity(key_home, create=False)
    atlas_backup.protect(output)
    output.mkdir(parents=True, exist_ok=True)
    decrypted_root = output / 'decrypted'
    restored_root = output / 'restored'
    decrypted_root.mkdir()
    restored_root.mkdir()
    report = {'formatVersion': 1, 'startedAt': datetime.now(timezone.utc).isoformat(), 'backup': str(backup),
              'output': str(output), 'components': {}, 'identityCopiedToRecovery': False, 'passed': False}
    try:
        for name, metadata in components.items():
            encrypted_name = metadata['encryptedFile']
            if Path(encrypted_name).name != encrypted_name or not encrypted_name.endswith('.zip.age'):
                raise RecoveryError(f'Unsafe encrypted component path: {name}')
            encrypted = backup / encrypted_name
            if atlas_backup.sha(encrypted) != metadata['encryptedSha256']:
                raise RecoveryError(f'Encrypted hash mismatch: {name}')
            decrypted = decrypted_root / f'{name}.zip'
            _decrypt(name, encrypted, decrypted, identity)
            if atlas_backup.sha(decrypted) != metadata['sha256']:
                raise RecoveryError(f'Decrypted hash mismatch: {name}')
            if name == 'applications':
                with zipfile.ZipFile(decrypted) as bundle:
                    _zip_infos(bundle)
                target = restored_root / name
            else:
                target = restored_root / name
                extract_zip(decrypted, target)
            component = validate_component(name, target)
            component['decryptedHashVerified'] = True
            report['components'][name] = component
        if run_tests:
            org_root = restored_root / 'org' / 'org'
            if not org_root.is_dir():
                raise RecoveryError('Restored org working tree is missing')
            environment = os.environ.copy()
            environment['PYTHONDONTWRITEBYTECODE'] = '1'
            result = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'testing', '-v'],
                                    cwd=org_root, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            (output / 'restored-tests.stdout.txt').write_bytes(result.stdout)
            (output / 'restored-tests.stderr.txt').write_bytes(result.stderr)
            report['restoredTests'] = {'exitCode': result.returncode, 'passed': result.returncode == 0,
                                       'stdoutFile': 'restored-tests.stdout.txt', 'stderrFile': 'restored-tests.stderr.txt'}
            if result.returncode:
                raise RecoveryError('Restored ATLAS tests failed')
        report['passed'] = True
    except Exception as error:
        report['errorType'] = type(error).__name__
        report['error'] = str(error)
        (output / 'recovery-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        raise
    report['verifiedAt'] = datetime.now(timezone.utc).isoformat()
    (output / 'recovery-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest='command', required=True)
    recover_parser = subparsers.add_parser('recover')
    recover_parser.add_argument('--backup', type=Path, required=True)
    recover_parser.add_argument('--output', type=Path, required=True)
    recover_parser.add_argument('--key-home', type=Path, default=Path(r'C:\ATLAS-Backups\keys'))
    recover_parser.add_argument('--run-tests', action='store_true')
    args = parser.parse_args()
    try:
        if args.command == 'recover':
            report = recover(args.backup, args.output, args.key_home, args.run_tests)
            print(json.dumps({'output': report['output'], 'components': list(report['components']), 'passed': report['passed']}, indent=2))
            return 0
    except (RecoveryError, OSError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile, tarfile.TarError, json.JSONDecodeError) as error:
        print(json.dumps({'passed': False, 'errorType': type(error).__name__, 'error': str(error)}))
        return 1
    return 2


if __name__ == '__main__':
    sys.exit(main())
