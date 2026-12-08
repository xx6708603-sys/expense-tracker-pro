"""Seeded randomised tests checked against brute-force reference code.

The reference implementations below are written independently from the
library (plain loops, O(n^2) duplicate search, no shared helpers) so a
bug in the library cannot be mirrored by construction.  Every run uses
fixed seeds, therefore failures are reproducible.
"""
import random
import unittest
from datetime import date
from decimal import Decimal

from expense_tracker_pro.anomaly import detect_anomalies, find_duplicate_groups
from expense_tracker_pro.budget import budget_execution
from expense_tracker_pro.models import Category, Expense
from expense_tracker_pro.reports import generate_claim, monthly_report

MERCHANTS = ["川香火锅", "滴滴出行", "全季酒店", "京东办公", "中国移动", "市医院", "新东方", "影城"]
DESCRIPTIONS = ["午餐", "打车", "住宿", "打印纸", "话费", "门诊", "培训", "电影"]
PAYERS = ["张伟", "李娜", "王五"]
CATEGORIES = list(Category)


def random_expenses(rng: random.Random, count: int) -> list[Expense]:
    expenses = []
    for i in range(count):
        # Reuse a small pool of (date, amount, merchant) triples sometimes so
        # genuine duplicates occur in the generated data.
        if expenses and rng.random() < 0.15:
            template = rng.choice(expenses)
            expenses.append(Expense(
                expense_id=f"r{i}",
                expense_date=template.expense_date,
                amount=template.amount,
                merchant=template.merchant,
                description=template.description,
                category=template.category,
                payer=template.payer,
                reimbursable=template.reimbursable,
                has_receipt=template.has_receipt,
            ))
            continue
        expenses.append(Expense(
            expense_id=f"r{i}",
            expense_date=date(2026, rng.choice([5, 6, 6, 6, 7]), rng.randint(1, 28)),
            amount=Decimal(rng.randint(100, 200000)) / Decimal(100),
            merchant=rng.choice(MERCHANTS),
            description=rng.choice(DESCRIPTIONS),
            category=rng.choice(CATEGORIES),
            payer=rng.choice(PAYERS),
            reimbursable=rng.random() < 0.8,
            has_receipt=rng.random() < 0.7,
        ))
    return expenses


def brute_monthly(expenses, year, month):
    total = Decimal("0.00")
    reimbursable_total = Decimal("0.00")
    by_category = {}
    by_payer = {}
    count = 0
    missing = 0
    for e in expenses:
        if e.expense_date.year != year or e.expense_date.month != month:
            continue
        count += 1
        total += e.amount
        if e.reimbursable:
            reimbursable_total += e.amount
            if not e.has_receipt:
                missing += 1
        by_category[e.category] = by_category.get(e.category, Decimal("0.00")) + e.amount
        payer = e.payer or "(未填写)"
        by_payer[payer] = by_payer.get(payer, Decimal("0.00")) + e.amount
    return total, reimbursable_total, by_category, by_payer, count, missing


def brute_duplicates(expenses):
    """O(n^2) duplicate search returning a set of frozensets of ids."""
    def key(e):
        return (
            e.expense_date.isoformat(),
            str(e.amount),
            e.merchant.strip().lower(),
            e.description.strip().lower(),
            e.payer.strip().lower(),
        )
    groups = []
    used = [False] * len(expenses)
    for i in range(len(expenses)):
        if used[i]:
            continue
        group = [expenses[i].expense_id]
        for j in range(i + 1, len(expenses)):
            if key(expenses[j]) == key(expenses[i]):
                group.append(expenses[j].expense_id)
                used[j] = True
        if len(group) >= 2:
            groups.append(frozenset(group))
    return set(groups)


def brute_anomaly_counts(expenses, limits, receipt_threshold):
    duplicate_ids = set()
    for group in brute_duplicates(expenses):
        duplicate_ids.update(group)
    counts = {"duplicate": 0, "over_limit": 0, "missing_receipt": 0}
    for e in expenses:
        if e.expense_id in duplicate_ids:
            counts["duplicate"] += 1
        if e.category in limits and e.amount > limits[e.category]:
            counts["over_limit"] += 1
        if e.reimbursable and not e.has_receipt and e.amount >= receipt_threshold:
            counts["missing_receipt"] += 1
    return counts


def brute_budget(expenses, budgets, year, month):
    spent = {}
    for e in expenses:
        if e.expense_date.year == year and e.expense_date.month == month:
            spent[e.category] = spent.get(e.category, Decimal("0.00")) + e.amount
    result = {}
    for category in set(budgets) | set(spent):
        budget = budgets.get(category, Decimal("0.00"))
        amount = spent.get(category, Decimal("0.00"))
        result[category] = (budget, amount, budget - amount, amount > budget)
    return result


def brute_claim_total(expenses, payer, year, month):
    total = Decimal("0.00")
    ids = []
    for e in expenses:
        if (
            e.expense_date.year == year
            and e.expense_date.month == month
            and e.reimbursable
            and e.payer == payer
        ):
            total += e.amount
            ids.append(e.expense_id)
    return total, sorted(ids)


class TestRandomizedAgainstBruteForce(unittest.TestCase):
    def run_scenario(self, seed):
        rng = random.Random(seed)
        expenses = random_expenses(rng, rng.randint(0, 60))

        # Monthly report vs brute force
        report = monthly_report(expenses, 2026, 6)
        total, reimbursable, by_category, by_payer, count, missing = brute_monthly(
            expenses, 2026, 6
        )
        self.assertEqual(report.total, total, f"seed={seed}")
        self.assertEqual(report.reimbursable_total, reimbursable, f"seed={seed}")
        self.assertEqual(report.by_category, by_category, f"seed={seed}")
        self.assertEqual(report.by_payer, by_payer, f"seed={seed}")
        self.assertEqual(report.count, count, f"seed={seed}")
        self.assertEqual(report.missing_receipt_count, missing, f"seed={seed}")

        # Duplicate groups vs O(n^2) brute force
        library_groups = {
            frozenset(e.expense_id for e in group)
            for group in find_duplicate_groups(expenses)
        }
        self.assertEqual(library_groups, brute_duplicates(expenses), f"seed={seed}")

        # Anomaly counts vs brute force
        limits = {
            Category.DINING: Decimal("300.00"),
            Category.TRANSPORT: Decimal("500.00"),
            Category.LODGING: Decimal("800.00"),
            Category.OFFICE: Decimal("1000.00"),
        }
        anomalies = detect_anomalies(
            expenses, limits=limits, flag_missing_receipt_over="150.00"
        )
        library_counts = {"duplicate": 0, "over_limit": 0, "missing_receipt": 0}
        for anomaly in anomalies:
            library_counts[anomaly.kind] += 1
        self.assertEqual(
            library_counts,
            brute_anomaly_counts(expenses, limits, Decimal("150.00")),
            f"seed={seed}",
        )

        # Budget execution vs brute force
        budgets = {
            Category.DINING: Decimal("1000.00"),
            Category.LODGING: Decimal("2000.00"),
            Category.OFFICE: Decimal("500.00"),
        }
        budget_report = budget_execution(expenses, budgets, 2026, 6)
        expected = brute_budget(expenses, budgets, 2026, 6)
        self.assertEqual(len(budget_report.lines), len(expected), f"seed={seed}")
        for line in budget_report.lines:
            budget, spent, remaining, over = expected[line.category]
            self.assertEqual(line.budget, budget, f"seed={seed}")
            self.assertEqual(line.spent, spent, f"seed={seed}")
            self.assertEqual(line.remaining, remaining, f"seed={seed}")
            self.assertEqual(line.over_budget, over, f"seed={seed}")
        self.assertEqual(
            budget_report.total_spent,
            sum((v[1] for v in expected.values()), Decimal("0.00")),
            f"seed={seed}",
        )

        # Claims vs brute force
        for payer in PAYERS:
            expected_total, expected_ids = brute_claim_total(expenses, payer, 2026, 6)
            if not expected_ids:
                with self.assertRaises(ValueError):
                    generate_claim(expenses, payer, 2026, 6)
            else:
                claim = generate_claim(expenses, payer, 2026, 6)
                self.assertEqual(claim.total, expected_total, f"seed={seed} payer={payer}")
                self.assertEqual(
                    sorted(item.expense_id for item in claim.items),
                    expected_ids,
                    f"seed={seed} payer={payer}",
                )

    def test_many_seeds(self):
        for seed in range(40):
            self.run_scenario(seed)

    def test_large_seed_set(self):
        for seed in range(1000, 1025):
            self.run_scenario(seed)

    def test_empty_and_single(self):
        self.run_scenario(99999)
        rng = random.Random(7)
        single = random_expenses(rng, 1)
        report = monthly_report(single, single[0].expense_date.year, single[0].expense_date.month)
        self.assertEqual(report.total, single[0].amount)
        self.assertEqual(find_duplicate_groups(single), [])


if __name__ == "__main__":
    unittest.main()
