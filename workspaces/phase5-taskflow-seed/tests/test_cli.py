from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from inspection_queue.cli import main
from inspection_queue.models import Inspection
from inspection_queue.storage import save_inspections


class CliTests(unittest.TestCase):
    def test_add_and_list(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["--file", str(path), "add", "a", "Alpha", "--severity", "high"]), 0)
                self.assertEqual(main(["--file", str(path), "list"]), 0)
            lines = output.getvalue().strip().splitlines()
            self.assertEqual(json.loads(lines[0])["id"], "a")
            self.assertEqual(json.loads(lines[1])["severity"], "high")

    def test_existing_records_list(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "records.json"
            save_inspections(path, [Inspection("b", "Beta", "critical", "closed")])
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["--file", str(path), "list"]), 0)
            self.assertEqual(json.loads(output.getvalue())["status"], "closed")


if __name__ == "__main__":
    unittest.main()
