import json
import unittest

from inspection_queue.core import list_inspections, summarize_inspections
from inspection_queue.models import Inspection


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            Inspection("I1", "Medium open", "medium", "open", "Zoë 東京 🚀"),
            Inspection("I2", "Critical closed", "critical", "closed"),
            Inspection("I3", "High open", "high", "open"),
            Inspection("I4", "Low closed", "low", "closed"),
            Inspection("I5", "Critical open", "critical", "open"),
            Inspection("I6", "Medium closed", "medium", "closed"),
        ]

    def assert_ids(self, actual, expected):
        self.assertEqual([record.id for record in actual], expected.split(","))

    def test_no_filters_preserves_input_order(self):
        """T01: baseline order and source values are unchanged."""
        source_before = json.dumps(
            [record.to_dict() for record in self.records],
            ensure_ascii=False,
        ).encode("utf-8")
        original_list = self.records

        selected = list_inspections(self.records)

        self.assert_ids(selected, "I1,I2,I3,I4,I5,I6")
        self.assertEqual(selected, self.records)
        self.assertIsNot(selected, original_list)
        source_after = json.dumps(
            [record.to_dict() for record in self.records],
            ensure_ascii=False,
        ).encode("utf-8")
        self.assertEqual(source_after, source_before)

    def test_minimum_critical(self):
        """T02: the critical threshold is inclusive."""
        selected = list_inspections(self.records, min_severity="critical")
        self.assert_ids(selected, "I2,I5")

    def test_minimum_high_stable_critical_tie(self):
        """T03: high includes critical/high and keeps critical input ties."""
        selected = list_inspections(self.records, min_severity="high")
        self.assert_ids(selected, "I2,I5,I3")

    def test_minimum_medium_stable_medium_tie(self):
        """T04: medium is inclusive and keeps medium input ties."""
        selected = list_inspections(self.records, min_severity="medium")
        self.assert_ids(selected, "I2,I5,I3,I1,I6")

    def test_minimum_low_uses_filtered_order(self):
        """T05: an all-admitting threshold still activates severity order."""
        selected = list_inspections(self.records, min_severity="low")
        self.assert_ids(selected, "I2,I5,I3,I1,I6,I4")

    def test_status_open_exact(self):
        """T06: status-only selection is exact and severity ordered."""
        selected = list_inspections(self.records, status="open")
        self.assert_ids(selected, "I5,I3,I1")

    def test_status_closed_exact(self):
        """T07: closed-only selection is exact and severity ordered."""
        selected = list_inspections(self.records, status="closed")
        self.assert_ids(selected, "I2,I6,I4")

    def test_minimum_high_and_status_open(self):
        """T08: severity and status predicates combine with AND."""
        selected = list_inspections(
            self.records,
            min_severity="high",
            status="open",
        )
        self.assert_ids(selected, "I5,I3")

    def test_empty_selection_and_summary_include_zero_groups(self):
        """T09: a no-match population retains every deterministic zero group."""
        records = [Inspection("E1", "No match", "low", "open")]
        selected = list_inspections(
            records,
            min_severity="critical",
            status="closed",
        )
        summary = summarize_inspections(
            records,
            min_severity="critical",
            status="closed",
        )
        self.assertEqual(selected, [])
        self.assertEqual(
            summary,
            {
                "total": 0,
                "severity": {
                    "critical": 0,
                    "high": 0,
                    "medium": 0,
                    "low": 0,
                },
                "status": {"open": 0, "closed": 0},
            },
        )
        self.assertEqual(list(summary), ["total", "severity", "status"])
        self.assertEqual(
            list(summary["severity"]),
            ["critical", "high", "medium", "low"],
        )
        self.assertEqual(list(summary["status"]), ["open", "closed"])

    def test_summary_high_open_counts(self):
        """T10: summary counts exactly the high/open selected population."""
        summary = summarize_inspections(
            self.records,
            min_severity="high",
            status="open",
        )
        self.assertEqual(
            summary,
            {
                "total": 2,
                "severity": {
                    "critical": 1,
                    "high": 1,
                    "medium": 0,
                    "low": 0,
                },
                "status": {"open": 2, "closed": 0},
            },
        )
        self.assertEqual(list(summary), ["total", "severity", "status"])
        self.assertEqual(
            list(summary["severity"]),
            ["critical", "high", "medium", "low"],
        )
        self.assertEqual(list(summary["status"]), ["open", "closed"])
        self.assertEqual(sum(summary["severity"].values()), summary["total"])
        self.assertEqual(sum(summary["status"].values()), summary["total"])

    def test_summary_unfiltered_counts_and_group_order(self):
        """T11: unfiltered totals and all fixed groups reconcile."""
        summary = summarize_inspections(self.records)
        self.assertEqual(
            summary,
            {
                "total": 6,
                "severity": {
                    "critical": 2,
                    "high": 1,
                    "medium": 2,
                    "low": 1,
                },
                "status": {"open": 3, "closed": 3},
            },
        )
        self.assertEqual(list(summary), ["total", "severity", "status"])
        self.assertEqual(
            list(summary["severity"]),
            ["critical", "high", "medium", "low"],
        )
        self.assertEqual(list(summary["status"]), ["open", "closed"])
        self.assertEqual(sum(summary["severity"].values()), 6)
        self.assertEqual(sum(summary["status"].values()), 6)

    def test_unknown_filter_values_are_rejected(self):
        operations = (
            lambda: list_inspections(self.records, min_severity="urgent"),
            lambda: list_inspections(self.records, status="pending"),
            lambda: summarize_inspections(self.records, min_severity="urgent"),
            lambda: summarize_inspections(self.records, status="pending"),
        )
        for operation in operations:
            with self.subTest(operation=operation):
                with self.assertRaises(ValueError):
                    operation()

    def test_unknown_record_values_are_validated_before_filtering(self):
        for field, value in (("severity", "urgent"), ("status", "pending")):
            with self.subTest(field=field):
                records = list(self.records)
                invalid = Inspection("I7", "Invalid low record", "low", "closed")
                object.__setattr__(invalid, field, value)
                records.append(invalid)
                with self.assertRaisesRegex(ValueError, value):
                    list_inspections(
                        records,
                        min_severity="critical",
                        status="open",
                    )
                with self.assertRaisesRegex(ValueError, value):
                    summarize_inspections(
                        records,
                        min_severity="critical",
                        status="open",
                    )

    def test_duplicate_ids_are_validated_before_filtering(self):
        records = list(self.records)
        records.extend(
            [
                Inspection("I7", "Duplicate one", "low", "closed"),
                Inspection("I7", "Duplicate two", "low", "closed"),
            ]
        )
        with self.assertRaisesRegex(ValueError, "duplicate inspection id: I7"):
            list_inspections(records, min_severity="critical", status="open")
        with self.assertRaisesRegex(ValueError, "duplicate inspection id: I7"):
            summarize_inspections(records, min_severity="critical", status="open")


if __name__ == "__main__":
    unittest.main()
