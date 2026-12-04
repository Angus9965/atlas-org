"""M11 end-to-end activation test: docs-writing + data-analysis templates,
sandbox-only, scripted provider, temp control plane. CI-discoverable, OS-portable."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'testing'))

from atlas_control_plane import apply_schema  # noqa: E402
from atlas_team_activation import TeamActivationService  # noqa: E402
from test_team_activation import ScriptedProvider  # noqa: E402

SCHEMAS = sorted((ROOT / 'schema' / 'atlas2-m1').glob('00*.sql'))


def sandbox_source() -> Path:
    """Locate the disposable synthetic sandbox repo portably; build a minimal one if absent."""
    env = os.environ.get('ATLAS_SANDBOX_REPO')
    if env and Path(env).is_dir():
        return Path(env)
    win = Path(r'C:\ATLAS\sandbox-repo')
    if win.is_dir():
        return win
    # CI fallback: build a minimal disposable synthetic repo in temp
    tmp = Path(tempfile.mkdtemp(prefix='m11-sandbox-src-'))
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(tmp)], check=True)
    subprocess.run(['git', '-C', str(tmp), 'config', 'user.name', 'Synthetic Test'], check=True)
    subprocess.run(['git', '-C', str(tmp), 'config', 'user.email', 'synthetic@localhost'], check=True)
    (tmp / 'src').mkdir()
    (tmp / 'src' / 'team_math.py').write_text('def add(left, right):\n    return left + right\n', encoding='utf-8')
    (tmp / 'tests').mkdir()
    (tmp / 'tests' / 'test_team_math.py').write_text('import unittest\nfrom src.team_math import add\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2,3),5)\n', encoding='utf-8')
    subprocess.run(['git', '-C', str(tmp), 'add', '-A'], check=True)
    subprocess.run(['git', '-C', str(tmp), 'commit', '-q', '-m', 'synthetic seed'], check=True)
    return tmp


def make_sandbox(tmp: Path) -> Path:
    """Clone the synthetic sandbox with a local-only git identity (CI runners have none)."""
    src = sandbox_source()
    sandbox = tmp / 'sandbox'
    subprocess.run(['git', 'clone', '-q', '--no-local', str(src), str(sandbox)], check=True)
    subprocess.run(['git', '-C', str(sandbox), 'remote', 'remove', 'origin'], check=True)
    subprocess.run(['git', '-C', str(sandbox), 'config', 'user.name', 'Synthetic Test'], check=True)
    subprocess.run(['git', '-C', str(sandbox), 'config', 'user.email', 'synthetic@localhost'], check=True)
    return sandbox


class M11ActivationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='m11-ci-'))
        self.db = self.tmp / 'cp.db'
        for s in SCHEMAS:
            apply_schema(self.db, s)
        self.sandbox = make_sandbox(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run_template(self, template_id, expect_specialist):
        prov = ScriptedProvider()
        svc = TeamActivationService(self.db, self.sandbox, provider=prov)
        try:
            created = svc.create_activation(template_id, f'm11-ci-{uuid.uuid4().hex}')
            aid = created['activation']['id']
            self.assertEqual(created['activation']['template_id'], template_id)
            svc.run_activation(aid)
        finally:
            svc.close()
        c = sqlite3.connect(f'file:{self.db}?mode=ro', uri=True)
        c.row_factory = sqlite3.Row
        act = c.execute('SELECT * FROM team_activations WHERE id=?', (aid,)).fetchone()
        self.assertEqual(act['status'], 'completed', act['details_json'][:400])
        orders = c.execute("SELECT worker, workspace FROM work_orders WHERE id LIKE 'M6-%'").fetchall()
        workers = {o['worker'] for o in orders}
        self.assertIn(expect_specialist, workers)
        self.assertIn('reviewer', workers)
        for o in orders:
            self.assertIn('m11-ci-', str(o['workspace']))
        routes = c.execute('SELECT DISTINCT provider FROM routing_decisions').fetchall()
        self.assertTrue(all(r['provider'] in ('nvidia', 'openai', 'mistralai', 'minimax', 'ollama') for r in routes))
        c.close()

    def test_docs_writing_template_completes_in_sandbox(self):
        self._run_template('docs-writing', 'writer')

    def test_data_analysis_template_completes_in_sandbox(self):
        self._run_template('data-analysis', 'researcher')


if __name__ == '__main__':
    unittest.main()
