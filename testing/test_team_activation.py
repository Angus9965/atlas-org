from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import uuid
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))

from atlas_control_plane import apply_schema
from atlas_dashboard import DashboardService, make_server
from atlas_team_activation import CliProviderExecutor, ProviderExecutionError, ProviderResult, SandboxGit, TeamActivationService

SCHEMAS = [ROOT/'schema'/'atlas2-m1'/name for name in ('001_control_plane.sql','002_run_coordination.sql','003_owner_controls.sql','004_team_activation.sql','005_provider_failover.sql')]


def request_id():
    return 'req-'+uuid.uuid4().hex


def git(repo,*args):
    return subprocess.run(['git','-C',str(repo),*args],capture_output=True,text=True,check=True).stdout.strip()


def make_repo(path):
    path.mkdir(parents=True)
    for directory in ('src','tests','docs','artifacts'):
        (path/directory).mkdir()
    (path/'.gitignore').write_text('.worktrees/\n__pycache__/\n*.pyc\n')
    (path/'AGENTS.md').write_text('Synthetic only. Never access other repositories or credentials.\n')
    (path/'README.md').write_text('# Disposable synthetic team fixture\n')
    (path/'src'/'__init__.py').write_text('')
    (path/'src'/'team_math.py').write_text('def add(left, right):\n    return left + right\n')
    (path/'tests'/'test_team_math.py').write_text('import unittest\nfrom src.team_math import add\nclass Tests(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2,3),5)\n')
    (path/'docs'/'research.md').write_text('# Synthetic research notes\n')
    (path/'artifacts'/'README.md').write_text('# Evidence\n')
    subprocess.run(['git','init','-b','main',str(path)],capture_output=True,check=True)
    git(path,'config','user.name','Synthetic Test')
    git(path,'config','user.email','synthetic@localhost')
    git(path,'add','--','.')
    git(path,'commit','-m','Initialize synthetic fixture')
    return path


class ScriptedProvider:
    def __init__(self,failures=0,reject_reviews=0,forbidden=False):
        self.failures = failures
        self.reject_reviews = reject_reviews
        self.forbidden = forbidden
        self.calls = []

    def execute(self,route,prompt,worktree,run_id,timeout=240):
        self.calls.append({'routeId':route['id'],'runId':run_id,'worktree':str(worktree)})
        if self.failures:
            self.failures -= 1
            raise ProviderExecutionError('Synthetic provider outage')
        if self.forbidden:
            (worktree/'forbidden.txt').write_text('sandbox escape attempt')
            return ProviderResult('Forbidden output')
        if 'Review the current branch changes' in prompt:
            if self.reject_reviews:
                self.reject_reviews -= 1
                verdict = 'CHANGES_REQUESTED'
            else:
                verdict = 'PASS'
            response = f'VERDICT: {verdict}\nIndependent synthetic review with test evidence.'
            (worktree/'artifacts'/'review.md').write_text(response)
            return ProviderResult(response)
        if 'subtract(left, right)' in prompt:
            source = worktree/'src'/'team_math.py'
            tests = worktree/'tests'/'test_team_math.py'
            if 'def subtract(' not in source.read_text():
                source.write_text(source.read_text()+'\n\ndef subtract(left, right):\n    return left - right\n')
                tests.write_text(tests.read_text()+'\n\nclass SubtractTests(unittest.TestCase):\n    def test_subtract(self):\n        from src.team_math import subtract\n        self.assertEqual(subtract(5,3),2)\n')
            return ProviderResult('Implemented and tested subtract.')
        if 'multiply(left, right)' in prompt:
            source = worktree/'src'/'team_math.py'
            tests = worktree/'tests'/'test_team_math.py'
            if 'def multiply(' not in source.read_text():
                source.write_text(source.read_text()+'\n\ndef multiply(left, right):\n    return left * right\n')
                tests.write_text(tests.read_text()+'\n\nclass MultiplyTests(unittest.TestCase):\n    def test_multiply(self):\n        from src.team_math import multiply\n        self.assertEqual(multiply(5,3),15)\n')
            return ProviderResult('Implemented and tested multiply.')
        research = worktree/'docs'/'research.md'
        research.write_text(research.read_text()+'\n## Synthetic activation note\n\nThis disposable synthetic note documents bounded local provider selection, M2 heartbeats, preserved retry lineage, and independent review evidence. It makes no production, customer, or real-repository claims and uses no external sources.\n')
        return ProviderResult('Recorded a bounded synthetic research note.')


class TeamActivationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.database = self.base/'activation.db'
        for schema in SCHEMAS:
            apply_schema(self.database,schema)
        self.repo = make_repo(self.base/'sandbox')
        self.provider = ScriptedProvider()
        self.service = TeamActivationService(self.database,self.repo,self.provider)

    def tearDown(self):
        self.service.close()
        self.temporary.cleanup()

    def activate(self,template):
        created = self.service.create_activation(template,request_id())
        return self.service.run_activation(created['activation']['id'])

    def orders(self,activation_id):
        ids = [row[0] for row in self.service.service.db.execute('SELECT DISTINCT work_order_id FROM team_events WHERE activation_id=? AND work_order_id IS NOT NULL ORDER BY work_order_id',(activation_id,))]
        return [dict(self.service.service._order(identifier)) for identifier in ids]

    def test_implementation_review_executes_real_m2_and_git_evidence(self):
        result = self.activate('implementation-review')
        activation_id = result['activation']['id']
        self.assertEqual(result['activation']['status'],'completed')
        orders = self.orders(activation_id)
        self.assertEqual([order['status'] for order in orders],['completed','completed'])
        self.assertEqual([route['route_id'] for route in result['routingDecisions']],['codex-gpt-6-luna','opencode-mistral-large-4'])
        self.assertTrue(all(route['fallback_executed'] == 0 for route in result['routingDecisions']))
        commits = [event['commit_sha'] for event in result['events'] if event['event_type'] == 'provider-executed']
        self.assertEqual(len(commits),2)
        self.assertEqual(len(set(commits)),2)
        for event in result['events']:
            if event['branch_name'] and event['commit_sha']:
                self.assertTrue(event['branch_name'].startswith('team/'))
                self.assertEqual(git(self.repo,'rev-parse',event['branch_name']),event['commit_sha'])
        run_ids = [route['run_id'] for route in result['routingDecisions']]
        for run_id in run_ids:
            types = [row[0] for row in self.service.service.db.execute('SELECT event_type FROM run_events WHERE run_id=?',(run_id,))]
            self.assertIn('started',types)
            self.assertIn('heartbeat',types)
            self.assertIn('completed',types)

    def test_implementation_test_provider_failure_retries_same_route(self):
        self.provider.failures = 1
        result = self.activate('implementation-test')
        self.assertEqual(result['activation']['status'],'completed')
        routes = result['routingDecisions']
        self.assertEqual(len(routes),3)
        self.assertEqual([route['route_id'] for route in routes],['codex-gpt-6-luna','codex-gpt-6-luna','openclaw-nemotron'])
        first_order = self.orders(result['activation']['id'])[0]
        runs = list(self.service.service.db.execute('SELECT id,attempt_number,status,retry_of_run_id FROM runs WHERE work_order_id=? ORDER BY attempt_number',(first_order['id'],)))
        self.assertEqual(len(runs),2)
        self.assertEqual(runs[0]['status'],'failed')
        self.assertEqual(runs[1]['status'],'completed')
        self.assertEqual(runs[1]['retry_of_run_id'],runs[0]['id'])
        self.assertTrue(any(event['event_type'] == 'attempt-failed' for event in result['events']))

    def test_research_review_rejection_creates_bounded_rework(self):
        self.provider.reject_reviews = 1
        result = self.activate('research-review')
        self.assertEqual(result['activation']['status'],'completed')
        self.assertEqual(result['activation']['revision'],2)
        orders = self.orders(result['activation']['id'])
        self.assertEqual(len(orders),4)
        statuses = [order['status'] for order in orders]
        self.assertEqual(statuses,['completed','failed','completed','completed'])
        rejected = list(self.service.service.db.execute("SELECT failure_category FROM runs WHERE failure_category='review_rejected'"))
        self.assertEqual(len(rejected),1)
        self.assertEqual(len(result['routingDecisions']),4)
        commits = [event['commit_sha'] for event in result['events'] if event['event_type'] == 'provider-executed']
        self.assertEqual(len(commits),4)

    def test_provider_exhaustion_is_bounded_and_preserves_history(self):
        self.provider.failures = 3
        result = self.activate('implementation-review')
        self.assertEqual(result['activation']['status'],'failed')
        self.assertEqual(len(result['routingDecisions']),3)
        self.assertEqual({route['route_id'] for route in result['routingDecisions']},{'codex-gpt-6-luna'})
        attempts = [event for event in result['events'] if event['event_type'] == 'attempt-failed']
        self.assertEqual(len(attempts),3)
        first_order = self.orders(result['activation']['id'])[0]
        runs = list(self.service.service.db.execute('SELECT attempt_number,status FROM runs WHERE work_order_id=?',(first_order['id'],)))
        self.assertEqual([tuple(run) for run in runs],[(1,'failed'),(2,'failed'),(3,'failed')])

    def test_activation_request_is_idempotent(self):
        request = request_id()
        first = self.service.create_activation('implementation-review',request)
        second = self.service.create_activation('implementation-review',request)
        self.assertEqual(first['activation']['id'],second['activation']['id'])
        self.assertFalse(first['idempotent'])
        self.assertTrue(second['idempotent'])
        self.assertEqual(self.service.service.db.execute('SELECT COUNT(*) FROM team_activations').fetchone()[0],1)

    def test_sandbox_boundary_and_forbidden_output_are_preserved(self):
        with self.assertRaises(ValueError):
            SandboxGit(ROOT)
        remote_repo = make_repo(self.base/'remote-sandbox')
        git(remote_repo,'remote','add','origin','https://example.invalid/repository.git')
        with self.assertRaises(ValueError):
            SandboxGit(remote_repo)
        self.provider.forbidden = True
        result = self.activate('implementation-review')
        self.assertEqual(result['activation']['status'],'failed')
        first_order = self.orders(result['activation']['id'])[0]
        metadata = json.loads(first_order['metadata_json'])
        self.assertTrue((Path(metadata['worktree'])/'forbidden.txt').is_file())
        self.assertTrue(str(metadata['worktree']).startswith(str(self.repo)))

    def test_restart_resumes_failed_attempt_with_linked_retry(self):
        created = self.service.create_activation('implementation-test',request_id())
        activation_id = created['activation']['id']
        order = self.service.service._order(created['activation']['next_work_order_id'])
        claimed = self.service.service.claim(order['id'],'coder',lease_seconds=60,max_attempts=3)
        self.service._route(self.service._activation(activation_id),order,claimed['runId'])
        self.service.service.fail(order['id'],'coder','provider_error','Synthetic restart interruption')
        self.service.close()
        self.provider = ScriptedProvider()
        self.service = TeamActivationService(self.database,self.repo,self.provider)
        result = self.service.run_activation(activation_id)
        self.assertEqual(result['activation']['status'],'completed')
        runs = list(self.service.service.db.execute('SELECT attempt_number,status,retry_of_run_id FROM runs WHERE work_order_id=? ORDER BY attempt_number',(order['id'],)))
        self.assertEqual(len(runs),2)
        self.assertEqual(runs[0]['status'],'failed')
        self.assertEqual(runs[1]['retry_of_run_id'],claimed['runId'])

    def test_schema_004_prerequisites_and_append_only_tables(self):
        created = self.service.create_activation('implementation-review',request_id())
        event_id = self.service.service.db.execute('SELECT id FROM team_events WHERE activation_id=?',(created['activation']['id'],)).fetchone()[0]
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.service.db.execute("UPDATE team_events SET actor='other' WHERE id=?",(event_id,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.service.db.execute('DELETE FROM team_events WHERE id=?',(event_id,))
        route_id = self.service.service.db.execute('SELECT id FROM routing_decisions WHERE activation_id=?',(created['activation']['id'],)).fetchone()
        self.assertIsNone(route_id)
        prerequisite = self.base/'prerequisite.db'
        for schema in SCHEMAS[:2]:
            apply_schema(prerequisite,schema)
        with self.assertRaises(ValueError):
            apply_schema(prerequisite,SCHEMAS[3])
        apply_schema(prerequisite,SCHEMAS[2])
        apply_schema(prerequisite,SCHEMAS[3])
        migrations = [row[0] for row in self.service.service.db.execute('SELECT version FROM schema_migrations ORDER BY version')]
        self.assertEqual(migrations,['001','002','003','004','005'])


class TeamActivationHttpTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.database = self.base/'activation-http.db'
        for schema in SCHEMAS:
            apply_schema(self.database,schema)
        self.repo = make_repo(self.base/'sandbox')
        self.provider = ScriptedProvider()
        workspace = (self.base/'owner-workspace').resolve()
        workspace.mkdir()
        self.service = DashboardService(self.database,workspace,True,sandbox_repo=self.repo,team_provider=self.provider,run_teams_async=False)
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

    def post(self,template,request,origin=None):
        body = urlencode({'request_id':request,'template_id':template}).encode()
        http_request = Request(self.base_url+'/control/team-activate',data=body,headers={'Content-Type':'application/x-www-form-urlencoded','Origin':origin or self.base_url,'Sec-Fetch-Site':'same-origin'},method='POST')
        try:
            with urlopen(http_request,timeout=20) as response:
                return response.status,json.loads(response.read())
        except HTTPError as exc:
            return exc.code,json.loads(exc.read())

    def test_owner_can_activate_all_templates_and_view_routing(self):
        with urlopen(self.base_url+'/health',timeout=5) as response:
            health = json.loads(response.read())
            self.assertTrue(health['teamActivationEnabled'])
        for template in ('implementation-review','implementation-test','research-review'):
            with self.subTest(template=template):
                request = request_id()
                status,created = self.post(template,request)
                self.assertEqual(status,200)
                result = created['result']
                self.assertEqual(result['activation']['template_id'],template)
                activation_id = result['activation']['id']
                status_view = TeamActivationService(self.database,self.repo,ScriptedProvider())
                try:
                    activated = status_view.activation_status(activation_id)
                    self.assertEqual(activated['activation']['status'],'completed')
                    self.assertEqual(len(activated['routingDecisions']),2)
                finally:
                    status_view.close()
                status,repeated = self.post(template,request)
                self.assertEqual(status,200)
                self.assertTrue(repeated['result']['idempotent'])
                self.assertEqual(repeated['result']['activation']['id'],activation_id)
        with urlopen(self.base_url+'/controls',timeout=5) as response:
            page = response.read().decode()
            self.assertIn('Per-run provider routing decisions',page)
            self.assertIn('codex-gpt-6-luna',page)
            self.assertIn('opencode-mistral-large-4',page)
            self.assertIn('openclaw-nemotron',page)
            self.assertNotIn('metadata_json',page)

    def test_cross_origin_team_activation_is_rejected_without_creation(self):
        status,_ = self.post('implementation-review',request_id(),origin='https://evil.example')
        self.assertEqual(status,403)
        service = TeamActivationService(self.database,self.repo,ScriptedProvider())
        try:
            self.assertEqual(service.service.db.execute('SELECT COUNT(*) FROM team_activations').fetchone()[0],0)
        finally:
            service.close()


class BifrostAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.worktree = make_repo(Path(self.temporary.name)/'sandbox')
        self.executor = CliProviderExecutor()
        self.catalog = json.loads((ROOT/'config'/'atlas2'/'model-routing.json').read_text())
        self.routes = {route['id']:route for route in self.catalog['routes']}

    def tearDown(self):
        self.temporary.cleanup()

    def response(self, events):
        class FakeResponse:
            def __enter__(self):
                return self
            def __exit__(self,*args):
                return False
            def __iter__(self):
                for event in events:
                    yield ('data: '+event+'\n').encode()
        return FakeResponse()

    def test_responses_stream_writes_structured_files(self):
        payload = json.dumps({'files':[{'path':'src/team_math.py','content':'def add(a,b):\n    return a+b\n\ndef subtract(a,b):\n    return a-b\n'},{'path':'tests/test_team_math.py','content':'import unittest\nfrom src.team_math import subtract\nclass Tests(unittest.TestCase):\n    def test_subtract(self):\n        self.assertEqual(subtract(5,3),2)\n'}],'summary':'Implemented subtract'})
        events = [json.dumps({'type':'response.output_text.delta','delta':payload[:100]}),json.dumps({'type':'response.output_text.delta','delta':payload[100:]}),json.dumps({'type':'response.completed','response':{'error':None}})]
        with mock.patch.object(self.executor,'_headers',return_value={}), mock.patch('urllib.request.urlopen',return_value=self.response(events)) as request:
            result = self.executor.execute(self.routes['codex-gpt-6-luna'],'Add a subtract(left, right) function',self.worktree,'run:test')
        self.assertIn('subtract',result.text)
        self.assertIn('def subtract', (self.worktree/'src'/'team_math.py').read_text())
        self.assertIn('subtract(5,3)', (self.worktree/'tests'/'test_team_math.py').read_text())
        self.assertTrue(request.called)

    def test_chat_stream_returns_review_verdict(self):
        payload = json.dumps({'verdict':'PASS','findings':['No issues'],'summary':'Synthetic review passed'})
        event = json.dumps({'choices':[{'delta':{'content':payload},'finish_reason':'stop'}]})
        with mock.patch.object(self.executor,'_headers',return_value={}), mock.patch('urllib.request.urlopen',return_value=self.response([event])):
            result = self.executor.execute(self.routes['opencode-mistral-large-4'],'Review the current branch changes',self.worktree,'run:test-review')
        self.assertTrue(result.text.startswith('VERDICT: PASS'))
        self.assertIn('No issues',(self.worktree/'artifacts'/'review.md').read_text())

    def test_missing_terminal_event_fails_closed(self):
        with mock.patch.object(self.executor,'_headers',return_value={}), mock.patch('urllib.request.urlopen',return_value=self.response([json.dumps({'type':'response.output_text.delta','delta':'{}'})])):
            with self.assertRaisesRegex(ProviderExecutionError,'terminal event'):
                self.executor.execute(self.routes['codex-gpt-6-luna'],'Add a subtract(left, right) function',self.worktree,'run:test')


if __name__ == '__main__':
    unittest.main()
