from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
from product_ops import prioritize, validate


def feature(id='feature', dependencies=None):
    return {'id': id, 'title': id, 'problem': 'problem', 'targetUser': 'user', 'benefit': 'benefit', 'owner': 'coder', 'reach': 5, 'impact': 2, 'confidence': 0.8, 'effort': 2, 'risk': 0.1, 'dependencies': dependencies or [], 'acceptance': ['works'], 'tests': ['test'], 'sourceEvidence': ['source'], 'complexity': 'medium'}


class ProductTests(unittest.TestCase):
    def test_dependency_precedes_dependent(self):
        ordered = prioritize([feature('ui', ['storage']), feature('storage')])
        self.assertEqual([x.id for x in ordered], ['storage', 'ui'])

    def test_invalid_confidence_rejected(self):
        with self.assertRaises(ValueError):
            validate(feature() | {'confidence': 1.2})

    def test_cycle_rejected(self):
        with self.assertRaises(ValueError):
            prioritize([feature('a', ['b']), feature('b', ['a'])])

    def test_missing_acceptance_rejected(self):
        with self.assertRaises(ValueError):
            validate(feature() | {'acceptance': []})

    def test_score_is_deterministic(self):
        item = validate(feature())
        self.assertEqual(item.score, 3.6)


if __name__ == '__main__':
    unittest.main()
