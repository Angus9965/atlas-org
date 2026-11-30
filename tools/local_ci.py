r"""Run the ATLAS Python CI contract locally with isolated environments.

Example:
  python tools/local_ci.py --repo C:\ATLAS\workspaces\demo --output C:\ATLAS-Backups\ci
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

DEFAULT_PYTHON = r'C:\Users\Angus\AppData\Local\Python\pythoncore-3.14-64\python.exe'
DEFAULT_ENVS = Path(r'C:\ATLAS\tools\ci-envs')


def venv_python(root: Path) -> Path:
    return root / 'Scripts' / 'python.exe'


def create_venv(system_python: str, root: Path) -> None:
    if venv_python(root).exists():
        return
    root.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([system_python, '-m', 'venv', str(root)], check=True, timeout=300)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--python', default=DEFAULT_PYTHON)
    parser.add_argument('--env-root', type=Path, default=DEFAULT_ENVS)
    parser.add_argument('--skip-install', action='store_true')
    args = parser.parse_args()
    repo = args.repo.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if not repo.is_dir():
        raise SystemExit(f'Not a repository directory: {repo}')
    project_env = args.env_root / f'{repo.name}-project'
    tools_env = args.env_root / f'{repo.name}-tools'
    create_venv(args.python, project_env)
    create_venv(args.python, tools_env)
    project = str(venv_python(project_env))
    tools = str(venv_python(tools_env))
    records: list[dict[str, object]] = []

    def run(name: str, command: list[str], timeout: int = 600) -> bool:
        started = datetime.now(timezone.utc)
        try:
            result = subprocess.run(command, cwd=repo, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=timeout)
            code = result.returncode
            stdout, stderr = result.stdout, result.stderr
        except subprocess.TimeoutExpired as error:
            code = 124
            stdout = error.stdout or b''
            stderr = (error.stderr or b'') + b'\nSTEP TIMEOUT'
        (output / f'{len(records):02d}-{name}.stdout.txt').write_bytes(stdout)
        (output / f'{len(records):02d}-{name}.stderr.txt').write_bytes(stderr)
        record = {
            'name': name,
            'command': command,
            'exitCode': code,
            'startedAt': started.isoformat(),
            'endedAt': datetime.now(timezone.utc).isoformat(),
        }
        records.append(record)
        print(f"{name}: exit {code}")
        return code == 0

    if not args.skip_install:
        if not run('project-dependencies', [project, '-m', 'pip', 'install', '--upgrade', 'pip']):
            return finish(output, records, False)
        if (repo / 'requirements.txt').exists():
            if not run('project-requirements', [project, '-m', 'pip', 'install', '-r', 'requirements.txt']):
                return finish(output, records, False)
        if (repo / 'pyproject.toml').exists():
            if not run('project-editable', [project, '-m', 'pip', 'install', '-e', '.']):
                return finish(output, records, False)
        if not run('ci-tools', [tools, '-m', 'pip', 'install', '--upgrade', 'pip', 'build', 'twine', 'bandit', 'pip-audit']):
            return finish(output, records, False)

    passed = run('unit-tests', [project, '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-v'])
    if (repo / 'pyproject.toml').exists():
        passed = run('build', [tools, '-m', 'build']) and passed
        distributions = sorted((repo / 'dist').glob('*'))
        if distributions:
            passed = run('distribution-check', [tools, '-m', 'twine', 'check', *map(str, distributions)]) and passed
        else:
            passed = False
    if (repo / 'src').is_dir():
        passed = run('bandit', [tools, '-m', 'bandit', '-r', 'src', '-f', 'screen']) and passed
    if (repo / 'requirements.txt').exists():
        passed = run('dependency-audit', [tools, '-m', 'pip_audit', '-r', 'requirements.txt']) and passed
    scanner = repo / '.github' / 'scripts' / 'scan_secrets.py'
    if scanner.exists():
        passed = run('secret-scan', [project, str(scanner), '.']) and passed
    return finish(output, records, passed)


def finish(output: Path, records: list[dict[str, object]], passed: bool) -> int:
    report = {
        'verifiedAt': datetime.now(timezone.utc).isoformat(),
        'passed': passed,
        'steps': records,
        'hostedGitHubActionsExecuted': False,
        'note': 'Local equivalent CI execution only; workflow syntax is validated separately.',
    }
    (output / 'local-ci-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'passed': passed, 'steps': len(records), 'report': str(output / 'local-ci-report.json')}, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
