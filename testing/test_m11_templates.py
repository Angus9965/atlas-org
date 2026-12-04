"""M11 team-template tests (unittest-compatible wrapper for CI discovery)."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from atlas_team_routing import validate_team_templates  # noqa: E402

CATALOG = json.loads((Path(__file__).resolve().parents[1] / 'config' / 'atlas2' / 'model-routing.json').read_text(encoding='utf-8'))
TPL = json.loads((Path(__file__).resolve().parents[1] / 'config' / 'atlas2' / 'team-templates.json').read_text(encoding='utf-8'))


class M11TemplateTests(unittest.TestCase):
    def test_templates_validate(self):
        validate_team_templates(TPL, CATALOG)

    def test_m11_templates_present_and_synthetic(self):
        for tid in ('docs-writing', 'data-analysis'):
            tpl = next(x for x in TPL['templates'] if x['id'] == tid)
            self.assertTrue(tpl['syntheticOnly'])
            self.assertLess(tpl['heartbeatSeconds'], tpl['leaseSeconds'])
            specs = [m['specialist'] for m in tpl['members']]
            self.assertIn('reviewer', specs)

    def test_writer_capability_supported(self):
        w = next(x for x in TPL['templates'] if x['id'] == 'docs-writing')
        m = w['members'][0]
        routes = {r['id']: r for r in CATALOG['routes']}
        self.assertIn(m['capability'], routes[m['routes'][0]]['capabilities'])
        self.assertLessEqual(len(m['routes']), m['maxFallbacks'] + 1)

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
