import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
from atlas_delivery import Delivery, STAGES, initial_state, main, sha256


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.state = self.root / 'delivery-state.json'

    def tearDown(self):
        self.temporary.cleanup()

    def evidence(self, name, content='verified evidence'):
        path = self.root / name
        path.write_text(content, encoding='utf-8')
        return path

    def complete_before_test(self, delivery):
        for stage in STAGES[:5]:
            delivery.complete(stage, [self.evidence(stage + '.md')])

    def test_ordering_worker_metadata_and_resume(self):
        delivery = Delivery(self.state, 'Test application')
        delivery.complete(
            'understand',
            [self.evidence('audit.md')],
            {'repo': 'C:/ATLAS/workspaces/demo'},
            worker='worker-1',
            owned_paths=['tools/atlas_delivery.py'],
            test_results=[{'name': 'audit-check', 'passed': True, 'details': {'count': 1}}],
        )
        self.assertEqual(delivery.state['currentPhase'], 'research')
        with self.assertRaises(ValueError):
            delivery.complete('design', [self.evidence('design-early.md')])
        completion = delivery.state['completedTasks']['understand']
        self.assertEqual(completion['worker'], 'worker-1')
        self.assertEqual(completion['ownedPaths'], ['tools/atlas_delivery.py'])
        self.assertEqual(completion['testResults'][0]['details']['count'], 1)
        for stage in STAGES[1:]:
            results = [{'name': 'unit', 'passed': True, 'command': 'synthetic-test'}] if stage == 'test' else None
            delivery.complete(stage, [self.evidence(stage + '.md')], test_results=results)
        self.assertEqual(delivery.state['currentPhase'], 'complete')
        resumed = Delivery(self.state)
        self.assertEqual(resumed.state['currentPhase'], 'complete')
        self.assertEqual(len(resumed.state['completedTasks']), len(STAGES))
        self.assertEqual(resumed.state['workspaces']['repo'], 'C:/ATLAS/workspaces/demo')

    def test_same_evidence_completion_is_true_noop(self):
        delivery = Delivery(self.state, 'Test application')
        evidence = self.evidence('audit.md')
        arguments = {
            'workspaces': {'repo': 'synthetic'},
            'worker': 'worker-1',
            'owned_paths': ['tools/atlas_delivery.py'],
            'test_results': [{'name': 'audit-check', 'passed': True}],
        }
        delivery.complete('understand', [evidence], **arguments)
        state_before = copy.deepcopy(delivery.state)
        bytes_before = self.state.read_bytes()
        timestamp_before = delivery.state['completedTasks']['understand']['completedAt']
        result = delivery.complete('understand', [evidence], **arguments)
        self.assertIs(result, delivery.state)
        self.assertEqual(delivery.state, state_before)
        self.assertEqual(self.state.read_bytes(), bytes_before)
        self.assertEqual(delivery.state['completedTasks']['understand']['completedAt'], timestamp_before)

    def test_changed_evidence_duplicate_is_rejected(self):
        delivery = Delivery(self.state, 'Test application')
        evidence = self.evidence('audit.md')
        delivery.complete('understand', [evidence])
        before = copy.deepcopy(delivery.state)
        evidence.write_text('changed evidence', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'different'):
            delivery.complete('understand', [evidence])
        self.assertEqual(delivery.state, before)

    def test_changed_metadata_duplicate_is_rejected(self):
        delivery = Delivery(self.state, 'Test application')
        evidence = self.evidence('audit.md')
        delivery.complete('understand', [evidence], worker='worker-1')
        with self.assertRaises(ValueError):
            delivery.complete('understand', [evidence], worker='worker-2')

    def test_blocked_complete_rejected_and_unblock_validated(self):
        delivery = Delivery(self.state, 'Test application')
        delivery.fail('understand', 'audit failed')
        with self.assertRaisesRegex(ValueError, 'blocked'):
            delivery.complete('understand', [self.evidence('audit.md')])
        with self.assertRaises(ValueError):
            delivery.unblock('research')
        delivery.unblock('understand')
        self.assertEqual(delivery.state['currentPhase'], 'understand')
        delivery.complete('understand', [self.evidence('audit.md')])
        self.assertEqual(delivery.state['lastSuccessfulVerification']['stage'], 'understand')

    def test_fail_rejects_completed_and_future_stages_without_state_change(self):
        delivery = Delivery(self.state, 'Test application')
        delivery.complete('understand', [self.evidence('audit.md')])
        state_before = copy.deepcopy(delivery.state)
        bytes_before = self.state.read_bytes()
        for stage in ('understand', 'prioritize'):
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                delivery.fail(stage, 'invalid failure record')
        self.assertEqual(delivery.state, state_before)
        self.assertEqual(self.state.read_bytes(), bytes_before)

    def test_failure_history_is_append_only_across_repeat_failures_and_unblocks(self):
        delivery = Delivery(self.state, 'Test application')
        delivery.fail('understand', 'first failure')
        delivery.fail('understand', 'second failure')
        self.assertEqual([entry['reason'] for entry in delivery.state['failureHistory']], ['first failure', 'second failure'])
        self.assertEqual(
            delivery.state['failureHistory'][-1],
            {'stage': 'understand', **delivery.state['blockedTasks']['understand']},
        )
        resumed = Delivery(self.state)
        resumed.unblock('understand')
        self.assertNotIn('understand', resumed.state['blockedTasks'])
        self.assertEqual(len(resumed.state['failureHistory']), 2)
        resumed.fail('understand', 'third failure')
        resumed.unblock('understand')
        self.assertEqual(len(Delivery(self.state).state['failureHistory']), 3)

    def test_contradictory_primary_recovers_from_valid_backup(self):
        delivery = Delivery(self.state, 'Test application')
        delivery.complete('understand', [self.evidence('audit.md')])
        delivery.complete('research', [self.evidence('research.md')])
        contradictory = copy.deepcopy(delivery.state)
        contradictory['pendingTasks'] = []
        self.state.write_text(json.dumps(contradictory), encoding='utf-8')
        recovered = Delivery(self.state)
        self.assertEqual(recovered.state['currentPhase'], 'research')
        self.assertEqual(recovered.state['pendingTasks'], list(STAGES[2:]))

    def test_corrupt_primary_recovers_from_backup_and_preserves_evidence(self):
        delivery = Delivery(self.state, 'Test application')
        evidence = self.evidence('audit.md')
        delivery.complete('understand', [evidence])
        delivery.complete('research', [self.evidence('research.md')])
        backup_before = self.state.with_name(self.state.name + '.bak').read_bytes()
        self.state.write_text('{"schemaVersion": 1, "completedTasks":', encoding='utf-8')
        recovered = Delivery(self.state)
        self.assertEqual(recovered.state['currentPhase'], 'research')
        self.assertIn('understand', recovered.state['completedTasks'])
        self.assertTrue(evidence.is_file())
        self.assertEqual(self.state.with_name(self.state.name + '.bak').read_bytes(), backup_before)
        self.assertEqual(json.loads(self.state.read_text(encoding='utf-8'))['currentPhase'], 'research')

    def test_cross_field_state_invariants_and_failure_history_validation(self):
        delivery = Delivery(self.state, 'Test application')
        delivery.complete('understand', [self.evidence('audit.md')])
        delivery.complete('research', [self.evidence('research.md')])
        baseline = copy.deepcopy(delivery.state)
        blockage = {'reason': 'blocked', 'recordedAt': '2026-01-01T00:00:00+00:00'}
        mutations = [
            lambda state: state['completedTasks'].pop('understand'),
            lambda state: state.update(currentPhase='design'),
            lambda state: state.update(inProgressTasks=[]),
            lambda state: state.update(pendingTasks=[]),
            lambda state: state.update(currentPhase='complete'),
            lambda state: state.update(nextAction='contradictory'),
            lambda state: state['blockedTasks'].update(understand=copy.deepcopy(blockage)),
            lambda state: state['blockedTasks'].update(design=copy.deepcopy(blockage)),
            lambda state: state['blockedTasks'].update(prioritize=copy.deepcopy(blockage), design=copy.deepcopy(blockage)),
            lambda state: state.update(failureHistory=[{'stage': 'understand', 'reason': '', 'recordedAt': 'now'}]),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                invalid = copy.deepcopy(baseline)
                mutate(invalid)
                path = self.root / f'invalid-state-{index}.json'
                path.write_text(json.dumps(invalid), encoding='utf-8')
                with self.assertRaises(ValueError):
                    Delivery(path)

    def test_empty_completed_evidence_is_rejected_and_recovers_from_backup(self):
        delivery = Delivery(self.state, 'Test application')
        delivery.complete('understand', [self.evidence('audit.md')])
        delivery.complete('research', [self.evidence('research.md')])
        invalid = copy.deepcopy(delivery.state)
        invalid['completedTasks']['understand']['evidence'] = []
        direct = self.root / 'empty-evidence-state.json'
        direct.write_text(json.dumps(invalid), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'nonempty list'):
            Delivery(direct)
        self.state.write_text(json.dumps(invalid), encoding='utf-8')
        recovered = Delivery(self.state)
        self.assertEqual(recovered.state['currentPhase'], 'research')
        self.assertTrue(recovered.state['completedTasks']['understand']['evidence'])

    def test_persisted_test_results_require_nonempty_all_true_and_recover(self):
        delivery = Delivery(self.state, 'Test application')
        self.complete_before_test(delivery)
        delivery.complete('test', [self.evidence('test.md')], test_results=[{'name': 'unit', 'passed': True}])
        for index, results in enumerate(([], [{'name': 'unit', 'passed': False}], [{'name': 'unit', 'passed': 1}])):
            with self.subTest(index=index):
                invalid = copy.deepcopy(delivery.state)
                invalid['completedTasks']['test']['testResults'] = results
                direct = self.root / f'invalid-test-results-{index}.json'
                direct.write_text(json.dumps(invalid), encoding='utf-8')
                with self.assertRaises(ValueError):
                    Delivery(direct)
                if index == 1:
                    self.state.write_text(json.dumps(invalid), encoding='utf-8')
                    recovered = Delivery(self.state)
                    self.assertEqual(recovered.state['currentPhase'], 'test')
                    self.assertNotIn('test', recovered.state['completedTasks'])

    def test_legacy_blocked_state_seeds_failure_history_before_unblock(self):
        for empty in (False, True):
            with self.subTest(empty=empty):
                legacy = initial_state('Legacy blocked delivery')
                legacy['blockedTasks']['understand'] = {
                    'reason': 'legacy blocker',
                    'recordedAt': '2026-01-01T00:00:00+00:00',
                }
                legacy['inProgressTasks'] = []
                legacy['nextAction'] = 'Resolve blocked stage understand: legacy blocker'
                if empty:
                    legacy['failureHistory'] = []
                else:
                    legacy.pop('failureHistory')
                path = self.root / f'legacy-blocked-{empty}.json'
                path.write_text(json.dumps(legacy), encoding='utf-8')
                resumed = Delivery(path)
                self.assertEqual(resumed.state['failureHistory'], [{
                    'stage': 'understand',
                    'reason': 'legacy blocker',
                    'recordedAt': '2026-01-01T00:00:00+00:00',
                }])
                resumed.unblock('understand')
                self.assertEqual(len(resumed.state['failureHistory']), 1)
                self.assertEqual(len(Delivery(path).state['failureHistory']), 1)

    def test_test_stage_requires_passed_structured_result(self):
        delivery = Delivery(self.state, 'Test application')
        self.complete_before_test(delivery)
        evidence = self.evidence('test.md')
        with self.assertRaisesRegex(ValueError, 'all results passed'):
            delivery.complete('test', [evidence])
        with self.assertRaises(ValueError):
            delivery.complete('test', [evidence], test_results=[{'name': 'unit', 'passed': False}])
        with self.assertRaises(ValueError):
            delivery.complete('test', [evidence], test_results=[{'name': 'unit', 'passed': 'yes'}])
        with self.assertRaises(ValueError):
            delivery.complete('test', [evidence], test_results=[
                {'name': 'unit', 'passed': False},
                {'name': 'integration', 'passed': True},
            ])
        delivery.complete('test', [evidence], test_results=[
            {'name': 'unit', 'passed': True},
            {'name': 'integration', 'passed': True},
        ])
        self.assertEqual(delivery.state['currentPhase'], 'review')

    def test_old_completed_test_state_remains_resumable(self):
        delivery = Delivery(self.state, 'Test application')
        self.complete_before_test(delivery)
        delivery.complete('test', [self.evidence('test.md')], test_results=[{'name': 'unit', 'passed': True}])
        for key in ('worker', 'ownedPaths', 'testResults'):
            delivery.state['completedTasks']['test'].pop(key, None)
        delivery.state.pop('failureHistory', None)
        delivery.save()
        resumed = Delivery(self.state)
        self.assertEqual(resumed.state['currentPhase'], 'review')
        self.assertEqual(resumed.state['failureHistory'], [])
        resumed.complete('review', [self.evidence('review.md')])
        self.assertEqual(resumed.state['currentPhase'], 'integrate')

    def test_empty_or_missing_evidence_rejected(self):
        delivery = Delivery(self.state, 'Test application')
        empty = self.evidence('empty.md', '')
        with self.assertRaises(ValueError):
            delivery.complete('understand', [empty])
        with self.assertRaises(ValueError):
            delivery.complete('understand', [self.root / 'missing.md'])
        with self.assertRaises(ValueError):
            delivery.complete('understand', [])

    def test_streaming_sha256_matches_expected_digest(self):
        path = self.root / 'large.bin'
        path.write_bytes(b'atlas' * 200000)
        expected = hashlib.sha256(b'atlas' * 200000).hexdigest().upper()
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('must stream')):
            self.assertEqual(sha256(path), expected)

    def test_invalid_state_and_unblock_stage_rejected(self):
        state = initial_state('Test application')
        state['pendingTasks'] = ['unknown']
        self.state.write_text(json.dumps(state), encoding='utf-8')
        with self.assertRaises(ValueError):
            Delivery(self.state)
        delivery = Delivery(self.root / 'other-state.json', 'Other')
        with self.assertRaises(ValueError):
            delivery.unblock('not-a-stage')

    def test_cli_records_worker_owned_paths_and_structured_tests(self):
        evidence = self.evidence('audit.md')
        arguments = [
            'atlas_delivery.py', 'complete', '--state', str(self.state), '--objective', 'CLI test',
            '--stage', 'understand', '--evidence', str(evidence), '--worker', 'cli-worker',
            '--owned-path', 'tools/atlas_delivery.py', '--owned-path', 'testing/test_atlas_delivery.py',
            '--test-result', '{"name":"smoke","passed":true,"command":"synthetic"}',
        ]
        with patch.object(sys, 'argv', arguments), redirect_stdout(io.StringIO()):
            self.assertEqual(main(), 0)
        completion = Delivery(self.state).state['completedTasks']['understand']
        self.assertEqual(completion['worker'], 'cli-worker')
        self.assertEqual(len(completion['ownedPaths']), 2)
        self.assertEqual(completion['testResults'][0]['command'], 'synthetic')


if __name__ == '__main__':
    unittest.main()
