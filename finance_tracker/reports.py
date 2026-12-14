"""Reporting logic: monthly/yearly summaries and category breakdowns.

Report *data* is computed here as plain dataclasses; formatting to
text also lives here so the CLI stays thin and both layers are easy
to unit-test.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .database import Database
from .models import TransactionType


@dataclass(frozen=True)
class PeriodReport:
    """Income, expenses and savings rate for a period."""

    label: str
    income: Decimal
    expenses: Decimal

    @property
    def net(self) -> Decimal:
        return self.income - self.expenses

    @property
    def savings_rate(self) -> float:
        """Net savings as a percentage of income (0 when no income)."""
        if self.income == 0:
            return 0.0
        return float(self.net / self.income * 100)


@dataclass(frozen=True)
class CategoryShare:
    """One category's total and its share of the whole."""

    category: str
    total: Decimal
    percent: float


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def monthly_report(db: Database, year: int, month: int) -> PeriodReport:
    start, end = _month_bounds(year, month)
    totals = db.totals(start=start, end=end)
    label = f"{calendar.month_name[month]} {year}"
    return PeriodReport(
        label=label,
        income=totals[TransactionType.INCOME],
        expenses=totals[TransactionType.EXPENSE],
    )


def yearly_report(db: Database, year: int) -> PeriodReport:
    totals = db.totals(start=date(year, 1, 1), end=date(year, 12, 31))
    return PeriodReport(
        label=str(year),
        income=totals[TransactionType.INCOME],
        expenses=totals[TransactionType.EXPENSE],
    )


def category_breakdown(
    db: Database,
    type: TransactionType = TransactionType.EXPENSE,
    *,
    year: int | None = None,
    month: int | None = None,
) -> list[CategoryShare]:
    """Per-category totals with percentages, largest first.

    With no year/month the breakdown covers all time; with both, a
    single month; with only a year, that whole year.
    """
    start: date | None = None
    end: date | None = None
    if year is not None and month is not None:
        start, end = _month_bounds(year, month)
    elif year is not None:
        start, end = date(year, 1, 1), date(year, 12, 31)

    rows = db.category_totals(type, start=start, end=end)
    grand_total = sum((total for _, total in rows), Decimal("0.00"))
    shares: list[CategoryShare] = []
    for category, total in rows:
        percent = float(total / grand_total * 100) if grand_total else 0.0
        shares.append(CategoryShare(category, total, percent))
    return shares


# ----------------------------------------------------------------------
# Text formatting
# ----------------------------------------------------------------------

def format_money(amount: Decimal) -> str:
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def format_period_report(report: PeriodReport) -> str:
    lines = [
        f"Report for {report.label}",
        "-" * (len(report.label) + 11),
        f"Income:        {format_money(report.income):>12}",
        f"Expenses:      {format_money(report.expenses):>12}",
        f"Net:           {format_money(report.net):>12}",
        f"Savings rate:  {report.savings_rate:>11.1f}%",
    ]
    return "\n".join(lines)


def format_category_breakdown(
    shares: list[CategoryShare], title: str, bar_width: int = 30
) -> str:
    """Render a breakdown with a simple text bar chart."""
    if not shares:
        return f"{title}\n(no transactions found)"
    lines = [title, "-" * len(title)]
    name_width = max(len(share.category) for share in shares)
    for share in shares:
        filled = round(share.percent / 100 * bar_width)
        bar = "#" * filled + "-" * (bar_width - filled)
        lines.append(
            f"{share.category:<{name_width}}  {format_money(share.total):>11}"
            f"  {share.percent:5.1f}%  |{bar}|"
        )
    return "\n".join(lines)
