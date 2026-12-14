"""Command-line interface built on :mod:`argparse`.

Examples
--------
    python -m finance_tracker add --type income --amount 3500 \\
        --category Salary --description "Monthly salary"
    python -m finance_tracker list --month 2026-12
    python -m finance_tracker report monthly --year 2026 --month 12
    python -m finance_tracker --db ~/money.db budget list
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from .models import DEFAULT_CATEGORIES, Transaction, TransactionType
from .reports import (
    format_category_breakdown,
    format_money,
    format_period_report,
)
from .tracker import FinanceTracker

DEFAULT_DB = "finance.db"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="finance_tracker",
        description="Personal finance tracker: income, expenses, budgets, "
        "reports and savings goals (pure Python, standard library only).",
    )
    parser.add_argument(
        "--db",
        default=DEFAULT_DB,
        help=f"path to the SQLite database file (default: {DEFAULT_DB})",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # add -------------------------------------------------------------
    p_add = sub.add_parser("add", help="add an income or expense transaction")
    p_add.add_argument("--type", required=True, choices=["income", "expense"])
    p_add.add_argument("--amount", required=True, help="e.g. 1200 or 1200.50")
    p_add.add_argument("--category", required=True, help="e.g. Salary, Food (custom names allowed)")
    p_add.add_argument("--description", default="", help="optional note")
    p_add.add_argument("--date", default=None, help="YYYY-MM-DD (default: today)")

    # list ------------------------------------------------------------
    p_list = sub.add_parser("list", help="list transactions, newest first")
    p_list.add_argument("--type", choices=["income", "expense"], default=None)
    p_list.add_argument("--category", default=None)
    p_list.add_argument("--month", default=None, help="filter by month, YYYY-MM")
    p_list.add_argument("--limit", type=int, default=None)

    # search / delete ---------------------------------------------------
    p_search = sub.add_parser("search", help="search descriptions and categories")
    p_search.add_argument("query", help="text to search for")

    p_delete = sub.add_parser("delete", help="delete a transaction by id")
    p_delete.add_argument("id", type=int, help="transaction id (see `list`)")

    # categories --------------------------------------------------------
    sub.add_parser("categories", help="show the default categories")

    # budget ------------------------------------------------------------
    p_budget = sub.add_parser("budget", help="manage monthly category budgets")
    budget_sub = p_budget.add_subparsers(dest="budget_command", required=True)
    p_budget_set = budget_sub.add_parser("set", help="set a monthly budget")
    p_budget_set.add_argument("--category", required=True)
    p_budget_set.add_argument("--amount", required=True, help="monthly limit")
    p_budget_list = budget_sub.add_parser(
        "list", help="show budgets and this month's spending"
    )
    p_budget_list.add_argument("--year", type=int, default=None)
    p_budget_list.add_argument("--month", type=int, default=None)

    # report ------------------------------------------------------------
    p_report = sub.add_parser("report", help="monthly / yearly / category reports")
    report_sub = p_report.add_subparsers(dest="report_command", required=True)
    p_monthly = report_sub.add_parser("monthly", help="report for one month")
    p_monthly.add_argument("--year", type=int, default=date.today().year)
    p_monthly.add_argument("--month", type=int, default=date.today().month)
    p_yearly = report_sub.add_parser("yearly", help="report for one year")
    p_yearly.add_argument("--year", type=int, default=date.today().year)
    p_categories = report_sub.add_parser(
        "categories", help="category breakdown with percentages"
    )
    p_categories.add_argument(
        "--type", choices=["income", "expense"], default="expense"
    )
    p_categories.add_argument("--year", type=int, default=None)
    p_categories.add_argument("--month", type=int, default=None)

    # goal --------------------------------------------------------------
    p_goal = sub.add_parser("goal", help="savings goal")
    goal_sub = p_goal.add_subparsers(dest="goal_command", required=True)
    p_goal_set = goal_sub.add_parser("set", help="set the savings goal")
    p_goal_set.add_argument("--name", required=True, help='e.g. "Emergency fund"')
    p_goal_set.add_argument("--target", required=True, help="target amount")
    goal_sub.add_parser("show", help="show progress towards the goal")

    # import / export / sample data --------------------------------------
    p_export = sub.add_parser("export", help="export transactions to CSV")
    p_export.add_argument("path", help="destination .csv file")

    p_import = sub.add_parser("import", help="import transactions from CSV")
    p_import.add_argument("path", help="source .csv file")

    sub.add_parser(
        "sample-data",
        help="load demo transactions, budgets and a savings goal",
    )
    return parser


def _print_transactions(transactions: list[Transaction]) -> None:
    if not transactions:
        print("No transactions found.")
        return
    print(f"{'ID':>4}  {'Date':<10}  {'Type':<7}  {'Category':<15}  {'Amount':>11}  Description")
    print("-" * 78)
    for tx in transactions:
        sign = "+" if tx.type is TransactionType.INCOME else "-"
        print(
            f"{tx.id:>4}  {tx.date.isoformat():<10}  {tx.type.value:<7}  "
            f"{tx.category:<15}  {sign}{format_money(tx.amount):>10}  {tx.description}"
        )


def _run(tracker: FinanceTracker, args: argparse.Namespace) -> int:
    command = args.command

    if command == "add":
        tx = tracker.add_transaction(
            args.type, args.amount, args.category, args.description, args.date
        )
        print(
            f"Added {tx.type.value} #{tx.id}: {format_money(tx.amount)} "
            f"({tx.category}) on {tx.date.isoformat()}"
            + (f" - {tx.description}" if tx.description else "")
        )
        # Immediate overspend feedback when a budget exists.
        if tx.type is TransactionType.EXPENSE:
            for status in tracker.budget_status(tx.date.year, tx.date.month):
                if status.category.lower() == tx.category.lower() and status.is_overspent:
                    print(
                        f"WARNING: {status.category} budget exceeded - "
                        f"spent {format_money(status.spent)} of "
                        f"{format_money(status.monthly_limit)} this month."
                    )
        return 0

    if command == "list":
        _print_transactions(
            tracker.list_transactions(
                type=args.type,
                category=args.category,
                month=args.month,
                limit=args.limit,
            )
        )
        return 0

    if command == "search":
        _print_transactions(tracker.search_transactions(args.query))
        return 0

    if command == "delete":
        if tracker.delete_transaction(args.id):
            print(f"Deleted transaction #{args.id}.")
            return 0
        print(f"No transaction with id {args.id}.", file=sys.stderr)
        return 1

    if command == "categories":
        for type_, names in DEFAULT_CATEGORIES.items():
            print(f"{type_.value.capitalize()}: {', '.join(names)}")
        print("Custom category names are always allowed.")
        return 0

    if command == "budget":
        if args.budget_command == "set":
            budget = tracker.set_budget(args.category, args.amount)
            print(
                f"Budget set: {budget.category} "
                f"{format_money(budget.monthly_limit)} per month."
            )
            return 0
        statuses = tracker.budget_status(args.year, args.month)
        if not statuses:
            print("No budgets set. Use `budget set --category Food --amount 300`.")
            return 0
        print(f"{'Category':<15}  {'Budget':>11}  {'Spent':>11}  {'Remaining':>11}  Used")
        print("-" * 66)
        for status in statuses:
            flag = "  WARNING: over budget!" if status.is_overspent else ""
            print(
                f"{status.category:<15}  {format_money(status.monthly_limit):>11}  "
                f"{format_money(status.spent):>11}  "
                f"{format_money(status.remaining):>11}  "
                f"{status.percent_used:5.1f}%{flag}"
            )
        return 0

    if command == "report":
        if args.report_command == "monthly":
            report = tracker.monthly_report(args.year, args.month)
            print(format_period_report(report))
            shares = tracker.category_breakdown(
                TransactionType.EXPENSE, year=args.year, month=args.month
            )
            if shares:
                print()
                print(format_category_breakdown(shares, "Expenses by category"))
            return 0
        if args.report_command == "yearly":
            print(format_period_report(tracker.yearly_report(args.year)))
            return 0
        # categories
        type_ = TransactionType.parse(args.type)
        shares = tracker.category_breakdown(
            type_, year=args.year, month=args.month
        )
        title = f"{type_.value.capitalize()} by category"
        if args.year and args.month:
            title += f" ({args.year}-{args.month:02d})"
        elif args.year:
            title += f" ({args.year})"
        print(format_category_breakdown(shares, title))
        return 0

    if command == "goal":
        if args.goal_command == "set":
            goal = tracker.set_savings_goal(args.name, args.target)
            print(
                f"Savings goal set: {goal.name} - "
                f"{format_money(goal.target_amount)}."
            )
            return 0
        progress = tracker.savings_progress()
        if progress is None:
            print('No savings goal set. Use `goal set --name "Emergency fund" --target 10000`.')
            return 0
        bar_width = 30
        filled = round(progress.percent_complete / 100 * bar_width)
        bar = "#" * filled + "-" * (bar_width - filled)
        print(f"Goal: {progress.goal.name}")
        print(f"Saved: {format_money(progress.saved)} of {format_money(progress.goal.target_amount)}")
        print(f"Remaining: {format_money(progress.remaining)}")
        print(f"Progress: {progress.percent_complete:.1f}%  |{bar}|")
        if progress.is_reached:
            print("Goal reached. Well done!")
        return 0

    if command == "export":
        count = tracker.export_csv(args.path)
        print(f"Exported {count} transaction(s) to {args.path}.")
        return 0

    if command == "import":
        count = tracker.import_csv(args.path)
        print(f"Imported {count} transaction(s) from {args.path}.")
        return 0

    if command == "sample-data":
        count = tracker.load_sample_data()
        print(
            f"Loaded {count} sample transactions, 2 budgets and a savings goal. "
            "Try `report monthly` or `budget list`."
        )
        return 0

    return 2  # pragma: no cover - argparse enforces valid commands


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        with FinanceTracker(args.db) as tracker:
            return _run(tracker, args)
    except (ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
