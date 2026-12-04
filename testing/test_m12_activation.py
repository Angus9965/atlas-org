"""M12 end-to-end activation test: notify-ops template, sandbox-only, scripted provider."""
import json
import shutil
import sqlite3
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
from test_team_activation import ScriptedProvider, make_repo  # noqa: E402

SCHEMAS = sorted((ROOT / 'schema' / 'atlas2-m1').glob('00*.sql'))


class M12ActivationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='m12-ci-'))
        self.db = self.tmp / 'cp.db'
        for s in SCHEMAS:
            apply_schema(self.db, s)
        self.sandbox = make_repo(self.tmp / 'sandbox')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_notify_ops_completes_in_sandbox(self):
        prov = ScriptedProvider()
        svc = TeamActivationService(self.db, self.sandbox, provider=prov)
        try:
            created = svc.create_activation('notify-ops', f'm12-ci-{uuid.uuid4().hex}')
            aid = created['activation']['id']
            self.assertEqual(created['activation']['template_id'], 'notify-ops')
            svc.run_activation(aid)
        finally:
            svc.close()
        c = sqlite3.connect(f'file:{self.db}?mode=ro', uri=True)
        c.row_factory = sqlite3.Row
        act = c.execute('SELECT * FROM team_activations WHERE id=?', (aid,)).fetchone()
        self.assertEqual(act['status'], 'completed', act['details_json'][:400])
        orders = c.execute("SELECT worker, workspace FROM work_orders WHERE id LIKE 'M6-%'").fetchall()
        workers = {o['worker'] for o in orders}
        self.assertIn('devops', workers)
        self.assertIn('reviewer', workers)
        for o in orders:
            self.assertIn('m12-ci-', str(o['workspace']))
        routes = c.execute('SELECT DISTINCT provider FROM routing_decisions').fetchall()
        self.assertTrue(all(r['provider'] in ('nvidia', 'openai', 'mistralai', 'minimax', 'ollama') for r in routes))
        c.close()


if __name__ == '__main__':
    unittest.main()
