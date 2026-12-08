"""Runnable demo: CSV import -> categorise -> budget -> anomalies -> claim.

Run from the repository root:

    PYTHONPATH=src:. python3 examples/demo.py
"""
from decimal import Decimal

from expense_tracker_pro import (
    Category,
    budget_execution,
    detect_anomalies,
    format_claim,
    format_monthly_report,
    generate_claim,
    monthly_report,
    parse_csv_text,
    summarize_anomalies,
)

CSV_TEXT = """date,amount,merchant,description,category,payer,reimbursable,receipt
2026-06-02,128.50,川香火锅,团队午餐,,张伟,true,true
2026-06-02,128.50,川香火锅,团队午餐,,张伟,true,true
2026-06-03,46.00,滴滴出行,去客户现场打车,,张伟,true,true
2026-06-05,899.00,全季酒店,出差住宿一晚,,李娜,true,true
2026-06-06,680.00,海底捞火锅,客户招待晚餐,,李娜,true,false
2026-06-08,259.90,京东办公,打印纸和墨盒,office,张伟,true,true
2026-06-10,1200.00,中国国航,北京出差机票,,李娜,true,true
2026-06-12,99.00,中国移动,手机话费,,张伟,true,false
2026-06-15,320.00,新东方,线上培训课程,,李娜,true,true
2026-06-20,58.00,星巴克,咖啡,,张伟,false,true
2026-06-21,not-a-number,坏行示例,金额写错,,张伟,true,true
2026-07-01,210.00,汉庭酒店,七月住宿不计入六月报表,,李娜,true,true
"""


def main() -> None:
    result = parse_csv_text(CSV_TEXT)
    print("=== CSV 导入 ===")
    print(f"成功导入: {result.ok_count} 笔")
    print(f"导入问题: {result.error_count} 行")
    for issue in result.issues:
        print(f"  第 {issue.line_number} 行: {issue.message}")

    expenses = result.expenses
    print()
    print("=== 自动分类结果 ===")
    for expense in expenses:
        print(
            f"{expense.expense_id} {expense.expense_date.isoformat()} "
            f"{expense.category.label_zh} {expense.amount:.2f} "
            f"{expense.merchant} {expense.description}"
        )

    print()
    print("=== 2026-06 月度报表 ===")
    report = monthly_report(expenses, 2026, 6)
    print(format_monthly_report(report))

    print()
    print("=== 2026-06 预算执行 ===")
    budgets = {
        Category.DINING: Decimal("800.00"),
        Category.TRANSPORT: Decimal("1500.00"),
        Category.LODGING: Decimal("1000.00"),
        Category.OFFICE: Decimal("500.00"),
        Category.COMMUNICATION: Decimal("200.00"),
        Category.EDUCATION: Decimal("500.00"),
    }
    budget_report = budget_execution(expenses, budgets, 2026, 6)
    for line in budget_report.lines:
        flag = "超预算" if line.over_budget else "预算内"
        print(
            f"{line.category.label_zh}: 预算 {line.budget:.2f} "
            f"已花 {line.spent:.2f} 剩余 {line.remaining:.2f} "
            f"执行率 {line.execution_rate * 100:.1f}% [{flag}]"
        )
    print(
        f"合计: 预算 {budget_report.total_budget:.2f} "
        f"已花 {budget_report.total_spent:.2f} "
        f"整体执行率 {budget_report.overall_rate * 100:.1f}%"
    )

    print()
    print("=== 异常开支标记 ===")
    anomalies = detect_anomalies(expenses)
    print(f"异常总数: {len(anomalies)}  按类型: {summarize_anomalies(anomalies)}")
    for anomaly in anomalies:
        print(f"[{anomaly.severity}] {anomaly.expense_id} {anomaly.kind}: {anomaly.reason}")

    print()
    print("=== 张伟 2026-06 报销单 ===")
    claim = generate_claim(expenses, "张伟", 2026, 6)
    print(format_claim(claim))


if __name__ == "__main__":
    main()
