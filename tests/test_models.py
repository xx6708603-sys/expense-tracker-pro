import unittest
from datetime import date
from decimal import Decimal

from expense_tracker_pro.models import Category, Expense, parse_category, sum_amounts, to_money


class TestToMoney(unittest.TestCase):
    def test_decimal_passthrough_quantized(self):
        self.assertEqual(to_money(Decimal("10.005")), Decimal("10.01"))

    def test_int_and_float(self):
        self.assertEqual(to_money(12), Decimal("12.00"))
        self.assertEqual(to_money(0.1), Decimal("0.10"))

    def test_string_with_symbols_and_commas(self):
        self.assertEqual(to_money("¥1,234.50"), Decimal("1234.50"))
        self.assertEqual(to_money("CNY 88"), Decimal("88.00"))

    def test_invalid_raises(self):
        with self.assertRaises(ValueError):
            to_money("not-a-number")
        with self.assertRaises(ValueError):
            to_money("")
        with self.assertRaises(ValueError):
            to_money(True)


class TestParseCategory(unittest.TestCase):
    def test_english_value(self):
        self.assertIs(parse_category("dining"), Category.DINING)

    def test_chinese_labels(self):
        self.assertIs(parse_category("餐饮"), Category.DINING)
        self.assertIs(parse_category("住宿"), Category.LODGING)
        self.assertIs(parse_category("办公用品"), Category.OFFICE)

    def test_unknown_and_empty_map_to_other(self):
        self.assertIs(parse_category("xyz"), Category.OTHER)
        self.assertIs(parse_category(""), Category.OTHER)
        self.assertIs(parse_category(None), Category.OTHER)

    def test_labels_zh(self):
        self.assertEqual(Category.TRANSPORT.label_zh, "交通")
        self.assertEqual(Category.OTHER.label_zh, "其他")


class TestExpense(unittest.TestCase):
    def make(self, **overrides):
        kwargs = dict(
            expense_id="e1",
            expense_date=date(2026, 6, 2),
            amount=Decimal("128.50"),
            merchant="川香火锅",
            description="团队午餐",
        )
        kwargs.update(overrides)
        return Expense(**kwargs)

    def test_defaults(self):
        expense = self.make()
        self.assertIs(expense.category, Category.OTHER)
        self.assertTrue(expense.reimbursable)
        self.assertFalse(expense.has_receipt)
        self.assertEqual(expense.month_key, "2026-06")

    def test_amount_normalised(self):
        self.assertEqual(self.make(amount="10").amount, Decimal("10.00"))

    def test_non_positive_amount_rejected(self):
        with self.assertRaises(ValueError):
            self.make(amount=Decimal("0"))
        with self.assertRaises(ValueError):
            self.make(amount=Decimal("-5"))

    def test_empty_id_rejected(self):
        with self.assertRaises(ValueError):
            self.make(expense_id="  ")

    def test_with_category_returns_copy(self):
        original = self.make()
        changed = original.with_category(Category.DINING)
        self.assertIs(changed.category, Category.DINING)
        self.assertIs(original.category, Category.OTHER)

    def test_sum_amounts(self):
        items = [self.make(expense_id="a", amount="1.10"),
                 self.make(expense_id="b", amount="2.20")]
        self.assertEqual(sum_amounts(items), Decimal("3.30"))
        self.assertEqual(sum_amounts([]), Decimal("0.00"))


if __name__ == "__main__":
    unittest.main()
