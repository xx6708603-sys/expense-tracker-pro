"""Core data models for expense tracking.

All monetary amounts are stored as ``Decimal`` quantized to two places
(cents).  Floating point is never used for money inside the package.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum
from typing import Iterable


CENT = Decimal("0.01")


def to_money(value: object) -> Decimal:
    """Convert *value* to a ``Decimal`` amount quantized to cents.

    Accepts ``Decimal``, ``int``, ``float`` (via ``str`` to avoid binary
    noise) and numeric strings, including strings with a leading currency
    symbol or thousands separators such as ``"¥1,234.50"``.

    Raises ``ValueError`` for anything that cannot be parsed.
    """
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, bool):
        raise ValueError("boolean is not a valid amount")
    elif isinstance(value, int):
        amount = Decimal(value)
    elif isinstance(value, float):
        amount = Decimal(str(value))
    elif isinstance(value, str):
        cleaned = value.strip().replace(",", "").replace("，", "")
        for symbol in ("¥", "￥", "$", "€", "£", "CNY", "RMB", "USD"):
            cleaned = cleaned.replace(symbol, "")
        cleaned = cleaned.strip()
        if not cleaned:
            raise ValueError("empty amount string")
        try:
            amount = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"invalid amount: {value!r}") from exc
    else:
        raise ValueError(f"unsupported amount type: {type(value).__name__}")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


class Category(str, Enum):
    """Expense categories used across categorisation, budgets and reports."""

    DINING = "dining"
    TRANSPORT = "transport"
    LODGING = "lodging"
    OFFICE = "office"
    COMMUNICATION = "communication"
    ENTERTAINMENT = "entertainment"
    MEDICAL = "medical"
    EDUCATION = "education"
    OTHER = "other"

    @property
    def label_zh(self) -> str:
        labels = {
            Category.DINING: "餐饮",
            Category.TRANSPORT: "交通",
            Category.LODGING: "住宿",
            Category.OFFICE: "办公",
            Category.COMMUNICATION: "通讯",
            Category.ENTERTAINMENT: "娱乐",
            Category.MEDICAL: "医疗",
            Category.EDUCATION: "教育",
            Category.OTHER: "其他",
        }
        return labels[self]


_CATEGORY_ALIASES = {
    "餐饮": Category.DINING,
    "餐费": Category.DINING,
    "food": Category.DINING,
    "meal": Category.DINING,
    "meals": Category.DINING,
    "交通": Category.TRANSPORT,
    "差旅交通": Category.TRANSPORT,
    "travel": Category.TRANSPORT,
    "住宿": Category.LODGING,
    "酒店": Category.LODGING,
    "hotel": Category.LODGING,
    "accommodation": Category.LODGING,
    "办公": Category.OFFICE,
    "办公用品": Category.OFFICE,
    "supplies": Category.OFFICE,
    "通讯": Category.COMMUNICATION,
    "通信": Category.COMMUNICATION,
    "phone": Category.COMMUNICATION,
    "telecom": Category.COMMUNICATION,
    "娱乐": Category.ENTERTAINMENT,
    "团建": Category.ENTERTAINMENT,
    "医疗": Category.MEDICAL,
    "医药": Category.MEDICAL,
    "health": Category.MEDICAL,
    "教育": Category.EDUCATION,
    "培训": Category.EDUCATION,
    "training": Category.EDUCATION,
    "其他": Category.OTHER,
    "misc": Category.OTHER,
}


def parse_category(value: object) -> Category:
    """Parse a category from an enum member, English name or Chinese label.

    Unknown values map to ``Category.OTHER`` so imports never crash on a
    free-text category column; empty values also map to ``OTHER`` and are
    expected to be filled later by the categoriser.
    """
    if isinstance(value, Category):
        return value
    if value is None:
        return Category.OTHER
    text = str(value).strip()
    if not text:
        return Category.OTHER
    lowered = text.lower()
    for member in Category:
        if lowered == member.value:
            return member
    if text in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[text]
    if lowered in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[lowered]
    return Category.OTHER


@dataclass(frozen=True)
class Expense:
    """A single expense record.

    ``amount`` must be strictly positive; refunds are represented by the
    caller as separate records outside this model.  ``category`` may be
    ``Category.OTHER`` on import and refined by the categoriser.
    """

    expense_id: str
    expense_date: date
    amount: Decimal
    merchant: str
    description: str
    category: Category = Category.OTHER
    payer: str = ""
    reimbursable: bool = True
    has_receipt: bool = False
    currency: str = "CNY"
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.expense_id or not str(self.expense_id).strip():
            raise ValueError("expense_id must not be empty")
        amount = to_money(self.amount)
        if amount <= Decimal("0"):
            raise ValueError("amount must be positive")
        object.__setattr__(self, "amount", amount)
        object.__setattr__(self, "category", parse_category(self.category))
        object.__setattr__(self, "merchant", str(self.merchant).strip())
        object.__setattr__(self, "description", str(self.description).strip())
        object.__setattr__(self, "payer", str(self.payer).strip())
        if not isinstance(self.expense_date, date):
            raise ValueError("expense_date must be a datetime.date")

    @property
    def month_key(self) -> str:
        return f"{self.expense_date.year:04d}-{self.expense_date.month:02d}"

    def with_category(self, category: Category) -> "Expense":
        """Return a copy of this expense with a different category."""
        return Expense(
            expense_id=self.expense_id,
            expense_date=self.expense_date,
            amount=self.amount,
            merchant=self.merchant,
            description=self.description,
            category=category,
            payer=self.payer,
            reimbursable=self.reimbursable,
            has_receipt=self.has_receipt,
            currency=self.currency,
            notes=self.notes,
        )


@dataclass(frozen=True)
class Anomaly:
    """A flagged problem attached to one expense."""

    expense_id: str
    kind: str
    severity: str
    reason: str
    related_ids: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ReimbursementClaim:
    """A grouped reimbursement request for one payer and one month."""

    claim_id: str
    payer: str
    month_key: str
    items: tuple[Expense, ...]
    total: Decimal
    by_category: dict[Category, Decimal]

    @property
    def item_count(self) -> int:
        return len(self.items)

    @property
    def missing_receipt_count(self) -> int:
        return sum(1 for item in self.items if not item.has_receipt)


def sum_amounts(expenses: Iterable[Expense]) -> Decimal:
    """Sum expense amounts exactly with Decimal arithmetic."""
    total = Decimal("0.00")
    for expense in expenses:
        total += expense.amount
    return total.quantize(CENT, rounding=ROUND_HALF_UP)
