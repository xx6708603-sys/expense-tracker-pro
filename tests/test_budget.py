import unittest
from datetime import date
from decimal import Decimal

from expense_tracker_pro.budget import budget_execution
from expense_tracker_pro.models import Category, Expense


def make(expense_id, day, amount, category, month=6):
    return Expense(
        expense_id=expense_id,
        expense_date=date(2026, month, day),
        amount=Decimal(amount),
        merchant="商户",
        description="说明",
        category=category,
    )


class TestBudgetExecution(unittest.TestCase):
    def setUp(self):
        self.expenses = [
            make("a", 2, "100.00", Category.DINING),
            make("b", 3, "50.00", Category.DINING),
            make("c", 5, "900.00", Category.LODGING),
            make("d", 6, "40.00", Category.TRANSPORT),
            make("e", 1, "999.00", Category.DINING, month=7),
        ]
        self.budgets = {
            Category.DINING: Decimal("200.00"),
            Category.LODGING: Decimal("800.00"),
            Category.OFFICE: Decimal("300.00"),
        }

    def test_lines_and_totals(self):
        report = budget_execution(self.expenses, self.budgets, 2026, 6)
        self.assertEqual(report.month_key, "2026-06")
        self.assertEqual(report.total_budget, Decimal("1300.00"))
        self.assertEqual(report.total_spent, Decimal("1090.00"))
        self.assertEqual(report.total_remaining, Decimal("210.00"))
        dining = report.line_for(Category.DINING)
        self.assertEqual(dining.spent, Decimal("150.00"))
        self.assertEqual(dining.remaining, Decimal("50.00"))
        self.assertAlmostEqual(dining.execution_rate, 0.75)
        self.assertFalse(dining.over_budget)
        self.assertEqual(dining.expense_count, 2)

    def test_over_budget_and_unbudgeted_category(self):
        report = budget_execution(self.expenses, self.budgets, 2026, 6)
        lodging = report.line_for(Category.LODGING)
        self.assertTrue(lodging.over_budget)
        self.assertEqual(lodging.remaining, Decimal("-100.00"))
        transport = report.line_for(Category.TRANSPORT)
        self.assertEqual(transport.budget, Decimal("0.00"))
        self.assertTrue(transport.over_budget)
        self.assertEqual(transport.execution_rate, float("inf"))
        self.assertEqual(
            set(report.over_budget_categories),
            {Category.LODGING, Category.TRANSPORT},
        )

    def test_zero_spending_line_present(self):
        report = budget_execution(self.expenses, self.budgets, 2026, 6)
        office = report.line_for(Category.OFFICE)
        self.assertEqual(office.spent, Decimal("0.00"))
        self.assertEqual(office.execution_rate, 0.0)
        self.assertFalse(office.over_budget)

    def test_other_month_excluded(self):
        report = budget_execution(self.expenses, self.budgets, 2026, 7)
        self.assertEqual(report.total_spent, Decimal("999.00"))
        self.assertEqual(report.line_for(Category.DINING).expense_count, 1)

    def test_empty_month(self):
        report = budget_execution([], self.budgets, 2026, 6)
        self.assertEqual(report.total_spent, Decimal("0.00"))
        self.assertEqual(report.overall_rate, 0.0)

    def test_invalid_month_and_negative_budget(self):
        with self.assertRaises(ValueError):
            budget_execution([], {}, 2026, 13)
        with self.assertRaises(ValueError):
            budget_execution([], {Category.DINING: Decimal("-1")}, 2026, 6)


if __name__ == "__main__":
    unittest.main()
