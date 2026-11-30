from __future__ import annotations
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from atlas_control_plane import apply_schema, connect

SCHEMA = ROOT/'schema'/'atlas2-m1'/'001_control_plane.sql'
REQUIRED_TABLES = {
    'projects','objectives','work_orders','teams','runs','run_events','artifacts',
    'approvals','reviews','cost_records','lessons','audit_events','schema_migrations',
    'work_order_dependencies','work_order_owned_paths',
}


class ControlPlaneSchemaTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.db = Path(self.temporary.name)/'test.db'
        self.result = apply_schema(self.db, SCHEMA)
        self.connection = connect(self.db)

    def tearDown(self):
        self.connection.close()
        self.temporary.cleanup()

    def insert_order(self, identifier='WO-1'):
        self.connection.execute(
            "INSERT INTO work_orders(id,title,problem,target_classification,action_class,owner,worker,workspace,role,status,acceptance_tests_json,required_evidence_json,rollback,stop_conditions_json,registered_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (identifier,'Test','Problem','atlas-local','routine-local','owner','coder',str(ROOT),'implementer','ready','[]','[]','rollback','[]','2026-01-01T00:00:00Z'),
        )

    def test_required_tables_exist(self):
        tables = {row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue(REQUIRED_TABLES.issubset(tables), REQUIRED_TABLES-tables)

    def test_migration_checksum_and_integrity(self):
        row = self.connection.execute('SELECT version,checksum FROM schema_migrations').fetchone()
        self.assertEqual(row[0], '001')
        self.assertEqual(len(row[1]), 64)
        self.assertEqual(self.connection.execute('PRAGMA integrity_check').fetchall(), [('ok',)])
        self.assertEqual(self.connection.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                "INSERT INTO work_orders(id,title,problem,target_classification,action_class,owner,worker,workspace,role,status,acceptance_tests_json,required_evidence_json,rollback,stop_conditions_json,registered_at) VALUES('bad','t','p','atlas-local','routine-local','o','w','/tmp','implementer','not-a-status','[]','[]','r','[]','2026-01-01')"
            )

    def test_active_run_uniqueness(self):
        self.insert_order()
        self.connection.execute("INSERT INTO runs(id,work_order_id,attempt_number,worker,harness,status) VALUES('run-1','WO-1',1,'coder','test','running')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute("INSERT INTO runs(id,work_order_id,attempt_number,worker,harness,status) VALUES('run-2','WO-1',2,'coder','test','running')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute("INSERT INTO runs(id,work_order_id,attempt_number,worker,harness,status) VALUES('run-3','WO-1',3,'coder','test','verification')")

    def test_dependency_uniqueness_and_cycle_guard_columns(self):
        self.insert_order('WO-1')
        self.insert_order('WO-2')
        self.connection.execute('INSERT INTO work_order_dependencies VALUES(?,?)',('WO-1','WO-2'))
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute('INSERT INTO work_order_dependencies VALUES(?,?)',('WO-1','WO-2'))
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute('INSERT INTO work_order_dependencies VALUES(?,?)',('WO-1','WO-1'))

    def test_append_only_event_triggers(self):
        self.insert_order()
        self.connection.execute("INSERT INTO runs(id,work_order_id,attempt_number,worker,harness,status) VALUES('run-1','WO-1',1,'coder','test','running')")
        self.connection.execute("INSERT INTO run_events(run_id,event_type,message,actor,timestamp) VALUES('run-1','started','start','coder','2026-01-01')")
        self.connection.execute("INSERT INTO audit_events(actor,action,target,timestamp,reason) VALUES('coder','start','WO-1','2026-01-01','test')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute("UPDATE run_events SET message='changed' WHERE run_id='run-1'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute('DELETE FROM audit_events')

    def test_existing_unrelated_database_is_not_overwritten(self):
        other = Path(self.temporary.name)/'other.db'
        connection = sqlite3.connect(other)
        connection.execute('CREATE TABLE unrelated(value TEXT)')
        connection.close()
        with self.assertRaises(ValueError):
            apply_schema(other, SCHEMA)


if __name__ == '__main__':
    unittest.main()
