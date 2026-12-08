import unittest
from decimal import Decimal

from expense_tracker_pro.importer import expenses_to_csv_text, parse_csv_text
from expense_tracker_pro.models import Category

ENGLISH_CSV = """date,amount,merchant,description,category,payer,reimbursable,receipt
2026-06-02,128.50,川香火锅,团队午餐,,张伟,true,true
2026-06-03,46.00,滴滴出行,打车,,张伟,true,false
"""

CHINESE_CSV = """日期,金额,商户,说明,类别,报销人,可报销,有发票
2026/06/05,899.00,全季酒店,出差住宿,,李娜,是,有
2026-06-08,259.90,京东办公,打印纸,办公,张伟,否,无
"""


class TestParseCsv(unittest.TestCase):
    def test_english_headers_and_auto_categorize(self):
        result = parse_csv_text(ENGLISH_CSV)
        self.assertEqual(result.ok_count, 2)
        self.assertEqual(result.error_count, 0)
        first, second = result.expenses
        self.assertIs(first.category, Category.DINING)
        self.assertIs(second.category, Category.TRANSPORT)
        self.assertEqual(first.amount, Decimal("128.50"))
        self.assertTrue(first.has_receipt)
        self.assertFalse(second.has_receipt)

    def test_chinese_headers_and_bool_values(self):
        result = parse_csv_text(CHINESE_CSV)
        self.assertEqual(result.ok_count, 2)
        hotel, office = result.expenses
        self.assertIs(hotel.category, Category.LODGING)
        self.assertTrue(hotel.reimbursable)
        self.assertIs(office.category, Category.OFFICE)
        self.assertFalse(office.reimbursable)

    def test_bad_rows_collected_not_fatal(self):
        text = (
            "date,amount,merchant,description\n"
            "2026-06-02,10.00,咖啡店,咖啡\n"
            "2026-13-40,10.00,坏日期,说明\n"
            "2026-06-03,abc,坏金额,说明\n"
            "2026-06-04,-5.00,负数,说明\n"
            "2026-06-05,20.00,面馆,午餐\n"
        )
        result = parse_csv_text(text)
        self.assertEqual(result.ok_count, 2)
        self.assertEqual(result.error_count, 3)
        self.assertEqual([issue.line_number for issue in result.issues], [3, 4, 5])

    def test_missing_required_column(self):
        result = parse_csv_text("merchant,description\n咖啡店,咖啡\n")
        self.assertEqual(result.ok_count, 0)
        self.assertEqual(result.error_count, 1)
        self.assertIn("missing required column", result.issues[0].message)

    def test_empty_input(self):
        result = parse_csv_text("   \n")
        self.assertEqual(result.ok_count, 0)
        self.assertEqual(result.error_count, 1)

    def test_duplicate_ids_rejected(self):
        text = (
            "expense_id,date,amount,merchant,description\n"
            "x1,2026-06-02,10.00,咖啡店,咖啡\n"
            "x1,2026-06-03,12.00,面馆,午餐\n"
        )
        result = parse_csv_text(text)
        self.assertEqual(result.ok_count, 1)
        self.assertEqual(result.error_count, 1)
        self.assertIn("duplicate expense_id", result.issues[0].message)

    def test_generated_ids_and_no_auto_categorize(self):
        result = parse_csv_text(ENGLISH_CSV, auto_categorize=False)
        self.assertEqual(result.expenses[0].expense_id, "row-2")
        self.assertIs(result.expenses[0].category, Category.OTHER)

    def test_blank_lines_skipped(self):
        text = "date,amount,merchant,description\n\n2026-06-02,10.00,咖啡店,咖啡\n\n"
        result = parse_csv_text(text)
        self.assertEqual(result.ok_count, 1)
        self.assertEqual(result.error_count, 0)

    def test_round_trip(self):
        original = parse_csv_text(ENGLISH_CSV).expenses
        exported = expenses_to_csv_text(original)
        reimported = parse_csv_text(exported)
        self.assertEqual(reimported.ok_count, len(original))
        for before, after in zip(original, reimported.expenses):
            self.assertEqual(before.expense_id, after.expense_id)
            self.assertEqual(before.amount, after.amount)
            self.assertEqual(before.category, after.category)
            self.assertEqual(before.payer, after.payer)


if __name__ == "__main__":
    unittest.main()
