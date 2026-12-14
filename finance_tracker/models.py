"""Domain models for the personal finance tracker.

Money is handled with :class:`decimal.Decimal` at the edges of the
application and stored as integer cents in SQLite (see
``database.py``).  Using integer cents avoids the rounding surprises
that binary floating point (``float``) introduces for currency.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from enum import Enum


class TransactionType(str, Enum):
    """The two kinds of transaction the tracker understands."""

    INCOME = "income"
    EXPENSE = "expense"

    @classmethod
    def parse(cls, value: str) -> "TransactionType":
        try:
            return cls(value.strip().lower())
        except ValueError:
            raise ValueError(
                f"invalid transaction type {value!r}: expected 'income' or 'expense'"
            ) from None


#: Sensible default categories.  Users may always use their own
#: category names; these exist so a new user can start immediately.
DEFAULT_CATEGORIES: dict[TransactionType, tuple[str, ...]] = {
    TransactionType.INCOME: (
        "Salary",
        "Freelance",
        "Business",
        "Investments",
        "Other Income",
    ),
    TransactionType.EXPENSE: (
        "Housing",
        "Food",
        "Transport",
        "Utilities",
        "Healthcare",
        "Entertainment",
        "Shopping",
        "Education",
        "Other",
    ),
}


def parse_amount(value: str | int | float | Decimal) -> Decimal:
    """Parse and validate a positive monetary amount.

    Accepts strings such as ``"1200"``, ``"1200.50"`` and ``"$1,200.50"``.
    Raises :class:`ValueError` for anything non-numeric, zero, or negative.
    The result is always quantised to two decimal places (cents).
    """
    if isinstance(value, Decimal):
        amount = value
    else:
        text = str(value).strip().replace("$", "").replace(",", "")
        try:
            amount = Decimal(text)
        except InvalidOperation:
            raise ValueError(f"invalid amount {value!r}") from None
    amount = amount.quantize(Decimal("0.01"))
    if amount <= 0:
        raise ValueError("amount must be greater than zero")
    return amount


def parse_date(value: str | date | None) -> date:
    """Parse an ISO ``YYYY-MM-DD`` date, defaulting to today."""
    if value is None:
        return date.today()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        raise ValueError(
            f"invalid date {value!r}: expected YYYY-MM-DD"
        ) from None


def to_cents(amount: Decimal) -> int:
    """Convert a Decimal amount to integer cents for storage."""
    return int((amount.quantize(Decimal("0.01")) * 100).to_integral_value())


def from_cents(cents: int) -> Decimal:
    """Convert integer cents back to a Decimal amount."""
    return (Decimal(cents) / Decimal(100)).quantize(Decimal("0.01"))


@dataclass(frozen=True)
class Transaction:
    """A single income or expense entry."""

    id: int | None
    type: TransactionType
    amount: Decimal
    category: str
    description: str
    date: date

    def __post_init__(self) -> None:
        if not self.category.strip():
            raise ValueError("category must not be empty")
        if self.amount <= 0:
            raise ValueError("amount must be greater than zero")


@dataclass(frozen=True)
class Budget:
    """A monthly spending limit for one expense category."""

    category: str
    monthly_limit: Decimal


@dataclass(frozen=True)
class BudgetStatus:
    """How one category's spending compares with its monthly budget."""

    category: str
    monthly_limit: Decimal
    spent: Decimal

    @property
    def remaining(self) -> Decimal:
        return self.monthly_limit - self.spent

    @property
    def percent_used(self) -> float:
        if self.monthly_limit == 0:
            return 0.0
        return float(self.spent / self.monthly_limit * 100)

    @property
    def is_overspent(self) -> bool:
        return self.spent > self.monthly_limit


@dataclass(frozen=True)
class SavingsGoal:
    """A named savings target, e.g. an emergency fund."""

    name: str
    target_amount: Decimal


@dataclass(frozen=True)
class SavingsProgress:
    """Progress towards a savings goal, based on net savings."""

    goal: SavingsGoal
    saved: Decimal

    @property
    def remaining(self) -> Decimal:
        return max(self.goal.target_amount - self.saved, Decimal("0.00"))

    @property
    def percent_complete(self) -> float:
        if self.goal.target_amount == 0:
            return 0.0
        percent = float(self.saved / self.goal.target_amount * 100)
        return max(0.0, min(percent, 100.0))

    @property
    def is_reached(self) -> bool:
        return self.saved >= self.goal.target_amount
