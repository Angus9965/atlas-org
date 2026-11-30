from pathlib import Path
import tempfile
import unittest

from inspection_queue.models import Inspection
from inspection_queue.storage import load_inspections, save_inspections


class StorageTests(unittest.TestCase):
    def test_missing_and_atomic_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            self.assertEqual(load_inspections(path), [])
            records = [Inspection("a", "Alpha", "low"), Inspection("b", "Beta", "critical", "closed")]
            save_inspections(path, records)
            self.assertEqual(load_inspections(path), records)
            self.assertEqual(list(path.parent.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
