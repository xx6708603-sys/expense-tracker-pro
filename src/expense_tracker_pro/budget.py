"""Monthly budget execution tracking per category."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, Mapping

from .models import Category, Expense, to_money


@dataclass(frozen=True)
class BudgetLine:
    category: Category
    budget: Decimal
    spent: Decimal
    remaining: Decimal
    execution_rate: float
    over_budget: bool
    expense_count: int


@dataclass(frozen=True)
class BudgetReport:
    month_key: str
    lines: tuple[BudgetLine, ...]
    total_budget: Decimal
    total_spent: Decimal
    total_remaining: Decimal
    overall_rate: float

    def line_for(self, category: Category) -> BudgetLine | None:
        for line in self.lines:
            if line.category is category:
                return line
        return None

    @property
    def over_budget_categories(self) -> tuple[Category, ...]:
        return tuple(line.category for line in self.lines if line.over_budget)


def _month_key(year: int, month: int) -> str:
    if not 1 <= month <= 12:
        raise ValueError("month must be between 1 and 12")
    return f"{year:04d}-{month:02d}"


def budget_execution(
    expenses: Iterable[Expense],
    budgets: Mapping[Category, object],
    year: int,
    month: int,
) -> BudgetReport:
    """Compute budget execution for one month.

    Only expenses whose date falls in ``year``/``month`` count.  Categories
    present in *budgets* always appear in the report (even with zero
    spending); categories with spending but no budget line appear with a
    budget of zero and are flagged over-budget when spent > 0.
    ``execution_rate`` is spent / budget, or ``0.0`` when both are zero and
    ``float('inf')`` when spending exists against a zero budget.
    """
    key = _month_key(year, month)
    budget_map: dict[Category, Decimal] = {}
    for category, value in budgets.items():
        amount = to_money(value)
        if amount < Decimal("0"):
            raise ValueError("budget must not be negative")
        budget_map[category] = amount

    spent: dict[Category, Decimal] = {}
    counts: dict[Category, int] = {}
    for expense in expenses:
        if expense.expense_date.year != year or expense.expense_date.month != month:
            continue
        spent[expense.category] = spent.get(expense.category, Decimal("0.00")) + expense.amount
        counts[expense.category] = counts.get(expense.category, 0) + 1

    categories = sorted(set(budget_map) | set(spent), key=lambda c: c.value)
    lines: list[BudgetLine] = []
    for category in categories:
        budget = budget_map.get(category, Decimal("0.00"))
        spent_amount = spent.get(category, Decimal("0.00"))
        remaining = budget - spent_amount
        if budget == Decimal("0"):
            rate = float("inf") if spent_amount > Decimal("0") else 0.0
        else:
            rate = float(spent_amount / budget)
        lines.append(BudgetLine(
            category=category,
            budget=budget,
            spent=spent_amount,
            remaining=remaining,
            execution_rate=rate,
            over_budget=spent_amount > budget,
            expense_count=counts.get(category, 0),
        ))

    total_budget = sum(budget_map.values(), Decimal("0.00"))
    total_spent = sum(spent.values(), Decimal("0.00"))
    if total_budget == Decimal("0"):
        overall = float("inf") if total_spent > Decimal("0") else 0.0
    else:
        overall = float(total_spent / total_budget)
    return BudgetReport(
        month_key=key,
        lines=tuple(lines),
        total_budget=total_budget,
        total_spent=total_spent,
        total_remaining=total_budget - total_spent,
        overall_rate=overall,
    )
