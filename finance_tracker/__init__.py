"""Personal finance tracker - pure Python, standard library only.

Quick start::

    from finance_tracker import FinanceTracker

    with FinanceTracker("finance.db") as tracker:
        tracker.add_transaction("income", "3500", "Salary", "Monthly salary")
        tracker.add_transaction("expense", "180.50", "Food", "Groceries")
        print(tracker.monthly_report(2026, 12))
"""

from .models import (
    DEFAULT_CATEGORIES,
    Budget,
    BudgetStatus,
    SavingsGoal,
    SavingsProgress,
    Transaction,
    TransactionType,
)
from .tracker import FinanceTracker

__version__ = "1.0.0"

__all__ = [
    "DEFAULT_CATEGORIES",
    "Budget",
    "BudgetStatus",
    "FinanceTracker",
    "SavingsGoal",
    "SavingsProgress",
    "Transaction",
    "TransactionType",
    "__version__",
]
