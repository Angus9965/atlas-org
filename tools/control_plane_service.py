"""Transactional ATLAS2 M1 domain and migration services."""
from __future__ import annotations
import hashlib
import json
import sqlite3
from pathlib import Path, PureWindowsPath
from datetime import datetime, timezone

from atlas_orchestration import (
    validate_work_order, evaluate_work_order, detect_dependency_cycles,
    normalize_owned_path, paths_overlap,
)

ACTIVE = ('running','waiting','verification','blocked')
STATUS_MAP = {'registered':'ready','in_progress':'running','blocked':'blocked','completed':'completed'}


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def j(value):
    return json.dumps(value, sort_keys=True, separators=(',',':'), ensure_ascii=False)


def sha256_file(path: Path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            digest.update(chunk)
    return digest.hexdigest().upper()


def connect(path: Path):
    connection = sqlite3.connect(str(path), timeout=5.0, isolation_level=None)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute('PRAGMA foreign_keys = ON')
        connection.execute('PRAGMA busy_timeout = 5000')
        connection.execute('PRAGMA journal_mode = WAL')
        return connection
    except Exception:
        connection.close()
        raise


class ControlPlaneService:
    def __init__(self, database: Path):
        self.database = Path(database)
        self.db = connect(self.database)

    def close(self):
        self.db.close()

    def _order(self, identifier):
        row = self.db.execute('SELECT * FROM work_orders WHERE id=?',(identifier,)).fetchone()
        if row is None:
            raise ValueError(f'Unknown work order {identifier}')
        return dict(row)

    def _audit(self, actor, action, target, reason, details=None):
        self.db.execute('INSERT INTO audit_events(actor,action,target,timestamp,reason,details_json) VALUES(?,?,?,?,?,?)',(actor,action,target,utcnow(),reason,j(details or {})))

    def _run_event(self, run_id, event_type, message, actor, details=None):
        self.db.execute('INSERT INTO run_events(run_id,event_type,message,actor,timestamp,details_json) VALUES(?,?,?,?,?,?)',(run_id,event_type,message,actor,utcnow(),j(details or {})))

    def create_work_order(self, raw, manage_transaction=True):
        normalized = validate_work_order(raw)
        status = STATUS_MAP.get(raw.get('status','draft'), raw.get('status','draft'))
        if status not in {'draft','awaiting_approval','ready','running','waiting','blocked','verification','completed','failed','cancelled'}:
            raise ValueError('Unsupported canonical status')
        dependencies = normalized['dependencies']
        graph = [{'id':row['id'],'dependencies':json.loads(row['metadata_json']).get('dependencies',[])} for row in self.db.execute('SELECT id,metadata_json FROM work_orders')]
        graph.append({'id':normalized['id'],'dependencies':dependencies})
        if detect_dependency_cycles(graph):
            raise ValueError('Dependency cycle detected')
        unknown = set(dependencies)-{entry['id'] for entry in graph}
        if unknown:
            raise ValueError(f'Unknown dependencies: {sorted(unknown)}')
        metadata = dict(raw)
        metadata['originalStatus'] = raw.get('status','draft')
        metadata['dependencies'] = dependencies
        if manage_transaction:
            self.db.execute('BEGIN IMMEDIATE')
        try:
            self.db.execute(
                'INSERT INTO work_orders(id,objective_id,title,problem,target_classification,action_class,owner,worker,workspace,role,status,owner_approved,acceptance_tests_json,required_evidence_json,rollback,stop_conditions_json,registered_at,started_at,completed_at,metadata_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (normalized['id'],raw.get('objectiveId'),normalized['title'],normalized['problem'],normalized['targetClassification'],normalized['actionClass'],normalized['owner'],normalized['worker'],normalized['workspace'],normalized['role'],status,int(bool(raw.get('ownerApproved'))),j(normalized['acceptanceTests']),j(normalized['requiredEvidence']),normalized['rollback'],j(normalized['stopConditions']),raw.get('registeredAt',utcnow()),raw.get('startedAt'),raw.get('completedAt'),j(metadata)),
            )
            for dependency in dependencies:
                self.db.execute('INSERT INTO work_order_dependencies VALUES(?,?)',(normalized['id'],dependency))
            for path in normalized['ownedPaths']:
                self.db.execute('INSERT INTO work_order_owned_paths VALUES(?,?)',(normalized['id'],path))
            self._audit(normalized['owner'],'work-order-created',normalized['id'],'Explicit service command',{'status':status})
            if manage_transaction:
                self.db.execute('COMMIT')
        except Exception:
            if manage_transaction and self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise
        return self._order(normalized['id'])

    def _check_start(self, order, owner_approved):
        legacy = dict(order)
        legacy['targetClassification'] = order['target_classification']
        legacy['actionClass'] = order['action_class']
        legacy['ownedPaths'] = [row['normalized_path'] for row in self.db.execute('SELECT normalized_path FROM work_order_owned_paths WHERE work_order_id=?',(order['id'],))]
        legacy['dependencies'] = [row['dependency_id'] for row in self.db.execute('SELECT dependency_id FROM work_order_dependencies WHERE work_order_id=?',(order['id'],))]
        legacy['acceptanceTests'] = json.loads(order['acceptance_tests_json'])
        legacy['requiredEvidence'] = json.loads(order['required_evidence_json'])
        legacy['stopConditions'] = json.loads(order['stop_conditions_json'])
        legacy['rollback'] = order['rollback']
        evaluation = evaluate_work_order(legacy, owner_approved)
        if not evaluation['allowed']:
            raise PermissionError(evaluation['reason'])
        for dependency in legacy['dependencies']:
            if self._order(dependency)['status'] != 'completed':
                raise ValueError(f'Dependency {dependency} is not completed')
        active_rows = [dict(row) for row in self.db.execute('SELECT * FROM work_orders WHERE status IN (?,?,?,?)',ACTIVE)]
        for other in active_rows:
            if other['id'] == order['id']:
                continue
            other_paths = [row['normalized_path'] for row in self.db.execute('SELECT normalized_path FROM work_order_owned_paths WHERE work_order_id=?',(other['id'],))]
            for left in legacy['ownedPaths']:
                for right in other_paths:
                    if paths_overlap(left,right):
                        raise ValueError(f'Active owned-path overlap with {other["id"]}: {left} and {right}')
        role = order['role']
        roles = (role,) if role == 'implementer' else ('tester','reviewer')
        active_count = sum(other['role'] in roles for other in active_rows)
        if active_count >= (2 if role == 'implementer' else 1):
            raise ValueError(f'Active {role} limit reached')
        metadata = json.loads(order['metadata_json'])
        if metadata.get('integrationWriter') and sum(json.loads(other['metadata_json']).get('integrationWriter',False) for other in active_rows) >= 1:
            raise ValueError('One integration writer is already active')
        if order['status'] not in {'ready','draft','awaiting_approval'}:
            raise ValueError(f'Cannot start work order from {order["status"]}')
        return evaluation

    def start(self, identifier, worker=None, harness='openclaw', runtime=None, owner_approved=False):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            order = self._order(identifier)
            evaluation = self._check_start(order, owner_approved)
            attempt = self.db.execute('SELECT COALESCE(MAX(attempt_number),0)+1 FROM runs WHERE work_order_id=?',(identifier,)).fetchone()[0]
            run_id = f'run:{identifier}:{attempt}'
            actual_worker = worker or order['worker']
            started = utcnow()
            self.db.execute('INSERT INTO runs(id,work_order_id,attempt_number,worker,harness,runtime_identity,status,started_at) VALUES(?,?,?,?,?,?,?,?)',(run_id,identifier,attempt,actual_worker,harness,runtime,'running',started))
            metadata = dict(json.loads(order['metadata_json']))
            metadata['ownerApproved'] = bool(owner_approved)
            self.db.execute('UPDATE work_orders SET status=?,worker=?,started_at=?,owner_approved=?,metadata_json=? WHERE id=?',('running',actual_worker,started,int(bool(owner_approved)),j(metadata),identifier))
            self._run_event(run_id,'started','Run started',actual_worker,{'attempt':attempt,'runtime':runtime,'policy':evaluation})
            self._audit(actual_worker,'run-started',identifier,'Policy, dependency, ownership, and worker-limit checks passed',{'runId':run_id})
            self.db.execute('COMMIT')
            return {'runId':run_id,'attempt':attempt,'status':'running'}
        except Exception:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise

    def submit_for_review(self, identifier, actor):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            order = self._order(identifier)
            if order['status'] != 'running':
                raise ValueError('Only running work can enter verification')
            run = self.db.execute("SELECT * FROM runs WHERE work_order_id=? AND status='running'",(identifier,)).fetchone()
            if run is None:
                raise ValueError('No active running attempt')
            self.db.execute("UPDATE work_orders SET status='verification' WHERE id=?",(identifier,))
            self.db.execute("UPDATE runs SET status='verification' WHERE id=?",(run['id'],))
            self._run_event(run['id'],'verification','Submitted for independent verification',actor)
            self._audit(actor,'verification-started',identifier,'Explicit transition')
            self.db.execute('COMMIT')
            return {'runId':run['id'],'status':'verification'}
        except Exception:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise

    def complete(self, identifier, evidence, test_results, reviewer_identity, independence=None):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            order = self._order(identifier)
            if order['status'] != 'verification':
                raise ValueError('Work must be in verification before completion')
            if reviewer_identity == order['worker']:
                raise ValueError('A worker cannot independently review its own output')
            acceptance = json.loads(order['acceptance_tests_json'])
            if not isinstance(test_results,dict) or any(result is not True for result in test_results.values()):
                raise ValueError('Every supplied test result must be exactly true')
            if any(test_results.get(test) is not True for test in acceptance):
                raise ValueError('Every acceptance test must be present and passing')
            required = json.loads(order['required_evidence_json'])
            run = self.db.execute("SELECT * FROM runs WHERE work_order_id=? AND status='verification' ORDER BY attempt_number DESC LIMIT 1",(identifier,)).fetchone()
            if run is None:
                raise ValueError('No verification attempt exists')
            for name in required:
                value = evidence.get(name) if isinstance(evidence,dict) else None
                if not isinstance(value,str) or not value.strip():
                    raise ValueError(f'Missing evidence path: {name}')
                path = Path(value).resolve()
                if not path.is_absolute() or str(path) != value:
                    raise ValueError(f'Evidence path is not resolved absolute: {value}')
                if not path.is_file() or path.stat().st_size <= 0:
                    raise ValueError(f'Evidence missing or empty: {path}')
                checksum = sha256_file(path)
                artifact_id = hashlib.sha256(f'{order["worker"]}|{path}|{name}'.encode()).hexdigest()
                metadata = {'workOrderId':identifier,'evidenceName':name,'controllerProduced':order['worker']=='pablo'}
                self.db.execute('INSERT INTO artifacts(id,absolute_path,sha256,byte_count,producer,artifact_type,verification_state,created_at,verified_at,metadata_json) VALUES(?,?,?,?,?,?,?,?,?,?)',(artifact_id,str(path),checksum,path.stat().st_size,order['worker'],name,'verified',utcnow(),utcnow(),j(metadata)))
            review_id = f'review:{run["id"]}:{reviewer_identity}'
            self.db.execute('INSERT INTO reviews(id,target_type,target_id,reviewer_identity,independence_json,verdict,findings_json,artifact_evidence_json,created_at) VALUES(?,?,?,?,?,?,?,?,?)',(review_id,'run',run['id'],reviewer_identity,j(independence or {'independent':True}),'PASS','[]',j(required),utcnow()))
            completed = utcnow()
            self.db.execute('UPDATE work_orders SET status=?,completed_at=? WHERE id=?',('completed',completed,identifier))
            self.db.execute('UPDATE runs SET status=?,ended_at=? WHERE id=?',('completed',completed,run['id']))
            self._run_event(run['id'],'completed','Evidence and independent review accepted',reviewer_identity)
            self._audit(reviewer_identity,'work-order-completed',identifier,'All artifacts and acceptance tests passed',{'runId':run['id']})
            self.db.execute('COMMIT')
            return {'status':'completed','runId':run['id'],'reviewId':review_id}
        except Exception:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise

    def fail(self, identifier, actor, category, reason):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            order = self._order(identifier)
            if order['status'] not in {'running','waiting','verification','blocked','ready'}:
                raise ValueError(f'Cannot fail from {order["status"]}')
            run = self.db.execute("SELECT * FROM runs WHERE work_order_id=? AND status IN ('running','waiting','verification') ORDER BY attempt_number DESC LIMIT 1",(identifier,)).fetchone()
            self.db.execute("UPDATE work_orders SET status='failed' WHERE id=?",(identifier,))
            if run:
                self.db.execute("UPDATE runs SET status='failed',ended_at=?,failure_category=? WHERE id=?",(utcnow(),category,run['id']))
                self._run_event(run['id'],'failed',reason,actor,{'category':category})
            self._audit(actor,'work-order-failed',identifier,reason,{'category':category})
            self.db.execute('COMMIT')
        except Exception:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise

    def import_legacy(self, legacy_path: Path):
        from atlas_control_plane import preview_legacy
        legacy_path = Path(legacy_path)
        preview = preview_legacy(legacy_path)
        if preview['errors']:
            raise ValueError(f'Legacy preview contains {len(preview["errors"])} errors')
        source = preview['source']
        self.db.execute('BEGIN IMMEDIATE')
        try:
            self.db.execute('INSERT OR IGNORE INTO projects(id,name,repository_workspace,status,created_at,updated_at,metadata_json) VALUES(?,?,?,?,?,?,?)',('legacy-atlas','Legacy ATLAS','C:/ATLAS','ready',utcnow(),utcnow(),j({'migrationSource':source})))
            self.db.execute('INSERT OR IGNORE INTO objectives(id,project_id,owner_objective,desired_outcome,scope,authority,status,created_at,updated_at,metadata_json) VALUES(?,?,?,?,?,?,?,?,?,?)',('legacy-objective','legacy-atlas','Preserve legacy work','Historical continuity','Legacy migration','legacy','completed',utcnow(),utcnow(),j({'source':source})))
            imported = 0
            skipped_existing = 0
            for raw in preview['records']:
                identifier = raw['id']
                if self.db.execute('SELECT 1 FROM work_orders WHERE id=?',(identifier,)).fetchone():
                    skipped_existing += 1
                    continue
                order = dict(raw)
                order['status'] = order.pop('originalStatus')
                self.create_work_order(order, manage_transaction=False)
                imported += 1
                metadata = dict(json.loads(self._order(identifier)['metadata_json']))
                metadata.update({'recordFingerprint':raw['recordFingerprint'],'originalTimestamps':{k:raw.get(k) for k in ('registeredAt','startedAt','completedAt')},'blockHistory':raw.get('blockHistory',[])})
                self.db.execute('UPDATE work_orders SET registered_at=?,started_at=?,completed_at=?,metadata_json=? WHERE id=?',(raw.get('registeredAt',utcnow()),raw.get('startedAt'),raw.get('completedAt'),j(metadata),identifier))
                attempt = 1
                run_id = f'legacy:{identifier}:1'
                self.db.execute('INSERT OR IGNORE INTO runs(id,work_order_id,attempt_number,worker,harness,runtime_identity,status,started_at,ended_at,failure_category,resume_metadata_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(run_id,identifier,attempt,raw['worker'],'legacy-json','legacy',order['canonicalStatus'],raw.get('startedAt'),raw.get('completedAt'),'blocked' if raw.get('block') else None,j({'originalStatus':raw['originalStatus'],'recordFingerprint':raw['recordFingerprint']})))
                for block in raw.get('blockHistory',[]):
                    self.db.execute('INSERT INTO run_events(run_id,event_type,message,actor,timestamp,details_json) VALUES(?,?,?,?,?,?)',(run_id,'blocked',block.get('reason',''),raw.get('owner','legacy'),block.get('recordedAt',utcnow()),j(block)))
                for name, artifact in raw.get('evidence',{}).items():
                    path = Path(artifact['path'])
                    verification = 'verified'
                    if identifier == 'ATLAS2-M0E' and name == 'm0eReport':
                        verification = 'superseded'
                    elif not path.is_file():
                        verification = 'missing'
                    elif path.stat().st_size != artifact['bytes'] or sha256_file(path) != artifact['sha256'].upper():
                        verification = 'review_required'
                    artifact_id = hashlib.sha256(f'{raw["worker"]}|{path}|{name}'.encode()).hexdigest()
                    self.db.execute('INSERT OR IGNORE INTO artifacts(id,absolute_path,sha256,byte_count,producer,artifact_type,verification_state,created_at,verified_at,metadata_json) VALUES(?,?,?,?,?,?,?,?,?,?)',(artifact_id,str(path),artifact['sha256'].upper(),artifact['bytes'],raw['worker'],name,verification,raw.get('completedAt',utcnow()),raw.get('completedAt'),j({'workOrderId':identifier,'evidenceName':name,'controllerProduced':raw['worker']=='pablo','recordFingerprint':raw['recordFingerprint'],'supersededBy':'ATLAS2-M0E-REMOTE' if verification=='superseded' else None})))
                self._audit('migration','legacy-record-imported',identifier,'Legacy record mapped without overwriting history',{'recordFingerprint':raw['recordFingerprint'],'source':source})
            self._audit('migration','legacy-snapshot-imported','legacy-atlas','Transactional snapshot import',{'source':source,'records':imported})
            self.db.execute('COMMIT')
            return {'source':source,'records':imported,'skippedExisting':skipped_existing,'status':'completed','database':str(self.database.resolve())}
        except Exception:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise

    def resume_integrity(self):
        changed = []
        for artifact in self.db.execute('SELECT * FROM artifacts'):
            if artifact['verification_state'] == 'superseded':
                continue
            path = Path(artifact['absolute_path'])
            if not path.is_file():
                changed.append({'artifactId':artifact['id'],'issue':'missing','path':str(path)})
                continue
            if path.stat().st_size == 0:
                changed.append({'artifactId':artifact['id'],'issue':'empty','path':str(path)})
                continue
            if path.stat().st_size != artifact['byte_count'] or sha256_file(path) != artifact['sha256'].upper():
                changed.append({'artifactId':artifact['id'],'issue':'changed','path':str(path)})
        for issue in changed:
            self._audit('integrity','evidence-review-required',issue['artifactId'],issue['issue'],issue)
        return {'resumeAllowed':not changed,'evidenceFindings':changed}

    def status(self):
        result = {'database':str(self.database.resolve()),'workOrders':{},'runs':{},'artifacts':{},'auditEvents':self.db.execute('SELECT COUNT(*) FROM audit_events').fetchone()[0]}
        for row in self.db.execute('SELECT status,COUNT(*) AS count FROM work_orders GROUP BY status'):
            result['workOrders'][row['status']] = row['count']
        for row in self.db.execute('SELECT status,COUNT(*) AS count FROM runs GROUP BY status'):
            result['runs'][row['status']] = row['count']
        for row in self.db.execute('SELECT verification_state,COUNT(*) AS count FROM artifacts GROUP BY verification_state'):
            result['artifacts'][row['verification_state']] = row['count']
        result['failedAttempts'] = self.db.execute("SELECT COUNT(*) FROM runs WHERE status='failed'").fetchone()[0]
        result['blockedHistoryEvents'] = self.db.execute("SELECT COUNT(*) FROM run_events WHERE event_type='blocked'").fetchone()[0]
        return result

    def inspect(self, identifier):
        order = self._order(identifier)
        order['dependencies'] = [row['dependency_id'] for row in self.db.execute('SELECT dependency_id FROM work_order_dependencies WHERE work_order_id=?',(identifier,))]
        order['ownedPaths'] = [row['normalized_path'] for row in self.db.execute('SELECT normalized_path FROM work_order_owned_paths WHERE work_order_id=?',(identifier,))]
        return {'workOrder':order,'runs':[dict(row) for row in self.db.execute('SELECT * FROM runs WHERE work_order_id=? ORDER BY attempt_number',(identifier,))],'artifacts':[dict(row) for row in self.db.execute("SELECT * FROM artifacts WHERE metadata_json LIKE ? ORDER BY absolute_path",(f'%"workOrderId": "{identifier}"%',))],'runEvents':[dict(row) for row in self.db.execute('SELECT run_events.* FROM run_events JOIN runs ON runs.id=run_events.run_id WHERE runs.work_order_id=? ORDER BY run_events.id',(identifier,))]}

    def integrity(self):
        integrity = self.db.execute('PRAGMA integrity_check').fetchall()
        foreign_keys = self.db.execute('PRAGMA foreign_key_check').fetchall()
        resume = self.resume_integrity()
        integrity_tuples = [tuple(row) for row in integrity]
        return {'integrityCheck':integrity_tuples,'foreignKeyViolations':[tuple(row) for row in foreign_keys],'passed':integrity_tuples==[('ok',)] and not foreign_keys,'resume':resume,'status':self.status()}

    def export(self):
        tables = ('projects','objectives','work_orders','work_order_dependencies','work_order_owned_paths','teams','runs','run_events','artifacts','approvals','reviews','cost_records','lessons','audit_events','schema_migrations')
        return {'schemaVersion':1,'exportedAt':utcnow(),'database':str(self.database.resolve()),'tables':{table:[dict(row) for row in self.db.execute(f'SELECT * FROM {table}')] for table in tables},'status':self.status()}
