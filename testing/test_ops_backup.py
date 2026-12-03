from __future__ import annotations
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'testing'))

from atlas_control_plane import apply_schema
from atlas_ops_backup import create_backup, restore_drill, rotate

SCHEMAS = [ROOT / 'schema' / 'atlas2-m1' / name for name in (
    '001_control_plane.sql', '002_run_coordination.sql', '003_owner_controls.sql',
    '004_team_activation.sql', '005_provider_failover.sql', '006_notifications.sql',
)]


class OpsBackupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.db = self.base / 'live' / 'atlas-control-plane.db'
        self.db.parent.mkdir(parents=True)
        for schema in SCHEMAS:
            apply_schema(self.db, schema)
        self.legacy = self.base / 'legacy.json'
        self.legacy.write_text('{"state":"legacy","rows":1}\n', encoding='utf-8')
        self.root = self.base / 'backups'

    def tearDown(self):
        self.temporary.cleanup()

    def test_create_backup_is_checksum_verified_and_never_overwrites(self):
        manifest = create_backup(self.root, self.db, self.legacy, label='m9test')
        self.assertEqual(manifest['database']['integrityCheck'], 'ok')
        self.assertEqual(manifest['database']['rowCounts'].get('schema_migrations'), 6)
        self.assertFalse(manifest['liveOverwritten'])
        with self.assertRaises(ValueError):
            create_backup(self.root, self.db, self.legacy, label='m9test')

    def test_restore_drill_restores_to_scratch_and_verifies_counts(self):
        manifest = create_backup(self.root, self.db, self.legacy, label='drill')
        scratch = self.base / 'scratch' / 'drill-1'
        result = restore_drill(self.root / f'control-plane-{manifest["label"]}', scratch)
        self.assertTrue(result['passed'])
        self.assertFalse(result['liveOverwritten'])
        self.assertTrue(result['matchesManifest'])
        self.assertNotEqual(result['restoredDbSha256'], '')
        with self.assertRaises(ValueError):
            restore_drill(self.root / f'control-plane-{manifest["label"]}', scratch)
        live_state = Path(r'C:\ATLAS\state')
        with self.assertRaises(ValueError):
            restore_drill(self.root / f'control-plane-{manifest["label"]}', live_state / 'drill')
        with self.assertRaises(ValueError):
            restore_drill(self.root / f'control-plane-{manifest["label"]}', live_state)

    def test_rotation_keeps_bounded_newest_runs(self):
        for i in range(12):
            create_backup(self.root, self.db, self.legacy, label=f'r{i:02d}')
        rotation = rotate(self.root, keep=5)
        self.assertEqual(len(rotation['kept']), 5)
        self.assertEqual(len(rotation['removed']), 7)
        self.assertEqual(sorted(p.name for p in self.root.glob('control-plane-*')), sorted(rotation['kept']))

    def test_manifest_contains_no_secret_material(self):
        manifest = create_backup(self.root, self.db, self.legacy, label='scan')
        blob = json.dumps(manifest)
        for needle in ('sk-', 'ghp_', 'Bearer ', 'PRIVATE KEY'):
            self.assertNotIn(needle, blob)


if __name__ == '__main__':
    unittest.main()
