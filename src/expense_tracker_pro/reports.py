"""Monthly summaries and reimbursement claim generation."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

from .models import Category, Expense, ReimbursementClaim, sum_amounts


@dataclass(frozen=True)
class MonthlyReport:
    month_key: str
    total: Decimal
    reimbursable_total: Decimal
    count: int
    by_category: dict[Category, Decimal]
    by_category_count: dict[Category, int]
    by_payer: dict[str, Decimal]
    missing_receipt_count: int
    largest_expense: Expense | None

    def category_share(self, category: Category) -> float:
        """Fraction (0..1) of the month total spent in *category*."""
        if self.total == Decimal("0"):
            return 0.0
        return float(self.by_category.get(category, Decimal("0.00")) / self.total)


def _in_month(expense: Expense, year: int, month: int) -> bool:
    return expense.expense_date.year == year and expense.expense_date.month == month


def monthly_report(expenses: Iterable[Expense], year: int, month: int) -> MonthlyReport:
    """Aggregate one month of expenses into a summary report."""
    if not 1 <= month <= 12:
        raise ValueError("month must be between 1 and 12")
    selected = [e for e in expenses if _in_month(e, year, month)]
    by_category: dict[Category, Decimal] = {}
    by_category_count: dict[Category, int] = {}
    by_payer: dict[str, Decimal] = {}
    for expense in selected:
        by_category[expense.category] = (
            by_category.get(expense.category, Decimal("0.00")) + expense.amount
        )
        by_category_count[expense.category] = by_category_count.get(expense.category, 0) + 1
        payer = expense.payer or "(未填写)"
        by_payer[payer] = by_payer.get(payer, Decimal("0.00")) + expense.amount
    largest = max(selected, key=lambda e: e.amount, default=None)
    return MonthlyReport(
        month_key=f"{year:04d}-{month:02d}",
        total=sum_amounts(selected),
        reimbursable_total=sum_amounts(e for e in selected if e.reimbursable),
        count=len(selected),
        by_category=by_category,
        by_category_count=by_category_count,
        by_payer=by_payer,
        missing_receipt_count=sum(
            1 for e in selected if e.reimbursable and not e.has_receipt
        ),
        largest_expense=largest,
    )


def available_months(expenses: Iterable[Expense]) -> list[str]:
    """Sorted distinct ``YYYY-MM`` keys present in *expenses*."""
    return sorted({expense.month_key for expense in expenses})


def generate_claim(
    expenses: Iterable[Expense],
    payer: str,
    year: int,
    month: int,
    claim_id: str | None = None,
) -> ReimbursementClaim:
    """Build a reimbursement claim for one payer in one month.

    Only reimbursable expenses belonging to *payer* in the month are
    included.  Items are sorted by date, then amount descending, then id,
    so the claim is stable regardless of input order.  Raises
    ``ValueError`` when no eligible expense exists.
    """
    selected = [
        e for e in expenses
        if _in_month(e, year, month) and e.reimbursable and e.payer == payer
    ]
    if not selected:
        raise ValueError(f"no reimbursable expenses for payer {payer!r} in {year:04d}-{month:02d}")
    selected.sort(key=lambda e: (e.expense_date, -e.amount, e.expense_id))
    by_category: dict[Category, Decimal] = {}
    for expense in selected:
        by_category[expense.category] = (
            by_category.get(expense.category, Decimal("0.00")) + expense.amount
        )
    month_key = f"{year:04d}-{month:02d}"
    resolved_id = claim_id or f"CLAIM-{month_key}-{payer}"
    return ReimbursementClaim(
        claim_id=resolved_id,
        payer=payer,
        month_key=month_key,
        items=tuple(selected),
        total=sum_amounts(selected),
        by_category=by_category,
    )


def generate_all_claims(
    expenses: Iterable[Expense], year: int, month: int
) -> list[ReimbursementClaim]:
    """One claim per payer with eligible expenses, sorted by payer name."""
    expense_list = list(expenses)
    payers = sorted({
        e.payer for e in expense_list
        if _in_month(e, year, month) and e.reimbursable and e.payer
    })
    return [generate_claim(expense_list, payer, year, month) for payer in payers]


def format_monthly_report(report: MonthlyReport) -> str:
    """Render a monthly report as plain text for terminals and email."""
    lines = [
        f"月度报表 {report.month_key}",
        f"开支笔数: {report.count}",
        f"总金额: {report.total:.2f}",
        f"可报销金额: {report.reimbursable_total:.2f}",
        f"缺发票笔数: {report.missing_receipt_count}",
        "按类别:",
    ]
    ordered = sorted(report.by_category.items(), key=lambda kv: kv[1], reverse=True)
    for category, amount in ordered:
        share = report.category_share(category) * 100
        lines.append(
            f"  {category.label_zh} ({category.value}): {amount:.2f} "
            f"({report.by_category_count[category]} 笔, {share:.1f}%)"
        )
    lines.append("按付款人:")
    for payer, amount in sorted(report.by_payer.items(), key=lambda kv: kv[1], reverse=True):
        lines.append(f"  {payer}: {amount:.2f}")
    if report.largest_expense is not None:
        item = report.largest_expense
        lines.append(
            f"最大单笔: {item.expense_id} {item.amount:.2f} "
            f"{item.merchant} {item.description}"
        )
    return "\n".join(lines)


def format_claim(claim: ReimbursementClaim) -> str:
    """Render a reimbursement claim as plain text."""
    lines = [
        f"报销单 {claim.claim_id}",
        f"报销人: {claim.payer}  月份: {claim.month_key}",
        f"笔数: {claim.item_count}  合计: {claim.total:.2f}  缺发票: {claim.missing_receipt_count} 笔",
        "明细:",
    ]
    for item in claim.items:
        receipt = "有票" if item.has_receipt else "无票"
        lines.append(
            f"  {item.expense_date.isoformat()} {item.category.label_zh} "
            f"{item.amount:.2f} {item.merchant} {item.description} [{receipt}]"
        )
    lines.append("类别汇总:")
    for category, amount in sorted(
        claim.by_category.items(), key=lambda kv: kv[1], reverse=True
    ):
        lines.append(f"  {category.label_zh}: {amount:.2f}")
    return "\n".join(lines)
