"""M12 team-template tests: notify-ops (Notification Manager) + templateCount regression guard."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from atlas_team_routing import validate_team_templates, validate_route_catalog  # noqa: E402

CATALOG = json.loads((ROOT / 'config' / 'atlas2' / 'model-routing.json').read_text(encoding='utf-8'))
TPL = json.loads((ROOT / 'config' / 'atlas2' / 'team-templates.json').read_text(encoding='utf-8'))


class M12TemplateTests(unittest.TestCase):
    def test_catalog_valid(self):
        validate_route_catalog(CATALOG)

    def test_templates_validate(self):
        validate_team_templates(TPL, CATALOG)

    def test_notify_ops_present_and_synthetic(self):
        tpl = next(x for x in TPL['templates'] if x['id'] == 'notify-ops')
        self.assertTrue(tpl['syntheticOnly'])
        self.assertLess(tpl['heartbeatSeconds'], tpl['leaseSeconds'])
        self.assertLessEqual(tpl['maxAttempts'], 3)
        specs = [m['specialist'] for m in tpl['members']]
        self.assertEqual(specs[0], 'devops')   # notifier owns M8 policy/drift work
        self.assertIn('reviewer', specs)

    def test_notify_ops_routes_bounded_and_covered(self):
        tpl = next(x for x in TPL['templates'] if x['id'] == 'notify-ops')
        routes = {r['id']: r for r in CATALOG['routes']}
        for m in tpl['members']:
            self.assertLessEqual(len(m['routes']), m['maxFallbacks'] + 1)
            self.assertIn(m['capability'], routes[m['routes'][0]]['capabilities'])

    def test_six_templates_shipped(self):
        self.assertEqual(len(TPL['templates']), 6)

    def test_unknown_specialist_rejected(self):
        bad = json.loads(json.dumps(TPL))
        bad['templates'].append({**bad['templates'][-1], 'id': 'bad-spec',
                                 'members': [{**bad['templates'][-1]['members'][0], 'specialist': 'admin'}]})
        with self.assertRaises(ValueError):
            validate_team_templates(bad, CATALOG)

    def test_non_synthetic_rejected(self):
        bad = json.loads(json.dumps(TPL))
        bad['templates'].append({**bad['templates'][-1], 'id': 'bad-syn', 'syntheticOnly': False})
        with self.assertRaises(ValueError):
            validate_team_templates(bad, CATALOG)


if __name__ == '__main__':
    unittest.main()
