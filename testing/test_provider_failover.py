from __future__ import annotations
import json
import sqlite3
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
sys.path.insert(0,str(ROOT/'testing'))

from atlas_control_plane import apply_schema
from atlas_team_activation import FaultInjectingProvider, ProviderExecutionError, ProviderResult, TeamActivationService, injected_provider_error
from control_plane_service import ControlPlaneService
from test_team_activation import ScriptedProvider, make_repo

SCHEMAS = [ROOT/'schema'/'atlas2-m1'/name for name in ('001_control_plane.sql','002_run_coordination.sql','003_owner_controls.sql','004_team_activation.sql','005_provider_failover.sql')]


def request_id():
    return 'req-'+uuid.uuid4().hex


class FailingThenProvider:
    def __init__(self, route_failures):
        self.route_failures = {key:list(value) for key,value in route_failures.items()}
        self.delegate = ScriptedProvider()
        self.calls = []

    def execute(self,route,prompt,worktree,run_id,timeout=240):
        self.calls.append(route['id'])
        pending = self.route_failures.get(route['id'])
        if pending:
            raise pending.pop(0)
        return self.delegate.execute(route,prompt,worktree,run_id,timeout)


class ProviderFailoverTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.database = self.base/'failover.db'
        for schema in SCHEMAS:
            apply_schema(self.database,schema)
        self.repo = make_repo(self.base/'sandbox')

    def tearDown(self):
        self.temporary.cleanup()

    def service(self, provider):
        return TeamActivationService(self.database,self.repo,provider)

    def activate(self, provider, template='implementation-review'):
        service = self.service(provider)
        try:
            created = service.create_activation(template,request_id())
            return service.run_activation(created['activation']['id'])
        finally:
            service.close()

    def test_schema_005_preserves_m6_routing_and_adds_append_only_fallback_tables(self):
        service = ControlPlaneService(self.database)
        try:
            service.create_work_order({'id':'M6LEGACY','title':'legacy route','problem':'fixture','targetClassification':'disposable-synthetic','actionClass':'routine-local','owner':'gateway-owner','worker':'coder','workspace':str(self.base),'role':'implementer','ownedPaths':['docs/x'],'dependencies':[],'acceptanceTests':['a'],'requiredEvidence':['r'],'rollback':'keep','stopConditions':['stop']})
            run = service.claim('M6LEGACY','coder')
            service.db.execute("INSERT INTO team_activations(id,request_id,template_id,sandbox_repo,owner,status,revision,max_revisions,next_work_order_id,base_branch,details_json,created_at,updated_at,completed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",('act-1','req-legacy-1','implementation-review',str(self.repo),'gateway-owner','running',1,2,'M6LEGACY','main','{}','2026-01-01T00:00:00+00:00','2026-01-01T00:00:00+00:00',None))
            self.assertEqual(service.db.execute('SELECT COUNT(*) FROM team_activations').fetchone()[0],1)
            service.db.execute("INSERT INTO routing_decisions(activation_id,run_id,work_order_id,member_id,route_id,gateway,provider,model,harness,fallback_executed,created_at) VALUES('act-1',?,'M6LEGACY','implementer','codex-gpt-6-luna','bifrost','openai','gpt-6-luna','bifrost-responses',0,'2026-01-01T00:00:00+00:00')",(run['runId'],))
            migrations = [row[0] for row in service.db.execute('SELECT version FROM schema_migrations ORDER BY version')]
            self.assertEqual(migrations,['001','002','003','004','005'])
            preserved = dict(service.db.execute('SELECT route_id,fallback_executed,fallback_index,fallback_of_run_id FROM routing_decisions WHERE run_id=?',(run['runId'],)).fetchone())
            self.assertEqual(preserved,{'route_id':'codex-gpt-6-luna','fallback_executed':0,'fallback_index':0,'fallback_of_run_id':None})
        finally:
            service.close()

    def test_injected_rate_limit_falls_back_with_lineage(self):
        provider = FailingThenProvider({'codex-gpt-6-luna':[injected_provider_error('rate_limit')]})
        result = self.activate(provider)
        if result['activation']['status'] != 'completed':
            service = ControlPlaneService(self.database)
            try:
                for event in service.db.execute("SELECT run_id,event_type,message,details_json FROM run_events WHERE event_type='failed' ORDER BY id"):
                    print(dict(event))
            finally:
                service.close()
        self.assertEqual(result['activation']['status'],'completed')
        routes = result['routingDecisions']
        self.assertEqual([route['route_id'] for route in routes],['codex-gpt-6-luna','openclaw-nemotron','opencode-mistral-large-4'])
        fallback = routes[1]
        self.assertEqual(fallback['fallback_executed'],1)
        self.assertEqual(fallback['fallback_index'],1)
        self.assertEqual(fallback['injected_failure'],1)
        service = ControlPlaneService(self.database)
        try:
            rows = [dict(row) for row in service.db.execute('SELECT * FROM provider_fallbacks')]
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['from_route_id'],'codex-gpt-6-luna')
            self.assertEqual(rows[0]['to_route_id'],'openclaw-nemotron')
            self.assertEqual(rows[0]['injected'],1)
            self.assertIn('rate_limit',rows[0]['reason'])
        finally:
            service.close()

    def test_hard_quota_does_not_fall_back(self):
        provider = FailingThenProvider({'codex-gpt-6-luna':[injected_provider_error('hard_quota')]*3})
        result = self.activate(provider)
        self.assertEqual(result['activation']['status'],'failed')
        self.assertEqual([route['route_id'] for route in result['routingDecisions']],['codex-gpt-6-luna']*3)
        service = ControlPlaneService(self.database)
        try:
            self.assertEqual(service.db.execute('SELECT COUNT(*) FROM provider_fallbacks').fetchone()[0],0)
        finally:
            service.close()

    def test_single_route_exhaustion_fails_closed(self):
        provider = FailingThenProvider({'openclaw-nemotron':[injected_provider_error('timeout')]})
        result = self.activate(provider,'implementation-test')
        self.assertIn(result['activation']['status'],{'completed','failed'})
        if result['activation']['status'] == 'failed':
            service = ControlPlaneService(self.database)
            try:
                for event in service.db.execute("SELECT run_id,event_type,details_json FROM run_events WHERE event_type='failed' ORDER BY id"):
                    print(dict(event))
            finally:
                service.close()
        service = ControlPlaneService(self.database)
        try:
            routes = [dict(row) for row in service.db.execute("SELECT route_id,fallback_executed FROM routing_decisions WHERE member_id='tester' ORDER BY id")]
            self.assertEqual([row['route_id'] for row in routes],['openclaw-nemotron']*2)
            self.assertTrue(all(row['fallback_executed'] == 0 for row in routes))
        finally:
            service.close()

    def test_owner_policy_is_bounded_idempotent_and_append_only(self):
        service = ControlPlaneService(self.database)
        try:
            request = request_id()
            first = service.set_route_policy('gateway-owner',request,'implementation-review','implementer',['codex-gpt-6-luna','openclaw-nemotron'])
            second = service.set_route_policy('gateway-owner',request,'implementation-review','implementer',['codex-gpt-6-luna','openclaw-nemotron'])
            self.assertFalse(first['idempotent'])
            self.assertTrue(second['idempotent'])
            with self.assertRaises(ValueError):
                service.set_route_policy('gateway-owner',request_id(),'implementation-review','implementer',['ollama-qwen3-5-9b'])
            service.db.execute("INSERT INTO team_activations(id,request_id,template_id,sandbox_repo,owner,status,revision,max_revisions,next_work_order_id,base_branch,details_json,created_at,updated_at,completed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",('act-policy','req-policy-1','implementation-review',str(self.base),'gateway-owner','running',1,2,None,'main','{}','2026-01-01T00:00:00+00:00','2026-01-01T00:00:00+00:00',None))
            service.create_work_order({'id':'POLICYORDER','title':'policy fixture','problem':'fixture','targetClassification':'disposable-synthetic','actionClass':'routine-local','owner':'gateway-owner','worker':'coder','workspace':str(self.base),'role':'implementer','ownedPaths':['docs/policy'],'dependencies':[],'acceptanceTests':['a'],'requiredEvidence':['r'],'rollback':'keep','stopConditions':['stop']})
            policy_run = service.claim('POLICYORDER','coder')
            service.db.execute("INSERT INTO routing_decisions(activation_id,run_id,work_order_id,member_id,route_id,gateway,provider,model,harness,fallback_executed,created_at) VALUES('act-policy',?,'POLICYORDER','implementer','codex-gpt-6-luna','bifrost','openai','gpt-6-luna','bifrost-responses',0,'2026-01-01T00:00:00+00:00')",(policy_run['runId'],))
            service.fail('POLICYORDER','coder','provider_error','fixture')
            second_policy_run = service.retry(policy_run['runId'],'coder')
            service.fail('POLICYORDER','coder','provider_error','fixture')
            service.db.execute("INSERT INTO provider_fallbacks(activation_id,run_id,previous_run_id,from_route_id,to_route_id,fallback_index,reason,injected,created_at) VALUES('act-policy',?,?, 'codex-gpt-6-luna','openclaw-nemotron',1,'fixture',0,'2026-01-01T00:00:00+00:00')",(second_policy_run['runId'],policy_run['runId']))
            with self.assertRaises(sqlite3.IntegrityError):
                service.db.execute("UPDATE provider_fallbacks SET reason='rewritten'")
            with self.assertRaises(sqlite3.IntegrityError):
                service.db.execute("DELETE FROM route_policy_events")
            with self.assertRaises(sqlite3.IntegrityError):
                service.db.execute("UPDATE routing_decisions SET provider='other'")
        finally:
            service.close()

    def test_fault_injecting_provider_maps_retryable_and_hard_categories(self):
        delegate = ScriptedProvider()
        provider = FaultInjectingProvider(delegate,{'openclaw-nemotron':['rate_limit','provider_5xx','timeout','hard_quota']})
        route = {'id':'openclaw-nemotron'}
        for expected in ('rate_limit','provider_5xx','timeout','hard_quota'):
            with self.assertRaises(ProviderExecutionError) as raised:
                provider.execute(route,'task',self.repo,run_id=f'run:x:{expected}')
            self.assertEqual(raised.exception.category,expected)
            self.assertEqual(raised.exception.retryable,expected != 'hard_quota')
            self.assertTrue(raised.exception.injected)


if __name__ == '__main__':
    unittest.main()
