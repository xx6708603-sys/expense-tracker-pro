"""Anomaly detection: duplicates, per-transaction limits, missing receipts.

Detection is deterministic and explainable: every anomaly carries a
human-readable reason so a finance reviewer can act on it without
guessing why a record was flagged.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Iterable, Mapping

from .models import Anomaly, Category, Expense, to_money

# Default single-transaction approval limits per category (CNY).
# A transaction strictly above its limit is flagged for review.
DEFAULT_LIMITS: dict[Category, Decimal] = {
    Category.DINING: Decimal("500.00"),
    Category.TRANSPORT: Decimal("2000.00"),
    Category.LODGING: Decimal("1500.00"),
    Category.OFFICE: Decimal("3000.00"),
    Category.COMMUNICATION: Decimal("500.00"),
    Category.ENTERTAINMENT: Decimal("1000.00"),
    Category.MEDICAL: Decimal("3000.00"),
    Category.EDUCATION: Decimal("5000.00"),
    Category.OTHER: Decimal("1000.00"),
}


def _duplicate_key(expense: Expense) -> tuple:
    merchant = expense.merchant.strip().lower()
    description = expense.description.strip().lower()
    return (
        expense.expense_date.isoformat(),
        str(expense.amount),
        merchant,
        description,
        expense.payer.strip().lower(),
    )


def find_duplicate_groups(expenses: Iterable[Expense]) -> list[list[Expense]]:
    """Group expenses that look like duplicate entries.

    Two expenses are duplicates of each other when date, amount, merchant,
    description and payer all match (text compared case-insensitively
    after trimming).  Groups are returned in first-appearance order and
    only groups with at least two members are returned.
    """
    groups: dict[tuple, list[Expense]] = {}
    order: list[tuple] = []
    for expense in expenses:
        key = _duplicate_key(expense)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(expense)
    return [groups[key] for key in order if len(groups[key]) >= 2]


def detect_anomalies(
    expenses: Iterable[Expense],
    limits: Mapping[Category, object] | None = None,
    flag_missing_receipt_over: object = "200.00",
) -> list[Anomaly]:
    """Run all anomaly checks and return anomalies in a stable order.

    Checks, in order:
    1. ``duplicate`` (severity ``high``) - one anomaly per expense in a
       duplicate group, with ``related_ids`` naming the other members.
    2. ``over_limit`` (severity ``high``) - amount strictly above the
       category single-transaction limit.
    3. ``missing_receipt`` (severity ``medium``) - reimbursable expense
       without a receipt whose amount is at or above
       ``flag_missing_receipt_over``.

    Within each check, anomalies follow the input order of the expenses.
    """
    expense_list = list(expenses)
    if limits is None:
        limit_map = dict(DEFAULT_LIMITS)
    else:
        limit_map = {category: to_money(value) for category, value in limits.items()}
    receipt_threshold = to_money(flag_missing_receipt_over)

    anomalies: list[Anomaly] = []

    duplicate_groups = find_duplicate_groups(expense_list)
    related: dict[str, tuple[str, ...]] = {}
    for group in duplicate_groups:
        ids = [item.expense_id for item in group]
        for item in group:
            related[item.expense_id] = tuple(other for other in ids if other != item.expense_id)
    for expense in expense_list:
        if expense.expense_id in related:
            others = related[expense.expense_id]
            anomalies.append(Anomaly(
                expense_id=expense.expense_id,
                kind="duplicate",
                severity="high",
                reason=(
                    f"疑似重复报销：与 {', '.join(others)} 日期、金额、商户、"
                    f"说明和付款人均相同（{expense.expense_date.isoformat()} "
                    f"{expense.amount} {expense.currency}）"
                ),
                related_ids=others,
            ))

    for expense in expense_list:
        limit = limit_map.get(expense.category)
        if limit is not None and expense.amount > limit:
            anomalies.append(Anomaly(
                expense_id=expense.expense_id,
                kind="over_limit",
                severity="high",
                reason=(
                    f"单笔超标：{expense.category.label_zh}类单笔上限 "
                    f"{limit}，本笔 {expense.amount} {expense.currency}"
                ),
                related_ids=(),
            ))

    for expense in expense_list:
        if (
            expense.reimbursable
            and not expense.has_receipt
            and expense.amount >= receipt_threshold
        ):
            anomalies.append(Anomaly(
                expense_id=expense.expense_id,
                kind="missing_receipt",
                severity="medium",
                reason=(
                    f"缺少发票：可报销金额 {expense.amount} {expense.currency} "
                    f"达到 {receipt_threshold} 阈值但未标记发票"
                ),
                related_ids=(),
            ))

    return anomalies


def summarize_anomalies(anomalies: Iterable[Anomaly]) -> dict[str, int]:
    """Count anomalies by kind, preserving first-seen kind order."""
    counts: dict[str, int] = {}
    for anomaly in anomalies:
        counts[anomaly.kind] = counts.get(anomaly.kind, 0) + 1
    return counts
