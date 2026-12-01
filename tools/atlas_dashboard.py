"""ATLAS2 M3 localhost read-only owner dashboard.

SQLite URI mode=ro and PRAGMA query_only enforce the boundary. No control actions.
"""
from __future__ import annotations
import argparse
import html
import json
import sqlite3
from pathlib import Path
from urllib.parse import quote, urlencode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATUS_VALUES = {'draft','awaiting_approval','ready','running','waiting','blocked','verification','completed','failed','cancelled'}
ALLOWED_EVENT_TYPES = {'blocked','cancelled','failed','heartbeat','started','completed','verification','lease_expired'}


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


def layout(title, body):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="refresh" content="60"><title>'+e(title)+'</title><style>'
            'body{font-family:system-ui,sans-serif;margin:0;background:#f4f6f8;color:#17202a}main{max-width:1500px;margin:auto;padding:24px}'
            'h1,h2{margin-top:0}.cards{display:flex;flex-wrap:wrap;gap:12px}.card{background:white;border:1px solid #d8dee6;border-radius:10px;padding:16px;min-width:150px}'
            'table{border-collapse:collapse;width:100%;background:white;font-size:14px}th,td{text-align:left;padding:10px;border-bottom:1px solid #e3e8ee;vertical-align:top}'
            'th{background:#edf1f5;position:sticky;top:0}a{color:#0645ad;text-decoration:none}a:hover,a:focus{text-decoration:underline}.status{font-weight:600;white-space:nowrap}'
            '.scroll{overflow-x:auto;margin-bottom:24px}.muted{color:#5d6975;font-size:13px}.badge{display:inline-block;padding:2px 7px;border-radius:5px;background:#e7edf3}'
            '</style></head><body><main><nav aria-label="Dashboard"><a href="/">Overview</a> · <a href="/runs">Runs</a> · <a href="/specialists">Specialists</a> · <a href="/health">Health</a></nav>'
            '<p class="muted">Read-only local owner dashboard · queries only · no control actions · refreshes every 60 seconds</p>'+body+'</main></body></html>')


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
    return layout('ATLAS owner dashboard',cards+active+orders)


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


class DashboardService:
    def __init__(self, database: Path):
        self.db = connect_readonly(database)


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
                self._send(200,json.dumps({'status':'ok','readOnly':True}),'application/json; charset=utf-8')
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

        def _read_only(self):
            self._send(405,json.dumps({'error':'Read-only dashboard; control actions are not supported','allow':'GET'}),'application/json; charset=utf-8')

        do_POST = _read_only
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
    args = parser.parse_args(argv)
    service = DashboardService(args.db)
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
            print(json.dumps({'url':f'http://{args.host}:{server.server_port}/','readOnly':True}),flush=True)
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
