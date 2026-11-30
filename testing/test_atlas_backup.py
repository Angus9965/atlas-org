import argparse
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
import tarfile

sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
import atlas_backup


class ChunkReader:
    def __init__(self, chunks):
        self.chunks = iter(chunks)
        self.read_sizes = []

    def read(self, size):
        self.read_sizes.append(size)
        return next(self.chunks, b'')

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class BackupTests(unittest.TestCase):
    def test_component_coverage(self):
        self.assertEqual(set(atlas_backup.BUILDERS), {'openclaw', 'hermes', 'codex', 'opencode', 'bifrost', 'ecc', 'org', 'applications'})

    def test_paths_are_relative_and_posix(self):
        path = PurePosixPath('org') / 'docs' / 'ARCHITECTURE.md'
        self.assertEqual(str(path), 'org/docs/ARCHITECTURE.md')
        self.assertFalse(path.is_absolute())
        self.assertNotIn('..', path.parts)

    def test_external_copy_is_optional(self):
        parser = atlas_backup.main
        self.assertTrue(callable(parser))

    def test_hermes_builder_uses_absolute_cli_for_task_scheduler(self):
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary) / 'hermes.zip'
            def fake_run(command, cwd=None, timeout=600):
                self.assertEqual(command[0], str(atlas_backup.HERMES_CLI))
                self.assertTrue(Path(command[0]).is_absolute())
                with zipfile.ZipFile(archive, 'w') as bundle:
                    bundle.writestr('state.db', b'synthetic')
                return subprocess.CompletedProcess(command, 0, stdout=b'', stderr=b'')
            with mock.patch.object(atlas_backup, 'run', side_effect=fake_run):
                result = atlas_backup.build_hermes(archive)
            self.assertEqual(result['fileCount'], 1)
            self.assertEqual(result['sha256'], atlas_backup.sha(archive))

    def test_bifrost_builder_uses_absolute_docker_cli_for_task_scheduler(self):
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary) / 'bifrost.zip'
            def fake_run(command, cwd=None, timeout=600):
                self.assertEqual(command[0], str(atlas_backup.DOCKER_CLI))
                self.assertTrue(Path(command[0]).is_absolute())
                tar_path = archive.parent / 'bifrost-data.tar.gz'
                with tarfile.open(tar_path, 'w:gz') as bundle:
                    info = tarfile.TarInfo('data/config.db')
                    info.size = 1
                    bundle.addfile(info, io.BytesIO(b'x'))
                return subprocess.CompletedProcess(command, 0, stdout=b'', stderr=b'')
            with mock.patch.object(atlas_backup, 'run', side_effect=fake_run):
                result = atlas_backup.build_bifrost(archive)
            self.assertGreaterEqual(result['fileCount'], 1)
            self.assertEqual(result['sha256'], atlas_backup.sha(archive))
            self.assertFalse((archive.parent / 'bifrost-data.tar.gz').exists())

    def test_org_builder_includes_source_tools_but_excludes_dependencies(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / 'repo'
            (repo / 'tools').mkdir(parents=True)
            (repo / 'tools' / 'atlas_ci.py').write_text('# synthetic\n', encoding='utf-8')
            (repo / 'docs').mkdir()
            (repo / 'docs' / 'ARCHITECTURE.md').write_text('# Architecture\n', encoding='utf-8')
            (repo / 'node_modules' / 'dependency').mkdir(parents=True)
            (repo / 'node_modules' / 'dependency' / 'index.js').write_text('ignored\n', encoding='utf-8')
            def fake_run(command, cwd=None, timeout=600):
                self.assertEqual(command[0], str(atlas_backup.GIT_CLI))
                (root / 'org.bundle').write_bytes(b'bundle')
                return subprocess.CompletedProcess(command, 0, stdout=b'', stderr=b'')
            with mock.patch.object(atlas_backup, 'run', side_effect=fake_run):
                result = atlas_backup.build_org(root / 'repo.zip', repo)
            with zipfile.ZipFile(root / 'repo.zip') as bundle:
                names = set(bundle.namelist())
            self.assertIn('org/tools/atlas_ci.py', names)
            self.assertIn('org/docs/ARCHITECTURE.md', names)
            self.assertNotIn('org/node_modules/dependency/index.js', names)
            self.assertIn('org.bundle', names)
            self.assertEqual(result['fileCount'], 3)

    def test_sha_streams_bounded_chunks(self):
        chunks = [b'a' * 17, b'b' * 11, b'']
        reader = ChunkReader(chunks)
        path = mock.Mock()
        path.open.return_value = reader

        actual = atlas_backup.sha(path)

        self.assertEqual(actual, hashlib.sha256(b'a' * 17 + b'b' * 11).hexdigest().upper())
        self.assertEqual(reader.read_sizes, [atlas_backup.HASH_CHUNK_BYTES] * 3)
        path.read_bytes.assert_not_called()

    def test_create_persists_manifest_before_external_and_timeout_is_nonfatal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / 'backup'
            external = root / 'unavailable-external'
            identity = root / 'keys' / 'identity.txt'
            recipient = 'age1-test-recipient-must-not-be-printed'
            observed_manifests = []

            def builder(archive):
                archive.parent.mkdir(parents=True, exist_ok=True)
                archive.write_bytes(b'plaintext component')
                return {
                    'bytes': archive.stat().st_size,
                    'sha256': atlas_backup.sha(archive),
                    'fileCount': 1,
                }

            def fake_run(command, cwd=None, timeout=600):
                encrypted = Path(command[command.index('-o') + 1])
                encrypted.write_bytes(b'encrypted component')
                return subprocess.CompletedProcess(command, 0, stdout=b'', stderr=b'')

            def failed_copy(source, target, expected_sha256, timeout):
                manifest = json.loads((output / 'backup-manifest.json').read_text(encoding='utf-8'))
                observed_manifests.append(manifest)
                raise subprocess.TimeoutExpired(['copy-worker'], timeout)

            args = argparse.Namespace(
                output=output,
                external_dir=external,
                external_timeout=0.25,
                key_home=root / 'keys',
                components=None,
            )
            stdout = io.StringIO()
            with mock.patch.dict(atlas_backup.BUILDERS, {'demo': builder}, clear=True), \
                    mock.patch.object(atlas_backup, 'protect'), \
                    mock.patch.object(atlas_backup, 'ensure_identity', return_value=(identity, recipient)), \
                    mock.patch.object(atlas_backup, 'run', side_effect=fake_run), \
                    mock.patch.object(atlas_backup, 'copy_file_bounded', side_effect=failed_copy) as copy:
                with redirect_stdout(stdout):
                    return_code = atlas_backup.create(args)

            self.assertEqual(return_code, 0)
            self.assertEqual(copy.call_count, 2, 'component and manifest copies must both be attempted')
            self.assertTrue(observed_manifests)
            self.assertIn('demo', observed_manifests[0]['components'])
            self.assertEqual(observed_manifests[0]['externalCopies'], [])
            manifest = json.loads((output / 'backup-manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(len(manifest['warnings']), 2)
            self.assertTrue(any('TimeoutExpired' in warning for warning in manifest['warnings']))
            self.assertTrue(any('External manifest copy failed' in warning for warning in manifest['warnings']))
            self.assertTrue((output / 'demo.zip.age').is_file())
            self.assertFalse((output / 'staging').exists())
            self.assertEqual(list(output.glob('*.tmp')), [])
            self.assertNotIn(recipient, stdout.getvalue())
            self.assertNotIn(str(identity), stdout.getvalue())

    def test_bounded_copy_kills_timed_out_child(self):
        process = mock.Mock()
        process.communicate.side_effect = [
            subprocess.TimeoutExpired(['copy-worker'], 0.01),
            ('', ''),
        ]
        with mock.patch.object(atlas_backup.subprocess, 'Popen', return_value=process) as popen:
            with self.assertRaisesRegex(RuntimeError, 'timed out'):
                atlas_backup.copy_file_bounded(
                    Path('local.zip.age'), Path('external.zip.age'), 'A' * 64, 0.01,
                )

        process.kill.assert_called_once_with()
        self.assertEqual(process.communicate.call_count, 2)
        self.assertEqual(process.communicate.call_args_list[1], mock.call(timeout=atlas_backup.EXTERNAL_REAP_TIMEOUT))
        self.assertIn('_copy-file', popen.call_args.args[0])

    def test_post_kill_reap_timeout_marks_worker_liveness_uncertain(self):
        process = mock.Mock()
        process.communicate.side_effect = [
            subprocess.TimeoutExpired(['copy-worker'], 0.01),
            subprocess.TimeoutExpired(['copy-worker'], atlas_backup.EXTERNAL_REAP_TIMEOUT),
        ]
        with mock.patch.object(atlas_backup.subprocess, 'Popen', return_value=process):
            with self.assertRaises(atlas_backup.ExternalWorkerLivenessError):
                atlas_backup.copy_file_bounded(
                    Path('local.zip.age'), Path('external.zip.age'), 'A' * 64, 0.01,
                )

        process.kill.assert_called_once_with()
        self.assertEqual(process.communicate.call_count, 2)
        self.assertEqual(process.communicate.call_args_list[1], mock.call(timeout=atlas_backup.EXTERNAL_REAP_TIMEOUT))

    def test_first_component_failure_stops_later_components_but_preserves_successes(self):
        with tempfile.TemporaryDirectory() as temporary:
            backup = Path(temporary)
            external = backup / 'external'
            result = {
                'components': {
                    name: {'encryptedFile': f'{name}.zip.age', 'encryptedSha256': 'A' * 64}
                    for name in ('first', 'second', 'third')
                },
                'externalCopies': [],
                'warnings': [],
            }
            calls = []

            def copy_with_failure(source, target, expected_sha256, timeout):
                calls.append(source.name)
                if source.name == 'second.zip.age':
                    raise RuntimeError('simulated copy failure')

            with mock.patch.object(atlas_backup, 'copy_file_bounded', side_effect=copy_with_failure):
                atlas_backup.copy_external_files(backup, result, external, 1.0)

            self.assertEqual(calls, ['first.zip.age', 'second.zip.age', 'backup-manifest.json'])
            self.assertEqual([copy['component'] for copy in result['externalCopies']], ['first'])
            self.assertEqual(len(result['warnings']), 1)
            self.assertIn('second: RuntimeError', result['warnings'][0])
            persisted = json.loads((backup / 'backup-manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(persisted['externalCopies'], result['externalCopies'])

    def test_uncertain_worker_liveness_skips_later_components_and_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            backup = Path(temporary)
            external = backup / 'external'
            result = {
                'components': {
                    name: {'encryptedFile': f'{name}.zip.age', 'encryptedSha256': 'A' * 64}
                    for name in ('first', 'second')
                },
                'externalCopies': [],
                'warnings': [],
            }

            with mock.patch.object(
                atlas_backup, 'copy_file_bounded',
                side_effect=atlas_backup.ExternalWorkerLivenessError('unreaped'),
            ) as copy:
                atlas_backup.copy_external_files(backup, result, external, 1.0)

            copy.assert_called_once()
            self.assertEqual(result['externalCopies'], [])
            self.assertTrue(any('ExternalWorkerLivenessError' in warning for warning in result['warnings']))
            self.assertIn('External manifest copy skipped: worker liveness uncertain', result['warnings'])
            persisted = json.loads((backup / 'backup-manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(persisted['warnings'], result['warnings'])

    def test_verified_copy_replaces_target_and_ignores_unrelated_partial(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source.zip.age'
            target = root / 'destination' / source.name
            unrelated_partial = target.with_name(target.name + '.partial')
            source.write_bytes(b'new ciphertext')
            target.parent.mkdir()
            target.write_bytes(b'previous ciphertext')
            unrelated_partial.write_bytes(b'owned by another operation')

            copied_sha256 = atlas_backup.copy_file_verified(source, target, atlas_backup.sha(source))

            self.assertEqual(copied_sha256, atlas_backup.sha(source))
            self.assertEqual(target.read_bytes(), b'new ciphertext')
            self.assertEqual(unrelated_partial.read_bytes(), b'owned by another operation')
            self.assertEqual(list(target.parent.glob('*.zip.age.*.partial')), [])

    def test_hash_mismatch_preserves_target_and_cleans_owned_partial(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source.zip.age'
            target = root / 'destination' / source.name
            source.write_bytes(b'actual ciphertext')
            target.parent.mkdir()
            target.write_bytes(b'previous ciphertext')

            with self.assertRaisesRegex(RuntimeError, 'hash mismatch'):
                atlas_backup.copy_file_verified(source, target, hashlib.sha256(b'expected').hexdigest())

            self.assertEqual(target.read_bytes(), b'previous ciphertext')
            self.assertEqual(list(target.parent.glob('*.partial')), [])

    def test_copy_external_resumes_without_rebuild_and_updates_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            backup = root / 'backup'
            external = root / 'external'
            backup.mkdir()
            encrypted = backup / 'org.zip.age'
            encrypted.write_bytes(b'encrypted org component')
            identity = backup / 'identity.txt'
            identity.write_text('private identity must never be copied', encoding='utf-8')
            manifest = {
                'formatVersion': 1,
                'createdAt': '2026-01-01T00:00:00+00:00',
                'components': {
                    'org': {
                        'bytes': 1,
                        'sha256': 'A' * 64,
                        'fileCount': 1,
                        'encryptedFile': encrypted.name,
                        'encryptedSha256': atlas_backup.sha(encrypted),
                        'encryptedBytes': encrypted.stat().st_size,
                    },
                },
                'externalCopies': [],
                'warnings': ['keep this warning', 'External copy failed: org: TimeoutExpired'],
                'keyFingerprintNotIncluded': True,
                'identityNotIncluded': True,
            }
            (backup / 'backup-manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
            calls = []

            def successful_copy(source, target, expected_sha256, timeout):
                calls.append((source, target, expected_sha256, timeout))

            args = argparse.Namespace(backup=backup, external_dir=external, external_timeout=7.5)
            stdout = io.StringIO()
            with mock.patch.object(atlas_backup, 'copy_file_bounded', side_effect=successful_copy), \
                    mock.patch.object(atlas_backup, 'ensure_identity', side_effect=AssertionError('identity accessed')), \
                    mock.patch.object(atlas_backup, 'create', side_effect=AssertionError('components rebuilt')):
                with redirect_stdout(stdout):
                    return_code = atlas_backup.copy_external(args)

            self.assertEqual(return_code, 0)
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0][0], encrypted)
            self.assertEqual(calls[0][1], external / encrypted.name)
            self.assertEqual(calls[0][2], atlas_backup.sha(encrypted))
            self.assertEqual(calls[0][3], 7.5)
            self.assertEqual(calls[1][0], backup / 'backup-manifest.json')
            self.assertTrue(all(call[0] != identity for call in calls))
            updated = json.loads((backup / 'backup-manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(updated['warnings'], ['keep this warning'])
            self.assertEqual(updated['externalCopies'], [{
                'component': 'org',
                'path': str(external / encrypted.name),
                'hashVerified': True,
            }])
            self.assertNotIn(identity.read_text(encoding='utf-8'), stdout.getvalue())


if __name__ == '__main__':
    unittest.main()
