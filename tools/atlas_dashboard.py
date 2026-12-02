"""ATLAS2 M3/M5 localhost owner dashboard.

GET queries use SQLite URI mode=ro and PRAGMA query_only. M5 POST controls are
localhost-only and delegate every write to M1/M2 transactional services.
"""
from __future__ import annotations
import argparse
import html
import ipaddress
import json
import os
import sqlite3
import threading
import uuid
from pathlib import Path
from urllib.parse import quote, urlencode, urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from atlas_owner_controls import OwnerControls
from atlas_team_activation import TeamActivationService, DEFAULT_SANDBOX

STATUS_VALUES = {'draft','awaiting_approval','ready','running','waiting','blocked','verification','completed','failed','cancelled'}
ALLOWED_EVENT_TYPES = {'blocked','cancelled','failed','heartbeat','started','completed','verification','lease_expired','owner-control'}


def connect_readonly(path: Path):
    uri = 'file:' + quote(str(path.resolve()).replace('\\','/'), safe='/:') + '?mode=ro'
    connection = sqlite3.connect(uri, uri=True, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA query_only = ON')
    connection.execute('PRAGMA foreign_keys = ON')
    connection.execute('PRAGMA busy_timeout = 5000')
    return connection


def rows(connection, sql, parameters=()):
    return [dict(row) for row in connection.execute(sql, parameters)]


def summary(connection):
    result = {'workOrders':{},'runs':{},'artifacts':{},'activeRuns':[],'auditEvents':connection.execute('SELECT COUNT(*) FROM audit_events').fetchone()[0]}
    for row in connection.execute('SELECT status,COUNT(*) AS count FROM work_orders GROUP BY status'):
        result['workOrders'][row['status']] = row['count']
    for row in connection.execute('SELECT status,COUNT(*) AS count FROM runs GROUP BY status'):
        result['runs'][row['status']] = row['count']
    for row in connection.execute('SELECT verification_state,COUNT(*) AS count FROM artifacts GROUP BY verification_state'):
        result['artifacts'][row['verification_state']] = row['count']
    result['activeRuns'] = rows(connection,"SELECT id,work_order_id,attempt_number,worker,harness,runtime_identity,status,heartbeat_at,started_at,ended_at,failure_category,lease_expires_at,claimed_at,retry_of_run_id,cancellation_reason,max_attempts FROM runs WHERE status IN ('running','waiting','verification') ORDER BY lease_expires_at")
    return result


def work_orders(connection):
    return rows(connection,'SELECT id,title,problem,target_classification,action_class,owner,worker,workspace,role,status,owner_approved,registered_at,started_at,completed_at FROM work_orders ORDER BY registered_at DESC LIMIT 200')


def runs(connection):
    return rows(connection,'SELECT id,work_order_id,attempt_number,worker,harness,runtime_identity,status,heartbeat_at,started_at,ended_at,failure_category,lease_expires_at,claimed_at,retry_of_run_id,cancellation_reason,max_attempts FROM runs ORDER BY started_at DESC LIMIT 250')


def specialists(connection):
    output = []
    for worker in sorted({row['worker'] for row in connection.execute('SELECT DISTINCT worker FROM runs')}):
        current = rows(connection,'SELECT id,work_order_id,attempt_number,worker,harness,runtime_identity,status,heartbeat_at,started_at,ended_at,failure_category,lease_expires_at,claimed_at,retry_of_run_id,cancellation_reason,max_attempts FROM runs WHERE worker=? ORDER BY started_at DESC LIMIT 1',(worker,))
        counts = {status:connection.execute('SELECT COUNT(*) FROM runs WHERE worker=? AND status=?',(worker,status)).fetchone()[0] for status in sorted(STATUS_VALUES)}
        latest = current[0] if current else None
        output.append({'worker':worker,'statusCounts':counts,'latestRun':latest})
    return output


def run_detail(connection, run_id):
    run = connection.execute('SELECT id,work_order_id,attempt_number,worker,harness,runtime_identity,status,heartbeat_at,started_at,ended_at,failure_category,lease_expires_at,claimed_at,retry_of_run_id,cancellation_reason,max_attempts FROM runs WHERE id=?',(run_id,)).fetchone()
    if run is None:
        return None
    run = dict(run)
    chain = []
    current = run
    seen = set()
    while current is not None and current['id'] not in seen and len(chain) < 100:
        seen.add(current['id'])
        chain.append(current)
        parent_id = current.get('retry_of_run_id')
        if not parent_id:
            break
        parent = connection.execute('SELECT id,work_order_id,attempt_number,worker,harness,runtime_identity,status,heartbeat_at,started_at,ended_at,failure_category,lease_expires_at,claimed_at,retry_of_run_id,cancellation_reason,max_attempts FROM runs WHERE id=?',(parent_id,)).fetchone()
        current = dict(parent) if parent is not None else None
    events = rows(connection,'SELECT id,event_type,message,actor,timestamp FROM run_events WHERE run_id=? ORDER BY id',(run_id,))
    audits = rows(connection,'SELECT id,actor,action,target,timestamp,reason FROM audit_events WHERE target=? OR target=? ORDER BY id',(run_id,run['work_order_id']))
    return {'run':run,'retryChain':chain,'events':events,'auditEvents':audits}


def e(value):
    return html.escape('' if value is None else str(value), quote=True)


def link_run(run_id):
    return '/run?' + urlencode({'id':run_id})


def layout(title, body, controls_enabled=False, claiming_paused=False):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="refresh" content="60"><title>'+e(title)+'</title><style>'
            'body{font-family:system-ui,sans-serif;margin:0;background:#f4f6f8;color:#17202a}main{max-width:1500px;margin:auto;padding:24px}'
            'h1,h2{margin-top:0}.cards{display:flex;flex-wrap:wrap;gap:12px}.card{background:white;border:1px solid #d8dee6;border-radius:10px;padding:16px;min-width:150px}'
            'table{border-collapse:collapse;width:100%;background:white;font-size:14px}th,td{text-align:left;padding:10px;border-bottom:1px solid #e3e8ee;vertical-align:top}'
            'th{background:#edf1f5;position:sticky;top:0}a{color:#0645ad;text-decoration:none}a:hover,a:focus{text-decoration:underline}.status{font-weight:600;white-space:nowrap}'
            '.scroll{overflow-x:auto;margin-bottom:24px}.muted{color:#5d6975;font-size:13px}.badge{display:inline-block;padding:2px 7px;border-radius:5px;background:#e7edf3}'
            '</style></head><body><main><nav aria-label="Dashboard"><a href="/">Overview</a> · <a href="/runs">Runs</a> · <a href="/specialists">Specialists</a> · <a href="/health">Health</a>'+(' · <a href="/controls">Owner controls</a>' if controls_enabled else '')+'</nav>'
            +('<p class="muted">Localhost owner controls · synthetic work only · claiming '+('paused' if claiming_paused else 'active')+' · no remote access</p>' if controls_enabled else '<p class="muted">Read-only local owner dashboard · queries only · no control actions · refreshes every 60 seconds</p>')+body+'</main></body></html>')


def overview(service):
    db = service.db
    counts = summary(db)
    cards = '<section class="cards">'+''.join(f'<div class="card"><strong>{e(status)}</strong><br><span class="status">{count}</span> work orders</div>' for status,count in sorted(counts['workOrders'].items()))+'</section>'
    cards += '<section class="cards">'+''.join(f'<div class="card"><strong>{e(status)}</strong><br><span class="status">{count}</span> runs</div>' for status,count in sorted(counts['runs'].items()))+'</section>'
    active = '<h2>Active leases</h2>'+run_table(counts['activeRuns'])
    orders = '<h2>Work orders</h2><div class="scroll"><table><thead><tr><th>ID</th><th>Title</th><th>Worker</th><th>Role</th><th>Status</th><th>Target / action</th><th>Registered</th><th>Started</th><th>Completed</th></tr></thead><tbody>'
    for order in work_orders(db):
        orders += '<tr><td>'+e(order['id'])+'</td><td>'+e(order['title'])+'</td><td>'+e(order['worker'])+'</td><td>'+e(order['role'])+'</td><td class="status">'+e(order['status'])+'</td><td>'+e(order['target_classification'])+' / '+e(order['action_class'])+'</td><td>'+e(order['registered_at'])+'</td><td>'+e(order['started_at'])+'</td><td>'+e(order['completed_at'])+'</td></tr>'
    orders += '</tbody></table></div>'
    status = service.control_status()
    return layout('ATLAS owner dashboard',cards+active+orders,service.controls_enabled,status['claimingPaused'])


def run_table(records):
    body = '<div class="scroll"><table><thead><tr><th>Run</th><th>Work order</th><th>Attempt</th><th>Worker</th><th>Status</th><th>Lease expires</th><th>Heartbeat</th><th>Retry of</th><th>Failure / cancellation</th></tr></thead><tbody>'
    for run in records:
        body += '<tr><td><a href="'+e(link_run(run['id']))+'">'+e(run['id'])+'</a></td><td>'+e(run['work_order_id'])+'</td><td>'+e(run['attempt_number'])+'</td><td>'+e(run['worker'])+'</td><td class="status">'+e(run['status'])+'</td><td>'+e(run['lease_expires_at'])+'</td><td>'+e(run['heartbeat_at'])+'</td><td>'+e(run['retry_of_run_id'])+'</td><td>'+e(run['failure_category'] or run['cancellation_reason'])+'</td></tr>'
    return body+'</tbody></table></div>'


def run_page(service, run_id):
    detail = run_detail(service.db,run_id)
    if detail is None:
        return None
    run = detail['run']
    body = '<h1>Run '+e(run['id'])+'</h1><p class="muted">'+e(run['work_order_id'])+' · '+e(run['worker'])+' · '+e(run['runtime_identity'])+'</p>'
    body += '<section class="cards"><div class="card"><strong>Status</strong><br>'+e(run['status'])+'</div><div class="card"><strong>Attempt</strong><br>'+e(run['attempt_number'])+' / '+e(run['max_attempts'])+'</div><div class="card"><strong>Lease expires</strong><br>'+e(run['lease_expires_at'])+'</div><div class="card"><strong>Heartbeat</strong><br>'+e(run['heartbeat_at'])+'</div></section>'
    body += '<p><span class="badge">Retry of: '+e(run['retry_of_run_id'])+'</span> <span class="badge">Failure: '+e(run['failure_category'])+'</span> <span class="badge">Cancellation: '+e(run['cancellation_reason'])+'</span></p>'
    body += '<h2>Retry history</h2>'+run_table(detail['retryChain'])
    body += '<h2>Run events</h2><div class="scroll"><table><thead><tr><th>ID</th><th>Type</th><th>Message</th><th>Actor</th><th>Timestamp</th></tr></thead><tbody>'
    for event in detail['events']:
        body += '<tr><td>'+e(event['id'])+'</td><td>'+e(event['event_type'])+'</td><td>'+e(event['message'])+'</td><td>'+e(event['actor'])+'</td><td>'+e(event['timestamp'])+'</td></tr>'
    body += '</tbody></table></div><h2>Audit events</h2><div class="scroll"><table><thead><tr><th>ID</th><th>Actor</th><th>Action</th><th>Target</th><th>Timestamp</th><th>Reason</th></tr></thead><tbody>'
    for event in detail['auditEvents']:
        body += '<tr><td>'+e(event['id'])+'</td><td>'+e(event['actor'])+'</td><td>'+e(event['action'])+'</td><td>'+e(event['target'])+'</td><td>'+e(event['timestamp'])+'</td><td>'+e(event['reason'])+'</td></tr>'
    return body+'</tbody></table></div>'


def specialists_page(service):
    body = '<h1>Specialist status</h1><div class="scroll"><table><thead><tr><th>Specialist</th><th>Latest run</th><th>Latest status</th><th>Latest heartbeat</th><th>Running</th><th>Blocked</th><th>Failed</th><th>Cancelled</th><th>Completed</th></tr></thead><tbody>'
    for item in specialists(service.db):
        latest = item['latestRun'] or {}
        counts = item['statusCounts']
        body += '<tr><td>'+e(item['worker'])+'</td><td>'+(('<a href="'+e(link_run(latest['id']))+'">'+e(latest['id'])+'</a>') if latest else '')+'</td><td>'+e(latest.get('status'))+'</td><td>'+e(latest.get('heartbeat_at'))+'</td><td>'+e(counts.get('running',0))+'</td><td>'+e(counts.get('blocked',0))+'</td><td>'+e(counts.get('failed',0))+'</td><td>'+e(counts.get('cancelled',0))+'</td><td>'+e(counts.get('completed',0))+'</td></tr>'
    return body+'</tbody></table></div>'


def request_field():
    return '<input type="hidden" name="request_id" value="req-'+uuid.uuid4().hex+'">'


def controls_page(service):
    status = service.control_status()
    body = '<h1>Bounded owner controls</h1><p class="muted">Controls run only inside this localhost dashboard process. Loopback binding, loopback peer, an exact local Host header, and a same-origin POST are the authorization boundary. This is not remote authentication: never use a proxy, tunnel, port forward, or external listener. Any action is limited to disposable synthetic work and is recorded with gateway-owner attribution.</p>'
    if status.get('migrationRequired'):
        return layout('Owner controls',body+'<h2>Schema 003 required</h2><p>Owner controls are unavailable until the reviewed migration is applied.</p>',True,False)
    body += '<section class="cards"><div class="card"><strong>Claiming</strong><br>'+('paused' if status['claimingPaused'] else 'active')+'</div></section>'
    action = 'resume' if status['claimingPaused'] else 'pause'
    body += '<form method="post" action="/control/'+action+'">'+request_field()+'<button type="submit">'+action.title()+' claiming</button></form>'
    body += '<h2>Create from M4 template</h2><form method="post" action="/control/create">'+request_field()
    body += '<label>Template <select name="template_id">'+''.join('<option value="'+e(item)+'">'+e(item)+'</option>' for item in ('implementation-review','implementation-test','research-review'))+'</select></label> '
    body += '<label>Title <input name="title" maxlength="120" placeholder="Synthetic owner work"></label> '
    body += '<label>Workspace <input name="workspace" size="60" value="'+e(service.synthetic_workspace)+'"></label> <button type="submit">Create synthetic work order</button></form>'
    body += '<p class="muted">Creation records a draft work order only. It does not claim a run, activate a team, invoke a provider, or execute work.</p>'
    records = runs(service.db)
    active = [run for run in records if run['status'] in {'running','waiting','verification'}]
    blocked = [run for run in records if run['status'] == 'blocked']
    body += '<h2>Cancel active runs</h2>'
    if not active:
        body += '<p class="muted">No active runs.</p>'
    for run in active:
        body += '<form method="post" action="/control/cancel">'+request_field()+'<input type="hidden" name="run_id" value="'+e(run['id'])+'"><code>'+e(run['id'])+'</code> <input name="reason" maxlength="500" value="Owner cancellation from localhost"> <button type="submit">Cancel</button></form>'
    body += '<h2>Retry blocked runs</h2>'
    if not blocked:
        body += '<p class="muted">No blocked runs.</p>'
    for run in blocked:
        body += '<form method="post" action="/control/retry">'+request_field()+'<input type="hidden" name="run_id" value="'+e(run['id'])+'"><code>'+e(run['id'])+'</code> <button type="submit">Retry attempt '+e(run['attempt_number'] + 1)+' / '+e(run['max_attempts'])+'</button></form>'
    body += '<h2>Owner-control events</h2><div class="scroll"><table><thead><tr><th>ID</th><th>Action</th><th>Owner</th><th>Request</th><th>Run</th><th>Work order</th><th>Idempotent</th><th>Created</th></tr></thead><tbody>'
    for event in status['events']:
        body += '<tr><td>'+e(event['id'])+'</td><td>'+e(event['action'])+'</td><td>'+e(event['owner'])+'</td><td>'+e(event['request_id'])+'</td><td>'+e(event['run_id'])+'</td><td>'+e(event['work_order_id'])+'</td><td>'+e(event['idempotent'])+'</td><td>'+e(event['created_at'])+'</td></tr>'
    body += '</tbody></table></div>'
    team = service.team_status()
    if team['available']:
        body += '<h2>Activate M4 teams in the sandbox</h2><p class="muted">Execution targets, worktrees, branches, commits, and generated evidence are confined to '+e(service.sandbox_repo)+'. Each attempt records its route; retryable rate-limit/5xx/timeout failures may advance only within the configured bounded chain.</p>'
        body += '<form method="post" action="/control/team-activate">'+request_field()+'<label>Team template <select name="template_id">'+''.join('<option value="'+e(item)+'">'+e(item)+'</option>' for item in ('implementation-review','implementation-test','research-review'))+'</select></label> <button type="submit">Activate synthetic team</button></form>'
        body += '<h3>Team activations</h3><div class="scroll"><table><thead><tr><th>ID</th><th>Template</th><th>Status</th><th>Revision</th><th>Next work order</th><th>Updated</th></tr></thead><tbody>'
        for activation in team['activations']:
            body += '<tr><td>'+e(activation['id'])+'</td><td>'+e(activation['template_id'])+'</td><td>'+e(activation['status'])+'</td><td>'+e(activation['revision'])+'</td><td>'+e(activation['next_work_order_id'])+'</td><td>'+e(activation['updated_at'])+'</td></tr>'
        body += '</tbody></table></div><h3>Per-run provider routing decisions</h3><div class="scroll"><table><thead><tr><th>Run</th><th>Member</th><th>Route</th><th>Provider</th><th>Model</th><th>Harness</th><th>Fallback executed</th><th>Fallback of</th><th>Index</th><th>Injected</th><th>Created</th></tr></thead><tbody>'
        for route in team['routingDecisions']:
            body += '<tr><td>'+e(route['run_id'])+'</td><td>'+e(route['member_id'])+'</td><td>'+e(route['route_id'])+'</td><td>'+e(route['provider'])+'</td><td>'+e(route['model'])+'</td><td>'+e(route['harness'])+'</td><td>'+e(route['fallback_executed'])+'</td><td>'+e(route.get('fallback_of_run_id'))+'</td><td>'+e(route.get('fallback_index'))+'</td><td>'+e(route.get('injected_failure'))+'</td><td>'+e(route['created_at'])+'</td></tr>'
        body += '</tbody></table></div><h3>Provider fallback lineage</h3><div class="scroll"><table><thead><tr><th>Activation</th><th>Run</th><th>Previous run</th><th>From</th><th>To</th><th>Index</th><th>Injected</th><th>Reason</th><th>Created</th></tr></thead><tbody>'
        for item in team['providerFallbacks']:
            body += '<tr><td>'+e(item['activation_id'])+'</td><td>'+e(item['run_id'])+'</td><td>'+e(item['previous_run_id'])+'</td><td>'+e(item['from_route_id'])+'</td><td>'+e(item['to_route_id'])+'</td><td>'+e(item['fallback_index'])+'</td><td>'+e(item['injected'])+'</td><td>'+e(item['reason'])+'</td><td>'+e(item['created_at'])+'</td></tr>'
        body += '</tbody></table></div><h2>Bounded route policies</h2><p class="muted">Owner edits only select a bounded ordered subset of the configured member chain. No new provider, model, endpoint, credential, account, or route is accepted.</p>'
        body += '<h3>Current policies</h3><div class="scroll"><table><thead><tr><th>Template</th><th>Member</th><th>Chain</th><th>Updated by</th><th>Updated</th></tr></thead><tbody>'
        for policy in team['routePolicies']['policies']:
            body += '<tr><td>'+e(policy['template_id'])+'</td><td>'+e(policy['member_id'])+'</td><td>'+e(policy['chain_json'])+'</td><td>'+e(policy['updated_by'])+'</td><td>'+e(policy['updated_at'])+'</td></tr>'
        body += '</tbody></table></div><h3>Update policy</h3><form method="post" action="/control/route-policy">'+request_field()
        body += '<label>Template <select name="template_id">'+''.join('<option value="'+e(item)+'">'+e(item)+'</option>' for item in ('implementation-review','implementation-test','research-review'))+'</select></label> '
        body += '<label>Member <input name="member_id" maxlength="64" value="implementer"></label> <label>Chain <input name="chain" size="80" maxlength="500" value="codex-gpt-6-luna,openclaw-nemotron"></label> <button type="submit">Save bounded chain</button></form>'
        body += '<h3>Policy events</h3><div class="scroll"><table><thead><tr><th>ID</th><th>Request</th><th>Owner</th><th>Template</th><th>Member</th><th>Chain</th><th>Idempotent</th><th>Created</th></tr></thead><tbody>'
        for event in team['routePolicies']['events']:
            body += '<tr><td>'+e(event['id'])+'</td><td>'+e(event['request_id'])+'</td><td>'+e(event['owner'])+'</td><td>'+e(event['template_id'])+'</td><td>'+e(event['member_id'])+'</td><td>'+e(event['chain_json'])+'</td><td>'+e(event['idempotent'])+'</td><td>'+e(event['created_at'])+'</td></tr>'
        body += '</tbody></table></div>'
    return layout('Owner controls',body,True,status['claimingPaused'])


class DashboardService:
    def __init__(self, database: Path, synthetic_workspace: Path | None = None, controls_enabled: bool = False,
                 sandbox_repo: Path | None = None, team_provider=None, run_teams_async: bool = True):
        self.database = Path(database).resolve()
        self.synthetic_workspace = Path(synthetic_workspace).resolve() if synthetic_workspace is not None else None
        self.controls_enabled = bool(controls_enabled and self.synthetic_workspace is not None)
        self.sandbox_repo = Path(sandbox_repo).resolve() if sandbox_repo is not None else None
        self.team_provider = team_provider
        self.run_teams_async = run_teams_async
        self.team_threads = {}
        self.team_lock = threading.Lock()
        self.db = connect_readonly(database)

    def control_status(self):
        if not self.controls_enabled:
            return {'claimingPaused':False,'events':[]}
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_control_events'").fetchone():
            return {'claimingPaused':False,'events':[],'migrationRequired':True}
        paused = self.db.execute("SELECT integer_value FROM control_state WHERE key='claiming_paused'").fetchone()
        events = rows(self.db,'SELECT id,request_id,action,owner,target_id,run_id,work_order_id,idempotent,created_at FROM owner_control_events ORDER BY id DESC LIMIT 50')
        return {'claimingPaused':bool(paused and paused[0]),'events':events,'migrationRequired':False}

    def controls(self):
        if not self.controls_enabled:
            raise PermissionError('Owner controls are not enabled for this dashboard service')
        return OwnerControls(self.database,self.synthetic_workspace)

    def team_status(self):
        if not self.controls_enabled or self.sandbox_repo is None or not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='team_activations'").fetchone():
            return {'available':False,'activations':[],'routingDecisions':[]}
        activations = rows(self.db,'SELECT id,template_id,status,revision,max_revisions,next_work_order_id,base_branch,updated_at,completed_at FROM team_activations ORDER BY created_at DESC LIMIT 20')
        columns = {row['name'] for row in self.db.execute('PRAGMA table_info(routing_decisions)')}
        selected = 'run_id,work_order_id,member_id,route_id,provider,model,harness,fallback_executed,created_at'
        if 'fallback_of_run_id' in columns:
            selected = 'run_id,work_order_id,member_id,route_id,provider,model,harness,fallback_executed,fallback_of_run_id,fallback_index,fallback_reason,injected_failure,created_at'
        decisions = rows(self.db,f'SELECT {selected} FROM routing_decisions ORDER BY id DESC LIMIT 50')
        fallbacks = []
        if self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='provider_fallbacks'").fetchone():
            fallbacks = rows(self.db,'SELECT activation_id,run_id,previous_run_id,from_route_id,to_route_id,fallback_index,reason,injected,created_at FROM provider_fallbacks ORDER BY id DESC LIMIT 50')
        policies = {'policies':[],'events':[]}
        if self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='team_route_policies'").fetchone():
            policies['policies'] = rows(self.db,'SELECT template_id,member_id,chain_json,updated_at,updated_by FROM team_route_policies ORDER BY template_id,member_id')
            policies['events'] = rows(self.db,'SELECT id,request_id,action,owner,template_id,member_id,chain_json,idempotent,created_at FROM route_policy_events ORDER BY id DESC LIMIT 50')
        return {'available':True,'activations':activations,'routingDecisions':decisions,'providerFallbacks':fallbacks,'routePolicies':policies}

    def start_team(self, template_id, request_id):
        if not self.controls_enabled or self.sandbox_repo is None:
            raise PermissionError('Team activation is not enabled for this dashboard service')
        activation = TeamActivationService(self.database,self.sandbox_repo,provider=self.team_provider)
        try:
            created = activation.create_activation(template_id,request_id)
        finally:
            activation.close()
        activation_id = created['activation']['id']
        if not self.run_teams_async:
            activation = TeamActivationService(self.database,self.sandbox_repo,provider=self.team_provider)
            try:
                activation.run_activation(activation_id)
            finally:
                activation.close()
            created['executionStarted'] = True
            return created
        with self.team_lock:
            existing = self.team_threads.get(activation_id)
            if existing is not None and existing.is_alive():
                created['executionStarted'] = False
                return created
            def execute():
                runner = TeamActivationService(self.database,self.sandbox_repo,provider=self.team_provider)
                try:
                    runner.run_activation(activation_id)
                finally:
                    runner.close()
            thread = threading.Thread(target=execute,daemon=True,name=f'atlas-{activation_id}')
            self.team_threads[activation_id] = thread
            thread.start()
        created['executionStarted'] = True
        return created


def make_server(service: DashboardService, host: str, port: int):
    if host not in {'127.0.0.1','localhost','::1'}:
        raise ValueError('Dashboard may bind only to localhost')
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, content, content_type='text/html; charset=utf-8'):
            data = content.encode('utf-8') if isinstance(content,str) else content
            self.send_response(status)
            self.send_header('Content-Type',content_type)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'none'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == '/health':
                status = service.control_status()
                team = service.team_status()
                self._send(200,json.dumps({'status':'ok','readOnly':not service.controls_enabled,'controlsEnabled':service.controls_enabled,'teamActivationEnabled':team['available'],'claimingPaused':status['claimingPaused']}),'application/json; charset=utf-8')
                return
            if self.path == '/':
                self._send(200,overview(service))
                return
            if self.path == '/runs':
                self._send(200,layout('Runs',run_table(runs(service.db))))
                return
            if self.path == '/specialists':
                self._send(200,specialists_page(service))
                return
            if self.path == '/controls':
                if not service.controls_enabled:
                    self._send(404,layout('Not found','<h1>Not found</h1>'))
                else:
                    self._send(200,controls_page(service))
                return
            if self.path.startswith('/run?') or self.path.startswith('/run/'):
                from urllib.parse import urlparse, parse_qs
                parsed = urlparse(self.path)
                run_id = parse_qs(parsed.query).get('id',[''])[0]
                page = run_page(service,run_id)
                if page is None:
                    self._send(404,layout('Not found','<h1>Run not found</h1>'))
                else:
                    self._send(200,page)
                return
            self._send(404,layout('Not found','<h1>Not found</h1>'))

        def _control_json(self, status, value):
            self._send(status,json.dumps(value),'application/json; charset=utf-8')

        def _authorize_control(self):
            try:
                peer = ipaddress.ip_address(self.client_address[0])
            except ValueError:
                peer = None
            if peer is None or not peer.is_loopback:
                self._control_json(403,{'error':'Owner controls require a loopback client'})
                return False
            host = self.headers.get('Host','')
            port = self.server.server_port
            if host not in {f'127.0.0.1:{port}',f'localhost:{port}',f'[::1]:{port}'}:
                self._control_json(403,{'error':'Owner controls require an exact localhost Host header'})
                return False
            if self.headers.get('Origin','') != f'http://{host}':
                self._control_json(403,{'error':'Owner controls require a same-origin POST'})
                return False
            if self.headers.get('Sec-Fetch-Site','same-origin') != 'same-origin':
                self._control_json(403,{'error':'Cross-site owner controls are forbidden'})
                return False
            return True

        def _control_fields(self, allowed):
            if self.headers.get('Transfer-Encoding'):
                raise ValueError('Transfer encoding is not supported')
            content_type = self.headers.get('Content-Type','').split(';',1)[0].strip().casefold()
            if content_type != 'application/x-www-form-urlencoded':
                raise ValueError('Owner controls require form encoding')
            try:
                length = int(self.headers.get('Content-Length',''))
            except ValueError:
                raise ValueError('A bounded Content-Length is required')
            if not 0 < length <= 16384:
                raise ValueError('Owner control body must be 1-16384 bytes')
            try:
                payload = self.rfile.read(length).decode('utf-8')
                parsed = parse_qs(payload,keep_blank_values=True,max_num_fields=20)
            except (UnicodeError,ValueError) as exc:
                raise ValueError('Invalid owner control form') from exc
            if any(len(values) != 1 for values in parsed.values()):
                raise ValueError('Duplicate form fields are forbidden')
            if set(parsed) != set(allowed):
                raise ValueError('Owner control fields do not match the action schema')
            return {key:values[0] for key,values in parsed.items()}

        def do_POST(self):
            actions = {'/control/create','/control/cancel','/control/retry','/control/pause','/control/resume','/control/team-activate','/control/route-policy'}
            if self.path not in actions:
                self._read_only()
                return
            if not service.controls_enabled or not self._authorize_control():
                if not service.controls_enabled:
                    self._control_json(403,{'error':'Owner controls are not enabled'})
                return
            try:
                if self.path == '/control/create':
                    fields = self._control_fields({'request_id','template_id','title','workspace'})
                elif self.path == '/control/cancel':
                    fields = self._control_fields({'request_id','run_id','reason'})
                elif self.path == '/control/retry':
                    fields = self._control_fields({'request_id','run_id'})
                elif self.path == '/control/team-activate':
                    fields = self._control_fields({'request_id','template_id'})
                elif self.path == '/control/route-policy':
                    fields = self._control_fields({'request_id','template_id','member_id','chain'})
                else:
                    fields = self._control_fields({'request_id'})
                if self.path == '/control/team-activate':
                    result = service.start_team(fields['template_id'],fields['request_id'])
                    self._control_json(200,{'owner':'gateway-owner','result':result})
                    return
                if self.path == '/control/route-policy':
                    chain = [item.strip() for item in fields['chain'].split(',') if item.strip()]
                    controls = service.controls()
                    try:
                        result = controls.set_route_policy(fields['template_id'],fields['member_id'],chain,fields['request_id'])
                    finally:
                        controls.close()
                    self._control_json(200,{'owner':'gateway-owner','result':result})
                    return
                controls = service.controls()
                try:
                    if self.path == '/control/create':
                        result = controls.create_from_template(fields['template_id'],fields['workspace'],fields['title'],fields['request_id'])
                    elif self.path == '/control/cancel':
                        result = controls.cancel(fields['run_id'],fields['reason'],fields['request_id'])
                    elif self.path == '/control/retry':
                        result = controls.retry(fields['run_id'],fields['request_id'])
                    elif self.path == '/control/pause':
                        result = controls.pause(fields['request_id'])
                    else:
                        result = controls.resume(fields['request_id'])
                finally:
                    controls.close()
                self._control_json(200,{'owner':'gateway-owner','result':result})
            except PermissionError as exc:
                self._control_json(403,{'error':str(exc)})
            except (ValueError,OSError) as exc:
                self._control_json(400,{'error':str(exc)})
            except sqlite3.Error:
                self._control_json(409,{'error':'Transactional owner control failed'})

        def _read_only(self):
            self._send(405,json.dumps({'error':'Unsupported dashboard route or method'}),'application/json; charset=utf-8')

        do_PUT = _read_only
        do_DELETE = _read_only
        do_PATCH = _read_only

        def log_message(self, format, *args):
            return

    return ThreadingHTTPServer((host,port),Handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['status','export','serve'])
    parser.add_argument('--db',type=Path,required=True)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=18790)
    parser.add_argument('--synthetic-workspace',type=Path,default=Path(r'C:\ATLAS\workspaces\atlas-synthetic-onboarding') if os.name == 'nt' else Path('/tmp/atlas-synthetic-onboarding'))
    parser.add_argument('--sandbox-repo',type=Path,default=DEFAULT_SANDBOX if os.name == 'nt' else Path('/tmp/atlas-sandbox-repo'))
    args = parser.parse_args(argv)
    service = DashboardService(args.db,args.synthetic_workspace,args.command == 'serve',sandbox_repo=args.sandbox_repo)
    try:
        if args.command == 'status':
            print(json.dumps({'workOrders':work_orders(service.db),'runs':runs(service.db),'specialists':specialists(service.db)},indent=2))
        elif args.command == 'export':
            if not args.output:
                parser.error('export requires --output')
            data = {'readOnly':True,'database':str(args.db.resolve()),'summary':summary(service.db),'workOrders':work_orders(service.db),'runs':runs(service.db),'specialists':specialists(service.db)}
            args.output.parent.mkdir(parents=True,exist_ok=True)
            args.output.write_text(json.dumps(data,indent=2),encoding='utf-8')
            print(json.dumps({'output':str(args.output),'readOnly':True},indent=2))
        else:
            server = make_server(service,args.host,args.port)
            print(json.dumps({'url':f'http://{args.host}:{server.server_port}/','readOnly':False,'controlsEnabled':True,'syntheticWorkspace':str(service.synthetic_workspace)}),flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
    finally:
        service.db.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
