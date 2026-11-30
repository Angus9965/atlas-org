"""Read-only Expo/React Native architecture and risk audit."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys


def source_findings(relative: str, text: str) -> list[dict]:
    findings = []
    def add(id: str, severity: str, needle: str, evidence: str, recommendation: str) -> None:
        if needle in text:
            line = next((index for index, value in enumerate(text.splitlines(), 1) if needle in value), None)
            findings.append({'id': id, 'severity': severity, 'file': relative, 'line': line, 'evidence': evidence, 'recommendation': recommendation})
    add('insecure-encryption', 'critical', 'function obfuscate', 'Custom XOR obfuscation is used while the application claims encryption at rest.', 'Migrate to authenticated encryption with versioned records and tamper tests.')
    add('silent-data-loss', 'high', 'return [];', 'A catch path can turn read/parse/decryption failures into an empty record list.', 'Distinguish empty data from corruption and surface a recoverable error state.')
    add('write-race', 'high', 'records = await storage.getRecords()', 'Read-modify-write persistence can lose concurrent updates without serialization.', 'Serialize mutations with an async mutex/queue and add concurrency tests.')
    add('legacy-encoding', 'medium', 'unescape(encodeURIComponent', 'Legacy escape/unescape encoding is fragile and can corrupt Unicode or throw.', 'Use explicit UTF-8 byte conversion and authenticated encrypted encoding.')
    add('plain-export-only', 'medium', 'Share.share({ message: json', 'Export shares JSON text rather than a versioned downloadable file and may leak sensitive records unintentionally.', 'Use an explicit versioned file/export confirmation and redaction policy.')
    add('accessibility-labels', 'medium', 'TouchableOpacity', 'Interactive controls require explicit accessible names/roles/states; static review alone cannot prove them.', 'Add accessibilityLabel/role/state and UI tests for every actionable control.')
    return findings


def analyze(repo: Path, run_audit: bool = True) -> dict:
    package = json.loads((repo / 'package.json').read_text(encoding='utf-8-sig'))
    app = json.loads((repo / 'app.json').read_text(encoding='utf-8-sig'))
    dependencies = package.get('dependencies') or {}
    dev_dependencies = package.get('devDependencies') or {}
    src = repo / 'src'
    source_files = sorted(p for p in src.rglob('*') if p.is_file() and p.suffix in {'.ts', '.tsx', '.js', '.jsx'})
    components = []
    tests = []
    for path in source_files:
        text = path.read_text(encoding='utf-8-sig')
        relative = str(path.relative_to(repo))
        if '__tests__' in path.parts or '.test.' in path.name or '.spec.' in path.name:
            tests.append({'file': relative, 'testCases': len(re.findall(r'\b(?:it|test)\s*\(', text))})
        else:
            imports = re.findall(r"from\s+['\"]([^'\"]+)['\"]", text)
            components.append({'file': relative, 'imports': imports, 'lines': len(text.splitlines())})
    findings = []
    for path in source_files:
        findings.extend(source_findings(str(path.relative_to(repo)), path.read_text(encoding='utf-8-sig')))
    if 'expo-location' not in dependencies:
        findings.append({'id': 'location-unavailable', 'severity': 'medium', 'file': 'package.json', 'line': None, 'evidence': 'No expo-location dependency; v1 documents device location as a no-op.', 'recommendation': 'Implement permission-aware device location with manual-coordinate fallback and tests.'})
    audit = {'available': False}
    if run_audit:
        process = subprocess.run([shutil.which('npm'), 'audit', '--json'], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=300)
        try:
            data = json.loads(process.stdout)
            audit = {'available': True, 'exitCode': process.returncode, 'vulnerabilities': (data.get('metadata') or {}).get('vulnerabilities'), 'dependencies': (data.get('metadata') or {}).get('dependencies')}
        except (json.JSONDecodeError, TypeError):
            audit = {'available': False, 'exitCode': process.returncode}
    return {
        'repository': str(repo),
        'technology': {'expo': dependencies.get('expo'), 'reactNative': dependencies.get('react-native'), 'react': dependencies.get('react'), 'typescript': dependencies.get('typescript') or dev_dependencies.get('typescript'), 'navigation': {name: version for name, version in dependencies.items() if name.startswith('@react-navigation')}, 'appName': (app.get('expo') or app).get('name')},
        'scripts': package.get('scripts') or {},
        'components': components,
        'tests': tests,
        'features': feature_inventory(app, components),
        'securityFindings': findings,
        'dependencyAudit': audit,
        'ciPresent': (repo / '.github/workflows').exists(),
        'performanceFindings': performance_findings(components),
    }


def feature_inventory(app: dict, components: list[dict]) -> list[str]:
    names = {(app.get('expo') or app).get('name', 'Application')}
    features = ['Local record creation, update, deletion, and JSON export']
    files = ' '.join(item['file'].lower() for item in components)
    if 'photo' in files:
        features.append('Photo attachment')
    if 'settings' in files:
        features.append('Settings and destructive data clearing')
    if 'recordlist' in files:
        features.append('Searchable record list')
    return features


def performance_findings(components: list[dict]) -> list[dict]:
    findings = []
    for item in components:
        if 'RecordListScreen' in item['file']:
            findings.append({'severity': 'low', 'area': 'record-list rendering', 'finding': 'Filtering, date formatting, and row rendering occur during each render; large-record benchmarks are missing.'})
        if 'Photo' in item['file']:
            findings.append({'severity': 'medium', 'area': 'photo memory/storage', 'finding': 'Photo compression, dimensions, storage limits, and large-gallery benchmarks are missing.'})
    return findings


def markdown(report: dict) -> str:
    tech = report['technology']
    lines = ['# Comprehensive Expo application audit', '', f"Repository: `{report['repository']}`", '', '## Architecture map', '', f"- Application: {tech['appName']}", f"- Expo: {tech['expo']}; React Native: {tech['reactNative']}; React: {tech['react']}", f"- TypeScript: {tech['typescript']}", f"- Navigation: {tech['navigation']}", f"- Components: {len(report['components'])}; test files: {len(report['tests'])}; CI present: {report['ciPresent']}", '', '## Feature inventory', '']
    lines.extend(f'- {feature}' for feature in report['features'])
    lines.extend(['', '## Security, reliability, UX, and technical-debt findings', ''])
    lines.extend(f"- **{item['severity']} {item['id']}** — {item['file']}:{item['line'] or 'n/a'} — {item['evidence']} **Correction:** {item['recommendation']}" for item in report['securityFindings'])
    lines.extend(['', '## Dependency audit', '', '```json', json.dumps(report['dependencyAudit'], indent=2), '```', '', '## Performance findings', ''])
    lines.extend(f"- {item['severity']}: {item['area']} — {item['finding']}" for item in report['performanceFindings'])
    lines.extend(['', '## Required roadmap', '', '1. Address insecure storage and silent data loss with migration/concurrency tests.', '2. Upgrade and verify Expo/React Navigation dependencies and CI.', '3. Implement accessible navigation, device location, resilient export, and UI states.', '4. Add UI, corruption, migration, concurrency, security, and performance evidence.', '5. Prepare release notes/artifacts/staging only; no production deployment.'])
    return '\n'.join(lines) + '\n'


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('repo', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--skip-audit', action='store_true')
    args = parser.parse_args()
    repo, output = args.repo.resolve(), args.output.resolve()
    report = analyze(repo, run_audit=not args.skip_audit)
    report['generatedAt'] = datetime.now(timezone.utc).isoformat()
    report['targetRepositoryModified'] = False
    output.mkdir(parents=True, exist_ok=True)
    (output / 'expo-audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (output / 'expo-audit.md').write_text(markdown(report), encoding='utf-8')
    print(json.dumps({'repository': str(repo), 'components': len(report['components']), 'testFiles': len(report['tests']), 'securityFindingCount': len(report['securityFindings']), 'dependencyAudit': report['dependencyAudit'], 'output': str(output), 'targetRepositoryModified': False}, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
