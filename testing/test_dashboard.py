from __future__ import annotations
import concurrent.futures
import io
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from atlas_control_plane import apply_schema
from control_plane_service import ControlPlaneService
from atlas_dashboard import DashboardService, connect_readonly, make_server, overview, run_page, specialists_page

SCHEMA1 = ROOT/'schema'/'atlas2-m1'/'001_control_plane.sql'
SCHEMA2 = ROOT/'schema'/'atlas2-m1'/'002_run_coordination.sql'


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.db_path = self.base/'dashboard.db'
        apply_schema(self.db_path, SCHEMA1)
        apply_schema(self.db_path, SCHEMA2)
        writer = ControlPlaneService(self.db_path)
        order = {
            'id':'SYNTHETIC','title':'Synthetic dashboard run','problem':'fixture',
            'targetClassification':'disposable-synthetic','actionClass':'routine-local',
            'owner':'gateway-owner','worker':'coder','workspace':str(self.base),'role':'implementer',
            'ownedPaths':['docs/synthetic'],'dependencies':[],'acceptanceTests':['test-pass'],
            'requiredEvidence':['report'],'rollback':'retain','stopConditions':['stop'],
        }
        writer.create_work_order(order)
        first = writer.claim('SYNTHETIC','coder',lease_seconds=1)
        writer.recover_stale('2027-01-01T00:00:00Z')
        second = writer.retry(first['runId'],'coder')
        writer.cancel(second['runId'],'coder','fixture cancellation')
        writer.create_work_order(dict(order,id='ACTIVE',title='<script>alert(1)</script>',ownedPaths=['docs/active']))
        writer.claim('ACTIVE','coder',lease_seconds=3600)
        writer.close()
        self.service = DashboardService(self.db_path)
        self.server = make_server(self.service,'127.0.0.1',0)
        self.thread = threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.base_url = f'http://127.0.0.1:{self.server.server_port}'

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.service.db.close()
        self.temporary.cleanup()

    def get(self, path, method='GET'):
        request = __import__('urllib.request',fromlist=['Request']).Request(self.base_url+path,method=method)
        return urlopen(request,timeout=5)

    def test_readonly_connection_rejects_writes(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.service.db.execute('CREATE TABLE forbidden(value TEXT)')

    def test_summary_and_specialist_status(self):
        data = __import__('atlas_dashboard',fromlist=['summary']).summary(self.service.db)
        self.assertEqual(data['runs'].get('blocked'),1)
        self.assertEqual(data['workOrders'].get('cancelled'),1)
        self.assertEqual(data['workOrders'].get('running'),1)
        specialists = __import__('atlas_dashboard',fromlist=['specialists']).specialists(self.service.db)
        self.assertEqual(specialists[0]['worker'],'coder')
        self.assertEqual(specialists[0]['statusCounts']['cancelled'],1)
        self.assertEqual(specialists[0]['latestRun']['status'],'running')

    def test_retry_cancellation_and_recovery_are_queryable(self):
        records = __import__('atlas_dashboard',fromlist=['runs']).runs(self.service.db)
        self.assertTrue(any(record['retry_of_run_id'] for record in records))
        cancelled = next(record for record in records if record['status']=='cancelled')
        self.assertEqual(cancelled['cancellation_reason'],'fixture cancellation')
        blocked = next(record for record in records if record['status']=='blocked')
        self.assertEqual(blocked['failure_category'],'lease_expired')

    def test_run_detail_preserves_retry_lineage(self):
        run = next(record for record in __import__('atlas_dashboard',fromlist=['runs']).runs(self.service.db) if record['retry_of_run_id'])
        detail = __import__('atlas_dashboard',fromlist=['run_detail']).run_detail(self.service.db,run['id'])
        self.assertEqual(len(detail['retryChain']),2)
        self.assertEqual(detail['retryChain'][1]['id'],run['retry_of_run_id'])
        self.assertTrue(any(event['event_type']=='cancelled' for event in detail['events']))

    def test_html_escapes_untrusted_text_and_has_no_script(self):
        page = overview(self.service)
        self.assertNotIn('<script>alert(1)</script>',page)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',page)
        self.assertNotIn('<script',page)
        self.assertIn('Read-only local owner dashboard',page)

    def test_http_routes_and_security_headers(self):
        for path in ('/','/runs','/specialists','/health'):
            with self.get(path) as response:
                body = response.read().decode()
                self.assertEqual(response.status,200)
                self.assertEqual(response.headers['X-Content-Type-Options'],'nosniff')
                self.assertEqual(response.headers['Cache-Control'],'no-store')
                self.assertEqual(response.headers['Referrer-Policy'],'no-referrer')
                self.assertIn("script-src 'none'",response.headers['Content-Security-Policy'])
                self.assertNotIn('metadata_json',body)

    def test_write_methods_return_405_without_mutating_data(self):
        before = __import__('atlas_dashboard',fromlist=['summary']).summary(self.service.db)
        for method in ('POST','PUT','DELETE','PATCH'):
            with self.assertRaises(Exception) as raised:
                self.get('/runs',method)
            self.assertIn('405',str(raised.exception))
        after = __import__('atlas_dashboard',fromlist=['summary']).summary(self.service.db)
        self.assertEqual(before,after)

    def test_external_binding_is_rejected(self):
        with self.assertRaises(ValueError):
            make_server(self.service,'0.0.0.0',0)

    def test_unknown_run_is_404(self):
        with self.assertRaises(Exception) as raised:
            self.get('/run?id=missing')
        self.assertIn('404',str(raised.exception))

    def test_run_detail_http_route(self):
        run = next(record for record in __import__('atlas_dashboard',fromlist=['runs']).runs(self.service.db) if record['retry_of_run_id'])
        with self.get('/run?id='+run['id']) as response:
            body = response.read().decode()
            self.assertIn('Retry history',body)
            self.assertIn('fixture cancellation',body)
            self.assertIn('cancelled',body)
            self.assertIn(run['retry_of_run_id'],body)

    def test_oversized_and_missing_parent_retry_chains_stop_safely(self):
        previous = None
        writer = ControlPlaneService(self.db_path)
        try:
            for attempt in range(1,106):
                run_id = f'chain-{attempt}'
                writer.db.execute('INSERT INTO runs(id,work_order_id,attempt_number,worker,harness,status,retry_of_run_id) VALUES(?,?,?,?,?,?,?)',(run_id,'SYNTHETIC',attempt+100,'coder','test','failed',previous))
                previous = run_id
            detail = __import__('atlas_dashboard',fromlist=['run_detail']).run_detail(self.service.db,'chain-105')
            self.assertEqual(len(detail['retryChain']),100)
            writer.db.execute('PRAGMA foreign_keys = OFF')
            writer.db.execute("DELETE FROM runs WHERE id='chain-104'")
            writer.db.execute('PRAGMA foreign_keys = ON')
        finally:
            writer.close()
        detail = __import__('atlas_dashboard',fromlist=['run_detail']).run_detail(self.service.db,'chain-105')
        self.assertEqual(len(detail['retryChain']),1)

    def test_concurrent_http_requests_are_read_only_and_consistent(self):
        def fetch():
            with urlopen(self.base_url+'/health',timeout=5) as response:
                return response.status,response.read().decode()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: fetch(),range(16)))
        self.assertTrue(all(status==200 and 'readOnly' in body for status,body in results))
        self.assertEqual(__import__('atlas_dashboard',fromlist=['summary']).summary(self.service.db)['runs'].get('running'),1)

    def test_cli_status_and_export(self):
        from atlas_dashboard import main
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            main(['status','--db',str(self.db_path)])
        status = json.loads(buffer.getvalue())
        self.assertIn('runs',status)
        output = self.base/'dashboard-export.json'
        with redirect_stdout(io.StringIO()):
            main(['export','--db',str(self.db_path),'--output',str(output)])
        exported = json.loads(output.read_text())
        self.assertTrue(exported['readOnly'])
        self.assertIn('summary',exported)
        self.assertIn('specialists',exported)
        self.assertNotIn('metadata_json',output.read_text())

    def test_empty_database_renders(self):
        empty = self.base/'empty.db'
        apply_schema(empty,SCHEMA1)
        apply_schema(empty,SCHEMA2)
        service = DashboardService(empty)
        try:
            page = overview(service)
            self.assertIn('Work orders',page)
            self.assertIn('Active leases',page)
            self.assertEqual(__import__('atlas_dashboard',fromlist=['summary']).summary(service.db)['workOrders'],{})
        finally:
            service.db.close()

    def test_export_shape_is_allowlisted(self):
        from atlas_dashboard import work_orders, runs, specialists
        self.assertNotIn('metadata_json',json.dumps(work_orders(self.service.db)))
        self.assertNotIn('metadata_json',json.dumps(runs(self.service.db)))
        self.assertNotIn('metadata_json',json.dumps(specialists(self.service.db)))


if __name__ == '__main__':
    unittest.main()
