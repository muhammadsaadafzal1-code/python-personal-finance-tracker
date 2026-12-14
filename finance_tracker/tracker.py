"""Service layer: the operations a user can perform.

``FinanceTracker`` sits between the CLI and the database.  It owns
validation, CSV import/export, budget checks, savings-goal progress
and sample data, so the same logic can be reused from a GUI, a web
app, or tests without going through the command line.
"""

from __future__ import annotations

import calendar
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

from .database import Database
from .models import (
    DEFAULT_CATEGORIES,
    Budget,
    BudgetStatus,
    SavingsGoal,
    SavingsProgress,
    Transaction,
    TransactionType,
    parse_amount,
    parse_date,
)
from . import reports

CSV_FIELDNAMES = ["date", "type", "category", "description", "amount"]


class FinanceTracker:
    """High-level API over a :class:`~finance_tracker.database.Database`."""

    def __init__(self, db_path: str | Path = "finance.db") -> None:
        self.db = Database(db_path)

    def close(self) -> None:
        self.db.close()

    def __enter__(self) -> "FinanceTracker":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # -- transactions --------------------------------------------------
    def add_transaction(
        self,
        type: str | TransactionType,
        amount: str | int | float | Decimal,
        category: str,
        description: str = "",
        date_value: str | date | None = None,
    ) -> Transaction:
        transaction = Transaction(
            id=None,
            type=type if isinstance(type, TransactionType) else TransactionType.parse(type),
            amount=parse_amount(amount),
            category=category.strip(),
            description=description.strip(),
            date=parse_date(date_value),
        )
        return self.db.insert_transaction(transaction)

    def list_transactions(
        self,
        *,
        type: str | TransactionType | None = None,
        category: str | None = None,
        month: str | None = None,
        limit: int | None = None,
    ) -> list[Transaction]:
        parsed_type = None
        if type is not None:
            parsed_type = (
                type if isinstance(type, TransactionType) else TransactionType.parse(type)
            )
        if month is not None:
            _validate_month_string(month)
        return self.db.fetch_transactions(
            type=parsed_type, category=category, month=month, limit=limit
        )

    def search_transactions(self, query: str) -> list[Transaction]:
        if not query.strip():
            raise ValueError("search query must not be empty")
        return self.db.search_transactions(query)

    def delete_transaction(self, transaction_id: int) -> bool:
        return self.db.delete_transaction(transaction_id)

    @staticmethod
    def default_categories(
        type: TransactionType | None = None,
    ) -> dict[TransactionType, tuple[str, ...]] | tuple[str, ...]:
        if type is None:
            return DEFAULT_CATEGORIES
        return DEFAULT_CATEGORIES[type]

    # -- budgets -------------------------------------------------------
    def set_budget(self, category: str, monthly_limit: str | Decimal) -> Budget:
        if not category.strip():
            raise ValueError("category must not be empty")
        return self.db.upsert_budget(
            Budget(category.strip(), parse_amount(monthly_limit))
        )

    def list_budgets(self) -> list[Budget]:
        return self.db.fetch_budgets()

    def budget_status(
        self, year: int | None = None, month: int | None = None
    ) -> list[BudgetStatus]:
        """Spending vs. budget for every budgeted category in a month.

        Defaults to the current month.
        """
        today = date.today()
        year = year or today.year
        month = month or today.month
        last_day = calendar.monthrange(year, month)[1]
        spent_by_category = {
            category.lower(): total
            for category, total in self.db.category_totals(
                TransactionType.EXPENSE,
                start=date(year, month, 1),
                end=date(year, month, last_day),
            )
        }
        return [
            BudgetStatus(
                category=budget.category,
                monthly_limit=budget.monthly_limit,
                spent=spent_by_category.get(budget.category.lower(), Decimal("0.00")),
            )
            for budget in self.db.fetch_budgets()
        ]

    # -- savings goal --------------------------------------------------
    def set_savings_goal(self, name: str, target_amount: str | Decimal) -> SavingsGoal:
        if not name.strip():
            raise ValueError("goal name must not be empty")
        return self.db.upsert_savings_goal(
            SavingsGoal(name.strip(), parse_amount(target_amount))
        )

    def savings_progress(self) -> SavingsProgress | None:
        """Progress based on lifetime net savings (income - expenses)."""
        goal = self.db.fetch_savings_goal()
        if goal is None:
            return None
        totals = self.db.totals()
        saved = totals[TransactionType.INCOME] - totals[TransactionType.EXPENSE]
        return SavingsProgress(goal=goal, saved=max(saved, Decimal("0.00")))

    # -- reports (delegated) -------------------------------------------
    def monthly_report(self, year: int, month: int) -> reports.PeriodReport:
        return reports.monthly_report(self.db, year, month)

    def yearly_report(self, year: int) -> reports.PeriodReport:
        return reports.yearly_report(self.db, year)

    def category_breakdown(
        self,
        type: TransactionType = TransactionType.EXPENSE,
        *,
        year: int | None = None,
        month: int | None = None,
    ) -> list[reports.CategoryShare]:
        return reports.category_breakdown(self.db, type, year=year, month=month)

    # -- CSV import / export -------------------------------------------
    def export_csv(self, path: str | Path) -> int:
        """Write all transactions (oldest first) to ``path``.

        Returns the number of transactions written.
        """
        transactions = list(reversed(self.db.fetch_transactions()))
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDNAMES)
            writer.writeheader()
            for tx in transactions:
                writer.writerow(
                    {
                        "date": tx.date.isoformat(),
                        "type": tx.type.value,
                        "category": tx.category,
                        "description": tx.description,
                        "amount": f"{tx.amount:.2f}",
                    }
                )
        return len(transactions)

    def import_csv(self, path: str | Path) -> int:
        """Import transactions from a CSV file in the export format.

        Rows are validated with the same rules as manual entry; a bad
        row raises :class:`ValueError` naming the line, and rows
        already imported before it stay imported.  Returns the number
        of transactions imported.
        """
        count = 0
        with open(path, newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            missing = [f for f in CSV_FIELDNAMES if f not in (reader.fieldnames or [])]
            if missing:
                raise ValueError(
                    f"CSV is missing required column(s): {', '.join(missing)}"
                )
            for line_number, row in enumerate(reader, start=2):
                try:
                    self.add_transaction(
                        type=(row["type"] or "").strip(),
                        amount=(row["amount"] or "").strip(),
                        category=(row["category"] or "").strip(),
                        description=(row["description"] or "").strip(),
                        date_value=(row["date"] or "").strip(),
                    )
                except ValueError as exc:
                    raise ValueError(f"line {line_number}: {exc}") from None
                count += 1
        return count

    # -- sample data ---------------------------------------------------
    def load_sample_data(self) -> int:
        """Insert a small, realistic set of demo transactions.

        Dates are anchored to the current month so monthly reports and
        budget warnings look sensible whenever the demo is run.
        Returns the number of transactions added.
        """
        today = date.today()

        def this_month(day: int) -> date:
            return date(today.year, today.month, min(day, today.day))

        sample: list[tuple[str, str, str, str, date]] = [
            ("income", "3500.00", "Salary", "Monthly salary", this_month(1)),
            ("income", "450.00", "Freelance", "Website design project", this_month(5)),
            ("expense", "1200.00", "Housing", "Rent", this_month(2)),
            ("expense", "180.50", "Food", "Groceries", this_month(3)),
            ("expense", "96.20", "Food", "Groceries", this_month(6)),
            ("expense", "60.00", "Transport", "Fuel", this_month(4)),
            ("expense", "85.00", "Utilities", "Electricity bill", this_month(7)),
            ("expense", "45.99", "Entertainment", "Streaming subscriptions", this_month(8)),
            ("expense", "120.00", "Shopping", "New shoes", this_month(9)),
        ]
        for type_, amount, category, description, when in sample:
            self.add_transaction(type_, amount, category, description, when)

        self.set_budget("Food", "250.00")
        self.set_budget("Entertainment", "50.00")
        self.set_savings_goal("Emergency fund", "10000.00")
        return len(sample)


def _validate_month_string(month: str) -> None:
    parts = month.split("-")
    if len(parts) != 2 or len(parts[0]) != 4 or len(parts[1]) != 2:
        raise ValueError(f"invalid month {month!r}: expected YYYY-MM")
    try:
        year, mon = int(parts[0]), int(parts[1])
        date(year, mon, 1)
    except ValueError:
        raise ValueError(f"invalid month {month!r}: expected YYYY-MM") from None
