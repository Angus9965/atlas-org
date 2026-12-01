from __future__ import annotations
import concurrent.futures
import json
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from atlas_control_plane import apply_schema
from control_plane_service import ControlPlaneService

SCHEMA1 = ROOT/'schema'/'atlas2-m1'/'001_control_plane.sql'
SCHEMA2 = ROOT/'schema'/'atlas2-m1'/'002_run_coordination.sql'


class RunCoordinationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.db_path = self.base/'coordination.db'
        apply_schema(self.db_path, SCHEMA1)
        apply_schema(self.db_path, SCHEMA2)
        self.service = ControlPlaneService(self.db_path)

    def tearDown(self):
        self.service.close()
        self.temporary.cleanup()

    def order(self, identifier='SYNTHETIC', target='disposable-synthetic', paths=None):
        return {
            'id':identifier,'title':identifier,'problem':'synthetic coordination test',
            'targetClassification':target,'actionClass':'routine-local','owner':'gateway-owner',
            'worker':'coder','workspace':str(self.base),'role':'implementer',
            'ownedPaths':paths or [f'docs/{identifier.lower()}'],'dependencies':[],
            'acceptanceTests':['test-pass'],'requiredEvidence':['report'],
            'rollback':'retain','stopConditions':['stop'],
        }

    def test_schema_002_version_and_metadata_columns(self):
        migrations = {row['version']:row['checksum'] for row in self.service.db.execute('SELECT version,checksum FROM schema_migrations')}
        self.assertEqual(set(migrations), {'001','002'})
        self.assertTrue(all(len(value)==64 for value in migrations.values()))
        columns = {row['name'] for row in self.service.db.execute('PRAGMA table_info(runs)')}
        self.assertTrue({'lease_expires_at','claimed_at','retry_of_run_id','cancellation_reason','max_attempts'}.issubset(columns))

    def test_claim_sets_bounded_lease_and_one_active_run(self):
        self.service.create_work_order(self.order())
        claimed = self.service.claim('SYNTHETIC','coder',lease_seconds=60,max_attempts=2)
        self.assertEqual(claimed['leaseExpiresAt'],self.service.inspect('SYNTHETIC')['runs'][0]['lease_expires_at'])
        self.assertEqual(self.service.inspect('SYNTHETIC')['runs'][0]['max_attempts'],2)
        with self.assertRaises(ValueError):
            self.service.claim('SYNTHETIC','coder')

    def test_concurrent_claims_allow_only_one_active_run(self):
        self.service.create_work_order(self.order())
        barrier = threading.Barrier(2)
        def claim():
            service = ControlPlaneService(self.db_path)
            try:
                barrier.wait(timeout=5)
                return service.claim('SYNTHETIC','coder')
            finally:
                service.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(claim) for _ in range(2)]
            outcomes = []
            for future in futures:
                try:
                    outcomes.append(future.result())
                except Exception as exc:
                    outcomes.append(exc)
        self.assertEqual(sum(isinstance(x,dict) for x in outcomes),1)
        self.assertEqual(sum(isinstance(x,Exception) for x in outcomes),1)
        self.assertEqual(self.service.db.execute('SELECT COUNT(*) FROM runs WHERE work_order_id=?',('SYNTHETIC',)).fetchone()[0],1)

    def test_heartbeat_extends_lease_and_enforces_worker(self):
        self.service.create_work_order(self.order())
        claimed = self.service.claim('SYNTHETIC','coder',lease_seconds=60)
        with self.assertRaises(PermissionError):
            self.service.heartbeat(claimed['runId'],'other')
        heartbeat = self.service.heartbeat(claimed['runId'],'coder',lease_seconds=120)
        self.assertGreater(heartbeat['leaseExpiresAt'],claimed['leaseExpiresAt'])
        self.assertEqual(self.service.db.execute("SELECT COUNT(*) FROM run_events WHERE run_id=? AND event_type='heartbeat'",(claimed['runId'],)).fetchone()[0],1)

    def test_natural_lease_expiry_recovery(self):
        self.service.create_work_order(self.order())
        self.service.claim('SYNTHETIC','coder',lease_seconds=1)
        time.sleep(1.05)
        recovered = self.service.recover_stale()
        self.assertEqual(recovered['count'],1)
        self.assertEqual(self.service._order('SYNTHETIC')['status'],'blocked')
        self.assertEqual(self.service.db.execute("SELECT failure_category FROM runs WHERE work_order_id='SYNTHETIC'").fetchone()[0],'lease_expired')

    def test_stale_recovery_and_linked_retry(self):
        self.service.create_work_order(self.order())
        claimed = self.service.claim('SYNTHETIC','coder',lease_seconds=1)
        recovered = self.service.recover_stale('2027-01-01T00:00:00Z')
        self.assertEqual(recovered['count'],1)
        self.assertEqual(self.service._order('SYNTHETIC')['status'],'blocked')
        self.assertEqual(self.service.db.execute("SELECT failure_category FROM runs WHERE id=?",(claimed['runId'],)).fetchone()[0],'lease_expired')
        retried = self.service.retry(claimed['runId'],'coder',lease_seconds=60)
        self.assertEqual(retried['attempt'],2)
        self.assertEqual(retried['retryOfRunId'],claimed['runId'])
        self.assertEqual(self.service._order('SYNTHETIC')['status'],'running')

    def test_attempt_limit_preserves_failed_history(self):
        self.service.create_work_order(self.order())
        claimed = self.service.claim('SYNTHETIC','coder',max_attempts=1)
        self.service.fail('SYNTHETIC','tester','synthetic','failed fixture')
        with self.assertRaises(ValueError):
            self.service.retry(claimed['runId'],'coder')
        self.assertEqual(self.service.status()['failedAttempts'],1)

    def test_cancellation_is_idempotent_and_append_only(self):
        self.service.create_work_order(self.order())
        claimed = self.service.claim('SYNTHETIC','coder')
        with self.assertRaises(PermissionError):
            self.service.cancel(claimed['runId'],'other','wrong worker')
        first = self.service.cancel(claimed['runId'],'coder','owner cancellation')
        second = self.service.cancel(claimed['runId'],'coder','owner cancellation')
        self.assertFalse(first['idempotent'])
        self.assertTrue(second['idempotent'])
        self.assertEqual(self.service.db.execute("SELECT COUNT(*) FROM run_events WHERE run_id=? AND event_type='cancelled'",(claimed['runId'],)).fetchone()[0],1)
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.db.execute('DELETE FROM run_events')

    def test_cancellation_frees_claim_slot(self):
        self.service.create_work_order(self.order())
        first = self.service.claim('SYNTHETIC','coder')
        self.service.cancel(first['runId'],'coder','release slot')
        second = self.service.retry(first['runId'],'coder')
        self.assertEqual(second['attempt'],2)
        self.assertEqual(self.service._order('SYNTHETIC')['status'],'running')

    def test_multi_retry_chain_and_limit(self):
        self.service.create_work_order(self.order())
        first = self.service.claim('SYNTHETIC','coder',lease_seconds=1,max_attempts=3)
        self.service.recover_stale('2027-01-01T00:00:00Z')
        second = self.service.retry(first['runId'],'coder',lease_seconds=1)
        self.service.recover_stale('2027-01-02T00:00:00Z')
        third = self.service.retry(second['runId'],'coder',lease_seconds=1)
        self.service.recover_stale('2027-01-03T00:00:00Z')
        with self.assertRaises(ValueError):
            self.service.retry(third['runId'],'coder')
        self.assertEqual(third['attempt'],3)
        self.assertEqual(third['retryOfRunId'],second['runId'])
        self.assertEqual(self.service.db.execute('SELECT COUNT(*) FROM runs WHERE work_order_id=?',('SYNTHETIC',)).fetchone()[0],3)

    def test_restart_preserves_lease_and_claim_state(self):
        self.service.create_work_order(self.order())
        claimed = self.service.claim('SYNTHETIC','coder',lease_seconds=60)
        self.service.close()
        self.service = ControlPlaneService(self.db_path)
        run = self.service.inspect('SYNTHETIC')['runs'][0]
        self.assertEqual(run['id'],claimed['runId'])
        self.assertEqual(run['lease_expires_at'],claimed['leaseExpiresAt'])
        self.assertEqual(run['claimed_at'],run['started_at'])

    def test_synthetic_scope_and_policy_are_enforced(self):
        self.service.create_work_order(self.order('REAL',target='real-application',paths=['docs/real']))
        with self.assertRaises(PermissionError):
            self.service.claim('REAL','coder',owner_approved=True)
        self.service.create_work_order(self.order('FROZEN',target='frozen-real-application',paths=['docs/frozen']))
        with self.assertRaises(PermissionError):
            self.service.claim('FROZEN','coder',owner_approved=True)

    def test_export_includes_both_migrations_and_retry_history(self):
        self.service.create_work_order(self.order())
        claimed = self.service.claim('SYNTHETIC','coder',lease_seconds=1)
        self.service.recover_stale('2027-01-01T00:00:00Z')
        self.service.retry(claimed['runId'],'coder')
        exported = self.service.export()
        self.assertEqual({row['version'] for row in exported['tables']['schema_migrations']},{'001','002'})
        self.assertTrue(any(row['retry_of_run_id']==claimed['runId'] for row in exported['tables']['runs']))
        self.assertGreaterEqual(exported['status']['blockedHistoryEvents'],1)


if __name__ == '__main__':
    unittest.main()
