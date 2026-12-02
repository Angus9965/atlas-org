"""ATLAS2 M5 bounded owner-control adapter.

All persistent changes are delegated to ControlPlaneService transactions. This
module validates M4 template inputs and synthetic workspaces; it never executes
SQL, workers, providers, or external services.
"""
from __future__ import annotations

from pathlib import Path
import uuid

from atlas_team_routing import load_json, validate_team_templates
from control_plane_service import CONTROL_OWNER, ControlPlaneService

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATES = ROOT/'config'/'atlas2'/'team-templates.json'
DEFAULT_ROUTING = ROOT/'config'/'atlas2'/'model-routing.json'


class OwnerControls:
    def __init__(self, database: Path, synthetic_workspace: Path,
                 templates_path: Path = DEFAULT_TEMPLATES,
                 routing_path: Path = DEFAULT_ROUTING,
                 owner: str = CONTROL_OWNER):
        if owner != CONTROL_OWNER:
            raise ValueError('Owner controls are fixed to the configured gateway owner')
        self.database = Path(database).resolve()
        workspace_root = Path(synthetic_workspace)
        if not workspace_root.is_absolute():
            raise ValueError('Synthetic workspace root must be absolute')
        self.synthetic_workspace = workspace_root.resolve()
        folded_root = str(self.synthetic_workspace).casefold()
        if 'clearcoat' in folded_root or 'fieldvault' in folded_root:
            raise ValueError('Frozen applications cannot be synthetic workspace roots')
        self.owner = owner
        self.templates = load_json(templates_path)
        self.routing = load_json(routing_path)
        validate_team_templates(self.templates,self.routing)
        self.service = ControlPlaneService(self.database)

    def close(self):
        self.service.close()

    def _workspace(self, raw):
        if not isinstance(raw,str) or not raw.strip() or len(raw) > 512 or any(ord(c) < 32 for c in raw):
            raise ValueError('Workspace must be a nonempty bounded absolute path')
        path = Path(raw)
        if not path.is_absolute():
            raise ValueError('Workspace must be absolute')
        resolved = path.resolve()
        folded = str(resolved).casefold()
        if 'clearcoat' in folded or 'fieldvault' in folded:
            raise ValueError('Frozen application workspaces are forbidden')
        if resolved != self.synthetic_workspace and self.synthetic_workspace not in resolved.parents:
            raise ValueError('Workspace must be inside the configured synthetic workspace root')
        return str(resolved)

    def create_from_template(self, template_id, workspace, title, request_id):
        template = next((item for item in self.templates['templates'] if item['id'] == template_id),None)
        if template is None:
            raise ValueError('Unknown M4 team template')
        if title is None or not str(title).strip():
            title = f'Synthetic {template_id}'
        if not isinstance(title,str) or not title.strip() or len(title) > 120 or any(ord(c) < 32 for c in title):
            raise ValueError('Title must be a nonempty bounded string without control characters')
        writer = next(member for member in template['members'] if member['integrationWriter'])
        identifier = f'M5-{template_id}-{uuid.uuid4().hex[:12]}'
        raw = {
            'id':identifier,
            'templateId':template_id,
            'title':title,
            'problem':f'Owner-created disposable synthetic work from M4 template {template_id}; no execution or team activation is implied.',
            'targetClassification':'disposable-synthetic',
            'actionClass':'routine-local',
            'owner':self.owner,
            'worker':writer['specialist'],
            'workspace':self._workspace(workspace),
            'role':'implementer',
            'integrationWriter':True,
            'ownedPaths':[f'output/{template_id}/{member["id"]}' for member in template['members']],
            'dependencies':[],
            'acceptanceTests':[
                'Work remains disposable-synthetic and within assigned owned paths.',
                'Required synthetic evidence and independent review pass before completion.',
            ],
            'requiredEvidence':['syntheticReport'],
            'rollback':'Preserve every attempt and event; cancel active work and retain history.',
            'stopConditions':[
                'Stop before production execution, external services, real provider failover, or real-repository activation.',
                'Stop on owned-path, policy, evidence, integrity, or independent-review failure.',
            ],
        }
        return self.service.create_work_order(raw,acting_owner=self.owner,request_id=request_id)

    def cancel(self, run_id, reason, request_id):
        return self.service.owner_cancel(run_id,self.owner,reason,request_id)

    def retry(self, run_id, request_id, lease_seconds=300):
        return self.service.owner_retry(run_id,self.owner,request_id,lease_seconds)

    def pause(self, request_id):
        return self.service.set_claiming_paused(self.owner,True,request_id)

    def resume(self, request_id):
        return self.service.set_claiming_paused(self.owner,False,request_id)

    def set_route_policy(self, template_id, member_id, chain, request_id):
        if not isinstance(chain,list) or not chain or len(chain) > 3 or any(not isinstance(item,str) or not item.strip() or len(item) > 64 for item in chain):
            raise ValueError('Route chain must be one to three bounded route IDs')
        if len(set(chain)) != len(chain):
            raise ValueError('Route chain IDs must be unique')
        return self.service.set_route_policy(self.owner,request_id,template_id,member_id,chain)

    def route_policy_status(self):
        return self.service.route_policy_status()

    def status(self):
        return self.service.owner_control_status()
