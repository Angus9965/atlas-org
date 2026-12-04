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


def make_sandbox(tmp: Path) -> Path:
    """Build a disposable synthetic sandbox from scratch (OS-portable, like test_team_activation.make_repo)."""
    sys.path.insert(0, str(ROOT / 'testing'))
    from test_team_activation import make_repo
    return make_repo(tmp / 'sandbox')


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
