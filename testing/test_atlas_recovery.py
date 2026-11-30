import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
import zipfile

sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
import atlas_backup
import atlas_recovery


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.backup = self.root / 'backup'
        self.backup.mkdir()
        self.output = self.root / 'recovery'

    def tearDown(self):
        self.temporary.cleanup()

    def write_zip(self, name, files):
        path = self.root / f'{name}.zip'
        with zipfile.ZipFile(path, 'w') as bundle:
            for filename, content in files.items():
                bundle.writestr(filename, content)
        return path

    def manifest(self, name, archive):
        encrypted = self.backup / f'{name}.zip.age'
        encrypted.write_bytes(b'ciphertext')
        metadata = {
            'bytes': archive.stat().st_size,
            'sha256': atlas_backup.sha(archive),
            'fileCount': 1,
            'encryptedFile': encrypted.name,
            'encryptedSha256': atlas_backup.sha(encrypted),
            'encryptedBytes': encrypted.stat().st_size,
        }
        (self.backup / 'backup-manifest.json').write_text(json.dumps({'components': {name: metadata}}), encoding='utf-8')
        return encrypted

    def recover_with(self, name, archive):
        encrypted = self.manifest(name, archive)
        with mock.patch.object(atlas_backup, 'ensure_identity', return_value=(self.root / 'identity', 'recipient')), \
                mock.patch.object(atlas_backup, 'protect'), \
                mock.patch.object(atlas_recovery, '_decrypt', side_effect=lambda name, source, destination, identity: Path(destination).write_bytes(archive.read_bytes())), \
                mock.patch.object(atlas_recovery, '_bundle', return_value={'path': 'synthetic.bundle', 'passed': True}):
            return atlas_recovery.recover(self.backup, self.output, self.root / 'keys')

    def test_minimal_opencode_recovery_validates_config_and_database(self):
        database = self.root / 'source.db'
        connection = sqlite3.connect(database)
        connection.execute('CREATE TABLE sample(id INTEGER PRIMARY KEY)')
        connection.close()
        archive = self.write_zip('opencode', {
            'opencode.jsonc': '// comment\n{"provider": {"name": "demo",},}\n',
            'opencode.db': database.read_bytes(),
        })
        report = self.recover_with('opencode', archive)
        self.assertTrue(report['passed'])
        self.assertEqual(report['components']['opencode']['databases'][0]['integrity'], 'ok')
        self.assertFalse(report['identityCopiedToRecovery'])

    def test_applications_crc_only_never_extracted(self):
        archive = self.write_zip('applications', {'repositories/demo/file.py': 'VALUE = 1\n'})
        report = self.recover_with('applications', archive)
        self.assertTrue(report['passed'])
        self.assertFalse((self.output / 'restored' / 'applications').exists())

    def test_existing_output_rejected(self):
        self.output.mkdir()
        with self.assertRaises(atlas_recovery.RecoveryError):
            atlas_recovery.recover(self.backup, self.output, self.root / 'keys')

    def test_encrypted_hash_mismatch_rejected(self):
        archive = self.write_zip('opencode', {'opencode.jsonc': '{}', 'opencode.db': b'x'})
        encrypted = self.manifest('opencode', archive)
        encrypted.write_bytes(b'changed')
        with mock.patch.object(atlas_backup, 'ensure_identity', return_value=(self.root / 'identity', 'recipient')), mock.patch.object(atlas_backup, 'protect'):
            with self.assertRaises(atlas_recovery.RecoveryError):
                atlas_recovery.recover(self.backup, self.output, self.root / 'keys')

    def test_absolute_drive_backslash_and_duplicate_paths_rejected(self):
        for index, name in enumerate(('/absolute', 'C:/drive', '..\\escape', 'safe/../../escape')):
            with self.subTest(name=name):
                archive = self.root / f'bad-{index}.zip'
                with zipfile.ZipFile(archive, 'w') as bundle:
                    bundle.writestr(name, 'x')
                with self.assertRaises(atlas_recovery.RecoveryError):
                    atlas_recovery.extract_zip(archive, self.root / f'out-{index}')
        duplicate = self.root / 'duplicate.zip'
        with zipfile.ZipFile(duplicate, 'w') as bundle:
            bundle.writestr('same.txt', 'one')
            bundle.writestr('same.txt', 'two')
        with self.assertRaises(atlas_recovery.RecoveryError):
            atlas_recovery.extract_zip(duplicate, self.root / 'duplicate-out')

    def test_symlink_zip_entry_rejected(self):
        archive = self.root / 'symlink.zip'
        info = zipfile.ZipInfo('linked.txt')
        info.external_attr = 0o120000 << 16
        with zipfile.ZipFile(archive, 'w') as bundle:
            bundle.writestr(info, 'target')
        with self.assertRaises(atlas_recovery.RecoveryError):
            atlas_recovery.extract_zip(archive, self.root / 'symlink-out')

    def test_nested_tar_link_rejected(self):
        archive = self.root / 'volume.tar.gz'
        with tarfile.open(archive, 'w:gz') as bundle:
            info = tarfile.TarInfo('data/link')
            info.type = tarfile.SYMTYPE
            info.linkname = '/outside'
            bundle.addfile(info)
        with self.assertRaises(atlas_recovery.RecoveryError):
            atlas_recovery.extract_bifrost_tar(archive, self.root / 'volume')

    def test_nested_tar_safe_extraction(self):
        archive = self.root / 'volume.tar.gz'
        with tarfile.open(archive, 'w:gz') as bundle:
            info = tarfile.TarInfo('data/config.db')
            info.size = 1
            bundle.addfile(info, io.BytesIO(b'x'))
        count = atlas_recovery.extract_bifrost_tar(archive, self.root / 'volume')
        self.assertEqual(count, 1)
        self.assertEqual((self.root / 'volume' / 'data' / 'config.db').read_bytes(), b'x')

    def test_invalid_sqlite_rejected(self):
        archive = self.write_zip('opencode', {'opencode.jsonc': '{}', 'opencode.db': b'not a database'})
        with self.assertRaises(atlas_recovery.RecoveryError):
            self.recover_with('opencode', archive)

    def test_invalid_jsonc_rejected_without_content_in_error(self):
        archive = self.write_zip('opencode', {'opencode.jsonc': '{not json, "pass' 'word":"value123"}'})
        with self.assertRaises(atlas_recovery.RecoveryError) as caught:
            self.recover_with('opencode', archive)
        self.assertNotIn('value123', str(caught.exception))

    def test_org_recovery_and_restored_test_command(self):
        archive = self.write_zip('org', {
            'org/docs/ARCHITECTURE.md': '# Architecture\n',
            'org/tools/atlas_ci.py': '# synthetic\n',
            'org/testing/test_placeholder.py': '# synthetic\n',
            'org.bundle': b'bundle',
        })
        report = self.recover_with('org', archive)
        self.assertTrue(report['passed'])
        self.assertTrue((self.output / 'restored' / 'org' / 'org' / 'docs' / 'ARCHITECTURE.md').is_file())

    def test_invalid_toml_rejected(self):
        archive = self.write_zip('codex', {'codex/config.toml': '[project\n', 'sqlite/state.sqlite': b'x'})
        with self.assertRaises(atlas_recovery.RecoveryError):
            self.recover_with('codex', archive)


if __name__ == '__main__':
    unittest.main()
