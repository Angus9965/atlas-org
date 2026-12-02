from __future__ import annotations

import ast
import concurrent.futures
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))

from atlas_control_plane import apply_schema
from atlas_dashboard import DashboardService, make_server, summary
from atlas_owner_controls import OwnerControls
from control_plane_service import ControlPlaneService

SCHEMA1 = ROOT/'schema'/'atlas2-m1'/'001_control_plane.sql'
SCHEMA2 = ROOT/'schema'/'atlas2-m1'/'002_run_coordination.sql'
SCHEMA3 = ROOT/'schema'/'atlas2-m1'/'003_owner_controls.sql'


def request_id():
    return 'req-'+uuid.uuid4().hex


class OwnerControlTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.database = self.base/'owner-controls.db'
        for schema in (SCHEMA1,SCHEMA2,SCHEMA3):
            apply_schema(self.database,schema)
        self.workspace = (self.base/'synthetic').resolve()
        self.workspace.mkdir()
        self.controls = OwnerControls(self.database,self.workspace)

    def tearDown(self):
        self.controls.close()
        self.temporary.cleanup()

    def create(self, template='implementation-review', title='Synthetic control test', request=None):
        return self.controls.create_from_template(template,str(self.workspace),title,request or request_id())

    def claim(self, order_id, lease_seconds=300, max_attempts=3):
        order = self.controls.service._order(order_id)
        return self.controls.service.claim(order_id,order['worker'],lease_seconds=lease_seconds,max_attempts=max_attempts)

    def test_schema_003_and_append_only_owner_events(self):
        migrations = {row['version'] for row in self.controls.service.db.execute('SELECT version FROM schema_migrations')}
        self.assertEqual(migrations,{'001','002','003'})
        result = self.controls.pause(request_id())
        event = self.controls.service.db.execute('SELECT * FROM owner_control_events WHERE request_id=?',(result['requestId'],)).fetchone()
        self.assertEqual(event['owner'],'gateway-owner')
        self.assertEqual(event['action'],'pause')
        with self.assertRaises(sqlite3.IntegrityError):
            self.controls.service.db.execute("UPDATE owner_control_events SET owner='other' WHERE id=?",(event['id'],))
        with self.assertRaises(sqlite3.IntegrityError):
            self.controls.service.db.execute('DELETE FROM owner_control_events WHERE id=?',(event['id'],))

    def test_create_from_all_m4_templates_is_synthetic_and_attributed(self):
        for template in ('implementation-review','implementation-test','research-review'):
            with self.subTest(template=template):
                result = self.create(template)
                order = self.controls.service._order(result['workOrderId'])
                self.assertEqual(order['target_classification'],'disposable-synthetic')
                self.assertEqual(order['action_class'],'routine-local')
                self.assertEqual(order['status'],'draft')
                self.assertEqual(order['owner'],'gateway-owner')
                self.assertEqual(result['templateId'],template)
                self.assertFalse(result['idempotent'])
                self.assertEqual(self.controls.service.db.execute('SELECT COUNT(*) FROM runs WHERE work_order_id=?',(order['id'],)).fetchone()[0],0)
                event = self.controls.service.db.execute('SELECT owner,action,work_order_id FROM owner_control_events WHERE request_id=?',(result['requestId'],)).fetchone()
                self.assertEqual(tuple(event),('gateway-owner','create',order['id']))

    def test_create_idempotency_and_concurrent_same_request(self):
        request = request_id()
        first = self.create(request=request)
        second = self.create(request=request)
        self.assertEqual(first['workOrderId'],second['workOrderId'])
        self.assertTrue(second['idempotent'])
        self.assertEqual(self.controls.service.db.execute("SELECT COUNT(*) FROM work_orders WHERE id LIKE 'M5-%'").fetchone()[0],1)
        barrier = threading.Barrier(2)
        shared = request_id()
        def create_concurrent():
            controls = OwnerControls(self.database,self.workspace)
            try:
                barrier.wait(timeout=5)
                return controls.create_from_template('implementation-review',str(self.workspace),'Concurrent create',shared)
            finally:
                controls.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: create_concurrent(),range(2)))
        self.assertEqual(len({result['workOrderId'] for result in results}),1)
        self.assertEqual(sum(result['idempotent'] for result in results),1)
        self.assertEqual(self.controls.service.db.execute("SELECT COUNT(*) FROM owner_control_events WHERE request_id=?",(shared,)).fetchone()[0],1)

    def test_create_rejects_outside_and_frozen_workspaces(self):
        for workspace in (self.base/'outside',self.workspace/'clearcoat-phase6',self.workspace/'FieldVault'):
            with self.subTest(workspace=workspace), self.assertRaises(ValueError):
                self.controls.create_from_template('implementation-review',str(workspace),'Forbidden',request_id())
        with self.assertRaises(ValueError):
            OwnerControls(self.database,Path('relative-synthetic'))
        raw = {
            'id':'REAL-M5','title':'Real','problem':'Forbidden','targetClassification':'real-application',
            'actionClass':'routine-local','owner':'gateway-owner','worker':'coder','workspace':str(self.workspace),
            'role':'implementer','ownedPaths':['output/real'],'dependencies':[],'acceptanceTests':['pass'],
            'requiredEvidence':['report'],'rollback':'retain','stopConditions':['stop'],
        }
        with self.assertRaises(PermissionError):
            self.controls.service.create_work_order(raw,acting_owner='gateway-owner',request_id=request_id())

    def test_pause_resume_blocks_claim_and_is_idempotent(self):
        order = self.create()
        paused = self.controls.pause(request_id())
        self.assertFalse(paused['idempotent'])
        with self.assertRaisesRegex(PermissionError,'Claiming is paused'):
            self.claim(order['workOrderId'])
        paused_again = self.controls.pause(request_id())
        self.assertTrue(paused_again['idempotent'])
        resumed = self.controls.resume(request_id())
        self.assertFalse(resumed['idempotent'])
        claimed = self.claim(order['workOrderId'])
        self.assertEqual(claimed['status'],'running')
        duplicate_resume = self.controls.resume(request_id())
        self.assertTrue(duplicate_resume['idempotent'])
        self.assertEqual(self.controls.service.db.execute('SELECT COUNT(*) FROM owner_control_events').fetchone()[0],5)

    def test_pause_survives_restart_and_allows_cancel(self):
        order = self.create()
        claimed = self.claim(order['workOrderId'])
        self.controls.pause(request_id())
        self.controls.close()
        self.controls = OwnerControls(self.database,self.workspace)
        self.assertTrue(self.controls.status()['claimingPaused'])
        cancelled = self.controls.cancel(claimed['runId'],'Cancel while paused',request_id())
        self.assertEqual(cancelled['status'],'cancelled')
        self.controls.resume(request_id())

    def test_concurrent_pause_has_one_transition(self):
        barrier = threading.Barrier(2)
        def pause():
            controls = OwnerControls(self.database,self.workspace)
            try:
                barrier.wait(timeout=5)
                return controls.pause(request_id())
            finally:
                controls.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: pause(),range(2)))
        self.assertEqual(sum(result['idempotent'] for result in results),1)
        self.assertTrue(self.controls.status()['claimingPaused'])
        self.assertEqual(self.controls.service.db.execute("SELECT COUNT(*) FROM owner_control_events WHERE action='pause'").fetchone()[0],2)

    def test_owner_cancel_is_idempotent_and_preserves_history(self):
        order = self.create()
        claimed = self.claim(order['workOrderId'])
        request = request_id()
        first = self.controls.cancel(claimed['runId'],'Owner test cancellation',request)
        second = self.controls.cancel(claimed['runId'],'Owner test cancellation',request)
        self.assertFalse(first['idempotent'])
        self.assertTrue(second['idempotent'])
        third = self.controls.cancel(claimed['runId'],'Owner test cancellation',request_id())
        self.assertTrue(third['idempotent'])
        run = self.controls.service.db.execute('SELECT status,cancellation_reason FROM runs WHERE id=?',(claimed['runId'],)).fetchone()
        self.assertEqual(tuple(run),('cancelled','Owner test cancellation'))
        self.assertEqual(self.controls.service.db.execute("SELECT COUNT(*) FROM run_events WHERE run_id=? AND event_type='cancelled'",(claimed['runId'],)).fetchone()[0],1)
        self.assertEqual(self.controls.service.db.execute("SELECT COUNT(*) FROM owner_control_events WHERE action='cancel'").fetchone()[0],2)

    def test_concurrent_cancel_has_one_m2_cancellation(self):
        order = self.create()
        claimed = self.claim(order['workOrderId'])
        barrier = threading.Barrier(2)
        def cancel():
            controls = OwnerControls(self.database,self.workspace)
            try:
                barrier.wait(timeout=5)
                return controls.cancel(claimed['runId'],'Concurrent owner cancellation',request_id())
            finally:
                controls.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: cancel(),range(2)))
        self.assertEqual(sum(result['idempotent'] for result in results),1)
        self.assertEqual(self.controls.service.db.execute("SELECT COUNT(*) FROM run_events WHERE run_id=? AND event_type='cancelled'",(claimed['runId'],)).fetchone()[0],1)
        self.assertEqual(self.controls.service.db.execute("SELECT COUNT(*) FROM owner_control_events WHERE action='cancel'").fetchone()[0],2)

    def blocked_run(self, max_attempts=3):
        order = self.create()
        claimed = self.claim(order['workOrderId'],lease_seconds=1,max_attempts=max_attempts)
        self.controls.service.recover_stale('2027-01-01T00:00:00+00:00')
        return order,claimed

    def test_owner_retry_preserves_lineage_and_same_request_is_idempotent(self):
        _,claimed = self.blocked_run()
        request = request_id()
        first = self.controls.retry(claimed['runId'],request,lease_seconds=60)
        second = self.controls.retry(claimed['runId'],request,lease_seconds=60)
        self.assertEqual(first['attempt'],2)
        self.assertEqual(first['retryOfRunId'],claimed['runId'])
        self.assertTrue(second['idempotent'])
        runs = self.controls.service.inspect(self.controls.service._order(claimed['workOrderId'])['id'])['runs']
        self.assertEqual(len(runs),2)
        self.assertEqual(runs[0]['status'],'blocked')
        self.assertEqual(runs[0]['failure_category'],'lease_expired')
        self.assertEqual(self.controls.service.db.execute("SELECT COUNT(*) FROM owner_control_events WHERE action='retry'").fetchone()[0],1)

    def test_concurrent_retry_creates_only_one_attempt(self):
        _,claimed = self.blocked_run()
        barrier = threading.Barrier(2)
        def retry():
            controls = OwnerControls(self.database,self.workspace)
            try:
                barrier.wait(timeout=5)
                try:
                    return controls.retry(claimed['runId'],request_id(),lease_seconds=60)
                except Exception as exc:
                    return exc
            finally:
                controls.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: retry(),range(2)))
        self.assertEqual(sum(isinstance(result,dict) for result in results),1)
        self.assertEqual(sum(isinstance(result,Exception) for result in results),1)
        self.assertEqual(self.controls.service.db.execute('SELECT COUNT(*) FROM runs WHERE work_order_id=?',(claimed['workOrderId'],)).fetchone()[0],2)

    def test_retry_obeys_attempt_limit_and_pause(self):
        _,claimed = self.blocked_run(max_attempts=1)
        with self.assertRaisesRegex(ValueError,'Maximum attempts'):
            self.controls.retry(claimed['runId'],request_id())
        self.controls.cancel(claimed['runId'],'Release exhausted blocked fixture',request_id())
        _,second = self.blocked_run(max_attempts=3)
        self.controls.pause(request_id())
        with self.assertRaisesRegex(PermissionError,'Claiming is paused'):
            self.controls.retry(second['runId'],request_id())
        self.assertEqual(self.controls.service.db.execute('SELECT COUNT(*) FROM runs WHERE work_order_id=?',(second['workOrderId'],)).fetchone()[0],1)

    def test_wrong_owner_is_rejected(self):
        order = self.create()
        claimed = self.claim(order['workOrderId'])
        with self.assertRaises(PermissionError):
            self.controls.service.owner_cancel(claimed['runId'],'other','Wrong owner',request_id())
        with self.assertRaises(PermissionError):
            self.controls.service.set_claiming_paused('other',True,request_id())

    def test_schema_003_prerequisites_and_idempotent_migration(self):
        first = apply_schema(self.database,SCHEMA3)
        second = apply_schema(self.database,SCHEMA3)
        self.assertEqual(first['checksum'],second['checksum'])
        self.assertEqual(self.controls.service.db.execute("SELECT COUNT(*) FROM schema_migrations WHERE version='003'").fetchone()[0],1)
        prerequisite = self.base/'prerequisite.db'
        apply_schema(prerequisite,SCHEMA1)
        with self.assertRaisesRegex(ValueError,'requires schema 002'):
            apply_schema(prerequisite,SCHEMA3)
        apply_schema(prerequisite,SCHEMA2)
        controls = OwnerControls(prerequisite,self.workspace)
        try:
            with self.assertRaisesRegex(ValueError,'Owner controls require schema 003'):
                controls.create_from_template('implementation-review',str(self.workspace),'Needs migration',request_id())
        finally:
            controls.close()
        apply_schema(prerequisite,SCHEMA3)

    def test_dashboard_and_adapter_contain_no_direct_sql_writes(self):
        for filename in ('atlas_dashboard.py','atlas_owner_controls.py'):
            tree = ast.parse((ROOT/'tools'/filename).read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Attribute):
                    continue
                if node.func.attr not in {'execute','executemany','executescript'}:
                    continue
                if filename == 'atlas_owner_controls.py':
                    self.fail('OwnerControls must delegate persistence to ControlPlaneService')
                if node.args and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str):
                    statement = node.args[0].value.lstrip().upper()
                    for forbidden in ('INSERT ','UPDATE ','DELETE ','CREATE ','ALTER ','DROP ','REPLACE '):
                        self.assertFalse(statement.startswith(forbidden),f'Direct dashboard write: {statement}')


class OwnerControlHttpTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.database = self.base/'http-controls.db'
        for schema in (SCHEMA1,SCHEMA2,SCHEMA3):
            apply_schema(self.database,schema)
        self.workspace = (self.base/'synthetic').resolve()
        self.workspace.mkdir()
        self.service = DashboardService(self.database,self.workspace,True)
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

    def post(self, path, fields, origin=None, host=None, fetch_site=None, raw=None, content_type='application/x-www-form-urlencoded'):
        body = raw if raw is not None else urlencode(fields)
        headers = {'Content-Type':content_type,'Origin':origin or self.base_url}
        if host:
            headers['Host'] = host
        if fetch_site:
            headers['Sec-Fetch-Site'] = fetch_site
        request = Request(self.base_url+path,data=body.encode(),headers=headers,method='POST')
        try:
            with urlopen(request,timeout=10) as response:
                return response.status,json.loads(response.read())
        except HTTPError as exc:
            return exc.code,json.loads(exc.read())

    def create_http(self, title='HTTP synthetic'):
        status,payload = self.post('/control/create',{
            'request_id':request_id(),'template_id':'implementation-review','title':title,'workspace':str(self.workspace),
        })
        self.assertEqual(status,200)
        return payload['result']

    def claim(self, order_id, lease=300):
        service = ControlPlaneService(self.database)
        try:
            order = service._order(order_id)
            return service.claim(order_id,order['worker'],lease_seconds=lease)
        finally:
            service.close()

    def test_http_all_controls_and_idempotency(self):
        with urlopen(self.base_url+'/health',timeout=5) as response:
            health = json.loads(response.read())
            self.assertTrue(health['controlsEnabled'])
            self.assertFalse(health['readOnly'])
        created = self.create_http()
        order_id = created['workOrderId']
        pause_request = request_id()
        status,paused = self.post('/control/pause',{'request_id':pause_request})
        self.assertEqual(status,200)
        service = ControlPlaneService(self.database)
        try:
            with self.assertRaises(PermissionError):
                service.claim(order_id,'coder')
        finally:
            service.close()
        status,again = self.post('/control/pause',{'request_id':pause_request})
        self.assertTrue(again['result']['idempotent'])
        status,resumed = self.post('/control/resume',{'request_id':request_id()})
        self.assertFalse(resumed['result']['claimingPaused'])
        claimed = self.claim(order_id)
        cancel_request = request_id()
        status,cancelled = self.post('/control/cancel',{'request_id':cancel_request,'run_id':claimed['runId'],'reason':'HTTP owner cancellation'})
        self.assertEqual(status,200)
        self.assertFalse(cancelled['result']['idempotent'])
        status,repeated = self.post('/control/cancel',{'request_id':cancel_request,'run_id':claimed['runId'],'reason':'HTTP owner cancellation'})
        self.assertTrue(repeated['result']['idempotent'])
        second = self.create_http('Retry HTTP')
        blocked = self.claim(second['workOrderId'],lease=1)
        service = ControlPlaneService(self.database)
        try:
            service.recover_stale('2027-01-01T00:00:00+00:00')
        finally:
            service.close()
        retry_request = request_id()
        status,retried = self.post('/control/retry',{'request_id':retry_request,'run_id':blocked['runId']})
        self.assertEqual(status,200)
        self.assertEqual(retried['result']['attempt'],2)
        status,retry_again = self.post('/control/retry',{'request_id':retry_request,'run_id':blocked['runId']})
        self.assertTrue(retry_again['result']['idempotent'])
        service = ControlPlaneService(self.database)
        try:
            self.assertEqual(service.db.execute('SELECT COUNT(*) FROM runs WHERE work_order_id=?',(second['workOrderId'],)).fetchone()[0],2)
            self.assertEqual(service.db.execute('SELECT COUNT(*) FROM owner_control_events').fetchone()[0],6)
        finally:
            service.close()

    def test_http_rejects_cross_origin_host_and_bad_forms_without_mutation(self):
        before = summary(self.service.db)
        fields = {'request_id':request_id()}
        for kwargs in (
            {'origin':'https://evil.example'},
            {'host':'evil.example'},
            {'fetch_site':'cross-site'},
            {'content_type':'application/json'},
        ):
            with self.subTest(kwargs=kwargs):
                status,_ = self.post('/control/pause',fields,**kwargs)
                self.assertIn(status,{400,403})
        status,_ = self.post('/control/pause',{},raw='request_id=one&request_id=two')
        self.assertEqual(status,400)
        status,_ = self.post('/control/pause',{},raw='x=1',content_type='text/plain')
        self.assertEqual(status,400)
        status,_ = self.post('/control/pause',{},raw='request_id='+('x'*17000))
        self.assertEqual(status,400)
        status,_ = self.post('/runs',{'request_id':request_id()})
        self.assertEqual(status,405)
        for method in ('PUT','DELETE','PATCH'):
            request = Request(self.base_url+'/control/pause',data=b'',method=method)
            with self.assertRaises(HTTPError) as raised:
                urlopen(request,timeout=5)
            self.assertEqual(raised.exception.code,405)
        self.assertEqual(summary(self.service.db),before)

    def test_http_concurrent_cancel_race(self):
        created = self.create_http()
        claimed = self.claim(created['workOrderId'])
        barrier = threading.Barrier(2)
        def cancel():
            barrier.wait(timeout=5)
            return self.post('/control/cancel',{'request_id':request_id(),'run_id':claimed['runId'],'reason':'Concurrent HTTP cancellation'})
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: cancel(),range(2)))
        self.assertTrue(all(status==200 for status,_ in results))
        self.assertEqual(sum(payload['result']['idempotent'] for _,payload in results),1)
        service = ControlPlaneService(self.database)
        try:
            self.assertEqual(service.db.execute("SELECT COUNT(*) FROM run_events WHERE run_id=? AND event_type='cancelled'",(claimed['runId'],)).fetchone()[0],1)
        finally:
            service.close()

    def test_controls_html_escapes_and_external_binding_is_rejected(self):
        self.create_http('<script>alert(1)</script>')
        with urlopen(self.base_url+'/',timeout=5) as response:
            body = response.read().decode()
            self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',body)
            self.assertNotIn('<script>alert(1)</script>',body)
            self.assertIn("script-src 'none'",response.headers['Content-Security-Policy'])
            self.assertIn('Localhost owner controls',body)
        with self.assertRaises(ValueError):
            make_server(self.service,'0.0.0.0',0)


if __name__ == '__main__':
    unittest.main()
