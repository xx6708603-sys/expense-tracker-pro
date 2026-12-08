"""CSV import for expense records.

Accepted columns (English or Chinese headers, case-insensitive):

- date / 日期  (required, ``YYYY-MM-DD``; ``YYYY/MM/DD`` also accepted)
- amount / 金额  (required, positive number)
- merchant / 商户  (required, may be empty string in the file)
- description / 说明 / 描述
- category / 类别 / 分类
- payer / 付款人 / 报销人
- reimbursable / 可报销  (true/false, yes/no, 1/0, 是/否)
- receipt / has_receipt / 有发票 / 发票
- currency / 币种
- notes / 备注
- expense_id / id / 编号  (generated as ``row-<n>`` when absent)

Bad rows never abort the whole import: they are collected as
``ImportIssue`` entries with the 1-based file line number.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from .categorize import categorize_expense
from .models import Expense, parse_category, to_money

_HEADER_ALIASES = {
    "date": "date", "日期": "date", "expense_date": "date",
    "amount": "amount", "金额": "amount", "money": "amount",
    "merchant": "merchant", "商户": "merchant", "商家": "merchant",
    "description": "description", "说明": "description", "描述": "description",
    "备注说明": "description",
    "category": "category", "类别": "category", "分类": "category",
    "payer": "payer", "付款人": "payer", "报销人": "payer", "employee": "payer",
    "reimbursable": "reimbursable", "可报销": "reimbursable", "报销": "reimbursable",
    "receipt": "receipt", "has_receipt": "receipt", "有发票": "receipt",
    "发票": "receipt",
    "currency": "currency", "币种": "currency",
    "notes": "notes", "备注": "notes", "note": "notes",
    "expense_id": "expense_id", "id": "expense_id", "编号": "expense_id",
}

_TRUE_VALUES = {"true", "yes", "y", "1", "是", "有", "可"}
_FALSE_VALUES = {"false", "no", "n", "0", "否", "无", "不可", ""}


@dataclass(frozen=True)
class ImportIssue:
    line_number: int
    message: str
    raw: str


@dataclass
class ImportResult:
    expenses: list[Expense] = field(default_factory=list)
    issues: list[ImportIssue] = field(default_factory=list)

    @property
    def ok_count(self) -> int:
        return len(self.expenses)

    @property
    def error_count(self) -> int:
        return len(self.issues)


def _parse_bool(value: str, default: bool) -> bool:
    text = value.strip().lower()
    if text in _TRUE_VALUES and text != "":
        return True
    if text in _FALSE_VALUES:
        return default if text == "" else False
    return default


def _parse_date(value: str) -> date:
    text = value.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"invalid date: {value!r} (expected YYYY-MM-DD)")


def parse_csv_text(text: str, auto_categorize: bool = True) -> ImportResult:
    """Parse CSV *text* into expenses, collecting per-row issues."""
    result = ImportResult()
    stripped = text.lstrip("\ufeff")
    if not stripped.strip():
        result.issues.append(ImportIssue(1, "empty input", ""))
        return result
    reader = csv.reader(io.StringIO(stripped))
    rows = list(reader)
    if not rows:
        result.issues.append(ImportIssue(1, "empty input", ""))
        return result
    header = [cell.strip().lower() for cell in rows[0]]
    field_index: dict[str, int] = {}
    for idx, name in enumerate(header):
        canonical = _HEADER_ALIASES.get(name) or _HEADER_ALIASES.get(rows[0][idx].strip())
        if canonical and canonical not in field_index:
            field_index[canonical] = idx
    for required in ("date", "amount"):
        if required not in field_index:
            result.issues.append(
                ImportIssue(1, f"missing required column: {required}", ",".join(rows[0]))
            )
            return result

    seen_ids: set[str] = set()
    for offset, row in enumerate(rows[1:]):
        line_number = offset + 2
        if not row or all(not cell.strip() for cell in row):
            continue
        raw = ",".join(row)

        def cell(field_name: str) -> str:
            idx = field_index.get(field_name)
            if idx is None or idx >= len(row):
                return ""
            return row[idx].strip()

        try:
            expense_date = _parse_date(cell("date"))
            amount = to_money(cell("amount"))
            expense_id = cell("expense_id") or f"row-{line_number}"
            if expense_id in seen_ids:
                raise ValueError(f"duplicate expense_id: {expense_id}")
            seen_ids.add(expense_id)
            expense = Expense(
                expense_id=expense_id,
                expense_date=expense_date,
                amount=amount,
                merchant=cell("merchant"),
                description=cell("description"),
                category=parse_category(cell("category")),
                payer=cell("payer"),
                reimbursable=_parse_bool(cell("reimbursable"), default=True),
                has_receipt=_parse_bool(cell("receipt"), default=False),
                currency=cell("currency") or "CNY",
                notes=cell("notes"),
            )
        except ValueError as exc:
            result.issues.append(ImportIssue(line_number, str(exc), raw))
            continue
        if auto_categorize:
            expense = categorize_expense(expense)
        result.expenses.append(expense)
    return result


def load_csv(path: str | Path, auto_categorize: bool = True) -> ImportResult:
    """Load expenses from a CSV file (UTF-8, BOM tolerated)."""
    text = Path(path).read_text(encoding="utf-8-sig")
    return parse_csv_text(text, auto_categorize=auto_categorize)


def expenses_to_csv_text(expenses: list[Expense]) -> str:
    """Serialise expenses back to CSV text with English headers."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "expense_id", "date", "amount", "merchant", "description",
        "category", "payer", "reimbursable", "receipt", "currency", "notes",
    ])
    for expense in expenses:
        writer.writerow([
            expense.expense_id,
            expense.expense_date.isoformat(),
            f"{expense.amount:.2f}",
            expense.merchant,
            expense.description,
            expense.category.value,
            expense.payer,
            "true" if expense.reimbursable else "false",
            "true" if expense.has_receipt else "false",
            expense.currency,
            expense.notes,
        ])
    return buffer.getvalue()
