"""ATLAS2 M6 sandbox-only M4 team activation.

Provider execution uses already-configured local harnesses. Each M2 attempt
records one immutable primary-route decision; no fallback is ever executed.
All execution targets, worktrees, commits, and evidence stay in one sandbox Git
repository with no remote.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path

from atlas_team_routing import load_json, validate_team_templates
from control_plane_service import CONTROL_OWNER, ControlPlaneService, utcnow, valid_request_id

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATES = ROOT/'config'/'atlas2'/'team-templates.json'
DEFAULT_ROUTING = ROOT/'config'/'atlas2'/'model-routing.json'
DEFAULT_SANDBOX = Path(r'C:\ATLAS\sandbox-repo')
ALLOWED_OUTPUTS = ('src/','tests/','docs/','artifacts/')
SAFE_RUN_ID = re.compile(r'[^A-Za-z0-9_.-]+')


def clean(value, limit=2000):
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]','',str(value or ''))
    text = re.sub(r'(?i)(api[_-]?key|token|secret|password)(\s*[:=]\s*)\S+',r'\1\2[redacted]',text)
    return text[:limit]


class ActivationError(RuntimeError):
    pass


class ProviderExecutionError(ActivationError):
    def __init__(self, message, category='invalid_output', retryable=False, status=None, injected=False):
        super().__init__(message)
        self.category = category
        self.retryable = bool(retryable)
        self.status = status
        self.injected = bool(injected)


def injected_provider_error(kind):
    if kind == 'rate_limit':
        return ProviderExecutionError('Synthetic rate-limit failure','rate_limit',True,429,True)
    if kind == 'provider_5xx':
        return ProviderExecutionError('Synthetic provider 5xx failure','provider_5xx',True,502,True)
    if kind == 'timeout':
        return ProviderExecutionError('Synthetic provider timeout','timeout',True,None,True)
    if kind == 'hard_quota':
        return ProviderExecutionError('Synthetic insufficient_quota hard wall','hard_quota',False,429,True)
    raise ValueError('Unknown injected failure kind')


class FaultInjectingProvider:
    def __init__(self, delegate, failures=None):
        self.delegate = delegate
        self.failures = {key:list(value) for key,value in (failures or {}).items()}

    def execute(self, route, prompt, worktree, run_id, timeout=240):
        pending = self.failures.get(route['id'])
        if pending:
            error = pending.pop(0)
            if isinstance(error,ProviderExecutionError):
                error.injected = True
                raise error
            raise injected_provider_error(error)
        return self.delegate.execute(route,prompt,worktree,run_id,timeout)


class SandboxGit:
    def __init__(self, repository: Path):
        self.repository = Path(repository).resolve()
        folded = str(self.repository).casefold()
        if any(forbidden in folded for forbidden in ('clearcoat','fieldvault')) or self.repository == ROOT or ROOT in self.repository.parents:
            raise ValueError('Team execution requires an independent sandbox repository')
        if not (self.repository/'.git').exists():
            raise ValueError('Sandbox repository is not a Git worktree')
        remotes = self._run(['remote'])[0].strip()
        if remotes:
            raise ValueError('Sandbox repository must not have remotes')

    def _run(self, arguments, cwd=None, check=True):
        result = subprocess.run(['git','-C',str(cwd or self.repository),*arguments],capture_output=True,text=True,timeout=60)
        if check and result.returncode != 0:
            raise ActivationError(clean(result.stderr or result.stdout,500))
        return result.stdout,result.stderr,result.returncode

    def worktree(self, branch, path, base_branch):
        if not re.fullmatch(r'team/[a-z0-9][a-z0-9_./-]+',branch) or '..' in branch:
            raise ValueError('Unsafe team branch')
        path = Path(path).resolve()
        root = (self.repository/'.worktrees').resolve()
        if path != root and root not in path.parents:
            raise ValueError('Team worktree escapes sandbox')
        if path.exists():
            if not (path/'.git').exists():
                raise ActivationError('Existing team worktree is invalid')
            current = self._run(['branch','--show-current'],path)[0].strip()
            if current != branch:
                raise ActivationError('Existing team worktree is on the wrong branch')
        else:
            path.parent.mkdir(parents=True,exist_ok=True)
            self._run(['worktree','add','-b',branch,str(path),base_branch])
        return path

    def tests(self, worktree):
        result = subprocess.run(['python','-B','-m','unittest','discover','-s','tests','-v'],cwd=worktree,capture_output=True,text=True,timeout=90)
        if result.returncode != 0:
            raise ProviderExecutionError('Synthetic tests failed: '+clean(result.stderr or result.stdout,500))
        return clean(result.stderr or result.stdout,1000)

    def commit(self, worktree, message):
        status = self._run(['status','--porcelain'],worktree)[0]
        changed = []
        for line in status.splitlines():
            if not line.strip():
                continue
            path = line[3:].replace('\\','/')
            if ' -> ' in path:
                path = path.split(' -> ',1)[1]
            path = path.strip('"')
            if not path.startswith(ALLOWED_OUTPUTS):
                raise ActivationError(f'Provider changed a forbidden path: {path}')
            changed.append(path)
        if not changed:
            raise ProviderExecutionError('Provider produced no committable evidence')
        self._run(['add','--','src','tests','docs','artifacts'],worktree)
        self._run(['commit','-m',clean(message,160)],worktree)
        commit = self._run(['rev-parse','HEAD'],worktree)[0].strip()
        return commit,changed


@dataclass
class ProviderResult:
    text: str


class CliProviderExecutor:
    """Direct Bifrost adapters for the M4 primary routes.

    Existing Bifrost virtual-key and Codex OpenAI credentials are used only in
    memory. No credential is logged, written to the repository, or changed.
    """
    HARNESSES = {'codex-gpt-6-luna':'bifrost-responses','opencode-mistral-large-4':'bifrost-chat','openclaw-nemotron':'bifrost-chat','hermes-minimax-m3-1-flash':'bifrost-chat','ollama-qwen3-5-9b':'ollama'}
    CHAT_MODELS = {
        'opencode-mistral-large-4':'mistralai/mistral-large-4-1t-a52b',
        'openclaw-nemotron':'nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b',
        'hermes-minimax-m3-1-flash':'minimaxai/minimax-m3.1-flash',
    }

    def _headers(self, route_id):
        import os
        headers = {'Content-Type':'application/json','x-bf-vk':os.environ['BIFROST_VK']}
        if route_id == 'codex-gpt-6-luna':
            auth_path = Path(os.environ.get('CODEX_HOME',str(Path.home()/'.codex'))) / 'auth.json'
            auth = json.loads(auth_path.read_text(encoding='utf-8-sig'))
            headers['Authorization'] = 'Bearer '+auth['tokens']['access_token']
        return headers

    def _call(self, route, prompt, timeout):
        import urllib.error
        import urllib.request
        if route['id'] == 'codex-gpt-6-luna':
            endpoint = 'http://127.0.0.1:8085/v1/responses'
            payload = {
                'model':'gpt-6-luna',
                'instructions':'You are a synthetic coding team member. Return only the requested JSON object, with no Markdown or commentary.',
                'input':[{'role':'user','content':[{'type':'input_text','text':prompt}]}],
                'stream':True,'store':False,'max_output_tokens':4096,
            }
        elif route['id'] in self.CHAT_MODELS:
            endpoint = 'http://127.0.0.1:8085/v1/chat/completions'
            payload = {
                'model':self.CHAT_MODELS[route['id']],
                'messages':[
                    {'role':'system','content':'You are a synthetic coding team member. Return only the requested JSON object, with no Markdown or commentary.'},
                    {'role':'user','content':prompt},
                ],
                'stream':True,'max_tokens':4096,'temperature':0.1,
            }
        else:
            raise ProviderExecutionError('No M6 primary-route adapter for '+route['id'])
        request = urllib.request.Request(endpoint,data=json.dumps(payload).encode(),headers=self._headers(route['id']),method='POST')
        chunks = []
        completed = False
        try:
            with urllib.request.urlopen(request,timeout=timeout) as response:
                for raw in response:
                    line = raw.decode('utf-8','replace').strip()
                    if not line.startswith('data:'):
                        continue
                    data = line[5:].strip()
                    if data == '[DONE]':
                        completed = True
                        break
                    try:
                        event = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    event_type = event.get('type','')
                    if event_type in {'response.failed','response.incomplete','error'}:
                        raise ProviderExecutionError('Provider stream failed: '+clean(event,500))
                    if event_type == 'response.output_text.delta':
                        chunks.append(event.get('delta',''))
                    elif event_type == 'response.completed':
                        if event.get('response',{}).get('error'):
                            raise ProviderExecutionError('Provider response failed')
                        completed = True
                        break
                    choices = event.get('choices') or []
                    if choices:
                        delta = choices[0].get('delta',{}).get('content')
                        if delta:
                            chunks.append(delta)
                        message = choices[0].get('message',{}).get('content')
                        if message and not chunks:
                            chunks.append(message)
                        if choices[0].get('finish_reason') is not None:
                            completed = True
                            break
        except urllib.error.HTTPError as exc:
            body = clean(exc.read().decode('utf-8','replace'),700)
            lowered = body.casefold()
            hard_terms = ('insufficient_quota','credit balance','billing','payment required','permission denied','invalid_api_key','account disabled','unauthorized')
            if exc.code in {401,403} or any(term in lowered for term in hard_terms):
                category,retryable = 'hard_quota',False
            elif exc.code == 408:
                category,retryable = 'timeout',True
            elif exc.code == 429:
                category,retryable = 'rate_limit',True
            elif 500 <= exc.code <= 599:
                category,retryable = 'provider_5xx',True
            else:
                category,retryable = 'hard_wall',False
            raise ProviderExecutionError(f'Provider HTTP {exc.code}: '+body,category,retryable,exc.code) from exc
        except (urllib.error.URLError,TimeoutError,OSError) as exc:
            raise ProviderExecutionError('Provider transport failed: '+clean(exc,300),'timeout',True) from exc
        if not completed:
            raise ProviderExecutionError('Provider terminal event was not observed','timeout',True)
        text = clean(''.join(chunks),32000)
        if not text:
            raise ProviderExecutionError('Provider returned no final response','timeout',True)
        return text

    def _structured(self, text):
        candidate = text.strip()
        if candidate.startswith('```'):
            candidate = re.sub(r'^```(?:json)?\s*','',candidate)
            candidate = re.sub(r'\s*```$','',candidate)
        start = candidate.find('{')
        end = candidate.rfind('}')
        if start < 0 or end <= start:
            raise ProviderExecutionError('Provider did not return a JSON object')
        try:
            result = json.loads(candidate[start:end+1])
        except json.JSONDecodeError as exc:
            raise ProviderExecutionError('Provider returned malformed JSON') from exc
        if not isinstance(result,dict):
            raise ProviderExecutionError('Provider JSON result is not an object')
        return result

    def _snapshot(self, worktree):
        snapshot = {}
        for relative in ('src/team_math.py','tests/test_team_math.py','docs/research.md'):
            path = worktree/relative
            if path.is_file():
                snapshot[relative] = path.read_text(encoding='utf-8-sig')[:16000]
        return json.dumps(snapshot,ensure_ascii=False)

    def execute(self, route, prompt, worktree, run_id, timeout=240):
        review = 'Review the current branch changes' in prompt
        research = 'docs/research.md' in prompt and not review
        if review:
            schema = '{"verdict":"PASS or CHANGES_REQUESTED","summary":"concise evidence"}'
        elif research:
            schema = '{"files":[{"path":"docs/research.md","content":"complete updated research document"}],"summary":"concise completion"}'
        else:
            schema = '{"files":[{"path":"src/team_math.py","content":"complete updated module"},{"path":"tests/test_team_math.py","content":"complete updated unittest module"}],"summary":"concise completion"}'
        augmented = prompt+'\nCurrent sandbox files (read-only context):\n'+self._snapshot(worktree)+'\nReturn exactly one JSON object with this shape: '+schema
        result = self._structured(self._call(route,augmented,timeout))
        if review:
            verdict = result.get('verdict')
            if verdict not in {'PASS','CHANGES_REQUESTED'}:
                raise ProviderExecutionError('Provider review verdict is missing or invalid')
            findings = result.get('findings',[])
            if not isinstance(findings,list):
                raise ProviderExecutionError('Provider findings are not a list')
            summary = clean(result.get('summary',''),2000)
            response = 'VERDICT: '+verdict+'\n'+summary+'\n'+'\n'.join(clean(item,500) for item in findings)
            (worktree/'artifacts'/'review.md').write_text(response,encoding='utf-8')
            return ProviderResult(response)
        files = result.get('files')
        if not isinstance(files,list) or not files:
            raise ProviderExecutionError('Provider returned no files')
        expected = {'docs/research.md'} if research else {'src/team_math.py','tests/test_team_math.py'}
        if {item.get('path') for item in files if isinstance(item,dict)} != expected:
            raise ProviderExecutionError('Provider returned an unexpected file set')
        for item in files:
            if not isinstance(item.get('content'),str) or not item['content'].strip():
                raise ProviderExecutionError('Provider returned empty file content')
            (worktree/item['path']).write_text(item['content'],encoding='utf-8')
        return ProviderResult(clean(result.get('summary') or 'Provider completed the synthetic task.',4000))


class Heartbeat:
    def __init__(self, database, run_id, worker, interval=30):
        self.database = database
        self.run_id = run_id
        self.worker = worker
        self.interval = interval
        self.stop_event = threading.Event()
        self.errors = []
        self.thread = threading.Thread(target=self._run,daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def _run(self):
        while not self.stop_event.wait(self.interval):
            service = ControlPlaneService(self.database)
            try:
                service.heartbeat(self.run_id,self.worker,lease_seconds=300)
            except Exception as exc:
                self.errors.append(exc)
                return
            finally:
                service.close()

    def __exit__(self, exc_type, exc, traceback):
        self.stop_event.set()
        self.thread.join(timeout=5)
        if self.errors:
            raise ProviderExecutionError('M2 heartbeat failed') from self.errors[0]


class TeamActivationService:
    def __init__(self, database: Path, sandbox_repo: Path = DEFAULT_SANDBOX,
                 provider=None, templates_path: Path = DEFAULT_TEMPLATES,
                 routing_path: Path = DEFAULT_ROUTING):
        self.database = Path(database).resolve()
        self.service = ControlPlaneService(self.database)
        for table in ('team_activations','team_events','routing_decisions'):
            if not self.service._has_table(table):
                self.service.close()
                raise ValueError('Team activation requires schema 004')
        self.templates = load_json(templates_path)
        self.catalog = load_json(routing_path)
        validate_team_templates(self.templates,self.catalog)
        self.routes = {route['id']:route for route in self.catalog['routes']}
        self.git = SandboxGit(sandbox_repo)
        self.provider = provider or CliProviderExecutor()
        self.route_policies = self._load_route_policies()

    def _load_route_policies(self):
        if not self.service._has_table('team_route_policies'):
            return {}
        policies = {}
        for row in self.service.db.execute('SELECT template_id,member_id,chain_json,updated_by,updated_at FROM team_route_policies ORDER BY updated_at,template_id,member_id'):
            template = next((item for item in self.templates['templates'] if item['id'] == row['template_id']),None)
            member = next((item for item in template['members'] if item['id'] == row['member_id']),None) if template else None
            chain = self._validate_policy_chain(row['chain_json'],template,member)
            policies[(row['template_id'],row['member_id'])] = chain
        return policies

    def _validate_policy_chain(self, raw, template, member):
        if template is None or member is None:
            raise ValueError('Route policy references unknown template or member')
        try:
            chain = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError('Route policy chain is not JSON') from exc
        allowed = member['routes'][:member['maxFallbacks']+1]
        if not isinstance(chain,list) or not chain or len(chain) > len(allowed) or any(item not in allowed for item in chain) or len(set(chain)) != len(chain):
            raise ValueError('Route policy must be a bounded ordered subset of the configured member chain')
        return chain

    def route_chain(self, template_id, member_id):
        template = next((item for item in self.templates['templates'] if item['id'] == template_id),None)
        member = next((item for item in template['members'] if item['id'] == member_id),None) if template else None
        if template is None or member is None:
            raise ValueError('Unknown template member')
        default = member['routes'][:member['maxFallbacks']+1]
        return self.route_policies.get((template_id,member_id),default)
        self.git = SandboxGit(sandbox_repo)
        self.provider = provider or CliProviderExecutor()

    def close(self):
        self.service.close()

    def _activation(self, activation_id):
        row = self.service.db.execute('SELECT * FROM team_activations WHERE id=?',(activation_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown team activation')
        return dict(row)

    def _event(self, key, activation_id, event_type, actor, work_order_id=None, run_id=None, branch=None, commit=None, verdict=None, details=None):
        self.service.db.execute(
            'INSERT OR IGNORE INTO team_events(event_key,activation_id,event_type,actor,work_order_id,run_id,branch_name,commit_sha,verdict,details_json,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
            (key,activation_id,event_type,actor,work_order_id,run_id,branch,commit,verdict,json.dumps(details or {},sort_keys=True),utcnow()),
        )

    def _insert_order(self, activation_id, template, member, revision, dependency, base_branch, feedback='', route_id=None):
        short = activation_id.rsplit('-',1)[-1]
        order_id = f'M6-{short}-r{revision}-{member["id"]}'
        route = self.routes[route_id or member['routes'][0]]
        worktree = self.git.repository/'.worktrees'/activation_id/order_id
        raw = {
            'id':order_id,'title':f'{template["id"]} {member["id"]} revision {revision}',
            'problem':f'Sandbox-only M7 team member execution for {activation_id}; bounded provider fallback only within configured routes.',
            'targetClassification':'disposable-synthetic','actionClass':'routine-local',
            'owner':CONTROL_OWNER,'worker':member['specialist'],'workspace':str(self.git.repository),
            'role':member['role'],'integrationWriter':member['integrationWriter'],
            'ownedPaths':[f'.worktrees/{activation_id}/{order_id}'],
            'dependencies':[dependency] if dependency else [],
            'acceptanceTests':['sandbox-team-evidence'],'requiredEvidence':['teamEvidence'],
            'rollback':'Preserve worktree, branch, commit, run and event history; no reset or deletion.',
            'stopConditions':['Stop on sandbox escape, quota/auth wall, provider failure after bounded chain retries, or independent review rejection beyond bounded revisions.'],
            'activationId':activation_id,'templateId':template['id'],'memberId':member['id'],
            'routeId':route['id'],'routeChain':self.route_chain(template['id'],member['id']),'revision':revision,'baseBranch':base_branch,
            'branch':f'team/{order_id.lower()}','worktree':str(worktree),'feedback':clean(feedback,4000),
            'maxAttempts':template['maxAttempts'],
        }
        self.service.create_work_order(raw,manage_transaction=False)
        return order_id

    def create_activation(self, template_id, request_id, owner=CONTROL_OWNER):
        valid_request_id(request_id)
        if owner != CONTROL_OWNER:
            raise PermissionError('Only the configured gateway owner may activate teams')
        template = next((item for item in self.templates['templates'] if item['id'] == template_id),None)
        if template is None:
            raise ValueError('Unknown M4 team template')
        self.service.db.execute('BEGIN IMMEDIATE')
        try:
            existing = self.service.db.execute('SELECT id FROM team_activations WHERE request_id=?',(request_id,)).fetchone()
            if existing:
                self.service.db.execute('COMMIT')
                result = self.activation_status(existing['id'])
                result['idempotent'] = True
                return result
            activation_id = f'M6-{template_id}-{uuid.uuid4().hex[:12]}'
            member = template['members'][0]
            order_id = self._insert_order(activation_id,template,member,1,None,'main')
            now = utcnow()
            self.service.db.execute(
                'INSERT INTO team_activations(id,request_id,template_id,sandbox_repo,owner,status,revision,max_revisions,next_work_order_id,base_branch,details_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (activation_id,request_id,template_id,str(self.git.repository),owner,'running',1,2,order_id,'main',json.dumps({'implementationBranch':None,'feedback':''}),now,now),
            )
            self._event('activation-created:'+activation_id,activation_id,'activation-created',owner,order_id,details={'templateId':template_id,'sandboxRepo':str(self.git.repository)})
            self.service.db.execute('COMMIT')
            result = self.activation_status(activation_id)
            result['idempotent'] = False
            return result
        except Exception:
            if self.service.db.in_transaction:
                self.service.db.execute('ROLLBACK')
            raise

    def _new_order(self, activation, member, revision, dependency, base_branch, feedback=''):
        template = next(item for item in self.templates['templates'] if item['id'] == activation['template_id'])
        self.service.db.execute('BEGIN IMMEDIATE')
        try:
            order_id = self._insert_order(activation['id'],template,member,revision,dependency,base_branch,feedback)
            details = json.loads(activation['details_json'])
            details['feedback'] = clean(feedback,4000)
            self.service.db.execute('UPDATE team_activations SET status=?,revision=?,next_work_order_id=?,base_branch=?,details_json=?,updated_at=? WHERE id=?',('running',revision,order_id,base_branch,json.dumps(details,sort_keys=True),utcnow(),activation['id']))
            self._event('member-ready:'+order_id,activation['id'],'member-ready',CONTROL_OWNER,order_id,branch=base_branch,details={'memberId':member['id'],'revision':revision})
            self.service.db.execute('COMMIT')
            return order_id
        except Exception:
            if self.service.db.in_transaction:
                self.service.db.execute('ROLLBACK')
            raise

    def _route(self, activation, order, run_id, fallback_index=None):
        metadata = json.loads(self.service._order(order['id'])['metadata_json'])
        existing = self.service.db.execute('SELECT route_id FROM routing_decisions WHERE run_id=?',(run_id,)).fetchone()
        if existing:
            return self.routes[existing['route_id']]
        if fallback_index is not None:
            metadata = dict(metadata)
            metadata['fallbackIndex'] = fallback_index
            metadata['fallbackOfRunId'] = metadata.get('fallbackOfRunId') or run_id.rsplit(':',1)[0]+':'+str(int(run_id.rsplit(':',1)[1])-1)
        chain = metadata.get('routeChain') or self.route_chain(activation['template_id'],metadata['memberId'])
        route_id = chain[min(int(metadata.get('fallbackIndex',0)),len(chain)-1)] if metadata.get('fallbackOfRunId') else chain[0]
        route = self.routes[route_id]
        harness = CliProviderExecutor.HARNESSES[route['id']]
        columns = {row['name'] for row in self.service.db.execute('PRAGMA table_info(routing_decisions)')}
        if {'fallback_of_run_id','fallback_index','fallback_reason','injected_failure'} <= columns:
            insert = 'INSERT INTO routing_decisions(activation_id,run_id,work_order_id,member_id,route_id,gateway,provider,model,harness,fallback_executed,fallback_of_run_id,fallback_index,fallback_reason,injected_failure,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)'
            values = (activation['id'],run_id,order['id'],metadata['memberId'],route['id'],route['gateway'],route['provider'],route['model'],harness,1 if metadata.get('fallbackOfRunId') else 0,metadata.get('fallbackOfRunId'),int(metadata.get('fallbackIndex',0)),metadata.get('fallbackReason'),1 if metadata.get('injectedFailure') else 0,utcnow())
        else:
            insert = 'INSERT INTO routing_decisions(activation_id,run_id,work_order_id,member_id,route_id,gateway,provider,model,harness,fallback_executed,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)'
            values = (activation['id'],run_id,order['id'],metadata['memberId'],route['id'],route['gateway'],route['provider'],route['model'],harness,0,utcnow())
        self.service.db.execute('BEGIN IMMEDIATE')
        try:
            self.service.db.execute(insert,values)
            self._event('route-selected:'+run_id,activation['id'],'route-selected',order['worker'],order['id'],run_id,details={'routeId':route['id'],'provider':route['provider'],'model':route['model'],'harness':harness,'fallbackExecuted':bool(metadata.get('fallbackOfRunId')),'fallbackIndex':metadata.get('fallbackIndex',0),'injectedFailure':bool(metadata.get('injectedFailure'))})
            self.service.db.execute('COMMIT')
            return route
        except Exception:
            if self.service.db.in_transaction:
                self.service.db.execute('ROLLBACK')
            raise

    def _prompt(self, activation, order, attempt):
        metadata = json.loads(order['metadata_json'])
        template_id = activation['template_id']
        member = metadata['memberId']
        if member in {'reviewer','tester'}:
            task = 'Review the current branch changes and synthetic tests. Write only artifacts under artifacts/. Begin your final response with VERDICT: PASS or VERDICT: CHANGES_REQUESTED and provide concise evidence.'
        elif template_id == 'implementation-review':
            task = 'Add a subtract(left, right) function to src/team_math.py and corresponding unittest coverage in tests/test_team_math.py. Keep the existing add function and tests.'
        elif template_id == 'implementation-test':
            task = 'Add a multiply(left, right) function to src/team_math.py and corresponding unittest coverage in tests/test_team_math.py. Keep the existing add function and tests.'
        else:
            task = 'Extend docs/research.md with a short clearly labeled synthetic research note about bounded local team activation. Do not make real-user or production claims.'
        feedback = metadata.get('feedback')
        if feedback:
            task += '\nAddress this independent review feedback without changing unrelated files:\n'+feedback
        if attempt > 1:
            task += '\nThis is a bounded retry after a failed attempt. Inspect existing partial work and finish it without resetting or deleting history.'
        return ('Work only in this assigned synthetic worktree. Modify only src/, tests/, docs/, or artifacts/. '
                'Do not access other repositories, network services, credentials, or remotes. Do not run Git mutations or create agents. '+task)

    def _validate_output(self, activation, order, worktree, response):
        member = json.loads(order['metadata_json'])['memberId']
        if member in {'reviewer','tester'}:
            if not re.match(r'^VERDICT:\s+(PASS|CHANGES_REQUESTED)\b',response):
                raise ProviderExecutionError('Reviewer/tester response has no explicit verdict')
            return response.split(':',1)[1].strip().split()[0]
        if member == 'implementer':
            source = (worktree/'src'/'team_math.py').read_text(encoding='utf-8')
            tests = (worktree/'tests'/'test_team_math.py').read_text(encoding='utf-8')
            expected = 'subtract' if activation['template_id'] == 'implementation-review' else 'multiply'
            if f'def {expected}(' not in source or expected not in tests:
                raise ProviderExecutionError(f'Implementation did not add and test {expected}')
        else:
            research = (worktree/'docs'/'research.md').read_text(encoding='utf-8')
            if len(research) < 250 or 'synthetic' not in research.casefold():
                raise ProviderExecutionError('Research output is missing a substantive synthetic note')
        return None

    def _artifact(self, activation, order, run, route, response, tests):
        metadata = json.loads(order['metadata_json'])
        path = Path(metadata['worktree'])/'artifacts'/(SAFE_RUN_ID.sub('-',run['runId'])+'.json')
        payload = {
            'schemaVersion':1,'activationId':activation['id'],'templateId':activation['template_id'],
            'workOrderId':order['id'],'runId':run['runId'],'attempt':run['attempt'],
            'memberId':metadata['memberId'],'worker':order['worker'],
            'route':{key:route[key] for key in ('id','gateway','provider','model')},
            'fallbackExecuted':bool(run.get('fallbackOfRunId')),'fallbackOfRunId':run.get('fallbackOfRunId'),'fallbackIndex':run.get('fallbackIndex',0),'fallbackReason':run.get('fallbackReason'),'injectedFailure':bool(run.get('injectedFailure')),'response':clean(response,8000),'syntheticTests':tests,
        }
        path.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8')
        return path

    def _complete(self, order, artifact):
        worker = order['worker']
        self.service.submit_for_review(order['id'],worker)
        return self.service.complete(order['id'],{'teamEvidence':str(artifact)},{'sandbox-team-evidence':True},'sandbox-verifier')

    def _finish_activation(self, activation, status, order, run, branch, commit, verdict):
        details = json.loads(activation['details_json'])
        details.setdefault('history',[]).append({'workOrderId':order['id'],'runId':run['runId'],'status':status,'commit':commit,'verdict':verdict})
        self.service.db.execute('BEGIN IMMEDIATE')
        try:
            self.service.db.execute('UPDATE team_activations SET status=?,details_json=?,updated_at=?,completed_at=? WHERE id=?',(status,json.dumps(details,sort_keys=True),utcnow(),utcnow() if status in {'completed','failed'} else None,activation['id']))
            self._event('activation-'+status+':'+activation['id'],activation['id'],'activation-'+status,CONTROL_OWNER,order['id'],run['runId'],branch,commit,verdict)
            self.service.db.execute('COMMIT')
        except Exception:
            if self.service.db.in_transaction:
                self.service.db.execute('ROLLBACK')
            raise

    def _fallback_chain(self, activation, order, run):
        metadata = json.loads(order['metadata_json'])
        chain = metadata.get('routeChain') or self.route_chain(activation['template_id'],metadata['memberId'])
        index = int(metadata.get('fallbackIndex',0)) if run.get('fallbackOfRunId') else 0
        return chain,index

    def _fallback_attempt(self, activation, order, run, exc):
        chain,index = self._fallback_chain(activation,order,run)
        if not isinstance(exc,ProviderExecutionError) or not exc.retryable or exc.category not in {'rate_limit','provider_5xx','timeout'}:
            return None
        if index + 1 >= len(chain):
            return None
        next_index = index + 1
        next_route = self.routes[chain[next_index]]
        previous_route = self.service.db.execute('SELECT route_id FROM routing_decisions WHERE run_id=?',(run['runId'],)).fetchone()
        if previous_route is None:
            raise ValueError('Fallback requires a recorded source route')
        fallback_run = self.service.retry(run['runId'],order['worker'],lease_seconds=300)
        self.service.db.execute('BEGIN IMMEDIATE')
        try:
            self.service.db.execute(
                'INSERT INTO provider_fallbacks(activation_id,run_id,previous_run_id,from_route_id,to_route_id,fallback_index,reason,injected,created_at) VALUES(?,?,?,?,?,?,?,?,?)',
                (activation['id'],fallback_run['runId'],run['runId'],previous_route['route_id'],next_route['id'],next_index,clean(f"{exc.category}: {exc}",500),1 if exc.injected else 0,utcnow()),
            )
            order = self.service._order(order['id'])
            metadata = json.loads(order['metadata_json'])
            metadata.update({'fallbackOfRunId':run['runId'],'fallbackIndex':next_index,'fallbackReason':clean(f'{exc.category}: {exc}',500),'injectedFailure':bool(exc.injected),'routeId':next_route['id']})
            self.service.db.execute('UPDATE work_orders SET metadata_json=? WHERE id=?',(json.dumps(metadata,sort_keys=True),order['id']))
            self._event('provider-fallback:'+fallback_run['runId'],activation['id'],'provider-fallback',order['worker'],order['id'],fallback_run['runId'],details={'fromRouteId':previous_route['route_id'],'toRouteId':next_route['id'],'fallbackIndex':next_index,'reason':metadata['fallbackReason'],'injected':bool(exc.injected)})
            self.service.db.execute('COMMIT')
            return fallback_run
        except Exception:
            if self.service.db.in_transaction:
                self.service.db.execute('ROLLBACK')
            raise

    def _run_current(self, activation, order):
        metadata = json.loads(order['metadata_json'])
        if metadata.get('fallbackOfRunId') and not self.service.db.execute('SELECT 1 FROM runs WHERE work_order_id=? AND status IN (\'running\',\'waiting\',\'verification\')',(order['id'],)).fetchone():
            fallback_exc = ProviderExecutionError(metadata.get('fallbackReason') or 'recorded fallback','rate_limit',True,None,bool(metadata.get('injectedFailure')))
            fallback = self._fallback_attempt(activation,order,{'runId':metadata['fallbackOfRunId'],'fallbackOfRunId':metadata.get('fallbackOfRunId'),'fallbackIndex':metadata.get('fallbackIndex',0)},fallback_exc)
            if fallback is None:
                raise ActivationError('Recorded fallback is no longer executable within its bounded chain')
            order = self.service._order(order['id'])
            metadata = json.loads(order['metadata_json'])
            run = fallback
            attempt = fallback['attempt']
            activation = self._activation(activation['id'])
            route = self._route(activation,order,run['runId'],fallback_index=int(metadata.get('fallbackIndex',0)))
            self.service.heartbeat(run['runId'],order['worker'],lease_seconds=300)
            try:
                worktree = self.git.worktree(metadata['branch'],metadata['worktree'],metadata['baseBranch'])
                prompt = self._prompt(activation,order,attempt)
                with Heartbeat(self.database,run['runId'],order['worker']):
                    result = self.provider.execute(route,prompt,worktree,run['runId'])
                self.service.heartbeat(run['runId'],order['worker'],lease_seconds=300)
                verdict = self._validate_output(activation,order,worktree,result.text)
                tests = self.git.tests(worktree)
                artifact = self._artifact(activation,order,run,route,result.text,tests)
                commit,changed = self.git.commit(worktree,f'{order["id"]} attempt {attempt}')
                self.service.db.execute('BEGIN IMMEDIATE')
                try:
                    self._event('provider-executed:'+run['runId'],activation['id'],'provider-executed',order['worker'],order['id'],run['runId'],metadata['branch'],commit,verdict,{'routeId':route['id'],'changedPaths':changed,'fallbackExecuted':True,'fallbackIndex':metadata.get('fallbackIndex',0),'injectedFailure':bool(metadata.get('injectedFailure'))})
                    self.service.db.execute('COMMIT')
                except Exception:
                    if self.service.db.in_transaction:
                        self.service.db.execute('ROLLBACK')
                    raise
                self._complete(order,artifact)
                activation = self._activation(activation['id'])
                template = next(item for item in self.templates['templates'] if item['id'] == activation['template_id'])
                if metadata['memberId'] == template['members'][0]['id']:
                    details = json.loads(activation['details_json'])
                    details['implementationBranch'] = metadata['branch']
                    self.service.db.execute('BEGIN IMMEDIATE')
                    try:
                        self.service.db.execute('UPDATE team_activations SET details_json=?,updated_at=? WHERE id=?',(json.dumps(details,sort_keys=True),utcnow(),activation['id']))
                        self._event('member-completed:'+run['runId'],activation['id'],'member-completed',order['worker'],order['id'],run['runId'],metadata['branch'],commit,verdict)
                        self.service.db.execute('COMMIT')
                    except Exception:
                        if self.service.db.in_transaction:
                            self.service.db.execute('ROLLBACK')
                        raise
                    activation = self._activation(activation['id'])
                    self._new_order(activation,template['members'][1],activation['revision'],order['id'],metadata['branch'])
                else:
                    self._finish_activation(activation,'completed',order,run,metadata['branch'],commit,verdict or 'PASS')
                return self.activation_status(activation['id'])
            except Exception as exc:
                reason = clean(exc,500)
                self.service.fail(order['id'],order['worker'],'provider_or_verification_failure',reason)
                fallback = self._fallback_attempt(activation,order,run,exc)
                if fallback is not None:
                    order = self.service._order(order['id'])
                    metadata = json.loads(order['metadata_json'])
                    self._run_current(activation,order)
                    return self.activation_status(activation['id'])
                if attempt >= metadata.get('maxAttempts',3):
                    self._finish_activation(activation,'failed',order,run,metadata['branch'],None,None)
                    return self.activation_status(activation['id'])
                raise
        template = next(item for item in self.templates['templates'] if item['id'] == activation['template_id'])
        max_attempts = template['maxAttempts']
        latest = self.service.db.execute('SELECT * FROM runs WHERE work_order_id=? ORDER BY attempt_number DESC LIMIT 1',(order['id'],)).fetchone()
        attempt = latest['attempt_number'] if latest else 1
        run = None
        resume_active = False
        if latest and latest['status'] in {'running','waiting','verification'}:
            run = {'runId':latest['id'],'workOrderId':order['id'],'attempt':attempt}
            resume_active = True
        elif latest and latest['status'] in {'failed','blocked','cancelled'}:
            run = {'runId':latest['id'],'workOrderId':order['id'],'attempt':attempt}
        if latest and latest['status'] in {'failed','blocked','cancelled'} and attempt >= max_attempts:
            self._finish_activation(activation,'failed',order,run,metadata['branch'],None,None)
            return self.activation_status(activation['id'])
        while attempt <= max_attempts:
            if resume_active:
                resume_active = False
            elif run is None or run.get('runId') is None:
                run = self.service.claim(order['id'],order['worker'],lease_seconds=300,max_attempts=max_attempts)
            else:
                latest_run = self.service.db.execute('SELECT status FROM runs WHERE id=?',(run['runId'],)).fetchone()
                if latest_run is None or latest_run['status'] in {'running','waiting','verification'}:
                    pass
                else:
                    run = self.service.retry(run['runId'],order['worker'],lease_seconds=300)
            activation = self._activation(activation['id'])
            current_metadata = json.loads(self.service._order(order['id'])['metadata_json'])
            route = self._route(activation,order,run['runId'],fallback_index=int(current_metadata.get('fallbackIndex',0)) if current_metadata.get('fallbackOfRunId') else None)
            self.service.heartbeat(run['runId'],order['worker'],lease_seconds=300)
            try:
                worktree = self.git.worktree(metadata['branch'],metadata['worktree'],metadata['baseBranch'])
                prompt = self._prompt(activation,order,attempt)
                with Heartbeat(self.database,run['runId'],order['worker']):
                    result = self.provider.execute(route,prompt,worktree,run['runId'])
                self.service.heartbeat(run['runId'],order['worker'],lease_seconds=300)
                verdict = self._validate_output(activation,order,worktree,result.text)
                tests = self.git.tests(worktree)
                artifact = self._artifact(activation,order,run,route,result.text,tests)
                commit,changed = self.git.commit(worktree,f'{order["id"]} attempt {attempt}')
                self.service.db.execute('BEGIN IMMEDIATE')
                try:
                    self._event('provider-executed:'+run['runId'],activation['id'],'provider-executed',order['worker'],order['id'],run['runId'],metadata['branch'],commit,verdict,{'routeId':route['id'],'changedPaths':changed,'fallbackExecuted':bool(run.get('fallbackOfRunId')),'fallbackIndex':run.get('fallbackIndex',0),'injectedFailure':bool(run.get('injectedFailure'))})
                    self.service.db.execute('COMMIT')
                except Exception:
                    if self.service.db.in_transaction:
                        self.service.db.execute('ROLLBACK')
                    raise
                if verdict == 'CHANGES_REQUESTED':
                    self.service.fail(order['id'],order['worker'],'review_rejected',clean(result.text,500))
                    if activation['revision'] >= activation['max_revisions']:
                        self._finish_activation(activation,'failed',order,run,metadata['branch'],commit,verdict)
                        return self.activation_status(activation['id'])
                    first = template['members'][0]
                    details = json.loads(activation['details_json'])
                    self._new_order(activation,first,activation['revision']+1,None,details['implementationBranch'],result.text)
                    return self.activation_status(activation['id'])
                self._complete(order,artifact)
                activation = self._activation(activation['id'])
                if metadata['memberId'] == template['members'][0]['id']:
                    details = json.loads(activation['details_json'])
                    details['implementationBranch'] = metadata['branch']
                    self.service.db.execute('BEGIN IMMEDIATE')
                    try:
                        self.service.db.execute('UPDATE team_activations SET details_json=?,updated_at=? WHERE id=?',(json.dumps(details,sort_keys=True),utcnow(),activation['id']))
                        self._event('member-completed:'+run['runId'],activation['id'],'member-completed',order['worker'],order['id'],run['runId'],metadata['branch'],commit,verdict)
                        self.service.db.execute('COMMIT')
                    except Exception:
                        if self.service.db.in_transaction:
                            self.service.db.execute('ROLLBACK')
                        raise
                    activation = self._activation(activation['id'])
                    next_member = template['members'][1]
                    self._new_order(activation,next_member,activation['revision'],order['id'],metadata['branch'])
                    return self.activation_status(activation['id'])
                self._finish_activation(activation,'completed',order,run,metadata['branch'],commit,verdict or 'PASS')
                return self.activation_status(activation['id'])
            except Exception as exc:
                reason = clean(exc,500)
                self.service.fail(order['id'],order['worker'],'provider_or_verification_failure',reason)
                self.service.db.execute('BEGIN IMMEDIATE')
                try:
                    self._event('attempt-failed:'+run['runId'],activation['id'],'attempt-failed',order['worker'],order['id'],run['runId'],metadata['branch'],None,None,{'reason':reason,'routeId':route['id'],'fallbackExecuted':bool(run.get('fallbackOfRunId')),'fallbackIndex':run.get('fallbackIndex',0),'retryableProviderFailure':bool(getattr(exc,'retryable',False)),'providerCategory':getattr(exc,'category',None),'injectedFailure':bool(getattr(exc,'injected',False))})
                    self.service.db.execute('COMMIT')
                except Exception:
                    if self.service.db.in_transaction:
                        self.service.db.execute('ROLLBACK')
                    raise
                fallback = self._fallback_attempt(activation,order,run,exc)
                if fallback is not None:
                    run = fallback
                    attempt = fallback['attempt']
                    continue
                if attempt >= max_attempts:
                    self._finish_activation(activation,'failed',order,run,metadata['branch'],None,None)
                    return self.activation_status(activation['id'])
                attempt += 1
        raise ActivationError('Attempt controller exited unexpectedly')

    def run_activation(self, activation_id):
        for _ in range(12):
            activation = self._activation(activation_id)
            if activation['status'] in {'completed','failed','cancelled'}:
                return self.activation_status(activation_id)
            order = self.service._order(activation['next_work_order_id'])
            metadata = json.loads(order['metadata_json'])
            template = next(item for item in self.templates['templates'] if item['id'] == activation['template_id'])
            if order['status'] == 'completed':
                latest = self.service.db.execute('SELECT * FROM runs WHERE work_order_id=? ORDER BY attempt_number DESC LIMIT 1',(order['id'],)).fetchone()
                run = {'runId':latest['id'],'workOrderId':order['id'],'attempt':latest['attempt_number']}
                event = self.service.db.execute("SELECT branch_name,commit_sha,verdict FROM team_events WHERE run_id=? AND event_type='provider-executed'",(latest['id'],)).fetchone()
                if metadata['memberId'] == template['members'][0]['id']:
                    details = json.loads(activation['details_json'])
                    details['implementationBranch'] = metadata['branch']
                    self.service.db.execute('BEGIN IMMEDIATE')
                    try:
                        self.service.db.execute('UPDATE team_activations SET details_json=?,updated_at=? WHERE id=?',(json.dumps(details,sort_keys=True),utcnow(),activation['id']))
                        self.service.db.execute('COMMIT')
                    except Exception:
                        if self.service.db.in_transaction:
                            self.service.db.execute('ROLLBACK')
                        raise
                    activation = self._activation(activation_id)
                    self._new_order(activation,template['members'][1],activation['revision'],order['id'],metadata['branch'])
                else:
                    self._finish_activation(activation,'completed',order,run,event['branch_name'] if event else metadata['branch'],event['commit_sha'] if event else None,event['verdict'] if event else 'PASS')
                continue
            if order['status'] == 'failed' and order['id'] and metadata['memberId'] in {'reviewer','tester'}:
                latest = self.service.db.execute("SELECT * FROM runs WHERE work_order_id=? AND failure_category='review_rejected' ORDER BY attempt_number DESC LIMIT 1",(order['id'],)).fetchone()
                if latest:
                    if activation['revision'] >= activation['max_revisions']:
                        self._finish_activation(activation,'failed',order,{'runId':latest['id'],'workOrderId':order['id'],'attempt':latest['attempt_number']},metadata['branch'],None,'CHANGES_REQUESTED')
                    else:
                        artifact = Path(metadata['worktree'])/'artifacts'/(SAFE_RUN_ID.sub('-',latest['id'])+'.json')
                        feedback = 'Address the recorded independent review rejection.'
                        if artifact.is_file():
                            feedback = json.loads(artifact.read_text(encoding='utf-8'))['response']
                        details = json.loads(activation['details_json'])
                        self._new_order(activation,template['members'][0],activation['revision']+1,None,details['implementationBranch'],feedback)
                    continue
            self._run_current(activation,order)
        raise ActivationError('Activation exceeded its bounded member/revision controller')

    def activation_status(self, activation_id):
        activation = self._activation(activation_id)
        activation.pop('details_json',None)
        events = [dict(row) for row in self.service.db.execute('SELECT id,event_type,actor,work_order_id,run_id,branch_name,commit_sha,verdict,created_at FROM team_events WHERE activation_id=? ORDER BY id',(activation_id,))]
        columns = {row['name'] for row in self.service.db.execute('PRAGMA table_info(routing_decisions)')}
        selected = 'run_id,work_order_id,member_id,route_id,gateway,provider,model,harness,fallback_executed,created_at'
        if 'fallback_of_run_id' in columns:
            selected = 'run_id,work_order_id,member_id,route_id,gateway,provider,model,harness,fallback_executed,fallback_of_run_id,fallback_index,fallback_reason,injected_failure,created_at'
        routes = [dict(row) for row in self.service.db.execute(f'SELECT {selected} FROM routing_decisions WHERE activation_id=? ORDER BY id',(activation_id,))]
        return {'activation':activation,'events':events,'routingDecisions':routes}


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['activate','run','status'])
    parser.add_argument('--db',type=Path,required=True)
    parser.add_argument('--sandbox',type=Path,default=DEFAULT_SANDBOX)
    parser.add_argument('--template')
    parser.add_argument('--activation')
    parser.add_argument('--request-id')
    args = parser.parse_args(argv)
    service = TeamActivationService(args.db,args.sandbox)
    try:
        if args.command == 'activate':
            if not args.template or not args.request_id:
                parser.error('activate requires --template and --request-id')
            created = service.create_activation(args.template,args.request_id)
            result = service.run_activation(created['activation']['id'])
        elif args.command == 'run':
            if not args.activation:
                parser.error('run requires --activation')
            result = service.run_activation(args.activation)
        else:
            if not args.activation:
                parser.error('status requires --activation')
            result = service.activation_status(args.activation)
        print(json.dumps(result,indent=2,ensure_ascii=False))
        return 0 if result['activation']['status'] in {'running','completed'} else 2
    finally:
        service.close()


if __name__ == '__main__':
    raise SystemExit(main())
