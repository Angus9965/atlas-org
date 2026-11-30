import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
from atlas_worktrees import owned, validate_manifest


class OwnershipTests(unittest.TestCase):
    def test_exact_and_nested_paths(self):
        self.assertTrue(owned('src/app.py', ['src/app.py']))
        self.assertTrue(owned('src/ui/button.py', ['src/ui']))
        self.assertFalse(owned('src/ui2/button.py', ['src/ui']))
        self.assertFalse(owned('tests/test_app.py', ['src']))

    def test_duplicate_owner_rejected(self):
        base = {'id': 'a', 'branch': 'worker/a', 'worktree': r'C:\ATLAS\workspaces\a'}
        other = {'id': 'b', 'branch': 'worker/b', 'worktree': r'C:\ATLAS\workspaces\b'}
        with self.assertRaises(ValueError):
            validate_manifest({'tasks': [dict(base, ownedPaths=['src']), dict(other, ownedPaths=['src'])]})

    def test_nested_owner_overlap_rejected(self):
        base = {'id': 'a', 'branch': 'worker/a', 'worktree': r'C:\ATLAS\workspaces\a'}
        other = {'id': 'b', 'branch': 'worker/b', 'worktree': r'C:\ATLAS\workspaces\b'}
        with self.assertRaises(ValueError):
            validate_manifest({'tasks': [dict(base, ownedPaths=['src']), dict(other, ownedPaths=['src/ui'])]})

    def test_parent_escape_rejected(self):
        task = {'id': 'a', 'branch': 'worker/a', 'worktree': r'C:\ATLAS\workspaces\a', 'ownedPaths': ['../secret']}
        with self.assertRaises(ValueError):
            validate_manifest({'tasks': [task]})


if __name__ == '__main__':
    unittest.main()
