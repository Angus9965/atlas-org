from contextlib import redirect_stdout
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
from atlas_orchestration import (
    ACTION_CLASSES,
    Orchestrator,
    detect_dependency_cycles,
    evaluate_work_order,
    main,
    paths_overlap,
    validate_work_order,
    work_orders_from_recommendations,
)


def make_order(identifier='order-1', **changes):
    order = {
        'id': identifier,
        'title': 'Synthetic ATLAS work',
        'problem': 'Verify an isolated orchestration transition.',
        'targetClassification': 'atlas-local',
        'actionClass': 'routine-local',
        'owner': 'Pablo',
        'worker': 'synthetic-worker',
        'workspace': 'C:/ATLAS/workspaces/synthetic',
        'role': 'implementer',
        'ownedPaths': [f'src/{identifier}'],
        'acceptanceTests': ['unit'],
        'requiredEvidence': ['report'],
        'dependencies': [],
        'rollback': 'Discard only the synthetic workspace.',
        'stopConditions': ['Stop on any scope change.'],
    }
    order.update(changes)
    return order


class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.state = self.root / 'orchestrator-state.json'
        self.evidence = self.root / 'verified-evidence.txt'
        self.evidence.write_bytes(b'verified synthetic artifact')
        self.orchestrator = Orchestrator(self.state)

    def tearDown(self):
        self.temporary.cleanup()

    def register(self, identifier='order-1', **changes):
        return self.orchestrator.register(make_order(identifier, **changes))

    def start(self, identifier='order-1', **changes):
        self.register(identifier, **changes)
        return self.orchestrator.start(identifier, owner_approved=changes.get('targetClassification') == 'real-application')

    def complete(self, identifier='order-1'):
        return self.orchestrator.complete(identifier, {'report': str(self.evidence)}, {'unit': True})

    def test_routine_atlas_and_disposable_synthetic_auto_allow(self):
        for target in ('atlas-local', 'disposable-synthetic'):
            with self.subTest(target=target):
                evaluation = evaluate_work_order(make_order(targetClassification=target))
                self.assertEqual(evaluation['decision'], 'ALLOW')
                self.assertTrue(evaluation['allowed'])

    def test_real_application_requires_owner_approval(self):
        order = make_order(targetClassification='real-application')
        denied = evaluate_work_order(order)
        self.assertEqual(denied['decision'], 'OWNER_APPROVAL')
        self.assertFalse(denied['allowed'])
        approved = evaluate_work_order(order, owner_approved=True)
        self.assertEqual(approved['decision'], 'OWNER_APPROVAL')
        self.assertTrue(approved['allowed'])

    def test_every_non_routine_action_requires_owner_approval(self):
        for action in ACTION_CLASSES:
            if action == 'routine-local':
                continue
            with self.subTest(action=action):
                order = make_order(actionClass=action)
                self.assertEqual(evaluate_work_order(order)['decision'], 'OWNER_APPROVAL')
                self.assertFalse(evaluate_work_order(order)['allowed'])
                self.assertTrue(evaluate_work_order(order, True)['allowed'])

    def test_frozen_real_application_always_denied_without_access(self):
        for action in ACTION_CLASSES:
            with self.subTest(action=action):
                order = make_order(targetClassification='frozen-real-application', actionClass=action)
                evaluation = evaluate_work_order(order, owner_approved=True)
                self.assertEqual(evaluation['decision'], 'DENY')
                self.assertFalse(evaluation['allowed'])
        self.register('frozen', targetClassification='frozen-real-application')
        with self.assertRaises(PermissionError):
            self.orchestrator.start('frozen', owner_approved=True)
        self.assertEqual(self.orchestrator.status()['workOrders']['frozen']['status'], 'registered')

    def test_owner_approval_gate_on_start(self):
        self.register('real', targetClassification='real-application')
        with self.assertRaises(PermissionError):
            self.orchestrator.start('real')
        result = self.orchestrator.start('real', owner_approved=True)
        self.assertEqual(result['status'], 'in_progress')
        self.assertTrue(result['ownerApproved'])

    def test_required_fields_and_safe_unique_ids(self):
        required = [
            'id', 'title', 'problem', 'targetClassification', 'actionClass', 'owner', 'worker',
            'workspace', 'ownedPaths', 'acceptanceTests', 'requiredEvidence', 'rollback', 'stopConditions',
        ]
        for field in required:
            with self.subTest(field=field):
                order = make_order()
                order.pop(field)
                with self.assertRaises(ValueError):
                    validate_work_order(order)
        for identifier in ('', '../escape', 'bad/id', 'bad id', 'x' * 65):
            with self.subTest(identifier=identifier):
                with self.assertRaises(ValueError):
                    validate_work_order(make_order(identifier))
        self.register('unique')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.register('unique')

    def test_path_escape_and_owned_path_validation(self):
        invalid = ['../outside', 'folder/../../outside', 'C:/outside', 'C:relative', '/absolute', r'\\server\share', '.']
        for path in invalid:
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    validate_work_order(make_order(ownedPaths=[path]))
        with self.assertRaises(ValueError):
            validate_work_order(make_order(ownedPaths=[]))

    def test_overlap_detection_parent_child_and_windows_case(self):
        self.assertTrue(paths_overlap('Src/ATLAS', 'src/atlas/Tools/file.py'))
        self.assertTrue(paths_overlap('src/atlas/file.py', 'SRC/ATLAS'))
        self.assertTrue(paths_overlap('src/atlas/file.py', 'SRC/ATLAS/FILE.PY'))
        self.assertFalse(paths_overlap('src/atlas', 'src/atlas-other'))
        self.register('parent', ownedPaths=['Src/ATLAS'])
        self.orchestrator.start('parent')
        self.register('child', ownedPaths=['src/atlas/tools/file.py'])
        with self.assertRaisesRegex(ValueError, 'overlap'):
            self.orchestrator.start('child')

    def test_disjoint_owned_paths_can_run(self):
        self.register('one', ownedPaths=['tools/one.py'])
        self.register('two', ownedPaths=['tools/two.py'])
        self.orchestrator.start('one')
        self.orchestrator.start('two')
        self.assertEqual(self.orchestrator.status()['counts']['active'], 2)

    def test_active_implementer_limit_is_two(self):
        for identifier in ('one', 'two', 'three'):
            self.register(identifier)
        self.orchestrator.start('one')
        self.orchestrator.start('two')
        with self.assertRaisesRegex(ValueError, 'implementer limit is 2'):
            self.orchestrator.start('three')

    def test_tester_and_reviewer_share_one_combined_active_slot(self):
        for active_role, waiting_role in (('tester', 'reviewer'), ('reviewer', 'tester')):
            with self.subTest(active=active_role, waiting=waiting_role):
                root = self.root / f'{active_role}-{waiting_role}'
                orchestrator = Orchestrator(root / 'state.json')
                orchestrator.register(make_order('active', role=active_role))
                orchestrator.register(make_order('waiting', role=waiting_role))
                orchestrator.start('active')
                with self.assertRaisesRegex(ValueError, 'tester/reviewer limit is 1'):
                    orchestrator.start('waiting')

    def test_unknown_missing_and_cyclic_dependencies_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Unknown or missing'):
            self.register('dependent', dependencies=['absent'])
        with self.assertRaisesRegex(ValueError, 'cycles'):
            self.register('self-cycle', dependencies=['self-cycle'])
        first = make_order('first', dependencies=['second'])
        second = make_order('second', dependencies=['first'])
        cycles = detect_dependency_cycles([first, second])
        self.assertTrue(cycles)

    def test_dependency_must_complete_before_dependent_starts(self):
        self.register('base')
        self.register('dependent', dependencies=['base'])
        with self.assertRaisesRegex(ValueError, 'not completed'):
            self.orchestrator.start('dependent')
        self.orchestrator.start('base')
        self.complete('base')
        self.assertEqual(self.orchestrator.start('dependent')['status'], 'in_progress')

    def test_completion_requires_verified_artifact_evidence_and_passed_tests(self):
        self.start()
        empty = self.root / 'empty-evidence.txt'
        empty.write_bytes(b'')
        invalid_evidence = (
            {},
            {'report': ''},
            {'report': '   '},
            {'report': {}},
            {'report': []},
            {'report': 'synthetic evidence'},
            {'report': str(self.root / 'missing-evidence.txt')},
            {'report': str(self.root)},
            {'report': str(empty)},
        )
        for evidence in invalid_evidence:
            with self.subTest(evidence=evidence):
                with self.assertRaises(ValueError):
                    self.orchestrator.complete('order-1', evidence, {'unit': True})
        for results in (
            {},
            {'unit': False},
            {'unit': 'passed'},
            {'unit': True, 'extra': False},
            {'unit': True, 'extra': 1},
        ):
            with self.subTest(results=results):
                with self.assertRaises(ValueError):
                    self.orchestrator.complete('order-1', {'report': str(self.evidence)}, results)
        completed = self.orchestrator.complete(
            'order-1', {'report': str(self.evidence)}, {'unit': True, 'extra': True}
        )
        self.assertEqual(completed['status'], 'completed')
        self.assertIs(completed['testResults']['extra'], True)
        artifact = completed['evidence']['report']
        self.assertEqual(artifact['path'], str(self.evidence.resolve()))
        self.assertEqual(artifact['sha256'], hashlib.sha256(self.evidence.read_bytes()).hexdigest().upper())
        self.assertEqual(artifact['bytes'], self.evidence.stat().st_size)
        resumed_artifact = Orchestrator(self.state).status()['workOrders']['order-1']['evidence']['report']
        self.assertEqual(resumed_artifact, artifact)

    def test_block_unblock_retains_append_only_history(self):
        self.start()
        blocked = self.orchestrator.block('order-1', 'First synthetic blocker')
        self.assertEqual(blocked['status'], 'blocked')
        with self.assertRaises(ValueError):
            self.complete()
        unblocked = self.orchestrator.unblock('order-1')
        self.assertEqual(unblocked['status'], 'in_progress')
        self.assertNotIn('block', unblocked)
        self.assertEqual(len(unblocked['blockHistory']), 1)
        blocked_again = self.orchestrator.block('order-1', 'Second synthetic blocker')
        self.assertEqual(blocked_again['blockHistory'][-1], blocked_again['block'])
        unblocked_again = self.orchestrator.unblock('order-1')
        self.assertEqual(
            [entry['reason'] for entry in unblocked_again['blockHistory']],
            ['First synthetic blocker', 'Second synthetic blocker'],
        )
        self.assertEqual(len(Orchestrator(self.state).status()['workOrders']['order-1']['blockHistory']), 2)
        self.complete()
        with self.assertRaises(ValueError):
            self.orchestrator.block('order-1', 'Too late')

    def test_legacy_current_block_seeds_history_before_unblock(self):
        self.start()
        blocked = self.orchestrator.block('order-1', 'Legacy blocker')
        for empty in (False, True):
            with self.subTest(empty=empty):
                order = copy.deepcopy(blocked)
                if empty:
                    order['blockHistory'] = []
                else:
                    order.pop('blockHistory')
                path = self.root / f'legacy-blocked-{empty}.json'
                path.write_text(json.dumps({
                    'schemaVersion': 1,
                    'workOrders': {'order-1': order},
                }), encoding='utf-8')
                resumed = Orchestrator(path)
                self.assertEqual(resumed.status()['workOrders']['order-1']['blockHistory'], [{
                    'reason': 'Legacy blocker',
                    'recordedAt': blocked['block']['recordedAt'],
                }])
                unblocked = resumed.unblock('order-1')
                self.assertNotIn('block', unblocked)
                self.assertEqual(len(unblocked['blockHistory']), 1)
                self.assertEqual(len(Orchestrator(path).status()['workOrders']['order-1']['blockHistory']), 1)

    def test_persistent_resume_and_completion_metrics(self):
        self.start()
        resumed = Orchestrator(self.state)
        self.assertEqual(resumed.status()['counts']['active'], 1)
        self.assertEqual(resumed.status()['counts']['inProgress'], 1)
        resumed.complete('order-1', {'report': str(self.evidence)}, {'unit': True})
        final = Orchestrator(self.state).status()
        self.assertEqual(final['counts']['total'], 1)
        self.assertEqual(final['counts']['completed'], 1)
        self.assertEqual(final['counts']['active'], 0)
        self.assertEqual(final['counts']['completionPercent'], 100.0)

    def test_legacy_order_defaults_are_normalized_on_resume_and_start(self):
        self.register('legacy')
        raw = json.loads(self.state.read_text(encoding='utf-8'))
        order = raw['workOrders']['legacy']
        for key in ('role', 'dependencies', 'blockHistory'):
            order.pop(key, None)
        self.state.write_text(json.dumps(raw), encoding='utf-8')
        resumed = Orchestrator(self.state)
        normalized = resumed.status()['workOrders']['legacy']
        self.assertEqual(normalized['role'], 'implementer')
        self.assertEqual(normalized['dependencies'], [])
        self.assertEqual(normalized['blockHistory'], [])
        self.assertEqual(resumed.start('legacy')['status'], 'in_progress')
        persisted = Orchestrator(self.state).status()['workOrders']['legacy']
        self.assertEqual(persisted['role'], 'implementer')
        self.assertEqual(persisted['dependencies'], [])

    def test_completed_state_metadata_is_validated_before_dependencies(self):
        self.start()
        self.complete()
        baseline = json.loads(self.state.read_text(encoding='utf-8'))['workOrders']['order-1']
        mutations = [
            lambda order: order.update(completedAt=''),
            lambda order: order['evidence'].pop('report'),
            lambda order: order['evidence']['report'].update(path=''),
            lambda order: order['evidence']['report'].update(path='relative/evidence.txt'),
            lambda order: order['evidence']['report'].update(sha256='not-a-hash'),
            lambda order: order['evidence']['report'].update(bytes=0),
            lambda order: order['evidence']['report'].update(bytes=True),
            lambda order: order.pop('testResults'),
            lambda order: order.update(testResults={}),
            lambda order: order.update(testResults={'unit': True, 'extra': False}),
            lambda order: order.update(testResults={'unit': 1}),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                invalid = copy.deepcopy(baseline)
                mutate(invalid)
                if index == 0:
                    invalid['dependencies'] = ['missing-dependency']
                state = {'schemaVersion': 1, 'workOrders': {'order-1': invalid}}
                path = self.root / f'invalid-completed-{index}.json'
                path.write_text(json.dumps(state), encoding='utf-8')
                with self.assertRaises(ValueError) as caught:
                    Orchestrator(path)
                if index == 0:
                    self.assertIn('completedAt', str(caught.exception))

    def test_recommendations_convert_to_validated_work_orders(self):
        defaults = {
            'targetClassification': 'disposable-synthetic',
            'actionClass': 'routine-local',
            'owner': 'Pablo',
            'worker': 'synthetic-worker',
            'workspace': 'synthetic-workspace',
            'role': 'implementer',
            'ownedPaths': ['reports/synthetic.md'],
            'acceptanceTests': ['unit'],
            'requiredEvidence': ['report'],
            'dependencies': [],
            'rollback': 'Discard synthetic artifacts.',
            'stopConditions': ['Stop on scope change.'],
        }
        recommendations = [
            {'id': 'rec-1', 'recommendation': 'Write a synthetic report', 'description': 'Audit found a documentation gap.'},
            {'id': 'rec-2', 'title': 'Frozen audit', 'problem': 'Check policy only.', 'targetClassification': 'frozen-real-application'},
        ]
        orders = work_orders_from_recommendations(recommendations, defaults)
        self.assertEqual(orders[0]['title'], 'Write a synthetic report')
        self.assertEqual(orders[0]['problem'], 'Audit found a documentation gap.')
        self.assertEqual(evaluate_work_order(orders[0])['decision'], 'ALLOW')
        self.assertEqual(evaluate_work_order(orders[1], True)['decision'], 'DENY')
        with self.assertRaises(ValueError):
            work_orders_from_recommendations([recommendations[0], recommendations[0]], defaults)

    def test_import_recommendations_prevalidates_batch_without_partial_registration(self):
        recommendations = [
            {'id': 'batch-1'},
            {'id': 'batch-2', 'dependencies': ['missing-dependency']},
        ]
        arguments = [
            'atlas_orchestration.py', 'import-recommendations', '--state', str(self.state),
            '--recommendations', json.dumps(recommendations),
            '--defaults', json.dumps(make_order('default')),
        ]
        bytes_before = self.state.read_bytes()
        with patch.object(sys, 'argv', arguments), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, 'Unknown or missing'):
                main()
        self.assertEqual(self.orchestrator.status()['counts']['total'], 0)
        self.assertEqual(self.state.read_bytes(), bytes_before)
        self.assertEqual(Orchestrator(self.state).status()['counts']['total'], 0)

    def test_atomic_writes_leave_no_unique_temp_files(self):
        self.start()
        self.complete()
        self.assertFalse(list(self.root.glob('.orchestrator-state.json.*.tmp')))
        reloaded = json.loads(self.state.read_text(encoding='utf-8'))
        self.assertEqual(reloaded['workOrders']['order-1']['status'], 'completed')

    def test_cli_json_register_evaluate_start_complete_and_status(self):
        order = make_order('cli-order')
        commands = [
            ['register', '--order', json.dumps(order)],
            ['evaluate', '--id', 'cli-order'],
            ['start', '--id', 'cli-order'],
            ['complete', '--id', 'cli-order', '--evidence', json.dumps({'report': str(self.evidence)}), '--tests', '{"unit":true}'],
            ['status'],
        ]
        outputs = []
        for arguments in commands:
            argv = ['atlas_orchestration.py', arguments[0], '--state', str(self.state)] + arguments[1:]
            output = io.StringIO()
            with patch.object(sys, 'argv', argv), redirect_stdout(output):
                self.assertEqual(main(), 0)
            outputs.append(json.loads(output.getvalue()))
        self.assertEqual(outputs[0]['status'], 'registered')
        self.assertEqual(outputs[1]['decision'], 'ALLOW')
        self.assertEqual(outputs[2]['status'], 'in_progress')
        self.assertEqual(outputs[3]['status'], 'completed')
        self.assertEqual(outputs[4]['counts']['completed'], 1)


if __name__ == '__main__':
    unittest.main()
