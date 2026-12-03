"""ATLAS2 M9 operational backup automation for the control plane.

Creates checksum-verified, consistently snapshotted backups of
`atlas-control-plane.db` and the protected legacy JSON, applies a bounded
retention policy, and supports a TESTED restore drill into a scratch copy.

Safety rules:
- Live databases are never overwritten. Restore drills must target a new
  scratch path that does not exist before the drill.
- The live DB is opened read-only via the SQLite online-backup API.
- Every artifact gets a SHA-256; manifests are append-only per backup run.
- No credentials, no external services, no production targets.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
from datetime import datetime, timezone

HASH_CHUNK = 1024 * 1024


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(HASH_CHUNK), b''):
            digest.update(chunk)
    return digest.hexdigest().upper()


def connect_ro(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    connection.execute('PRAGMA busy_timeout = 5000')
    return connection


def snapshot_db(source: Path, destination: Path) -> dict:
    if destination.exists():
        raise ValueError(f'Refusing to overwrite existing backup target {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = connect_ro(source)
    dst = sqlite3.connect(str(destination))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    check = connect_ro(destination)
    try:
        integrity = check.execute('PRAGMA integrity_check').fetchall()
        fk = check.execute('PRAGMA foreign_key_check').fetchall()
        tables = [row[0] for row in check.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        counts = {table: check.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in tables}
    finally:
        check.close()
    if integrity != [('ok',)] or fk:
        raise ValueError('Backup snapshot failed integrity validation')
    return {
        'path': str(destination),
        'bytes': destination.stat().st_size,
        'sha256': sha256_file(destination),
        'integrityCheck': 'ok',
        'foreignKeyViolations': len(fk),
        'tables': len(tables),
        'rowCounts': counts,
    }


def copy_verified(source: Path, destination: Path) -> dict:
    if destination.exists():
        raise ValueError(f'Refusing to overwrite existing backup target {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    return {'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha256_file(destination)}


def create_backup(root: Path, db: Path, legacy: Path, label: str | None = None) -> dict:
    root.mkdir(parents=True, exist_ok=True)
    stamp = label or datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    run_dir = root / f'control-plane-{stamp}'
    if run_dir.exists():
        raise ValueError(f'Backup run directory already exists: {run_dir}')
    run_dir.mkdir()
    manifest = {
        'createdAt': utcnow(),
        'label': stamp,
        'kind': 'atlas-control-plane-operational-backup',
        'database': snapshot_db(db, run_dir / 'atlas-control-plane.db'),
        'legacyJson': copy_verified(legacy, run_dir / 'legacy-state.json'),
        'liveOverwritten': False,
    }
    manifest['sha256'] = sha256_file(run_dir / 'atlas-control-plane.db')
    (run_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return manifest


def rotate(root: Path, keep: int = 10) -> dict:
    if type(keep) is not int or keep < 1:
        raise ValueError('Retention keep count must be a positive integer')
    runs = sorted((p for p in root.glob('control-plane-*') if p.is_dir()), key=lambda p: p.name)
    removed = []
    for stale in runs[:-keep]:
        shutil.rmtree(stale)
        removed.append(stale.name)
    return {'kept': [p.name for p in runs[-keep:]], 'removed': removed}


def restore_drill(backup_dir: Path, scratch: Path) -> dict:
    """Restore a backup into a NEW scratch path and verify it read-only."""
    manifest_path = backup_dir / 'manifest.json'
    if not manifest_path.is_file():
        raise ValueError(f'Not a backup run directory: {backup_dir}')
    if scratch.exists():
        raise ValueError('Restore drill target must not exist before the drill; the live DB is never a valid target')
    live_state = Path(r'C:\ATLAS\state').resolve()
    resolved_scratch = scratch.resolve()
    if resolved_scratch == live_state or live_state in resolved_scratch.parents or resolved_scratch in live_state.parents:
        raise ValueError('Refusing restore drill into the live state directory')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    scratch.mkdir(parents=True)
    restored_db = scratch / 'restored-atlas-control-plane.db'
    shutil.copyfile(backup_dir / 'atlas-control-plane.db', restored_db)
    restored_legacy = scratch / 'restored-legacy-state.json'
    shutil.copyfile(backup_dir / 'legacy-state.json', restored_legacy)
    db_hash = sha256_file(restored_db)
    legacy_hash = sha256_file(restored_legacy)
    if db_hash != manifest['database']['sha256']:
        raise ValueError('Restored database hash mismatch')
    if legacy_hash != manifest['legacyJson']['sha256']:
        raise ValueError('Restored legacy JSON hash mismatch')
    check = connect_ro(restored_db)
    try:
        integrity = check.execute('PRAGMA integrity_check').fetchall()
        fk = check.execute('PRAGMA foreign_key_check').fetchall()
        counts = {row[0]: check.execute(f'SELECT COUNT(*) FROM "{row[0]}"').fetchone()[0] for row in check.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")}
    finally:
        check.close()
    result = {
        'backup': str(backup_dir),
        'scratch': str(scratch),
        'liveStateDir': str(live_state),
        'liveOverwritten': False,
        'restoredDbSha256': db_hash,
        'restoredLegacySha256': legacy_hash,
        'integrityCheck': integrity[0][0],
        'foreignKeyViolations': len(fk),
        'rowCounts': counts,
        'matchesManifest': counts == manifest['database']['rowCounts'],
        'passed': integrity == [('ok',)] and not fk and counts == manifest['database']['rowCounts'],
    }
    (scratch / 'restore-drill-report.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='ATLAS2 M9 control-plane backup automation')
    sub = parser.add_subparsers(dest='command', required=True)
    create = sub.add_parser('create')
    create.add_argument('--root', required=True)
    create.add_argument('--db', default=r'C:\ATLAS\state\atlas-control-plane.db')
    create.add_argument('--legacy', default=r'C:\ATLAS-Backups\2026-11-26\phase4\atlas-orchestration-state.json')
    create.add_argument('--label')
    create.add_argument('--keep', type=int, default=10)
    drill = sub.add_parser('restore-drill')
    drill.add_argument('--backup', required=True)
    drill.add_argument('--scratch', required=True)
    args = parser.parse_args(argv)
    if args.command == 'create':
        manifest = create_backup(Path(args.root), Path(args.db), Path(args.legacy), args.label)
        rotation = rotate(Path(args.root), args.keep)
        print(json.dumps({'manifest': manifest, 'rotation': rotation}, indent=2, sort_keys=True))
        return 0
    if args.command == 'restore-drill':
        result = restore_drill(Path(args.backup), Path(args.scratch))
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result['passed'] else 1
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
