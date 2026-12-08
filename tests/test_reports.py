import unittest
from datetime import date
from decimal import Decimal

from expense_tracker_pro.models import Category, Expense
from expense_tracker_pro.reports import (
    available_months,
    format_claim,
    format_monthly_report,
    generate_all_claims,
    generate_claim,
    monthly_report,
)


def make(expense_id, day, amount, category, payer, month=6, reimbursable=True, receipt=True):
    return Expense(
        expense_id=expense_id,
        expense_date=date(2026, month, day),
        amount=Decimal(amount),
        merchant="商户" + expense_id,
        description="说明" + expense_id,
        category=category,
        payer=payer,
        reimbursable=reimbursable,
        has_receipt=receipt,
    )


class TestMonthlyReport(unittest.TestCase):
    def setUp(self):
        self.expenses = [
            make("a", 2, "100.00", Category.DINING, "张伟"),
            make("b", 3, "300.00", Category.DINING, "李娜", receipt=False),
            make("c", 5, "600.00", Category.LODGING, "李娜"),
            make("d", 6, "50.00", Category.TRANSPORT, "张伟", reimbursable=False),
            make("e", 1, "999.00", Category.DINING, "张伟", month=7),
        ]

    def test_totals(self):
        report = monthly_report(self.expenses, 2026, 6)
        self.assertEqual(report.month_key, "2026-06")
        self.assertEqual(report.count, 4)
        self.assertEqual(report.total, Decimal("1050.00"))
        self.assertEqual(report.reimbursable_total, Decimal("1000.00"))
        self.assertEqual(report.missing_receipt_count, 1)
        self.assertEqual(report.largest_expense.expense_id, "c")

    def test_breakdowns(self):
        report = monthly_report(self.expenses, 2026, 6)
        self.assertEqual(report.by_category[Category.DINING], Decimal("400.00"))
        self.assertEqual(report.by_category_count[Category.DINING], 2)
        self.assertEqual(report.by_payer["李娜"], Decimal("900.00"))
        self.assertAlmostEqual(report.category_share(Category.LODGING), 600 / 1050)

    def test_empty_month(self):
        report = monthly_report(self.expenses, 2026, 1)
        self.assertEqual(report.count, 0)
        self.assertEqual(report.total, Decimal("0.00"))
        self.assertIsNone(report.largest_expense)
        self.assertEqual(report.category_share(Category.DINING), 0.0)

    def test_available_months(self):
        self.assertEqual(available_months(self.expenses), ["2026-06", "2026-07"])

    def test_format_contains_key_figures(self):
        text = format_monthly_report(monthly_report(self.expenses, 2026, 6))
        self.assertIn("月度报表 2026-06", text)
        self.assertIn("总金额: 1050.00", text)
        self.assertIn("住宿", text)

    def test_invalid_month(self):
        with self.assertRaises(ValueError):
            monthly_report([], 2026, 0)


class TestClaims(unittest.TestCase):
    def setUp(self):
        self.expenses = [
            make("b", 3, "50.00", Category.DINING, "张伟"),
            make("a", 2, "100.00", Category.DINING, "张伟"),
            make("c", 2, "200.00", Category.TRANSPORT, "张伟", receipt=False),
            make("d", 4, "80.00", Category.DINING, "张伟", reimbursable=False),
            make("e", 4, "70.00", Category.DINING, "李娜"),
        ]

    def test_claim_filters_and_sorts(self):
        claim = generate_claim(self.expenses, "张伟", 2026, 6)
        self.assertEqual(claim.total, Decimal("350.00"))
        self.assertEqual(claim.item_count, 3)
        self.assertEqual([item.expense_id for item in claim.items], ["c", "a", "b"])
        self.assertEqual(claim.by_category[Category.DINING], Decimal("150.00"))
        self.assertEqual(claim.missing_receipt_count, 1)
        self.assertEqual(claim.claim_id, "CLAIM-2026-06-张伟")

    def test_claim_custom_id(self):
        claim = generate_claim(self.expenses, "李娜", 2026, 6, claim_id="BX-001")
        self.assertEqual(claim.claim_id, "BX-001")

    def test_claim_no_eligible_raises(self):
        with self.assertRaises(ValueError):
            generate_claim(self.expenses, "王五", 2026, 6)

    def test_generate_all_claims(self):
        claims = generate_all_claims(self.expenses, 2026, 6)
        self.assertEqual([claim.payer for claim in claims], ["张伟", "李娜"])

    def test_format_claim(self):
        text = format_claim(generate_claim(self.expenses, "张伟", 2026, 6))
        self.assertIn("报销单 CLAIM-2026-06-张伟", text)
        self.assertIn("合计: 350.00", text)
        self.assertIn("无票", text)


if __name__ == "__main__":
    unittest.main()
