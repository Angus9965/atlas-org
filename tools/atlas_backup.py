r"""Encrypted, verifiable ATLAS backups with no retention deletion.

Commands:
  python tools/atlas_backup.py create --output <protected-dir> [--external-dir E:\ATLAS-Backups]
  python tools/atlas_backup.py copy-external --backup <backup-dir> --external-dir E:\ATLAS-Backups
  python tools/atlas_backup.py verify --backup <backup-dir> --output <protected-audit-dir>

Plaintext staging and decryption audits are allowed only on ACL-protected NTFS.
External media receives ciphertext and a sanitized manifest, never the identity.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

AGE = Path(r'C:\ATLAS\tools\age\v1.3.2\age\age.exe')
AGE_KEYGEN = Path(r'C:\ATLAS\tools\age\v1.3.2\age\age-keygen.exe')
HOME = Path.home()
HERMES = HOME / 'AppData/Local/hermes'
HERMES_CLI = HERMES / 'bin' / 'hermes.exe'
DOCKER_CLI = HOME / 'AppData/Local/Programs/DockerDesktop/resources/bin/docker.exe'
GIT_CLI = HOME / 'AppData/Local/Programs/Git/cmd/git.exe'
SKIP_DIRS = {'.git', 'node_modules', '__pycache__', '.cache', 'cache', 'installs', 'tools', '.tmp', 'tmp', 'backups', 'state-snapshots', 'dist', 'build', '.venv', 'venv'}
SKIP_FILES = {'*.db-wal', '*.db-shm', '*.sqlite-wal', '*.sqlite-shm', '*.lock', '*.guard', '*.sock', '*.pipe'}
DEFAULT_EXTERNAL_TIMEOUT = 120.0
EXTERNAL_REAP_TIMEOUT = 5.0
HASH_CHUNK_BYTES = 1024 * 1024


class ExternalWorkerLivenessError(RuntimeError):
    """A timed-out worker could not be killed and reaped with certainty."""


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(HASH_CHUNK_BYTES), b''):
            digest.update(chunk)
    return digest.hexdigest().upper()


def run(args: list[str], cwd: Path | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    result = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}): {Path(args[0]).name}")
    return result


def protect(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if os.name == 'nt':
        sid = subprocess.run(['whoami', '/user', '/fo', 'csv'], stdout=subprocess.PIPE, text=True).stdout.splitlines()[1].split(',')[1].strip('"')
        subprocess.run(['icacls', str(path), '/inheritance:r', '/grant:r', f'*{sid}:(OI)(CI)F', '*S-1-5-18:(OI)(CI)F', '*S-1-5-32-544:(OI)(CI)F'], stdout=subprocess.DEVNULL, check=True)


def protect_file(path: Path) -> None:
    if os.name == 'nt':
        sid = subprocess.run(['whoami', '/user', '/fo', 'csv'], stdout=subprocess.PIPE, text=True).stdout.splitlines()[1].split(',')[1].strip('"')
        subprocess.run(['icacls', str(path), '/inheritance:r', '/grant:r', f'*{sid}:F', '*S-1-5-18:F', '*S-1-5-32-544:F'], stdout=subprocess.DEVNULL, check=True)


def ensure_identity(key_home: Path, create: bool = True) -> tuple[Path, str]:
    protect(key_home)
    identity = key_home / 'identity.txt'
    recipient = key_home / 'recipient.txt'
    if not identity.exists() and not create:
        raise RuntimeError('Recovery identity is missing; no new identity was generated')
    if not identity.exists():
        result = run([str(AGE_KEYGEN), '-o', str(identity)])
        public = next(line.split(': ', 1)[1].strip() for line in result.stderr.decode().splitlines() if line.startswith('Public key:'))
        recipient.write_text(public + '\n', encoding='ascii')
        protect_file(identity)
    if not recipient.exists():
        public = run([str(AGE_KEYGEN), '-y', str(identity)]).stdout.decode('ascii').strip()
        recipient.write_text(public + '\n', encoding='ascii')
    return identity, recipient.read_text(encoding='ascii').strip()


def add_file(z: zipfile.ZipFile, source: Path, arcname: str) -> int:
    if source.is_symlink() or not source.is_file():
        return 0
    z.write(source, arcname)
    return 1


def add_tree(z: zipfile.ZipFile, root: Path, prefix: str = '', skip_dirs: set[str] | None = None) -> int:
    count = 0
    excluded = SKIP_DIRS if skip_dirs is None else skip_dirs
    for path in sorted(root.rglob('*')):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(root)
        if any(part in excluded for part in relative.parts) or any(path.match(pattern) for pattern in SKIP_FILES):
            continue
        count += add_file(z, path, str(PurePosixPath(prefix) / relative.as_posix()))
    return count


def sqlite_snapshot(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(source))
    target = sqlite3.connect(str(destination))
    db.backup(target)
    target.close()
    db.close()


def make_zip(output: Path, builder) -> dict:
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        count = builder(z)
    return {'bytes': output.stat().st_size, 'sha256': sha(output), 'fileCount': count}


def build_openclaw(path: Path) -> dict:
    def build(z):
        count = 0
        for source in [HOME / '.openclaw/openclaw.json', HOME / '.openclaw/extensions/codex/openclaw.plugin.json', HOME / '.openclaw/extensions/codex/package.json']:
            count += add_file(z, source, 'config/' + source.name)
        for role in ('pablo', 'researcher', 'writer', 'reviewer', 'coder', 'tester', 'designer', 'devops'):
            count += add_file(z, HOME / '.openclaw/workspace' / role / 'AGENTS.md', f'agents/{role}/AGENTS.md')
        snapshot = path.parent / 'openclaw-state.sqlite'
        sqlite_snapshot(HOME / '.openclaw/state/openclaw.sqlite', snapshot)
        count += add_file(z, snapshot, 'state/openclaw.sqlite')
        snapshot.unlink()
        return count
    return make_zip(path, build)


def build_hermes(path: Path) -> dict:
    run([str(HERMES_CLI), 'backup', '--output', str(path), '--keep', '0'], timeout=900)
    with zipfile.ZipFile(path) as z:
        count = len(z.namelist())
        if z.testzip():
            raise RuntimeError('Hermes archive CRC failure')
    return {'bytes': path.stat().st_size, 'sha256': sha(path), 'fileCount': count}


def build_codex(path: Path) -> dict:
    def build(z):
        count = add_tree(z, HOME / '.codex', 'codex')
        for source in sorted((HOME / '.codex').glob('*.sqlite')):
            snapshot = path.parent / source.name
            sqlite_snapshot(source, snapshot)
            count += add_file(z, snapshot, 'sqlite/' + source.name)
            snapshot.unlink()
        return count
    return make_zip(path, build)


def build_opencode(path: Path) -> dict:
    def build(z):
        count = add_file(z, HOME / '.config/opencode/opencode.jsonc', 'opencode.jsonc')
        snapshot = path.parent / 'opencode.sqlite'
        sqlite_snapshot(HOME / '.local/share/opencode/opencode.db', snapshot)
        count += add_file(z, snapshot, 'opencode.db')
        snapshot.unlink()
        return count
    return make_zip(path, build)


def build_bifrost(path: Path) -> dict:
    tar_path = path.parent / 'bifrost-data.tar.gz'
    run([str(DOCKER_CLI), 'run', '--rm', '-v', 'bifrost-model-router-data:/data:ro', '-v', f'{path.parent}:/backup', 'alpine', 'tar', 'czf', '/backup/bifrost-data.tar.gz', '-C', '/data', '.'], timeout=900)
    def build(z):
        count = add_file(z, tar_path, 'bifrost-data.tar.gz')
        config = Path(r'\\wsl$\Ubuntu\home\angus\.local\state\bifrost-model-router\config.json')
        if config.exists():
            count += add_file(z, config, 'bifrost-config.json')
        tar_path.unlink()
        return count
    return make_zip(path, build)


def build_ecc(path: Path) -> dict:
    repo = Path(r'C:\ATLAS\vendor\ECC')
    bundle = path.parent / 'ecc.bundle'
    run([str(GIT_CLI), '-C', str(repo), 'bundle', 'create', str(bundle), '--all'])
    def build(z):
        count = add_file(z, bundle, 'ecc.bundle')
        for name in ('package.json', 'package-lock.json', 'yarn.lock'):
            count += add_file(z, repo / name, name)
        vault = Path(r'C:\ATLAS\workspaces\atlas-phase3-learning\.ecc')
        if vault.exists():
            count += add_tree(z, vault, 'memory-vault')
        bundle.unlink()
        return count
    return make_zip(path, build)


def build_org(path: Path, repo: Path | None = None) -> dict:
    repo = repo or Path(r'C:\ATLAS\org')
    bundle = path.parent / 'org.bundle'
    run([str(GIT_CLI), '-C', str(repo), 'bundle', 'create', str(bundle), '--all'])
    def build(z):
        count = add_tree(z, repo, 'org', skip_dirs=SKIP_DIRS - {'tools'})
        count += add_file(z, bundle, 'org.bundle')
        bundle.unlink()
        return count
    return make_zip(path, build)


def build_applications(path: Path) -> dict:
    repos = [HOME / '.openclaw/workspace/pablo']
    for root in (Path(r'C:\ATLAS\apps'), Path(r'C:\ATLAS\workspaces')):
        if root.exists():
            repos.extend(p for p in root.iterdir() if p.is_dir() and (p / '.git').exists())
    def build(z):
        count = 0
        for index, repo in enumerate(repos):
            safe_name = repo.name.replace(' ', '-')
            count += add_tree(z, repo, f'repositories/{index}-{safe_name}-files', skip_dirs=SKIP_DIRS - {'tools'})
            history = subprocess.run([str(GIT_CLI), '-C', str(repo), 'rev-list', '--all', '--count'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            if history.returncode == 0 and int(history.stdout.strip() or '0') > 0:
                bundle = path.parent / f'{index}-{safe_name}.bundle'
                run([str(GIT_CLI), '-C', str(repo), 'bundle', 'create', str(bundle), '--all'])
                count += add_file(z, bundle, f'repositories/{index}-{safe_name}.bundle')
                bundle.unlink()
        field = HOME / '.openclaw/workspace/pablo'
        archive = path.parent / 'fieldvault-source.zip'
        run([str(GIT_CLI), '-C', str(field), 'archive', '--format=zip', '--output', str(archive), 'HEAD'])
        count += add_file(z, archive, 'fieldvault-source.zip')
        archive.unlink()
        return count
    return make_zip(path, build)


BUILDERS = {
    'openclaw': build_openclaw,
    'hermes': build_hermes,
    'codex': build_codex,
    'opencode': build_opencode,
    'bifrost': build_bifrost,
    'ecc': build_ecc,
    'org': build_org,
    'applications': build_applications,
}


def write_manifest(path: Path, result: dict) -> None:
    """Atomically persist a manifest without exposing a partial local JSON file."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w', encoding='utf-8', dir=path.parent,
            prefix=path.name + '.', suffix='.tmp', delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(result, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def copy_file_verified(source: Path, target: Path, expected_sha256: str) -> str:
    """Copy through a uniquely owned partial, then atomically replace target."""
    partial = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open('rb') as source_stream:
            with tempfile.NamedTemporaryFile(
                mode='wb', dir=target.parent, prefix=target.name + '.',
                suffix='.partial', delete=False,
            ) as target_stream:
                partial = Path(target_stream.name)
                for chunk in iter(lambda: source_stream.read(HASH_CHUNK_BYTES), b''):
                    target_stream.write(chunk)
                target_stream.flush()
                os.fsync(target_stream.fileno())
        copied_sha256 = sha(partial)
        if copied_sha256 != expected_sha256.upper():
            raise RuntimeError(f'External hash mismatch: {source.name}')
        os.replace(partial, target)
        return copied_sha256
    except Exception:
        if partial is not None:
            try:
                if not partial.is_symlink() and partial.is_file():
                    partial.unlink()
            except OSError:
                pass
        raise


def copy_file_bounded(source: Path, target: Path, expected_sha256: str, timeout: float) -> None:
    """Run all source/target I/O in a killable child with a hard wait bound."""
    command = [
        sys.executable, str(Path(__file__).resolve()), '_copy-file',
        '--source', str(source), '--target', str(target),
        '--expected-sha256', expected_sha256,
    ]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        stdout, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        try:
            process.kill()
            process.communicate(timeout=EXTERNAL_REAP_TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as reap_error:
            raise ExternalWorkerLivenessError(f'External copy worker could not be reaped: {target.name}') from reap_error
        raise RuntimeError(f'External copy timed out: {target.name}') from error
    if process.returncode:
        raise RuntimeError(f'External copy worker failed: {target.name}')
    try:
        result = json.loads(stdout)
    except (TypeError, json.JSONDecodeError) as error:
        raise RuntimeError(f'External copy worker returned invalid output: {target.name}') from error
    if not result.get('copied') or result.get('sha256') != expected_sha256.upper():
        raise RuntimeError(f'External copy worker did not verify: {target.name}')


def copy_external_files(backup: Path, result: dict, external: Path, timeout: float) -> None:
    """Resume external copies from local ciphertext; every external error is a warning."""
    result['externalCopies'] = []
    result['warnings'] = [
        warning for warning in result.get('warnings', [])
        if not warning.startswith(('External copy failed:', 'External manifest copy failed:', 'External manifest copy skipped:'))
    ]
    worker_liveness_uncertain = False
    for name, metadata in result['components'].items():
        try:
            encrypted_name = metadata['encryptedFile']
            relative = Path(encrypted_name)
            if relative.is_absolute() or relative.name != encrypted_name or not encrypted_name.endswith('.zip.age'):
                raise RuntimeError(f'Unsafe encrypted component path: {name}')
            source = backup / relative.name
            target = external / source.name
            copy_file_bounded(source, target, metadata['encryptedSha256'], timeout)
            result['externalCopies'].append({'component': name, 'path': str(target), 'hashVerified': True})
        except ExternalWorkerLivenessError as error:
            result['warnings'].append(f'External copy failed: {name}: {type(error).__name__}')
            worker_liveness_uncertain = True
            break
        except Exception as error:
            result['warnings'].append(f'External copy failed: {name}: {type(error).__name__}')
            break

    manifest = backup / 'backup-manifest.json'
    write_manifest(manifest, result)
    if worker_liveness_uncertain:
        result['warnings'].append('External manifest copy skipped: worker liveness uncertain')
        write_manifest(manifest, result)
        return
    try:
        copy_file_bounded(manifest, external / manifest.name, sha(manifest), timeout)
    except Exception as error:
        result['warnings'].append(f'External manifest copy failed: {type(error).__name__}')
        write_manifest(manifest, result)


def create(args: argparse.Namespace) -> int:
    output = args.output.resolve()
    protect(output)
    key_home = args.key_home.resolve()
    identity, recipient = ensure_identity(key_home)
    staging = output / 'staging'
    protect(staging)
    components = args.components or list(BUILDERS)
    result = {'formatVersion': 1, 'createdAt': datetime.now(timezone.utc).isoformat(), 'components': {}, 'externalCopies': [], 'warnings': []}
    for name in components:
        builder = BUILDERS[name]
        archive = staging / f'{name}.zip'
        metadata = builder(archive)
        encrypted = output / f'{name}.zip.age'
        run([str(AGE), '--encrypt', '-r', recipient, '-o', str(encrypted), str(archive)])
        result['components'][name] = {**metadata, 'encryptedFile': encrypted.name, 'encryptedSha256': sha(encrypted), 'encryptedBytes': encrypted.stat().st_size}
        archive.unlink()
    result['keyFingerprintNotIncluded'] = True
    result['identityNotIncluded'] = True
    manifest = output / 'backup-manifest.json'
    # The durable local restore point exists before any external media is touched.
    write_manifest(manifest, result)
    staging.rmdir()
    if args.external_dir:
        copy_external_files(output, result, args.external_dir, args.external_timeout)
    print(json.dumps({'backup': str(output), 'components': list(result['components']), 'externalCopyCount': len(result['externalCopies']), 'warnings': result['warnings']}, indent=2))
    return 0


def copy_external(args: argparse.Namespace) -> int:
    backup = args.backup.resolve()
    manifest = backup / 'backup-manifest.json'
    result = json.loads(manifest.read_text(encoding='utf-8-sig'))
    copy_external_files(backup, result, args.external_dir, args.external_timeout)
    print(json.dumps({'backup': str(backup), 'components': list(result['components']), 'externalCopyCount': len(result['externalCopies']), 'warnings': result['warnings']}, indent=2))
    return 0


def copy_file_command(args: argparse.Namespace) -> int:
    copied_sha256 = copy_file_verified(args.source, args.target, args.expected_sha256)
    print(json.dumps({'copied': True, 'sha256': copied_sha256}))
    return 0


def verify(args: argparse.Namespace) -> int:
    backup = args.backup.resolve()
    output = args.output.resolve()
    protect(output)
    identity, _ = ensure_identity(args.key_home.resolve(), create=False)
    manifest = json.loads((backup / 'backup-manifest.json').read_text(encoding='utf-8-sig'))
    results = {}
    for name, metadata in manifest['components'].items():
        encrypted = backup / metadata['encryptedFile']
        if sha(encrypted) != metadata['encryptedSha256']:
            raise RuntimeError(f'Encrypted hash mismatch: {name}')
        restored = output / f'{name}.zip'
        run([str(AGE), '--decrypt', '-i', str(identity), '-o', str(restored), str(encrypted)])
        match = sha(restored) == metadata['sha256']
        if not match:
            raise RuntimeError(f'Decrypted hash mismatch: {name}')
        with zipfile.ZipFile(restored) as z:
            if z.testzip():
                raise RuntimeError(f'Restored archive CRC failure: {name}')
            unsafe = [n for n in z.namelist() if PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts]
            if unsafe:
                raise RuntimeError(f'Unsafe restored paths: {name}')
            count = len(z.namelist())
        results[name] = {'decryptedHashVerified': True, 'archiveEntries': count}
    report = {'verifiedAt': datetime.now(timezone.utc).isoformat(), 'backup': str(backup), 'components': results, 'passed': True, 'identityCopiedToAudit': False}
    (output / 'recovery-verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    create_parser = sub.add_parser('create')
    create_parser.add_argument('--output', type=Path, required=True)
    create_parser.add_argument('--external-dir', type=Path)
    create_parser.add_argument('--external-timeout', type=float, default=DEFAULT_EXTERNAL_TIMEOUT, metavar='SECONDS')
    create_parser.add_argument('--key-home', type=Path, default=Path(r'C:\ATLAS-Backups\keys'))
    create_parser.add_argument('--components', nargs='+', choices=list(BUILDERS))
    create_parser.set_defaults(func=create)
    copy_parser = sub.add_parser('copy-external')
    copy_parser.add_argument('--backup', type=Path, required=True)
    copy_parser.add_argument('--external-dir', type=Path, required=True)
    copy_parser.add_argument('--external-timeout', type=float, default=DEFAULT_EXTERNAL_TIMEOUT, metavar='SECONDS')
    copy_parser.set_defaults(func=copy_external)
    copy_worker = sub.add_parser('_copy-file')
    copy_worker.add_argument('--source', type=Path, required=True)
    copy_worker.add_argument('--target', type=Path, required=True)
    copy_worker.add_argument('--expected-sha256', required=True)
    copy_worker.set_defaults(func=copy_file_command)
    verify_parser = sub.add_parser('verify')
    verify_parser.add_argument('--backup', type=Path, required=True)
    verify_parser.add_argument('--output', type=Path, required=True)
    verify_parser.add_argument('--key-home', type=Path, default=Path(r'C:\ATLAS-Backups\keys'))
    verify_parser.set_defaults(func=verify)
    args = parser.parse_args()
    if hasattr(args, 'external_timeout') and args.external_timeout <= 0:
        parser.error('--external-timeout must be greater than zero')
    return args.func(args)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        print(json.dumps({'passed': False, 'errorType': type(error).__name__, 'error': str(error)}))
        sys.exit(1)
