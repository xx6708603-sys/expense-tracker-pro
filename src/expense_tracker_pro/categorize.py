"""Rule-based expense categorisation.

Rules are ordered: the first rule whose keyword appears in the combined
merchant + description text wins.  Specific rules (for example a hotel
name containing "餐" for its restaurant) are placed before generic ones,
and callers may supply their own rule list to override the defaults.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from .models import Category, Expense


@dataclass(frozen=True)
class CategoryRule:
    category: Category
    keywords: tuple[str, ...]

    def matches(self, text: str) -> bool:
        lowered = text.lower()
        return any(keyword.lower() in lowered for keyword in self.keywords)


DEFAULT_RULES: tuple[CategoryRule, ...] = (
    CategoryRule(Category.LODGING, (
        "酒店", "宾馆", "民宿", "旅馆", "住宿", "hotel", "inn", "hostel",
        "airbnb", "如家", "汉庭", "全季", "亚朵", "希尔顿", "万豪",
    )),
    CategoryRule(Category.TRANSPORT, (
        "机票", "火车", "高铁", "动车", "地铁", "公交", "出租车", "打车",
        "滴滴", "网约车", "加油", "停车", "过路费", "高速", "航班", "车票",
        "flight", "train", "taxi", "uber", "parking", "fuel", "toll",
    )),
    CategoryRule(Category.DINING, (
        "餐厅", "饭店", "火锅", "烧烤", "咖啡", "奶茶", "外卖", "餐费",
        "午餐", "晚餐", "早餐", "食堂", "小吃", "面馆", "寿司", "披萨",
        "restaurant", "cafe", "coffee", "lunch", "dinner", "breakfast",
        "mcdonald", "kfc", "starbucks",
    )),
    CategoryRule(Category.OFFICE, (
        "办公", "文具", "打印", "墨盒", "纸张", "笔记本电脑", "键盘",
        "鼠标", "显示器", "耗材", "邮寄", "快递", "顺丰", "办公桌",
        "office", "printer", "stationery", "supplies", "courier",
    )),
    CategoryRule(Category.COMMUNICATION, (
        "话费", "宽带", "流量", "手机费", "通讯", "电话费", "中国移动",
        "中国联通", "中国电信", "phone bill", "broadband", "telecom",
    )),
    CategoryRule(Category.MEDICAL, (
        "医院", "药店", "药品", "门诊", "体检", "挂号", "诊所", "牙科",
        "hospital", "pharmacy", "clinic", "medical",
    )),
    CategoryRule(Category.EDUCATION, (
        "培训", "课程", "学费", "考试", "教材", "书籍", "图书", "网课",
        "training", "course", "tuition", "book",
    )),
    CategoryRule(Category.ENTERTAINMENT, (
        "电影", "ktv", "团建", "聚会", "游戏", "门票", "景点", "演出",
        "movie", "cinema", "concert", "ticket",
    )),
)


def categorize_text(
    merchant: str,
    description: str,
    rules: Sequence[CategoryRule] = DEFAULT_RULES,
) -> Category:
    """Return the category for a merchant/description pair.

    Matching is case-insensitive substring matching over
    ``merchant + " " + description``.  When no rule matches the result is
    ``Category.OTHER``.
    """
    text = f"{merchant} {description}".strip()
    if not text:
        return Category.OTHER
    for rule in rules:
        if rule.matches(text):
            return rule.category
    return Category.OTHER


def categorize_expense(
    expense: Expense,
    rules: Sequence[CategoryRule] = DEFAULT_RULES,
    respect_existing: bool = True,
) -> Expense:
    """Return *expense* with its category filled by the rules.

    When ``respect_existing`` is true (the default) an expense that already
    carries a non-OTHER category is returned unchanged, so a category the
    user set by hand in a spreadsheet is never overwritten.
    """
    if respect_existing and expense.category is not Category.OTHER:
        return expense
    category = categorize_text(expense.merchant, expense.description, rules)
    return expense.with_category(category)


def categorize_all(
    expenses: Iterable[Expense],
    rules: Sequence[CategoryRule] = DEFAULT_RULES,
    respect_existing: bool = True,
) -> list[Expense]:
    """Categorise every expense, preserving input order."""
    return [
        categorize_expense(expense, rules=rules, respect_existing=respect_existing)
        for expense in expenses
    ]
