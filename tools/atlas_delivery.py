"""Persistent, evidence-gated ATLAS application-delivery state machine."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import string
import sys
import tempfile

STAGES = ('understand', 'research', 'prioritize', 'design', 'implement', 'test', 'review', 'integrate', 'release', 'learn')
NEXT_ACTION = {
    'understand': 'Inspect the application and produce an architecture/risk audit.',
    'research': 'Research current product evidence and opportunities.',
    'prioritize': 'Validate and prioritize the product backlog and PRD.',
    'design': 'Produce and independently review implementable design artifacts.',
    'implement': 'Implement owned features in isolated worktrees.',
    'test': 'Run independent unit/integration/regression/UI/security checks.',
    'review': 'Obtain independent code/architecture/security review.',
    'integrate': 'Integrate owned branches and run the complete suite.',
    'release': 'Prepare release notes, artifacts, staging, and rollback.',
    'learn': 'Record verified lessons and evaluate workflow improvements.',
}


def sha256(path: Path) -> str:
    """Hash a file without loading it all into memory."""
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest().upper()


def initial_state(objective: str) -> dict:
    return {
        'schemaVersion': 1,
        'objective': objective,
        'currentPhase': 'understand',
        'currentObjective': objective,
        'completedTasks': {},
        'inProgressTasks': ['understand'],
        'pendingTasks': list(STAGES[1:]),
        'blockedTasks': {},
        'failureHistory': [],
        'lastSuccessfulVerification': None,
        'workspaces': {},
        'recovery': 'Restore the last valid state file; do not delete evidence. Resume at the first incomplete gate.',
        'nextAction': NEXT_ACTION['understand'],
    }


def _nonempty_string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{label} must be a nonempty string')
    return value


def _validate_stage_list(value: object, label: str) -> None:
    if not isinstance(value, list) or any(stage not in STAGES for stage in value):
        raise ValueError(f'{label} must contain only known stages')
    if len(set(value)) != len(value):
        raise ValueError(f'{label} contains duplicate stages')


def _validate_test_results(value: object, label: str) -> None:
    if not isinstance(value, list):
        raise ValueError(f'{label} must be a list')
    names = set()
    for index, result in enumerate(value):
        if not isinstance(result, dict):
            raise ValueError(f'{label}[{index}] must be an object')
        name = _nonempty_string(result.get('name'), f'{label}[{index}].name')
        if name in names:
            raise ValueError(f'{label} contains duplicate test {name}')
        names.add(name)
        if not isinstance(result.get('passed'), bool):
            raise ValueError(f'{label}[{index}].passed must be a boolean')


class Delivery:
    def __init__(self, state_path: Path, objective: str | None = None):
        self.path = Path(state_path)
        self.backup_path = self.path.with_name(self.path.name + '.bak')
        self._recovered_from_backup = False
        if self.path.exists():
            try:
                self.state = self._load_state(self.path)
            except (UnicodeError, json.JSONDecodeError, ValueError) as primary_error:
                try:
                    self.state = self._load_state(self.backup_path)
                except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as backup_error:
                    raise ValueError(
                        f'Primary state is invalid ({primary_error}); recovery backup is invalid or missing ({backup_error})'
                    ) from backup_error
                self._recovered_from_backup = True
                # Restore availability while retaining the known-good .bak. Evidence files
                # themselves are never removed or rewritten by recovery.
                self.save()
        else:
            if not objective:
                raise ValueError('objective is required for a new delivery')
            self.state = initial_state(_nonempty_string(objective, 'objective'))
            self.save()

    def _load_state(self, path: Path) -> dict:
        state = json.loads(path.read_text(encoding='utf-8-sig'))
        if isinstance(state, dict):
            history = state.setdefault('failureHistory', [])
            blocked = state.get('blockedTasks')
            if isinstance(history, list) and not history and isinstance(blocked, dict):
                for stage, blockage in blocked.items():
                    if isinstance(blockage, dict):
                        history.append({
                            'stage': stage,
                            'reason': blockage.get('reason'),
                            'recordedAt': blockage.get('recordedAt'),
                        })
        self._validate_state(state)
        return state

    def _validate_state(self, state: dict | None = None) -> None:
        state = self.state if state is None else state
        if not isinstance(state, dict) or type(state.get('schemaVersion')) is not int or state['schemaVersion'] != 1:
            raise ValueError('Unsupported state schema')
        for key in ('objective', 'currentObjective'):
            _nonempty_string(state.get(key), key)
        if state.get('currentPhase') not in STAGES + ('complete',):
            raise ValueError('Invalid currentPhase')
        if not isinstance(state.get('completedTasks'), dict):
            raise ValueError('completedTasks must be an object')
        if not isinstance(state.get('blockedTasks'), dict):
            raise ValueError('blockedTasks must be an object')
        if not isinstance(state.get('workspaces'), dict):
            raise ValueError('workspaces must be an object')
        _validate_stage_list(state.get('inProgressTasks'), 'inProgressTasks')
        _validate_stage_list(state.get('pendingTasks'), 'pendingTasks')
        for stage, completion in state['completedTasks'].items():
            if stage not in STAGES:
                raise ValueError(f'Unknown completed stage {stage}')
            if not isinstance(completion, dict):
                raise ValueError(f'Completion for {stage} must be an object')
            _nonempty_string(completion.get('completedAt'), f'{stage}.completedAt')
            evidence = completion.get('evidence')
            if not isinstance(evidence, list) or not evidence:
                raise ValueError(f'{stage}.evidence must be a nonempty list')
            for item in evidence:
                if not isinstance(item, dict):
                    raise ValueError(f'{stage} evidence entries must be objects')
                _nonempty_string(item.get('path'), f'{stage} evidence path')
                checksum = item.get('sha256')
                if (not isinstance(checksum, str) or len(checksum) != 64
                        or any(character not in string.hexdigits for character in checksum)):
                    raise ValueError(f'{stage} evidence has an invalid SHA-256')
                if type(item.get('bytes')) is not int or item['bytes'] <= 0:
                    raise ValueError(f'{stage} evidence has an invalid byte count')
            if 'worker' in completion and completion['worker'] is not None:
                _nonempty_string(completion['worker'], f'{stage}.worker')
            if 'ownedPaths' in completion:
                owned = completion['ownedPaths']
                if not isinstance(owned, list) or any(not isinstance(path, str) or not path.strip() for path in owned):
                    raise ValueError(f'{stage}.ownedPaths must be a list of nonempty strings')
            if 'testResults' in completion:
                _validate_test_results(completion['testResults'], f'{stage}.testResults')
                if stage == 'test' and (
                    not completion['testResults']
                    or any(result['passed'] is not True for result in completion['testResults'])
                ):
                    raise ValueError('Completed test stage requires nonempty testResults with every result exactly True')
        for stage, blockage in state['blockedTasks'].items():
            if stage not in STAGES:
                raise ValueError(f'Unknown blocked stage {stage}')
            if not isinstance(blockage, dict):
                raise ValueError(f'Blockage for {stage} must be an object')
            _nonempty_string(blockage.get('reason'), f'{stage}.reason')
            _nonempty_string(blockage.get('recordedAt'), f'{stage}.recordedAt')
        history = state.get('failureHistory', [])
        if not isinstance(history, list):
            raise ValueError('failureHistory must be a list')
        for index, failure in enumerate(history):
            if not isinstance(failure, dict) or failure.get('stage') not in STAGES:
                raise ValueError(f'failureHistory[{index}] has an invalid stage or record')
            _nonempty_string(failure.get('reason'), f'failureHistory[{index}].reason')
            _nonempty_string(failure.get('recordedAt'), f'failureHistory[{index}].recordedAt')
        for name, workspace in state['workspaces'].items():
            _nonempty_string(name, 'workspace name')
            _nonempty_string(workspace, f'workspace {name}')
        verification = state.get('lastSuccessfulVerification')
        if verification is not None and not isinstance(verification, dict):
            raise ValueError('lastSuccessfulVerification must be an object or null')

        completed = state['completedTasks']
        completed_prefix = STAGES[:len(completed)]
        if tuple(stage for stage in STAGES if stage in completed) != completed_prefix:
            raise ValueError('Completed stages must form an exact STAGES prefix')
        next_stage = STAGES[len(completed)] if len(completed) < len(STAGES) else None
        expected_phase = next_stage or 'complete'
        if state['currentPhase'] != expected_phase:
            raise ValueError(f'currentPhase must be {expected_phase}')
        expected_pending = list(STAGES[len(completed) + 1:]) if next_stage else []
        if state['pendingTasks'] != expected_pending:
            raise ValueError('pendingTasks does not match the next incomplete stage')
        blocked = state['blockedTasks']
        if set(completed) & set(blocked):
            raise ValueError('Completed and blocked stages must not overlap')
        if len(blocked) > 1 or (blocked and next_stage not in blocked):
            raise ValueError('Only the current next-incomplete stage may have one blocker')
        expected_progress = [] if next_stage is None or blocked else [next_stage]
        if state['inProgressTasks'] != expected_progress:
            raise ValueError('inProgressTasks does not match the current stage and blocker')
        expected_action = (
            f'Resolve blocked stage {next_stage}: {blocked[next_stage]["reason"]}'
            if blocked else NEXT_ACTION.get(next_stage, 'Review the completed delivery and verified lessons.')
        )
        if state.get('nextAction') != expected_action:
            raise ValueError('nextAction does not match the current stage and blocker')

    def _atomic_write(self, path: Path, payload: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(prefix=f'.{path.name}.', suffix='.tmp', dir=path.parent)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if temporary.exists():
                temporary.unlink()

    def save(self) -> None:
        payload = (json.dumps(self.state, indent=2) + '\n').encode('utf-8')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and not self._recovered_from_backup:
            # Only a valid primary is worthy of becoming the recovery copy.
            try:
                previous = self.path.read_bytes()
                previous_state = json.loads(previous.decode('utf-8-sig'))
                self._validate_state(previous_state)
            except (UnicodeError, json.JSONDecodeError, ValueError):
                pass
            else:
                self._atomic_write(self.backup_path, previous)
        self._atomic_write(self.path, payload)
        self._recovered_from_backup = False

    def _next_incomplete(self) -> str | None:
        return next((stage for stage in STAGES if stage not in self.state['completedTasks']), None)

    def _sync(self) -> None:
        next_stage = self._next_incomplete()
        self.state['currentPhase'] = next_stage or 'complete'
        self.state['inProgressTasks'] = [next_stage] if next_stage else []
        self.state['pendingTasks'] = [stage for stage in STAGES if stage not in self.state['completedTasks'] and stage != next_stage]
        self.state['nextAction'] = NEXT_ACTION.get(next_stage, 'Review the completed delivery and verified lessons.')

    def _collect_evidence(self, evidence_paths: list[Path]) -> list[dict]:
        if not evidence_paths:
            raise ValueError('At least one evidence file is required')
        evidence = []
        for path in evidence_paths:
            resolved = Path(path).resolve()
            if not resolved.is_file() or resolved.stat().st_size == 0:
                raise ValueError(f'Missing or empty evidence: {resolved}')
            evidence.append({'path': str(resolved), 'sha256': sha256(resolved), 'bytes': resolved.stat().st_size})
        return evidence

    def complete(
        self,
        stage: str,
        evidence_paths: list[Path],
        workspaces: dict | None = None,
        worker: str | None = None,
        owned_paths: list[str] | None = None,
        test_results: list[dict] | None = None,
    ) -> dict:
        if stage not in STAGES:
            raise ValueError(f'Unknown stage {stage}')
        if stage in self.state['blockedTasks']:
            raise ValueError(f'Stage {stage} is blocked and must be unblocked before completion')
        if worker is not None:
            _nonempty_string(worker, 'worker')
        if owned_paths is not None and (
            not isinstance(owned_paths, list) or any(not isinstance(path, str) or not path.strip() for path in owned_paths)
        ):
            raise ValueError('owned_paths must be a list of nonempty strings')
        if test_results is not None:
            _validate_test_results(test_results, 'test_results')
        if workspaces is not None:
            if not isinstance(workspaces, dict):
                raise ValueError('workspaces must be an object')
            for name, workspace in workspaces.items():
                _nonempty_string(name, 'workspace name')
                _nonempty_string(workspace, f'workspace {name}')

        existing = self.state['completedTasks'].get(stage)
        if existing is None:
            next_stage = self._next_incomplete()
            if stage != next_stage:
                raise ValueError(f'Stage {stage} is not the next required gate: {next_stage}')
        evidence = self._collect_evidence(evidence_paths)
        if existing is not None:
            unchanged = evidence == existing.get('evidence', [])
            if worker is not None or existing.get('worker') is not None:
                unchanged = unchanged and worker == existing.get('worker')
            if owned_paths is not None or existing.get('ownedPaths'):
                unchanged = unchanged and (owned_paths or []) == existing.get('ownedPaths', [])
            if test_results is not None or existing.get('testResults'):
                unchanged = unchanged and (test_results or []) == existing.get('testResults', [])
            if workspaces:
                unchanged = unchanged and all(self.state['workspaces'].get(key) == value for key, value in workspaces.items())
            if unchanged:
                return self.state
            raise ValueError(f'Stage {stage} is already completed with different completion evidence or metadata')
        if stage == 'test' and (not test_results or not all(result['passed'] for result in test_results)):
            raise ValueError('The test stage requires a nonempty structured test result list with all results passed')

        now = datetime.now(timezone.utc).isoformat()
        self.state['completedTasks'][stage] = {
            'completedAt': now,
            'evidence': evidence,
            'worker': worker,
            'ownedPaths': list(owned_paths or []),
            'testResults': test_results or [],
        }
        if workspaces:
            self.state['workspaces'].update(workspaces)
        self.state['lastSuccessfulVerification'] = {'stage': stage, 'completedAt': now, 'evidenceCount': len(evidence)}
        self._sync()
        self.save()
        return self.state

    def fail(self, stage: str, reason: str) -> dict:
        if stage not in STAGES:
            raise ValueError(f'Unknown stage {stage}')
        next_stage = self._next_incomplete()
        if stage != next_stage:
            raise ValueError(f'Stage {stage} cannot fail because it is not the current next-incomplete stage: {next_stage}')
        _nonempty_string(reason, 'reason')
        recorded_at = datetime.now(timezone.utc).isoformat()
        failure = {'stage': stage, 'reason': reason, 'recordedAt': recorded_at}
        self.state.setdefault('failureHistory', []).append(failure)
        self.state['blockedTasks'][stage] = {'reason': reason, 'recordedAt': recorded_at}
        self.state['inProgressTasks'] = []
        self.state['nextAction'] = f'Resolve blocked stage {stage}: {reason}'
        self.save()
        return self.state

    def unblock(self, stage: str) -> dict:
        if stage not in STAGES:
            raise ValueError(f'Unknown stage {stage}')
        if stage not in self.state['blockedTasks']:
            raise ValueError(f'Stage {stage} is not blocked')
        self.state['blockedTasks'].pop(stage)
        self._sync()
        self.save()
        return self.state


def _json_test_result(value: str) -> dict:
    try:
        result = json.loads(value)
    except json.JSONDecodeError as error:
        raise argparse.ArgumentTypeError(f'Invalid test-result JSON: {error}') from error
    if not isinstance(result, dict):
        raise argparse.ArgumentTypeError('A test result must be a JSON object')
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['status', 'next', 'complete', 'fail', 'unblock'])
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--objective')
    parser.add_argument('--stage', choices=STAGES)
    parser.add_argument('--evidence', type=Path, nargs='+')
    parser.add_argument('--reason')
    parser.add_argument('--workspace', action='append', help='name=path')
    parser.add_argument('--worker')
    parser.add_argument('--owned-path', action='append', default=[])
    parser.add_argument('--test-result', action='append', type=_json_test_result, default=[], help='JSON object with name and passed')
    args = parser.parse_args()
    delivery = Delivery(args.state, args.objective)
    if args.command in {'status', 'next'}:
        print(json.dumps(delivery.state, indent=2))
        return 0
    if not args.stage:
        parser.error('--stage is required')
    if args.command == 'complete':
        if not args.evidence:
            parser.error('--evidence is required')
        try:
            workspaces = dict(item.split('=', 1) for item in args.workspace or [])
        except ValueError as error:
            parser.error(f'--workspace must be name=path: {error}')
        result = delivery.complete(
            args.stage,
            args.evidence,
            workspaces,
            worker=args.worker,
            owned_paths=args.owned_path,
            test_results=args.test_result,
        )
    elif args.command == 'fail':
        if not args.reason:
            parser.error('--reason is required')
        result = delivery.fail(args.stage, args.reason)
    else:
        result = delivery.unblock(args.stage)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(json.dumps({'error': str(error)}))
        sys.exit(1)
