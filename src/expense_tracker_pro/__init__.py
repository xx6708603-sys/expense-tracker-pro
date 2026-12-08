"""expense-tracker-pro: zero-dependency expense and reimbursement tracking."""
from .anomaly import DEFAULT_LIMITS, detect_anomalies, find_duplicate_groups, summarize_anomalies
from .budget import BudgetLine, BudgetReport, budget_execution
from .categorize import DEFAULT_RULES, CategoryRule, categorize_all, categorize_expense, categorize_text
from .importer import ImportIssue, ImportResult, expenses_to_csv_text, load_csv, parse_csv_text
from .models import (
    Anomaly,
    Category,
    Expense,
    ReimbursementClaim,
    parse_category,
    sum_amounts,
    to_money,
)
from .reports import (
    MonthlyReport,
    available_months,
    format_claim,
    format_monthly_report,
    generate_all_claims,
    generate_claim,
    monthly_report,
)

__version__ = "1.0.0"

__all__ = [
    "Anomaly",
    "BudgetLine",
    "BudgetReport",
    "Category",
    "CategoryRule",
    "DEFAULT_LIMITS",
    "DEFAULT_RULES",
    "Expense",
    "ImportIssue",
    "ImportResult",
    "MonthlyReport",
    "ReimbursementClaim",
    "__version__",
    "available_months",
    "budget_execution",
    "categorize_all",
    "categorize_expense",
    "categorize_text",
    "detect_anomalies",
    "expenses_to_csv_text",
    "find_duplicate_groups",
    "format_claim",
    "format_monthly_report",
    "generate_all_claims",
    "generate_claim",
    "load_csv",
    "monthly_report",
    "parse_category",
    "parse_csv_text",
    "sum_amounts",
    "summarize_anomalies",
    "to_money",
]
