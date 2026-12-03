"""ATLAS2 M1 durable control-plane administrative CLI (M1A/M1B).

Uses only Python's standard library and SQLite. Legacy JSON is read-only input.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from datetime import datetime, timezone

def schema_version(schema: Path) -> str:
    prefix = schema.name.split('_',1)[0]
    if prefix not in {'001','002','003','004','005','006'}:
        raise ValueError(f'Unsupported schema migration: {schema.name}')
    return prefix


STATUS_MAP = {'registered':'ready','in_progress':'running','blocked':'blocked','completed':'completed'}
CANONICAL_STATUSES = {'draft','awaiting_approval','ready','running','waiting','blocked','verification','completed','failed','cancelled'}
REQUIRED_ORDER_FIELDS = ('id','title','problem','targetClassification','actionClass','owner','worker','workspace','role','ownedPaths','acceptanceTests','requiredEvidence','rollback','stopConditions','status')


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            digest.update(chunk)
    return digest.hexdigest().upper()


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(',',':'), ensure_ascii=False)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    os.replace(temporary, path)


def connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(path), timeout=5.0, isolation_level=None)
    try:
        connection.execute('PRAGMA foreign_keys = ON')
        connection.execute('PRAGMA busy_timeout = 5000')
        connection.execute('PRAGMA journal_mode = WAL')
        return connection
    except Exception:
        connection.close()
        raise


def apply_schema(database: Path, schema: Path) -> dict:
    sql = schema.read_bytes()
    checksum = sha256_bytes(sql)
    version = schema_version(schema)
    database.parent.mkdir(parents=True, exist_ok=True)
    connection = connect(database)
    try:
        existing_tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if existing_tables and 'schema_migrations' not in existing_tables:
            raise ValueError('Refusing to overwrite an existing non-control-plane database')
        if 'schema_migrations' in existing_tables:
            row = connection.execute('SELECT checksum FROM schema_migrations WHERE version=?',(version,)).fetchone()
            if row and row[0] != checksum:
                raise ValueError('Refusing to replace a schema migration with a different checksum')
            if version == '002' and 'work_orders' not in existing_tables:
                raise ValueError('Schema 002 requires schema 001 first')
            if version == '003':
                run_columns = {row[1] for row in connection.execute('PRAGMA table_info(runs)')}
                if 'lease_expires_at' not in run_columns:
                    raise ValueError('Schema 003 requires schema 002 first')
            if version == '004' and 'control_state' not in existing_tables:
                raise ValueError('Schema 004 requires schema 003 first')
            if version == '005' and 'team_activations' not in existing_tables:
                raise ValueError('Schema 005 requires schema 004 first')
            if version == '006' and 'routing_decisions' not in existing_tables:
                raise ValueError('Schema 006 requires schema 005 first')
        history = canonical({'source':str(schema.resolve())}).replace("'","''")
        script = "BEGIN IMMEDIATE;\n" + sql.decode('utf-8') + (
            "\nINSERT OR IGNORE INTO schema_migrations(version,checksum,applied_at,history_json) "
            f"VALUES('{version}','{checksum}','{now()}','{history}');\n"
        )
        connection.executescript(script)
        integrity = connection.execute('PRAGMA integrity_check').fetchall()
        foreign_keys = connection.execute('PRAGMA foreign_key_check').fetchall()
        if integrity != [('ok',)] or foreign_keys:
            raise ValueError('Schema integrity validation failed')
        connection.execute('COMMIT')
        return {'database':str(database.resolve()),'schema':str(schema.resolve()),'version':version,'checksum':checksum,'integrity':'ok','foreignKeyViolations':len(foreign_keys)}
    except Exception:
        if connection.in_transaction:
            connection.execute('ROLLBACK')
        raise
    finally:
        connection.close()


def evidence_findings(order: dict) -> list[dict]:
    findings = []
    evidence = order.get('evidence', {})
    if not isinstance(evidence, dict):
        return [{'severity':'error','kind':'invalid-evidence-container','workOrderId':order.get('id')}]
    for name, artifact in evidence.items():
        if not isinstance(artifact, dict):
            findings.append({'severity':'error','kind':'invalid-evidence-entry','workOrderId':order.get('id'),'artifact':name})
            continue
        raw_path = artifact.get('path','')
        expected_hash = str(artifact.get('sha256','')).upper()
        expected_bytes = artifact.get('bytes')
        path = Path(raw_path)
        if not path.is_absolute():
            findings.append({'severity':'error','kind':'non-absolute-evidence-path','workOrderId':order.get('id'),'artifact':name,'path':raw_path})
            continue
        if not path.is_file():
            findings.append({'severity':'warning','kind':'missing-evidence','workOrderId':order.get('id'),'artifact':name,'path':raw_path})
            continue
        actual_bytes = path.stat().st_size
        if actual_bytes == 0 or actual_bytes != expected_bytes:
            findings.append({'severity':'warning','kind':'evidence-byte-mismatch','workOrderId':order.get('id'),'artifact':name,'path':raw_path,'expectedBytes':expected_bytes,'actualBytes':actual_bytes})
            continue
        actual_hash = sha256_file(path)
        if actual_hash != expected_hash:
            findings.append({'severity':'warning','kind':'evidence-hash-mismatch','workOrderId':order.get('id'),'artifact':name,'path':raw_path,'expectedSha256':expected_hash,'actualSha256':actual_hash})
    return findings


def preview_legacy(legacy: Path, preflight: Path | None = None) -> dict:
    raw = legacy.read_bytes()
    result = {
        'previewVersion':1,'generatedAt':now(),'mode':'non-writing-preview',
        'source':{'path':str(legacy.resolve()),'bytes':len(raw),'sha256':sha256_bytes(raw)},
        'statusMappings':STATUS_MAP,'counts':{},'records':[],'warnings':[],'errors':[],
        'importStrategy':'Deterministic fingerprints and one transaction per explicit snapshot; repeat import must not duplicate records.'
    }
    if preflight is not None:
        if preflight.is_file():
            old = preflight.read_bytes()
            result['preflightComparison'] = {
                'path':str(preflight.resolve()),'bytes':len(old),'sha256':sha256_bytes(old),
                'note':'The preflight snapshot and current source are distinct; the live source may include subsequently registered M1 work.'
            }
        else:
            result['preflightComparison'] = {'path':str(preflight),'exists':False}
    try:
        state = json.loads(raw.decode('utf-8-sig'))
    except (UnicodeError,json.JSONDecodeError) as exc:
        result['errors'].append({'severity':'error','kind':'malformed-json','message':str(exc)})
        return result
    if not isinstance(state,dict) or state.get('schemaVersion') != 1 or not isinstance(state.get('workOrders'),dict):
        result['errors'].append({'severity':'error','kind':'unsupported-legacy-structure','expected':'schemaVersion=1 and workOrders object'})
        return result
    orders = state['workOrders']
    result['counts']['workOrders'] = len(orders)
    result['counts']['legacyStatuses'] = {}
    result['counts']['canonicalStatuses'] = {}
    result['counts']['roles'] = {}
    result['counts']['dependencies'] = 0
    result['counts']['evidenceArtifacts'] = 0
    identifiers = set(orders)
    for key, order in orders.items():
        if not isinstance(order,dict):
            result['errors'].append({'severity':'error','kind':'invalid-work-order','workOrderId':key})
            continue
        identifier = order.get('id',key)
        for field in REQUIRED_ORDER_FIELDS:
            if field not in order:
                result['errors'].append({'severity':'error','kind':'missing-required-field','workOrderId':identifier,'field':field})
        if identifier != key:
            result['errors'].append({'severity':'error','kind':'work-order-key-mismatch','workOrderId':key,'recordId':identifier})
        legacy_status = order.get('status')
        canonical_status = STATUS_MAP.get(legacy_status)
        if canonical_status is None:
            result['errors'].append({'severity':'error','kind':'unsupported-status','workOrderId':identifier,'status':legacy_status})
            continue
        result['counts']['legacyStatuses'][legacy_status] = result['counts']['legacyStatuses'].get(legacy_status,0)+1
        result['counts']['canonicalStatuses'][canonical_status] = result['counts']['canonicalStatuses'].get(canonical_status,0)+1
        role = order.get('role','implementer')
        result['counts']['roles'][role] = result['counts']['roles'].get(role,0)+1
        dependencies = order.get('dependencies',[])
        result['counts']['dependencies'] += len(dependencies) if isinstance(dependencies,list) else 0
        if not isinstance(dependencies,list):
            result['errors'].append({'severity':'error','kind':'invalid-dependencies','workOrderId':identifier})
            dependencies = []
        for dependency in dependencies:
            if dependency not in identifiers:
                result['errors'].append({'severity':'error','kind':'unknown-dependency','workOrderId':identifier,'dependency':dependency})
        evidence = order.get('evidence',{})
        if isinstance(evidence,dict):
            result['counts']['evidenceArtifacts'] += len(evidence)
        findings = evidence_findings(order)
        result['warnings'].extend(x for x in findings if x['severity']=='warning')
        result['errors'].extend(x for x in findings if x['severity']=='error')
        mapped = dict(order)
        mapped['originalStatus'] = legacy_status
        mapped['canonicalStatus'] = canonical_status
        mapped['recordFingerprint'] = sha256_bytes(canonical(order).encode('utf-8'))
        result['records'].append(mapped)
    result['counts']['warnings'] = len(result['warnings'])
    result['counts']['errors'] = len(result['errors'])
    result['previewFingerprint'] = sha256_bytes(canonical(result['records']).encode('utf-8'))
    return result


def main(argv=None) -> int:
    from control_plane_service import ControlPlaneService
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command',required=True)
    schema_parser = sub.add_parser('apply-schema')
    schema_parser.add_argument('--db',type=Path,required=True)
    schema_parser.add_argument('--schema',type=Path,required=True)
    preview_parser = sub.add_parser('preview')
    preview_parser.add_argument('--legacy',type=Path,required=True)
    preview_parser.add_argument('--preflight',type=Path)
    preview_parser.add_argument('--output',type=Path,required=True)
    import_parser = sub.add_parser('import')
    import_parser.add_argument('--db',type=Path,required=True)
    import_parser.add_argument('--legacy',type=Path,required=True)
    import_parser.add_argument('--output',type=Path)
    for name in ('status','integrity','export'):
        command = sub.add_parser(name)
        command.add_argument('--db',type=Path,required=True)
        if name == 'integrity':
            command.add_argument('--output',type=Path)
        if name == 'export':
            command.add_argument('--output',type=Path,required=True)
    inspect_parser = sub.add_parser('inspect')
    inspect_parser.add_argument('--db',type=Path,required=True)
    inspect_parser.add_argument('--id',required=True)
    start_parser = sub.add_parser('start')
    start_parser.add_argument('--db',type=Path,required=True)
    start_parser.add_argument('--id',required=True)
    start_parser.add_argument('--worker')
    start_parser.add_argument('--harness',default='openclaw')
    start_parser.add_argument('--runtime')
    start_parser.add_argument('--owner-approved',action='store_true')
    review_parser = sub.add_parser('submit-for-review')
    review_parser.add_argument('--db',type=Path,required=True)
    review_parser.add_argument('--id',required=True)
    review_parser.add_argument('--actor',required=True)
    complete_parser = sub.add_parser('complete')
    complete_parser.add_argument('--db',type=Path,required=True)
    complete_parser.add_argument('--id',required=True)
    complete_parser.add_argument('--reviewer',required=True)
    complete_parser.add_argument('--evidence',required=True,help='JSON object or @file')
    complete_parser.add_argument('--tests',required=True,help='JSON object or @file')
    claim_parser = sub.add_parser('claim')
    claim_parser.add_argument('--db',type=Path,required=True)
    claim_parser.add_argument('--id',required=True)
    claim_parser.add_argument('--worker',required=True)
    claim_parser.add_argument('--harness',default='openclaw')
    claim_parser.add_argument('--runtime')
    claim_parser.add_argument('--owner-approved',action='store_true')
    claim_parser.add_argument('--lease-seconds',type=int,default=300)
    claim_parser.add_argument('--max-attempts',type=int,default=3)
    heartbeat_parser = sub.add_parser('heartbeat')
    heartbeat_parser.add_argument('--db',type=Path,required=True)
    heartbeat_parser.add_argument('--run',required=True)
    heartbeat_parser.add_argument('--actor',required=True)
    heartbeat_parser.add_argument('--lease-seconds',type=int,default=300)
    retry_parser = sub.add_parser('retry')
    retry_parser.add_argument('--db',type=Path,required=True)
    retry_parser.add_argument('--run',required=True)
    retry_parser.add_argument('--actor',required=True)
    retry_parser.add_argument('--owner-approved',action='store_true')
    retry_parser.add_argument('--lease-seconds',type=int,default=300)
    cancel_parser = sub.add_parser('cancel')
    cancel_parser.add_argument('--db',type=Path,required=True)
    cancel_parser.add_argument('--run',required=True)
    cancel_parser.add_argument('--actor',required=True)
    cancel_parser.add_argument('--reason',required=True)
    recover_parser = sub.add_parser('recover')
    recover_parser.add_argument('--db',type=Path,required=True)
    recover_parser.add_argument('--now')
    args = parser.parse_args(argv)
    try:
        if args.command == 'apply-schema':
            result = apply_schema(args.db,args.schema)
        elif args.command == 'preview':
            result = preview_legacy(args.legacy,args.preflight)
            write_json(args.output,result)
        else:
            service = ControlPlaneService(args.db)
            try:
                if args.command == 'import':
                    result = service.import_legacy(args.legacy)
                    if args.output:
                        write_json(args.output,result)
                elif args.command == 'status':
                    result = service.status()
                elif args.command == 'integrity':
                    result = service.integrity()
                    if args.output:
                        write_json(args.output,result)
                elif args.command == 'inspect':
                    result = service.inspect(args.id)
                elif args.command == 'export':
                    result = service.export()
                    write_json(args.output,result)
                elif args.command == 'start':
                    result = service.start(args.id,args.worker,args.harness,args.runtime,args.owner_approved)
                elif args.command == 'submit-for-review':
                    result = service.submit_for_review(args.id,args.actor)
                elif args.command == 'claim':
                    result = service.claim(args.id,args.worker,args.harness,args.runtime,args.owner_approved,args.lease_seconds,args.max_attempts)
                elif args.command == 'heartbeat':
                    result = service.heartbeat(args.run,args.actor,args.lease_seconds)
                elif args.command == 'retry':
                    result = service.retry(args.run,args.actor,args.owner_approved,args.lease_seconds)
                elif args.command == 'cancel':
                    result = service.cancel(args.run,args.actor,args.reason)
                elif args.command == 'recover':
                    result = service.recover_stale(args.now)
                else:
                    load = lambda value: json.loads(Path(value[1:]).read_text(encoding='utf-8-sig') if value.startswith('@') else value)
                    result = service.complete(args.id,load(args.evidence),load(args.tests),args.reviewer)
            finally:
                service.close()
        print(json.dumps(result,indent=2,ensure_ascii=False))
        return 2 if result.get('errors') else 0
    except (OSError,ValueError,PermissionError,sqlite3.Error) as exc:
        print(json.dumps({'error':str(exc)},indent=2))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
