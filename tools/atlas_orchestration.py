"""Persistent ATLAS decisions/work orders; never executes work.

Single-controller use only: interprocess locking is intentionally not provided.
Completed evidence metadata is validated on resume, but artifacts are not rehashed.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import string
import sys
import tempfile

TARGET_CLASSIFICATIONS = ('atlas-local', 'disposable-synthetic', 'real-application', 'frozen-real-application')
ACTION_CLASSES = ('routine-local', 'external', 'production', 'spending', 'credential', 'destructive')
ROLES = ('implementer', 'tester', 'reviewer')
ACTIVE_STATUSES = ('in_progress', 'blocked')
SAFE_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(path: Path) -> str:
    """Hash an evidence artifact without loading its contents into memory."""
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest().upper()


def _nonempty(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{label} must be a nonempty string')
    return value


def _string_list(value: object, label: str, *, nonempty: bool = True) -> list[str]:
    if not isinstance(value, list) or (nonempty and not value):
        raise ValueError(f'{label} must be a {"nonempty " if nonempty else ""}list')
    result = [_nonempty(item, f'{label} item') for item in value]
    if len(set(result)) != len(result):
        raise ValueError(f'{label} contains duplicate entries')
    return result


def normalize_owned_path(value: object) -> str:
    """Return a case-folded Windows-safe relative path used for overlap checks."""
    raw = _nonempty(value, 'owned path')
    path = PureWindowsPath(raw)
    if path.is_absolute() or path.drive or path.root or raw.startswith(('/', '\\')) or ':' in raw:
        raise ValueError(f'Owned path must be relative and have no drive/anchor: {raw}')
    if any(part == '..' for part in path.parts):
        raise ValueError(f'Owned path escapes its workspace: {raw}')
    parts = [part for part in path.parts if part not in ('', '.')]
    if not parts:
        raise ValueError(f'Owned path is empty: {raw}')
    return PureWindowsPath(*parts).as_posix().casefold()


def paths_overlap(left: str, right: str) -> bool:
    left_normalized = normalize_owned_path(left)
    right_normalized = normalize_owned_path(right)
    return (left_normalized == right_normalized
            or left_normalized.startswith(right_normalized + '/')
            or right_normalized.startswith(left_normalized + '/'))


def validate_work_order(order: dict) -> dict:
    """Validate and normalize one machine-readable work order without executing it."""
    if not isinstance(order, dict):
        raise ValueError('A work order must be a JSON object')
    normalized = copy.deepcopy(order)
    identifier = _nonempty(normalized.get('id'), 'id')
    if not SAFE_ID.fullmatch(identifier):
        raise ValueError('id must be 1-64 safe characters: letters, digits, dot, underscore, or hyphen')
    _nonempty(normalized.get('title'), 'title')
    _nonempty(normalized.get('problem'), 'problem')
    if normalized.get('targetClassification') not in TARGET_CLASSIFICATIONS:
        raise ValueError('Invalid targetClassification')
    if normalized.get('actionClass') not in ACTION_CLASSES:
        raise ValueError('Invalid actionClass')
    _nonempty(normalized.get('owner'), 'owner')
    _nonempty(normalized.get('worker'), 'worker')
    _nonempty(normalized.get('workspace'), 'workspace')
    role = normalized.get('role', 'implementer')
    if role not in ROLES:
        raise ValueError('role must be implementer, tester, or reviewer')
    normalized['role'] = role
    owned_paths = normalized.get('ownedPaths')
    if not isinstance(owned_paths, list) or not owned_paths:
        raise ValueError('ownedPaths must be a nonempty list of relative paths')
    normalized_paths = [normalize_owned_path(path) for path in owned_paths]
    if len(set(normalized_paths)) != len(normalized_paths):
        raise ValueError('ownedPaths contains duplicate paths')
    _string_list(normalized.get('acceptanceTests'), 'acceptanceTests')
    _string_list(normalized.get('requiredEvidence'), 'requiredEvidence')
    dependencies = normalized.get('dependencies', [])
    dependencies = _string_list(dependencies, 'dependencies', nonempty=False)
    if any(not SAFE_ID.fullmatch(dependency) for dependency in dependencies):
        raise ValueError('dependencies contains an unsafe ID')
    normalized['dependencies'] = dependencies
    _nonempty(normalized.get('rollback'), 'rollback')
    _string_list(normalized.get('stopConditions'), 'stopConditions')
    return normalized


def detect_dependency_cycles(orders: list[dict] | dict[str, dict]) -> list[list[str]]:
    """Return dependency cycles, using iterative DFS so malformed graphs fail safely."""
    values = list(orders.values()) if isinstance(orders, dict) else orders
    graph = {order['id']: list(order.get('dependencies', [])) for order in values}
    cycles = []
    seen_cycles = set()
    state = {}
    for root in graph:
        if state.get(root) == 2:
            continue
        stack = [(root, iter(graph[root]))]
        state[root] = 1
        trail = [root]
        while stack:
            node, children = stack[-1]
            try:
                child = next(children)
            except StopIteration:
                state[node] = 2
                stack.pop()
                trail.pop()
                continue
            if child not in graph:
                continue
            if state.get(child) == 1:
                start = trail.index(child)
                cycle = trail[start:] + [child]
                key = frozenset(cycle[:-1])
                if key not in seen_cycles:
                    seen_cycles.add(key)
                    cycles.append(cycle)
            elif state.get(child) != 2:
                state[child] = 1
                trail.append(child)
                stack.append((child, iter(graph[child])))
    return cycles


def evaluate_work_order(order: dict, owner_approved: bool = False) -> dict:
    """Evaluate policy only. OWNER_APPROVAL remains visible after approval; allowed shows the effective result."""
    order = validate_work_order(order)
    target = order['targetClassification']
    action = order['actionClass']
    if target == 'frozen-real-application':
        return {'decision': 'DENY', 'allowed': False, 'reason': 'Frozen real applications are always denied.'}
    if action != 'routine-local':
        return {
            'decision': 'OWNER_APPROVAL',
            'allowed': bool(owner_approved),
            'reason': f'Action class {action} requires owner approval.',
        }
    if target == 'real-application':
        return {
            'decision': 'OWNER_APPROVAL',
            'allowed': bool(owner_approved),
            'reason': 'Real-application work requires owner approval and never auto-allows.',
        }
    return {'decision': 'ALLOW', 'allowed': True, 'reason': 'Routine local ATLAS/disposable synthetic work may auto-allow.'}


def work_orders_from_recommendations(recommendations: list[dict], defaults: dict) -> list[dict]:
    """Convert audit recommendation objects to validated orders.

    Each recommendation overrides a copy of ``defaults``. ``title`` falls back to
    ``recommendation`` and ``problem`` falls back to ``description``. Callers must
    provide every required policy field in the recommendation or defaults; this
    function neither registers orders nor relaxes approval rules.
    """
    if not isinstance(recommendations, list) or not isinstance(defaults, dict):
        raise ValueError('recommendations must be a list and defaults must be an object')
    orders = []
    identifiers = set()
    for index, recommendation in enumerate(recommendations):
        if not isinstance(recommendation, dict):
            raise ValueError(f'recommendation {index} must be an object')
        order = copy.deepcopy(defaults)
        order.update(copy.deepcopy(recommendation))
        if not order.get('title') and recommendation.get('recommendation'):
            order['title'] = recommendation['recommendation']
        if not order.get('problem') and recommendation.get('description'):
            order['problem'] = recommendation['description']
        order = validate_work_order(order)
        if order['id'] in identifiers:
            raise ValueError(f'Duplicate work-order ID {order["id"]}')
        identifiers.add(order['id'])
        orders.append(order)
    return orders


class Orchestrator:
    """Store work orders and transitions in one atomically-written JSON state file."""

    def __init__(self, state_path: Path):
        self.path = Path(state_path)
        if self.path.exists():
            self.state = json.loads(self.path.read_text(encoding='utf-8-sig'))
            self._validate_state()
        else:
            self.state = {'schemaVersion': 1, 'workOrders': {}}
            self.save()

    def _validate_state(self) -> None:
        if not isinstance(self.state, dict) or self.state.get('schemaVersion') != 1:
            raise ValueError('Unsupported orchestrator state schema')
        orders = self.state.get('workOrders')
        if not isinstance(orders, dict):
            raise ValueError('workOrders must be an object')
        normalized_orders = {}
        for identifier, order in orders.items():
            if not isinstance(order, dict) or identifier != order.get('id'):
                raise ValueError(f'Work-order key mismatch for {identifier}')
            normalized = validate_work_order(order)
            status = normalized.get('status')
            if status not in ('registered', 'in_progress', 'blocked', 'completed'):
                raise ValueError(f'Invalid status for {identifier}')
            history = normalized.setdefault('blockHistory', [])
            if not isinstance(history, list):
                raise ValueError(f'blockHistory must be a list for {identifier}')
            for index, blockage in enumerate(history):
                if not isinstance(blockage, dict):
                    raise ValueError(f'blockHistory[{index}] must be an object for {identifier}')
                _nonempty(blockage.get('reason'), f'{identifier}.blockHistory[{index}].reason')
                _nonempty(blockage.get('recordedAt'), f'{identifier}.blockHistory[{index}].recordedAt')
            if status == 'blocked':
                blockage = normalized.get('block')
                if not isinstance(blockage, dict):
                    raise ValueError(f'Blocked order {identifier} requires a current block record')
                _nonempty(blockage.get('reason'), f'{identifier}.block.reason')
                _nonempty(blockage.get('recordedAt'), f'{identifier}.block.recordedAt')
                if not history:
                    history.append({
                        'reason': blockage['reason'],
                        'recordedAt': blockage['recordedAt'],
                    })
            if status == 'completed':
                _nonempty(normalized.get('completedAt'), f'{identifier}.completedAt')
                evidence = normalized.get('evidence')
                if not isinstance(evidence, dict):
                    raise ValueError(f'Completed order {identifier} requires evidence metadata')
                for required in normalized['requiredEvidence']:
                    artifact = evidence.get(required)
                    if not isinstance(artifact, dict):
                        raise ValueError(f'Completed evidence is missing for {identifier}: {required}')
                    path_value = _nonempty(artifact.get('path'), f'{identifier}.{required}.path')
                    try:
                        path = Path(path_value)
                        if not path.is_absolute() or str(path.resolve()) != path_value:
                            raise ValueError(f'Completed evidence path is not resolved for {identifier}: {required}')
                    except (OSError, RuntimeError) as error:
                        raise ValueError(f'Completed evidence path is invalid for {identifier}: {required}') from error
                    checksum = artifact.get('sha256')
                    if (not isinstance(checksum, str) or len(checksum) != 64
                            or any(character not in string.hexdigits for character in checksum)):
                        raise ValueError(f'Completed evidence SHA-256 is invalid for {identifier}: {required}')
                    if type(artifact.get('bytes')) is not int or artifact['bytes'] <= 0:
                        raise ValueError(f'Completed evidence bytes are invalid for {identifier}: {required}')
                test_results = normalized.get('testResults')
                if not isinstance(test_results, dict):
                    raise ValueError(f'Completed order {identifier} requires testResults')
                if any(result is not True for result in test_results.values()):
                    raise ValueError(f'Completed order {identifier} contains a non-passing test result')
                for test in normalized['acceptanceTests']:
                    if test_results.get(test) is not True:
                        raise ValueError(f'Completed order {identifier} is missing acceptance test {test}')
            normalized_orders[identifier] = normalized
        # Normalized defaults must be in place before dependency/start/role logic.
        self.state['workOrders'] = normalized_orders
        identifiers = set(normalized_orders)
        for order in normalized_orders.values():
            unknown = set(order['dependencies']) - identifiers
            if unknown:
                raise ValueError(f'Unknown dependencies for {order["id"]}: {sorted(unknown)}')
        cycles = detect_dependency_cycles(normalized_orders)
        if cycles:
            raise ValueError(f'Dependency cycles detected: {cycles}')

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = (json.dumps(self.state, indent=2) + '\n').encode('utf-8')
        descriptor, temporary_name = tempfile.mkstemp(prefix=f'.{self.path.name}.', suffix='.tmp', dir=self.path.parent)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary.exists():
                temporary.unlink()

    def _order(self, identifier: str) -> dict:
        try:
            return self.state['workOrders'][identifier]
        except KeyError as error:
            raise ValueError(f'Unknown work order {identifier}') from error

    def register(self, order: dict) -> dict:
        return self.register_many([order])[0]

    def register_many(self, orders: list[dict]) -> list[dict]:
        """Prevalidate and register a whole batch with one atomic state write."""
        if not isinstance(orders, list) or not orders:
            raise ValueError('orders must be a nonempty list')
        candidate_graph = copy.deepcopy(self.state['workOrders'])
        stored_orders = []
        for raw_order in orders:
            order = validate_work_order(raw_order)
            identifier = order['id']
            if identifier in candidate_graph:
                raise ValueError(f'Duplicate work-order ID {identifier}')
            candidate_graph[identifier] = order
            cycles = detect_dependency_cycles(candidate_graph)
            if cycles:
                raise ValueError(f'Dependency cycles detected: {cycles}')
            unknown = set(order['dependencies']) - set(candidate_graph)
            if unknown:
                raise ValueError(f'Unknown or missing dependencies: {sorted(unknown)}')
            stored = copy.deepcopy(order)
            stored.update({'status': 'registered', 'registeredAt': _now(), 'blockHistory': []})
            candidate_graph[identifier] = stored
            stored_orders.append(stored)
        self.state['workOrders'] = candidate_graph
        self.save()
        return copy.deepcopy(stored_orders)

    def evaluate(self, order_or_id: dict | str, owner_approved: bool = False) -> dict:
        order = self._order(order_or_id) if isinstance(order_or_id, str) else order_or_id
        return evaluate_work_order(order, owner_approved)

    def _check_active_conflicts(self, candidate: dict) -> None:
        for other in self.state['workOrders'].values():
            if other['id'] == candidate['id'] or other['status'] not in ACTIVE_STATUSES:
                continue
            for left in candidate['ownedPaths']:
                for right in other['ownedPaths']:
                    if paths_overlap(left, right):
                        raise ValueError(
                            f'Active owned-path overlap with {other["id"]}: {left} and {right}'
                        )
        role = candidate['role']
        limited_roles = (role,) if role == 'implementer' else ('tester', 'reviewer')
        active_role_count = sum(
            order['status'] in ACTIVE_STATUSES and order['role'] in limited_roles and order['id'] != candidate['id']
            for order in self.state['workOrders'].values()
        )
        limit = 2 if role == 'implementer' else 1
        if active_role_count >= limit:
            label = role if role == 'implementer' else 'tester/reviewer'
            raise ValueError(f'Active {label} limit is {limit}')

    def start(self, identifier: str, owner_approved: bool = False) -> dict:
        order = self._order(identifier)
        if order['status'] != 'registered':
            raise ValueError(f'Work order {identifier} must be registered to start')
        evaluation = evaluate_work_order(order, owner_approved)
        if not evaluation['allowed']:
            if evaluation['decision'] == 'DENY':
                raise PermissionError(evaluation['reason'])
            raise PermissionError(f'{evaluation["reason"]} Explicit owner approval was not supplied.')
        for dependency in order['dependencies']:
            if self._order(dependency)['status'] != 'completed':
                raise ValueError(f'Dependency {dependency} is not completed')
        self._check_active_conflicts(order)
        order['status'] = 'in_progress'
        order['startedAt'] = _now()
        order['ownerApproved'] = bool(owner_approved)
        self.save()
        return copy.deepcopy(order)

    def complete(self, identifier: str, evidence: dict, test_results: dict[str, bool]) -> dict:
        order = self._order(identifier)
        if order['status'] != 'in_progress':
            raise ValueError(f'Work order {identifier} must be in progress to complete')
        if not isinstance(evidence, dict):
            raise ValueError('evidence must be an object keyed by required evidence name')
        verified_evidence = {}
        for required in order['requiredEvidence']:
            value = evidence.get(required)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'Required evidence must be an artifact file path: {required}')
            artifact = Path(value).resolve()
            if not artifact.is_file() or artifact.stat().st_size == 0:
                raise ValueError(f'Required evidence artifact is missing, empty, or not a regular file: {required}')
            verified_evidence[required] = {
                'path': str(artifact),
                'sha256': sha256(artifact),
                'bytes': artifact.stat().st_size,
            }
        if not isinstance(test_results, dict):
            raise ValueError('test_results must be an object keyed by acceptance test name')
        if any(result is not True for result in test_results.values()):
            raise ValueError('Every supplied test result, including extras, must be exactly True')
        for test in order['acceptanceTests']:
            if test_results.get(test) is not True:
                raise ValueError(f'Acceptance test is missing or did not pass: {test}')
        order['evidence'] = verified_evidence
        order['testResults'] = copy.deepcopy(test_results)
        order['status'] = 'completed'
        order['completedAt'] = _now()
        self.save()
        return copy.deepcopy(order)

    def block(self, identifier: str, reason: str) -> dict:
        order = self._order(identifier)
        _nonempty(reason, 'reason')
        if order['status'] != 'in_progress':
            raise ValueError(f'Work order {identifier} must be in progress to block')
        blockage = {'reason': reason, 'recordedAt': _now()}
        order['status'] = 'blocked'
        order['block'] = blockage
        order.setdefault('blockHistory', []).append(blockage)
        self.save()
        return copy.deepcopy(order)

    def unblock(self, identifier: str) -> dict:
        order = self._order(identifier)
        if order['status'] != 'blocked':
            raise ValueError(f'Work order {identifier} is not blocked')
        order['status'] = 'in_progress'
        order.pop('block', None)
        order['unblockedAt'] = _now()
        self.save()
        return copy.deepcopy(order)

    def status(self) -> dict:
        orders = list(self.state['workOrders'].values())
        completed = sum(order['status'] == 'completed' for order in orders)
        active = sum(order['status'] in ACTIVE_STATUSES for order in orders)
        total = len(orders)
        return {
            'counts': {
                'total': total,
                'registered': sum(order['status'] == 'registered' for order in orders),
                'inProgress': sum(order['status'] == 'in_progress' for order in orders),
                'blocked': sum(order['status'] == 'blocked' for order in orders),
                'completed': completed,
                'active': active,
                'completionPercent': round(completed * 100 / total, 2) if total else 0.0,
            },
            'workOrders': copy.deepcopy(self.state['workOrders']),
        }


def _json_input(value: str):
    if value.startswith('@'):
        value = Path(value[1:]).read_text(encoding='utf-8-sig')
    try:
        return json.loads(value)
    except json.JSONDecodeError as error:
        raise ValueError(f'Invalid JSON input: {error}') from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['status', 'evaluate', 'register', 'start', 'complete', 'block', 'unblock', 'import-recommendations'])
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--order', help='Work-order JSON, or @path to a JSON file')
    parser.add_argument('--id')
    parser.add_argument('--owner-approved', action='store_true')
    parser.add_argument('--evidence', help='Evidence JSON object, or @path')
    parser.add_argument('--tests', help='Test-result JSON object, or @path')
    parser.add_argument('--reason')
    parser.add_argument('--recommendations', help='Recommendation JSON list, or @path')
    parser.add_argument('--defaults', help='Default work-order JSON object, or @path')
    args = parser.parse_args()
    orchestrator = Orchestrator(args.state)
    if args.command == 'status':
        result = orchestrator.status()
    elif args.command == 'evaluate':
        if not args.order and not args.id:
            parser.error('evaluate requires --order or --id')
        result = orchestrator.evaluate(_json_input(args.order) if args.order else args.id, args.owner_approved)
    elif args.command == 'register':
        if not args.order:
            parser.error('register requires --order')
        result = orchestrator.register(_json_input(args.order))
    elif args.command == 'start':
        if not args.id:
            parser.error('start requires --id')
        result = orchestrator.start(args.id, args.owner_approved)
    elif args.command == 'complete':
        if not args.id or not args.evidence or not args.tests:
            parser.error('complete requires --id, --evidence, and --tests')
        result = orchestrator.complete(args.id, _json_input(args.evidence), _json_input(args.tests))
    elif args.command == 'block':
        if not args.id or not args.reason:
            parser.error('block requires --id and --reason')
        result = orchestrator.block(args.id, args.reason)
    elif args.command == 'unblock':
        if not args.id:
            parser.error('unblock requires --id')
        result = orchestrator.unblock(args.id)
    else:
        if not args.recommendations or not args.defaults:
            parser.error('import-recommendations requires --recommendations and --defaults')
        orders = work_orders_from_recommendations(_json_input(args.recommendations), _json_input(args.defaults))
        result = orchestrator.register_many(orders)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError) as error:
        print(json.dumps({'error': str(error)}))
        sys.exit(1)
