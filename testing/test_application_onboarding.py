from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import shutil
import uuid
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
import application_onboarding as onboarding
from atlas_orchestration import validate_work_order


class OnboardingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()

    def tearDown(self):
        self.temporary.cleanup()

    def write(self, relative, content='sample'):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
        return path

    def healthy(self):
        self.write('README.md', '# Synthetic\npython -m unittest discover -s tests -v\n')
        self.write('ARCHITECTURE.md', '# Architecture\n')
        self.write('SECURITY.md', '# Security\n')
        self.write('.gitignore', '__pycache__/\n')
        self.write('pyproject.toml', '[project]\nname="demo"\nversion="1.0.0"\ndependencies=["toml>=1"]\n')
        self.write('src/demo.py', 'def add(left, right):\n    return left + right\n')
        self.write('tests/test_demo.py', 'def test_add():\n    assert True\n')
        self.write('.github/workflows/ci.yml', 'name: CI\n')

    def base(self):
        return {'repository': str(self.repo), 'documentation': [], 'testFiles': [], 'workflowFiles': [],
                'trackedGeneratedArtifacts': [], 'git': {'uncommittedPaths': []}}

    def test_missing_controls_are_prioritized(self):
        report = self.base()
        result = onboarding.risks(report)
        self.assertIn('missing-readme', {x['id'] for x in result})
        self.assertIn('missing-tests', {x['id'] for x in result})
        self.assertTrue(any(x['task'].startswith('Create a smallest') for x in onboarding.roadmap(report)))

    def test_healthy_baseline_has_no_false_missing_controls(self):
        report = self.base()
        report.update(documentation=['README.md'], testFiles=['tests/test_app.py'], workflowFiles=['.github/workflows/ci.yml'])
        result = onboarding.risks(report)
        self.assertNotIn('missing-readme', {x['id'] for x in result})
        self.assertNotIn('missing-tests', {x['id'] for x in result})
        self.assertNotIn('missing-ci', {x['id'] for x in result})

    def test_inspect_inventory_is_deterministic_and_components_discovered(self):
        self.healthy()
        with mock.patch.object(onboarding, 'git', return_value=''):
            first = onboarding.inspect(self.repo)
            second = onboarding.inspect(self.repo)
        self.assertEqual(first, second)
        self.assertNotIn('generatedAt', first)
        self.assertEqual(first['components'][0]['names'], ['add'])
        self.assertEqual(first['featureInventory']['testCommand'], 'python -m unittest discover -s tests -v')
        self.assertIn('toml>=1', first['declaredDependencies'])
        self.assertFalse(first['git']['present'])
        self.assertTrue(all('evidence' in risk and 'confidence' in risk for risk in first['risks']))

    def test_conventional_app_tests_file_prevents_false_missing_tests(self):
        self.healthy()
        (self.repo / 'tests' / 'test_demo.py').unlink()
        self.write('app/tests.py', 'class SyntheticTests:\n    pass\n')
        with mock.patch.object(onboarding, 'git', return_value=''):
            report = onboarding.inspect(self.repo)
        self.assertEqual(report['testFiles'], ['app/tests.py'])
        self.assertTrue(report['featureInventory']['hasTests'])
        self.assertNotIn('missing-tests', {risk['id'] for risk in report['risks']})

    def test_package_and_requirements_dependencies_and_unpinned_risk(self):
        self.healthy()
        self.write('package.json', '{"dependencies":{"react":"^19.0.0"},"devDependencies":{"jest":"30.0.0"}}')
        self.write('requirements.txt', 'demo>=1\nexact==2\n')
        with mock.patch.object(onboarding, 'git', return_value=''):
            report = onboarding.inspect(self.repo)
        self.assertIn('react@^19.0.0', report['declaredDependencies'])
        self.assertIn('jest@30.0.0', report['declaredDependencies'])
        self.assertIn('unpinned-dependencies', {risk['id'] for risk in report['risks']})

    def test_malformed_manifests_fail_cleanly(self):
        self.healthy()
        self.write('pyproject.toml', '[project\ninvalid')
        with mock.patch.object(onboarding, 'git', return_value=''), self.assertRaises(onboarding.AuditError):
            onboarding.inspect(self.repo)
        self.write('pyproject.toml', '[project]\nname="demo"\nversion="1"\n')
        self.write('package.json', '{bad json')
        with mock.patch.object(onboarding, 'git', return_value=''), self.assertRaises(onboarding.AuditError):
            onboarding.inspect(self.repo)

    def test_invalid_dependency_types_return_two_without_partial_report(self):
        self.healthy()
        self.write('pyproject.toml', '[project]\nname="demo"\nversion="1"\ndependencies=1\n')
        output = self.root / 'invalid-dependencies'
        argv = ['audit', str(self.repo), '--output', str(output)]
        stdout = io.StringIO()
        with mock.patch.object(onboarding, 'git', return_value=''), mock.patch.object(sys, 'argv', argv), redirect_stdout(stdout):
            self.assertEqual(onboarding.main(), 2)
        self.assertNotIn('Traceback', stdout.getvalue())
        self.assertFalse(output.exists())
        self.write('pyproject.toml', '[project]\nname="demo"\nversion="1"\ndependencies=["ok", 2]\n')
        with mock.patch.object(onboarding, 'git', return_value=''), mock.patch.object(sys, 'argv', argv), redirect_stdout(io.StringIO()):
            self.assertEqual(onboarding.main(), 2)
        self.assertFalse(output.exists())

    def test_git_wrapper_preserves_status_whitespace_and_nul_records(self):
        completed = subprocess.CompletedProcess(['git'], 0, stdout=' M src/demo.py\0', stderr='')
        with mock.patch.object(onboarding.subprocess, 'run', return_value=completed):
            raw = onboarding.git(self.repo, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--', '.')
        self.assertEqual(raw, ' M src/demo.py\0')
        self.assertEqual(onboarding.parse_status(raw)[0]['path'], 'src/demo.py')
        def fake_run(command, **kwargs):
            args = tuple(command[3:])
            output = ' M src/demo.py\0' if args == ('status', '--porcelain=v1', '-z', '--untracked-files=all', '--', '.') else ''
            return subprocess.CompletedProcess(command, 0, stdout=output, stderr='')
        with mock.patch.object(onboarding.subprocess, 'run', side_effect=fake_run):
            report = onboarding.inspect(self.repo)
        self.assertEqual(report['git']['uncommittedPaths'], ['src/demo.py'])
        self.assertNotIn('rc/demo.py', report['git']['uncommittedPaths'])
        recommendation = next(item for item in report['recommendations'] if item['id'] == 'risk-uncommitted-work')
        self.assertEqual(recommendation['ownedPaths'], ['src/demo.py'])

    def test_falsy_invalid_pyproject_types_return_two_without_output(self):
        self.healthy()
        cases = [
            'project=[]\n',
            '[project]\nname="demo"\nversion="1"\ndependencies=0\n',
            '[project]\nname="demo"\nversion="1"\ndependencies=""\n',
            '[project]\nname="demo"\nversion="1"\ndependencies={}\n',
        ]
        for content in cases:
            with self.subTest(content=content):
                self.write('pyproject.toml', content)
                output = self.root / 'falsy-invalid'
                argv = ['audit', str(self.repo), '--output', str(output)]
                stdout = io.StringIO()
                with mock.patch.object(onboarding, 'git', return_value=''), mock.patch.object(sys, 'argv', argv), redirect_stdout(stdout):
                    self.assertEqual(onboarding.main(), 2)
                self.assertNotIn('Traceback', stdout.getvalue())
                self.assertFalse(output.exists())

    def test_status_parser_handles_modified_untracked_renamed_and_quoted_paths(self):
        raw = ' M src/demo.py\0?? tests/new.py\0R  src/new.py\0src/old.py\0'
        records = onboarding.parse_status(raw)
        self.assertEqual([item['path'] for item in records], ['src/demo.py', 'tests/new.py', 'src/new.py'])
        self.assertEqual(records[2]['previousPath'], 'src/old.py')
        quoted = onboarding.parse_status('R  "src/old name.py" -> "src/new name.py"')
        self.assertEqual(quoted[0]['path'], 'src/new name.py')
        self.assertEqual(quoted[0]['previousPath'], 'src/old name.py')

    def test_missing_repo_and_output_inside_target_rejected(self):
        with self.assertRaises(onboarding.AuditError):
            onboarding.inspect(self.root / 'missing')
        output = io.StringIO()
        with mock.patch.object(sys, 'argv', ['audit', str(self.root / 'missing'), '--output', str(self.root / 'evidence')]), redirect_stdout(output):
            code = onboarding.main()
        self.assertEqual(code, 2)
        self.assertNotIn('Traceback', output.getvalue())
        with mock.patch.object(sys, 'argv', ['audit', str(self.repo), '--output', str(self.repo / 'evidence')]), redirect_stdout(io.StringIO()):
            self.assertEqual(onboarding.main(), 2)
        self.assertFalse((self.repo / 'evidence').exists())

    def test_main_preserves_target_and_writes_actual_fingerprints(self):
        self.healthy()
        output = self.root / 'evidence'
        argv = ['audit', str(self.repo), '--output', str(output)]
        with mock.patch.object(onboarding, 'git', return_value=''), mock.patch.object(sys, 'argv', argv), redirect_stdout(io.StringIO()):
            self.assertEqual(onboarding.main(), 0)
        report = json.loads((output / 'onboarding-audit.json').read_text(encoding='utf-8'))
        self.assertFalse(report['targetRepositoryModified'])
        self.assertEqual(report['targetFingerprintBefore'], report['targetFingerprintAfter'])
        self.assertEqual(len(report['targetFingerprintBefore']), 64)
        self.assertIn('generatedAt', report)
        self.assertIn('Bounded recommendations', (output / 'onboarding-audit.md').read_text(encoding='utf-8'))

    def test_fingerprint_changes_with_content(self):
        path = self.write('src/value.py', 'VALUE = 1\n')
        first, _ = onboarding.fingerprint(self.repo)
        path.write_text('VALUE = 2\n', encoding='utf-8')
        second, _ = onboarding.fingerprint(self.repo)
        self.assertNotEqual(first, second)

    def test_secret_content_is_never_read_or_reported(self):
        self.write('src/ok.py', 'VALUE = 1\n')
        secret = self.write('.env', 'SYNTHETIC_SECRET_' 'NEVER_READ=abcd1234\n')
        secret_source = self.write('.env.py', "SEC" "RET = 'abcd1234'\n")
        original_open = Path.open
        def guarded(path, *args, **kwargs):
            if path in {secret, secret_source}:
                raise AssertionError('secret content was read')
            return original_open(path, *args, **kwargs)
        with mock.patch.object(Path, 'open', guarded):
            digest, excluded = onboarding.fingerprint(self.repo)
        self.assertEqual(excluded, ['.env', '.env.py'])
        self.assertEqual(len(digest), 64)
        self.assertNotIn('abcd1234', json.dumps(excluded))
        with mock.patch.object(Path, 'open', guarded), mock.patch.object(onboarding, 'git', return_value=''):
            report = onboarding.inspect(self.repo)
        self.assertEqual(report['secretFilesExcludedFromContentRead'], ['.env', '.env.py'])
        self.assertNotIn('.env.py', [item['path'] for item in report['components']])
        self.assertIn('.env.py', [item['path'] for item in report['sourceInventory']])
        self.assertNotIn('abcd1234', json.dumps(report))
        output = self.root / 'secret-audit'
        argv = ['audit', str(self.repo), '--output', str(output)]
        with mock.patch.object(Path, 'open', guarded), mock.patch.object(onboarding, 'git', return_value=''), \
                mock.patch.object(sys, 'argv', argv), redirect_stdout(io.StringIO()):
            self.assertEqual(onboarding.main(), 0)
        cli_report = json.loads((output / 'onboarding-audit.json').read_text(encoding='utf-8'))
        self.assertFalse(cli_report['targetRepositoryModified'])
        self.assertNotIn('abcd1234', json.dumps(cli_report))

    def test_recommendations_match_work_order_contract(self):
        self.healthy()
        (self.repo / '.gitignore').unlink()
        with mock.patch.object(onboarding, 'git', side_effect=lambda repo, *args: ' M src/demo.py\0' if args == ('status', '--porcelain=v1', '-z', '--untracked-files=all', '--', '.') else ''):
            report = onboarding.inspect(self.repo)
        self.assertTrue(report['recommendations'])
        for item in report['recommendations']:
            for field in ('id', 'title', 'problem', 'owner', 'ownedPaths', 'acceptanceTests', 'requiredEvidence', 'dependencies', 'rollback', 'stopConditions', 'priority'):
                self.assertIn(field, item)
            order = dict(item, targetClassification='disposable-synthetic', actionClass='routine-local', worker='synthetic-worker', workspace=str(self.repo), role='implementer')
            validate_work_order(order)
        uncommitted = next(item for item in report['recommendations'] if item['id'] == 'risk-uncommitted-work')
        self.assertTrue(all(item['id'] == uncommitted['id'] or uncommitted['id'] in item['dependencies'] for item in report['recommendations']))

    def test_large_file_and_accessibility_are_heuristics(self):
        self.healthy()
        self.write('src/component.tsx', 'export function Button() { return null; }\n')
        large = self.repo / 'src' / 'large.bin'
        large.write_bytes(b'\0' * (1024 * 1024 + 1))
        with mock.patch.object(onboarding, 'git', return_value=''):
            report = onboarding.inspect(self.repo)
        ids = {risk['id'] for risk in report['risks']}
        self.assertIn('large-files', ids)
        self.assertIn('accessibility-review', ids)
        confidence = {risk['id']: risk['confidence'] for risk in report['risks']}
        self.assertEqual(confidence['large-files'], 'medium')
        self.assertEqual(confidence['accessibility-review'], 'medium')

    def test_linked_root_is_rejected_and_nested_link_not_followed(self):
        self.healthy()
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'secret.py').write_text('VALUE = 1\n', encoding='utf-8')
        link = self.repo / 'src' / 'linked'
        try:
            os.symlink(outside, link, target_is_directory=True)
        except (NotImplementedError, OSError):
            result = subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(outside)], capture_output=True)
            if result.returncode:
                self.skipTest('directory links unavailable')
        with mock.patch.object(onboarding, 'git', return_value=''):
            report = onboarding.inspect(self.repo)
        self.assertNotIn('src/linked/secret.py', [item['path'] for item in report['sourceInventory']])
        with self.assertRaises(onboarding.AuditError):
            onboarding.inspect(link)

    def test_git_generated_and_uncommitted_findings(self):
        self.healthy()
        def fake_git(repo, *args):
            return {
                ('rev-parse', '--git-dir'): '.git',
                ('ls-files',): 'src/demo.py\nsrc/demo.egg-info/PKG-INFO\n',
                ('status', '--porcelain=v1', '-z', '--untracked-files=all', '--', '.'): ' M src/demo.py\0',
                ('rev-list', '--all', '--count'): '2',
            }.get(args, '')
        with mock.patch.object(onboarding, 'git', side_effect=fake_git):
            report = onboarding.inspect(self.repo)
        self.assertTrue(report['git']['present'])
        self.assertEqual(report['git']['commitCount'], 2)
        self.assertIn('generated-artifacts', {risk['id'] for risk in report['risks']})
        self.assertIn('uncommitted-work', {risk['id'] for risk in report['risks']})

    def test_git_status_pathspec_excludes_parent_repository_paths(self):
        self.healthy()
        status_commands = []
        def fake_run(command, **kwargs):
            args = tuple(command[3:])
            output = ''
            if args[:4] == ('status', '--porcelain=v1', '-z', '--untracked-files=all'):
                status_commands.append(args)
                # Simulate a parent repository: only the scoped invocation omits org-wide paths.
                output = '?? src/demo.py\0' if args[-2:] == ('--', '.') else ' M tools/unrelated.py\0?? src/demo.py\0'
            return subprocess.CompletedProcess(command, 0, stdout=output, stderr='')
        with mock.patch.object(onboarding.subprocess, 'run', side_effect=fake_run):
            report = onboarding.inspect(self.repo)
        self.assertEqual(status_commands, [
            ('status', '--porcelain=v1', '-z', '--untracked-files=all', '--', '.'),
        ])
        self.assertEqual(report['git']['uncommittedPaths'], ['src/demo.py'])
        self.assertNotIn('tools/unrelated.py', report['git']['uncommittedPaths'])
        recommendation = next(item for item in report['recommendations'] if item['id'] == 'risk-uncommitted-work')
        self.assertEqual(recommendation['ownedPaths'], ['src/demo.py'])
        self.assertNotIn('tools/unrelated.py', recommendation['ownedPaths'])

    def test_nested_target_normalizes_nul_status_and_excludes_outside_previous_path(self):
        self.healthy()
        prefix = 'nested/target/'
        raw = (' M nested/target/src/modified.py\0'
               '?? nested/target/tests/new.py\0'
               'R  nested/target/src/new.py\0nested/target/src/old.py\0'
               'R  nested/target/src/imported.py\0nested/other/outside-previous.py\0'
               ' M nested/other/current-outside.py\0')
        calls = []
        def fake_git(repo, *args):
            calls.append(args)
            if args == ('rev-parse', '--show-prefix'):
                return prefix
            if args == ('status', '--porcelain=v1', '-z', '--untracked-files=all', '--', '.'):
                return raw
            return ''
        with mock.patch.object(onboarding, 'git', side_effect=fake_git):
            report = onboarding.inspect(self.repo)
        self.assertIn(('rev-parse', '--show-prefix'), calls)
        expected = ['src/imported.py', 'src/modified.py', 'src/new.py', 'src/old.py', 'tests/new.py']
        self.assertEqual(report['git']['uncommittedPaths'], expected)
        self.assertEqual([item['path'] for item in report['git']['uncommittedRecords']], [
            'src/modified.py', 'tests/new.py', 'src/new.py', 'src/imported.py',
        ])
        inside_rename = report['git']['uncommittedRecords'][2]
        self.assertEqual(inside_rename['previousPath'], 'src/old.py')
        self.assertIn('R', inside_rename['status'])
        outside_previous = report['git']['uncommittedRecords'][3]
        self.assertNotIn('previousPath', outside_previous)
        self.assertTrue(outside_previous['previousPathOutsideTarget'])
        self.assertIn('R', outside_previous['status'])
        recommendation = next(item for item in report['recommendations'] if item['id'] == 'risk-uncommitted-work')
        self.assertEqual(recommendation['ownedPaths'], expected)
        self.assertNotIn('outside-previous.py', json.dumps(report['git']))
        self.assertNotIn('current-outside.py', json.dumps(report['git']))
        self.assertNotIn('outside-previous.py', json.dumps(recommendation))

    def test_nested_target_quoted_line_status_remains_compatible(self):
        self.healthy()
        raw = 'R  "nested/target/src/old name.py" -> "nested/target/src/new name.py"'
        def fake_git(repo, *args):
            if args == ('rev-parse', '--show-prefix'):
                return 'nested/target/'
            if args == ('status', '--porcelain=v1', '-z', '--untracked-files=all', '--', '.'):
                return raw
            return ''
        with mock.patch.object(onboarding, 'git', side_effect=fake_git):
            report = onboarding.inspect(self.repo)
        expected = ['src/new name.py', 'src/old name.py']
        self.assertEqual(report['git']['uncommittedPaths'], expected)
        self.assertEqual(report['git']['uncommittedRecords'], [
            {'status': 'R ', 'previousPath': 'src/old name.py', 'path': 'src/new name.py'},
        ])
        recommendation = next(item for item in report['recommendations'] if item['id'] == 'risk-uncommitted-work')
        self.assertEqual(recommendation['ownedPaths'], expected)

    def new_workspace_path(self):
        onboarding.WORKSPACES_ROOT.mkdir(parents=True, exist_ok=True)
        path = onboarding.WORKSPACES_ROOT / f'phase5-synthetic-{uuid.uuid4().hex}'
        self.assertFalse(path.exists())
        return path

    def run_cli(self, output, workspace=None, classification=None):
        argv = ['audit', str(self.repo), '--output', str(output)]
        if workspace is not None:
            argv.extend(['--prepare-workspace', str(workspace)])
        if classification is not None:
            argv.extend(['--target-classification', classification])
        stdout = io.StringIO()
        with mock.patch.object(onboarding, 'git', return_value=''), \
                mock.patch.object(sys, 'argv', argv), redirect_stdout(stdout):
            code = onboarding.main()
        return code, stdout.getvalue()

    def test_framework_and_exact_command_discovery_from_manifests(self):
        self.healthy()
        self.write('pyproject.toml', '[project]\nname="demo"\nversion="1"\ndependencies=["Django==5.0", "fastapi>=0.100"]\n'
                   '[build-system]\nrequires=["setuptools"]\nbuild-backend="setuptools.build_meta"\n'
                   '[tool.pytest.ini_options]\ntestpaths=["tests"]\n')
        self.write('package.json', json.dumps({
            'dependencies': {'react': '19.0.0', 'expo': '~54.0.0', 'react-native': '0.81.0'},
            'devDependencies': {'jest': '30.0.0'},
            'scripts': {'build': 'expo export', 'test': 'jest', 'test:ci': 'jest --ci'},
        }))
        with mock.patch.object(onboarding, 'git', return_value=''):
            report = onboarding.inspect(self.repo)
        frameworks = {item['name'] for item in report['frameworks']}
        self.assertTrue({'Python packaging', 'Django', 'FastAPI', 'Node.js package', 'React', 'Expo', 'React Native'} <= frameworks)
        self.assertIn('python -m build', report['baselineCommands']['build'])
        self.assertIn('npm run build', report['baselineCommands']['build'])
        self.assertIn('npm run test', report['baselineCommands']['test'])
        self.assertIn('npm run test:ci', report['baselineCommands']['test'])
        self.assertIn('python -m pytest tests', report['baselineCommands']['test'])
        self.assertTrue(all(item['evidence'] for item in report['commandDiscovery']['build']))

    def test_django_command_needs_only_manage_py_and_declared_django(self):
        self.write('pyproject.toml', '[project]\nname="demo"\nversion="1"\ndependencies=["Django==5.0"]\n')
        self.write('manage.py', 'def main():\n    pass\n')
        self.write('app/models.py', 'class Record:\n    pass\n')
        with mock.patch.object(onboarding, 'git', return_value=''):
            report = onboarding.inspect(self.repo)
        self.assertEqual(report['testFiles'], [])
        self.assertIn('python manage.py test', report['baselineCommands']['test'])
        self.assertEqual(report['featureInventory']['testCommand'], 'python manage.py test')
        django = next(item for item in report['commandDiscovery']['test']
                      if item['command'] == 'python manage.py test')
        self.assertEqual(django['evidence'], ['manage.py'])

    def test_functionality_product_ux_unknowns_and_secret_route_exclusion(self):
        self.healthy()
        self.write('src/api.py', 'from flask import Flask\napp = Flask(__name__)\n@app.get("/health")\ndef health():\n    return {"ok": True}\n')
        self.write('src/App.tsx', 'export function Dashboard() { return null; }\n')
        self.write('.env.py', 'from flask import Flask\napp = Flask(__name__)\n@app.get("/hidden")\ndef hidden():\n    pass\n')
        with mock.patch.object(onboarding, 'git', return_value=''):
            report = onboarding.inspect(self.repo)
        self.assertIn('/health', [route['path'] for route in report['httpRoutes']])
        self.assertNotIn('/hidden', [route['path'] for route in report['httpRoutes']])
        mapped = {(item['kind'], item['path']) for item in report['functionalityMap']}
        self.assertIn(('source-components', 'src/App.tsx'), mapped)
        self.assertIn(('http-route', 'src/api.py'), mapped)
        ux = report['productUXAnalysis']
        self.assertTrue(ux['facts'] and ux['heuristics'] and ux['unknowns'])
        self.assertIn('users-and-customers', {item['topic'] for item in ux['unknowns']})
        serialized = json.dumps(ux)
        self.assertIn('none are inferred', serialized)
        self.assertNotIn('typical user', serialized.lower())

    def test_implementation_plan_covers_all_stages_commands_and_boundaries(self):
        self.healthy()
        self.write('package.json', '{"scripts":{"build":"tsc","test":"node --test"}}')
        with mock.patch.object(onboarding, 'git', return_value=''):
            report = onboarding.inspect(self.repo)
        self.assertEqual([item['stage'] for item in report['implementationPlan']], list(onboarding.PLAN_STAGES))
        self.assertEqual([item['priority'] for item in report['implementationPlan']], list(range(1, 8)))
        self.assertTrue(all('recommendationIds' in item and 'approvalBoundary' in item for item in report['implementationPlan']))
        self.assertIn('npm run build', report['baselineCommands']['build'])
        self.assertIn('npm run test', report['baselineCommands']['test'])
        self.assertTrue(report['controlledIntegrationRequirements'])
        rendered = onboarding.markdown(report)
        self.assertIn('Prioritized implementation plan', rendered)
        self.assertIn('Controlled integration requirements', rendered)
        self.assertIn('Product and UX: unknowns', rendered)

    def test_prepare_workspace_copies_only_hashed_safe_synthetic_source_and_preserves_target(self):
        self.healthy()
        self.write('.env', 'SYNTHETIC_SECRET_' 'NEVER_COPY=abcd1234')
        self.write('.env.py', 'VALUE = "never copy"\n')
        self.write('src/generated.pyc', 'generated')
        self.write('dist/bundle.js', 'generated')
        before, _ = onboarding.fingerprint(self.repo)
        workspace = self.new_workspace_path()
        output = self.root / 'prepare-allow-evidence'
        try:
            code, stdout = self.run_cli(output, workspace, 'disposable-synthetic')
            self.assertEqual(code, 0, stdout)
            after, _ = onboarding.fingerprint(self.repo)
            self.assertEqual(before, after)
            self.assertTrue((workspace / 'src/demo.py').is_file())
            self.assertFalse((workspace / '.env').exists())
            self.assertFalse((workspace / '.env.py').exists())
            self.assertFalse((workspace / 'src/generated.pyc').exists())
            self.assertFalse((workspace / 'dist').exists())
            preparation = json.loads((output / 'onboarding-preparation.json').read_text(encoding='utf-8'))
            self.assertFalse(preparation['targetRepositoryModified'])
            self.assertEqual(preparation['targetFingerprintAfterAudit'], after)
            self.assertTrue(preparation['safeFiles'])
            for item in preparation['safeFiles']:
                self.assertEqual(len(item['sourceSha256']), 64)
                self.assertEqual(item['sourceSha256'], item['preparedSha256'])
            self.assertNotIn('.env', [item['path'] for item in preparation['safeFiles']])
            self.assertNotIn('abcd1234', json.dumps(preparation))
            audit = json.loads((output / 'onboarding-audit.json').read_text(encoding='utf-8'))
            self.assertFalse(audit['targetRepositoryModified'])
        finally:
            if workspace.exists():
                shutil.rmtree(workspace)

    def test_prepare_workspace_rejects_missing_or_wrong_classification_after_audit(self):
        self.healthy()
        for classification in (None, 'real-application', 'Disposable-Synthetic', ''):
            with self.subTest(classification=classification):
                workspace = self.new_workspace_path()
                output = self.root / f'deny-classification-{uuid.uuid4().hex}'
                with mock.patch.object(onboarding, 'fingerprint', wraps=onboarding.fingerprint) as fingerprints:
                    code, stdout = self.run_cli(output, workspace, classification)
                self.assertEqual(code, 2, stdout)
                self.assertGreaterEqual(fingerprints.call_count, 2)
                self.assertFalse(workspace.exists())
                self.assertFalse(output.exists())

    def test_prepare_workspace_rejects_outside_existing_and_unexpected_change(self):
        self.healthy()
        outside = self.root / f'outside-{uuid.uuid4().hex}'
        code, stdout = self.run_cli(self.root / 'outside-evidence', outside, 'disposable-synthetic')
        self.assertEqual(code, 2, stdout)
        self.assertFalse(outside.exists())
        workspace = self.new_workspace_path()
        workspace.mkdir()
        sentinel = workspace / 'sentinel.txt'
        sentinel.write_text('preserve', encoding='utf-8')
        try:
            code, stdout = self.run_cli(self.root / 'existing-evidence', workspace, 'disposable-synthetic')
            self.assertEqual(code, 2, stdout)
            self.assertEqual(sentinel.read_text(encoding='utf-8'), 'preserve')
        finally:
            shutil.rmtree(workspace)
        changed = self.new_workspace_path()
        with mock.patch.object(onboarding, 'fingerprint', side_effect=[('A' * 64, []), ('A' * 64, []), ('B' * 64, [])]):
            code, stdout = self.run_cli(self.root / 'changed-evidence', changed, 'disposable-synthetic')
        self.assertEqual(code, 2, stdout)
        self.assertFalse(changed.exists())

    def test_prepare_workspace_never_follows_nested_source_link(self):
        self.healthy()
        outside = self.root / 'linked-source'
        outside.mkdir()
        (outside / 'private.py').write_text('VALUE = 1\n', encoding='utf-8')
        link = self.repo / 'src' / 'linked'
        try:
            os.symlink(outside, link, target_is_directory=True)
        except (NotImplementedError, OSError):
            result = subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(outside)], capture_output=True)
            if result.returncode:
                self.skipTest('directory links unavailable')
        workspace = self.new_workspace_path()
        try:
            code, stdout = self.run_cli(self.root / 'link-evidence', workspace, 'disposable-synthetic')
            self.assertEqual(code, 0, stdout)
            self.assertFalse((workspace / 'src' / 'linked').exists())
            self.assertFalse((workspace / 'src' / 'linked' / 'private.py').exists())
        finally:
            if workspace.exists():
                shutil.rmtree(workspace)


if __name__ == '__main__':
    unittest.main()
