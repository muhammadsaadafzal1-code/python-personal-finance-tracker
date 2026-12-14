"""Shared pytest fixtures."""

import sys
from pathlib import Path

import pytest

# Make the package importable when running pytest from the repo root
# without installing anything.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from finance_tracker import FinanceTracker  # noqa: E402


@pytest.fixture()
def tracker(tmp_path):
    """A tracker backed by a throwaway database file."""
    with FinanceTracker(tmp_path / "test.db") as instance:
        yield instance


@pytest.fixture()
def seeded(tracker):
    """A tracker with a known set of December 2026 transactions.

    Income:  3500.00 salary + 500.00 freelance        = 4000.00
    Expenses: 1200 rent + 200 + 100 food + 500 other  = 2000.00
    Net: 2000.00, savings rate 50%.
    """
    tracker.add_transaction("income", "3500.00", "Salary", "Monthly salary", "2026-12-01")
    tracker.add_transaction("income", "500.00", "Freelance", "Logo design", "2026-12-05")
    tracker.add_transaction("expense", "1200.00", "Housing", "Rent", "2026-12-02")
    tracker.add_transaction("expense", "200.00", "Food", "Groceries", "2026-12-03")
    tracker.add_transaction("expense", "100.00", "Food", "Groceries", "2026-12-10")
    tracker.add_transaction("expense", "500.00", "Shopping", "Laptop stand", "2026-12-12")
    # A November entry, to prove monthly filtering excludes it.
    tracker.add_transaction("expense", "999.00", "Food", "Old groceries", "2026-11-15")
    return tracker
