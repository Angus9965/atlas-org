from __future__ import annotations
import concurrent.futures
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from atlas_control_plane import apply_schema, preview_legacy, sha256_file
from control_plane_service import ControlPlaneService, connect

SCHEMA = ROOT/'schema'/'atlas2-m1'/'001_control_plane.sql'


class ControlPlaneDomainTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.db_path = self.base/'control.db'
        apply_schema(self.db_path, SCHEMA)
        self.service = ControlPlaneService(self.db_path)
        self.legacy_path = self.base/'legacy.json'
        if os.environ.get('ATLAS_LEGACY_FIXTURE'):
            self.legacy_path = Path(os.environ['ATLAS_LEGACY_FIXTURE'])
        else:
            evidence = ROOT/'docs'/'verification'/'atlas2-m1'/'M1A-REPORT.md'
            digest = sha256_file(evidence)
            orders = {}
            for identifier, worker, role, dependencies, blocked in (
                ('LEGACY-COMPLETE','coder','implementer',[],False),
                ('LEGACY-BLOCKED','reviewer','reviewer',['LEGACY-COMPLETE'],True),
            ):
                orders[identifier] = {
                    'id':identifier,'title':identifier,'problem':'isolated migration fixture',
                    'targetClassification':'atlas-local','actionClass':'routine-local',
                    'owner':'gateway-owner','worker':worker,'workspace':str(ROOT),'role':role,
                    'ownedPaths':[f'docs/{identifier.lower()}'],'dependencies':dependencies,
                    'acceptanceTests':['test-pass'],'requiredEvidence':['report'],
                    'rollback':'retain','stopConditions':['stop'],'status':'completed',
                    'registeredAt':'2026-01-01T00:00:00Z','startedAt':'2026-01-01T00:01:00Z',
                    'completedAt':'2026-01-01T00:02:00Z','ownerApproved':False,
                    'evidence':{'report':{'path':str(evidence),'sha256':digest,'bytes':evidence.stat().st_size}},
                    'testResults':{'test-pass':True},
                    'blockHistory':[{'reason':'resolved fixture blocker','recordedAt':'2026-01-01T00:01:30Z'}] if blocked else [],
                }
            self.legacy_path.write_text(json.dumps({'schemaVersion':1,'workOrders':orders}),encoding='utf-8')

    def tearDown(self):
        self.service.close()
        self.temporary.cleanup()

    def order(self, identifier, *, dependencies=None, paths=None, role='implementer', target='atlas-local', action='routine-local', worker=None):
        return {
            'id':identifier,'title':identifier,'problem':'test','targetClassification':target,'actionClass':action,
            'owner':'owner','worker':worker or identifier.lower(),'workspace':str(self.base),'role':role,
            'ownedPaths':paths or [f'docs/{identifier.lower()}'],
            'dependencies':dependencies or [],'acceptanceTests':['test-pass'],
            'requiredEvidence':['report'],'rollback':'retain','stopConditions':['stop'],
        }

    def test_legacy_import_and_repeat_have_identical_counts(self):
        first = self.service.import_legacy(self.legacy_path)
        before = self.service.status()
        second = self.service.import_legacy(self.legacy_path)
        after = self.service.status()
        self.assertGreater(first['records'], 0)
        self.assertEqual(first['records'], len(preview_legacy(self.legacy_path)['records']))
        self.assertEqual(second['records'], 0)
        self.assertEqual(before['workOrders'], after['workOrders'])
        self.assertEqual(before['runs'], after['runs'])
        self.assertEqual(before['artifacts'], after['artifacts'])

    def test_wal_busy_timeout_and_run_resume_metadata(self):
        self.assertEqual(self.service.db.execute('PRAGMA journal_mode').fetchone()[0].lower(),'wal')
        self.assertEqual(self.service.db.execute('PRAGMA busy_timeout').fetchone()[0],5000)
        self.service.create_work_order(self.order('A'))
        started = self.service.start('A',runtime='test-runtime')
        heartbeat = '2026-01-01T00:00:00Z'
        self.service.db.execute('UPDATE runs SET heartbeat_at=?,resume_metadata_json=? WHERE id=?',(heartbeat,json.dumps({'checkpoint':'safe'}),started['runId']))
        self.service.close()
        self.service = ControlPlaneService(self.db_path)
        run = self.service.inspect('A')['runs'][0]
        self.assertEqual(run['heartbeat_at'],heartbeat)
        self.assertEqual(json.loads(run['resume_metadata_json'])['checkpoint'],'safe')
        self.assertEqual(run['runtime_identity'],'test-runtime')

    def test_missing_malformed_and_unsupported_legacy_inputs(self):
        with self.assertRaises((OSError,ValueError)):
            self.service.import_legacy(self.base/'missing.json')
        malformed = self.base/'malformed.json'
        malformed.write_text('{not json',encoding='utf-8')
        self.assertTrue(preview_legacy(malformed)['errors'])
        unsupported = self.base/'unsupported.json'
        unsupported.write_text('{"schemaVersion":99,"workOrders":{}}',encoding='utf-8')
        self.assertTrue(preview_legacy(unsupported)['errors'])

    def test_dependency_cycle_rejection(self):
        self.service.create_work_order(self.order('A'))
        self.service.create_work_order(self.order('B',dependencies=['A']))
        self.service.db.execute('INSERT INTO work_order_dependencies VALUES(?,?)',('A','B'))
        metadata = json.loads(self.service._order('A')['metadata_json'])
        metadata['dependencies'] = ['B']
        self.service.db.execute('UPDATE work_orders SET metadata_json=? WHERE id=?',(json.dumps(metadata),'A'))
        with self.assertRaises(ValueError):
            self.service.create_work_order(self.order('C'))

    def test_incomplete_dependency_blocks_start(self):
        self.service.create_work_order(self.order('B'))
        self.service.create_work_order(self.order('A',dependencies=['B']))
        with self.assertRaises(ValueError):
            self.service.start('A')

    def test_duplicate_active_run_rejection(self):
        self.service.create_work_order(self.order('A'))
        self.service.start('A')
        with self.assertRaises(ValueError):
            self.service.start('A')

    def test_concurrent_start_attempts_allow_only_one_run(self):
        self.service.create_work_order(self.order('A'))
        barrier = concurrent.futures.threading.Barrier(2) if hasattr(concurrent.futures,'threading') else None
        import threading
        barrier = threading.Barrier(2)
        def start():
            service = ControlPlaneService(self.db_path)
            try:
                barrier.wait(timeout=5)
                return service.start('A')
            finally:
                service.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(start) for _ in range(2)]
            outcomes = []
            for future in futures:
                try:
                    outcomes.append(future.result())
                except Exception as exc:
                    outcomes.append(exc)
        self.assertEqual(sum(isinstance(x,dict) for x in outcomes),1)
        self.assertEqual(sum(isinstance(x,Exception) for x in outcomes),1)
        self.assertEqual(self.service.db.execute('SELECT COUNT(*) FROM runs WHERE work_order_id=?',('A',)).fetchone()[0],1)

    def test_overlapping_paths_and_worker_limits(self):
        self.service.create_work_order(self.order('A',paths=['docs/shared']))
        self.service.create_work_order(self.order('B',paths=['docs/shared/nested']))
        self.service.start('A')
        with self.assertRaises(ValueError):
            self.service.start('B')
        self.service.create_work_order(self.order('C',paths=['docs/c']))
        self.service.start('C')
        self.service.create_work_order(self.order('D',paths=['docs/d']))
        with self.assertRaises(ValueError):
            self.service.start('D')

    def test_tester_reviewer_combined_limit(self):
        self.service.create_work_order(self.order('R1',role='reviewer',paths=['docs/r1']))
        self.service.create_work_order(self.order('T1',role='tester',paths=['docs/t1']))
        self.service.start('R1')
        with self.assertRaises(ValueError):
            self.service.start('T1')

    def test_policy_allow_deny_and_owner_approval(self):
        self.service.create_work_order(self.order('FROZEN',target='frozen-real-application'))
        with self.assertRaises(PermissionError):
            self.service.start('FROZEN')
        self.service.create_work_order(self.order('REAL',target='real-application',paths=['docs/real']))
        with self.assertRaises(PermissionError):
            self.service.start('REAL')
        self.assertEqual(self.service.start('REAL',owner_approved=True)['status'],'running')
        self.service.create_work_order(self.order('LOCAL',paths=['docs/local']))
        self.assertEqual(self.service.start('LOCAL')['status'],'running')

    def start_verification(self, identifier='A'):
        self.service.create_work_order(self.order(identifier))
        self.service.start(identifier)
        self.service.submit_for_review(identifier,'tester')

    def test_missing_empty_and_modified_evidence_rejection(self):
        self.start_verification()
        with self.assertRaises(ValueError):
            self.service.complete('A',{'report':str(self.base/'missing.txt')},{'test-pass':True},'reviewer')
        empty = self.base/'empty.txt'
        empty.write_bytes(b'')
        with self.assertRaises(ValueError):
            self.service.complete('A',{'report':str(empty)},{'test-pass':True},'reviewer')
        evidence = self.base/'evidence.txt'
        evidence.write_text('proof',encoding='utf-8')
        with self.assertRaises(ValueError):
            self.service.complete('A',{'report':str(evidence)},{'test-pass':False},'reviewer')
        self.service.complete('A',{'report':str(evidence)},{'test-pass':True},'reviewer')
        evidence.write_text('changed',encoding='utf-8')
        integrity = self.service.integrity()
        self.assertFalse(integrity['resume']['resumeAllowed'])

    def test_acceptance_test_and_self_review_enforcement(self):
        self.start_verification()
        evidence = self.base/'proof.txt'
        evidence.write_text('proof',encoding='utf-8')
        with self.assertRaises(ValueError):
            self.service.complete('A',{'report':str(evidence)}, {},'reviewer')
        with self.assertRaises(ValueError):
            self.service.complete('A',{'report':str(evidence)},{'test-pass':True},'a')

    def test_append_only_history_and_failed_attempts(self):
        self.service.create_work_order(self.order('A'))
        first = self.service.start('A')
        self.service.fail('A','tester','synthetic','failed fixture')
        self.assertEqual(first['attempt'],1)
        self.assertEqual(self.service.status()['failedAttempts'],1)
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.db.execute('DELETE FROM audit_events')
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.db.execute('DELETE FROM run_events')

    def test_transaction_failure_rolls_back_order_and_audit(self):
        self.service.db.execute("CREATE TRIGGER fail_owned_path BEFORE INSERT ON work_order_owned_paths WHEN NEW.normalized_path='abort' BEGIN SELECT RAISE(ABORT,'fixture abort'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.create_work_order(self.order('ABORT',paths=['abort']))
        self.assertIsNone(self.service.db.execute('SELECT 1 FROM work_orders WHERE id=?',('ABORT',)).fetchone())
        self.assertEqual(self.service.db.execute("SELECT COUNT(*) FROM audit_events WHERE target='ABORT'").fetchone()[0],0)

    def test_restart_recovers_exact_state(self):
        self.service.create_work_order(self.order('A'))
        started = self.service.start('A')
        self.service.close()
        self.service = ControlPlaneService(self.db_path)
        inspected = self.service.inspect('A')
        self.assertEqual(inspected['workOrder']['status'],'running')
        self.assertEqual(inspected['runs'][0]['id'],started['runId'])
        self.assertEqual(inspected['runs'][0]['attempt_number'],1)

    def test_corrupt_primary_detection(self):
        corrupt = self.base/'corrupt.db'
        corrupt.write_bytes(b'not a sqlite database')
        connection = None
        try:
            with self.assertRaises(sqlite3.DatabaseError):
                connection = connect(corrupt)
                connection.execute('PRAGMA integrity_check').fetchall()
        finally:
            if connection is not None:
                connection.close()

    def test_integrity_and_foreign_key_checks(self):
        self.service.create_work_order(self.order('A'))
        report = self.service.integrity()
        self.assertTrue(report['passed'])
        self.assertEqual(report['integrityCheck'],[('ok',)])
        self.assertEqual(report['foreignKeyViolations'],[])

    def test_export_and_rollback_representation(self):
        self.service.import_legacy(self.legacy_path)
        before = self.service.status()
        exported = self.service.export()
        self.assertIn('work_orders',exported['tables'])
        self.assertIn('run_events',exported['tables'])
        self.assertIn('audit_events',exported['tables'])
        second_path = self.base/'rollback.db'
        apply_schema(second_path,SCHEMA)
        second = ControlPlaneService(second_path)
        try:
            second.import_legacy(self.legacy_path)
            self.assertEqual(second.status()['workOrders'],before['workOrders'])
            self.assertEqual(second.status()['runs'],before['runs'])
        finally:
            second.close()


if __name__ == '__main__':
    unittest.main()
