import unittest
from datetime import date
from decimal import Decimal

from expense_tracker_pro.anomaly import (
    detect_anomalies,
    find_duplicate_groups,
    summarize_anomalies,
)
from expense_tracker_pro.models import Category, Expense


def make(expense_id, amount="100.00", merchant="川香火锅", description="团队午餐",
         category=Category.DINING, payer="张伟", day=2, receipt=True, reimbursable=True):
    return Expense(
        expense_id=expense_id,
        expense_date=date(2026, 6, day),
        amount=Decimal(amount),
        merchant=merchant,
        description=description,
        category=category,
        payer=payer,
        reimbursable=reimbursable,
        has_receipt=receipt,
    )


class TestDuplicates(unittest.TestCase):
    def test_exact_duplicates_grouped(self):
        items = [make("a"), make("b"), make("c", amount="90.00")]
        groups = find_duplicate_groups(items)
        self.assertEqual(len(groups), 1)
        self.assertEqual([e.expense_id for e in groups[0]], ["a", "b"])

    def test_case_and_whitespace_insensitive(self):
        items = [
            make("a", merchant="Cafe", description="Lunch"),
            make("b", merchant=" cafe ", description="lunch"),
        ]
        self.assertEqual(len(find_duplicate_groups(items)), 1)

    def test_different_payer_not_duplicate(self):
        items = [make("a"), make("b", payer="李娜")]
        self.assertEqual(find_duplicate_groups(items), [])

    def test_duplicate_anomalies_reference_each_other(self):
        anomalies = detect_anomalies([make("a"), make("b")])
        duplicates = [a for a in anomalies if a.kind == "duplicate"]
        self.assertEqual(len(duplicates), 2)
        self.assertEqual(duplicates[0].related_ids, ("b",))
        self.assertEqual(duplicates[1].related_ids, ("a",))
        self.assertEqual(duplicates[0].severity, "high")


class TestOverLimit(unittest.TestCase):
    def test_over_default_limit_flagged(self):
        anomalies = detect_anomalies([make("a", amount="600.00")])
        kinds = [a.kind for a in anomalies]
        self.assertIn("over_limit", kinds)

    def test_at_limit_not_flagged(self):
        anomalies = detect_anomalies([make("a", amount="500.00")])
        self.assertNotIn("over_limit", [a.kind for a in anomalies])

    def test_custom_limits(self):
        anomalies = detect_anomalies(
            [make("a", amount="150.00")], limits={Category.DINING: "100.00"}
        )
        self.assertIn("over_limit", [a.kind for a in anomalies])


class TestMissingReceipt(unittest.TestCase):
    def test_large_without_receipt_flagged(self):
        anomalies = detect_anomalies([make("a", amount="250.00", receipt=False)])
        self.assertIn("missing_receipt", [a.kind for a in anomalies])

    def test_small_without_receipt_not_flagged(self):
        anomalies = detect_anomalies([make("a", amount="50.00", receipt=False)])
        self.assertNotIn("missing_receipt", [a.kind for a in anomalies])

    def test_non_reimbursable_not_flagged(self):
        anomalies = detect_anomalies(
            [make("a", amount="250.00", receipt=False, reimbursable=False)]
        )
        self.assertNotIn("missing_receipt", [a.kind for a in anomalies])

    def test_summarize_counts(self):
        items = [make("a", amount="600.00", receipt=False), make("b", amount="600.00", receipt=False)]
        summary = summarize_anomalies(detect_anomalies(items))
        self.assertEqual(summary["duplicate"], 2)
        self.assertEqual(summary["over_limit"], 2)
        self.assertEqual(summary["missing_receipt"], 2)


if __name__ == "__main__":
    unittest.main()
