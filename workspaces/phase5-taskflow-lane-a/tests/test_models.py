import unittest

from inspection_queue.models import Inspection


class ModelTests(unittest.TestCase):
    def test_round_trip_unicode(self):
        record = Inspection("inspect-1", "Uneven surface ⚠️", "high", note="Määritelmä")
        self.assertEqual(Inspection.from_dict(record.to_dict()), record)

    def test_rejects_invalid_severity(self):
        with self.assertRaises(ValueError):
            Inspection("inspect-2", "Invalid", "urgent")


if __name__ == "__main__":
    unittest.main()
