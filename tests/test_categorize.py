import unittest
from datetime import date
from decimal import Decimal

from expense_tracker_pro.categorize import (
    CategoryRule,
    categorize_all,
    categorize_expense,
    categorize_text,
)
from expense_tracker_pro.models import Category, Expense


def make_expense(expense_id, merchant, description, category=Category.OTHER):
    return Expense(
        expense_id=expense_id,
        expense_date=date(2026, 6, 2),
        amount=Decimal("50.00"),
        merchant=merchant,
        description=description,
        category=category,
    )


class TestCategorizeText(unittest.TestCase):
    def test_dining_keywords(self):
        self.assertIs(categorize_text("川香火锅", "团队午餐"), Category.DINING)
        self.assertIs(categorize_text("Starbucks", "coffee"), Category.DINING)

    def test_transport_keywords(self):
        self.assertIs(categorize_text("滴滴出行", "打车"), Category.TRANSPORT)
        self.assertIs(categorize_text("中国国航", "机票"), Category.TRANSPORT)

    def test_lodging_beats_dining_for_hotel(self):
        self.assertIs(categorize_text("全季酒店", "住宿含早餐"), Category.LODGING)

    def test_office_communication_medical_education_entertainment(self):
        self.assertIs(categorize_text("京东", "打印纸墨盒"), Category.OFFICE)
        self.assertIs(categorize_text("中国移动", "手机话费"), Category.COMMUNICATION)
        self.assertIs(categorize_text("市医院", "门诊挂号"), Category.MEDICAL)
        self.assertIs(categorize_text("新东方", "培训课程"), Category.EDUCATION)
        self.assertIs(categorize_text("万达影城", "电影门票"), Category.ENTERTAINMENT)

    def test_unknown_is_other(self):
        self.assertIs(categorize_text("神秘商户", "无法判断"), Category.OTHER)
        self.assertIs(categorize_text("", ""), Category.OTHER)

    def test_custom_rules(self):
        rules = (CategoryRule(Category.OFFICE, ("云服务器",)),)
        self.assertIs(categorize_text("云服务器", "月费", rules), Category.OFFICE)
        self.assertIs(categorize_text("火锅店", "午餐", rules), Category.OTHER)


class TestCategorizeExpense(unittest.TestCase):
    def test_fills_other_category(self):
        expense = make_expense("e1", "滴滴出行", "打车去客户现场")
        self.assertIs(categorize_expense(expense).category, Category.TRANSPORT)

    def test_respects_existing_category_by_default(self):
        expense = make_expense("e1", "滴滴出行", "打车", category=Category.OFFICE)
        self.assertIs(categorize_expense(expense).category, Category.OFFICE)

    def test_force_recategorise(self):
        expense = make_expense("e1", "滴滴出行", "打车", category=Category.OFFICE)
        result = categorize_expense(expense, respect_existing=False)
        self.assertIs(result.category, Category.TRANSPORT)

    def test_categorize_all_preserves_order(self):
        items = [
            make_expense("a", "川香火锅", "午餐"),
            make_expense("b", "全季酒店", "住宿"),
            make_expense("c", "未知", "未知"),
        ]
        result = categorize_all(items)
        self.assertEqual([e.expense_id for e in result], ["a", "b", "c"])
        self.assertEqual(
            [e.category for e in result],
            [Category.DINING, Category.LODGING, Category.OTHER],
        )


if __name__ == "__main__":
    unittest.main()
