"""Core logic: adding, listing, searching, deleting, validation."""

from decimal import Decimal

import pytest

from finance_tracker import TransactionType
from finance_tracker.models import parse_amount


def test_add_and_list_transaction(tracker):
    tx = tracker.add_transaction(
        "income", "3500.00", "Salary", "Monthly salary", "2026-12-01"
    )
    assert tx.id is not None
    assert tx.type is TransactionType.INCOME
    assert tx.amount == Decimal("3500.00")

    listed = tracker.list_transactions()
    assert len(listed) == 1
    assert listed[0].category == "Salary"
    assert listed[0].description == "Monthly salary"


def test_custom_category_is_allowed(tracker):
    tx = tracker.add_transaction("expense", "25.00", "Pet Care", "Cat food", "2026-12-03")
    assert tx.category == "Pet Care"
    assert tracker.list_transactions(category="pet care")[0].id == tx.id


def test_list_filters_by_type_category_and_month(seeded):
    assert len(seeded.list_transactions(type="income")) == 2
    assert len(seeded.list_transactions(category="Food")) == 3
    december = seeded.list_transactions(month="2026-12")
    assert len(december) == 6  # the November entry is excluded
    assert all(tx.date.month == 12 for tx in december)


def test_list_is_newest_first_and_limit_works(seeded):
    listed = seeded.list_transactions(limit=2)
    assert [tx.date.isoformat() for tx in listed] == ["2026-12-12", "2026-12-10"]


def test_search_matches_description_and_category_case_insensitively(seeded):
    groceries = seeded.search_transactions("groceries")
    assert len(groceries) == 3
    assert len(seeded.search_transactions("HOUSING")) == 1
    assert seeded.search_transactions("nonexistent") == []


def test_search_rejects_empty_query(tracker):
    with pytest.raises(ValueError):
        tracker.search_transactions("   ")


def test_delete_transaction(seeded):
    target = seeded.search_transactions("Laptop stand")[0]
    assert seeded.delete_transaction(target.id) is True
    assert seeded.search_transactions("Laptop stand") == []
    # Deleting the same id again reports that nothing was removed.
    assert seeded.delete_transaction(target.id) is False
    assert seeded.delete_transaction(999_999) is False


@pytest.mark.parametrize("bad_amount", ["0", "-10", "abc", ""])
def test_invalid_amounts_are_rejected(tracker, bad_amount):
    with pytest.raises(ValueError):
        tracker.add_transaction("expense", bad_amount, "Food")


def test_invalid_type_date_and_month_are_rejected(tracker):
    with pytest.raises(ValueError):
        tracker.add_transaction("refund", "10", "Food")
    with pytest.raises(ValueError):
        tracker.add_transaction("expense", "10", "Food", date_value="12/01/2026")
    with pytest.raises(ValueError):
        tracker.list_transactions(month="Dec 2026")


def test_empty_category_is_rejected(tracker):
    with pytest.raises(ValueError):
        tracker.add_transaction("expense", "10", "   ")


def test_parse_amount_accepts_currency_formatting():
    assert parse_amount("$1,200.50") == Decimal("1200.50")
    assert parse_amount("42") == Decimal("42.00")


def test_money_is_exact_to_the_cent(tracker):
    # 0.10 + 0.20 style float errors must not appear in totals.
    for _ in range(3):
        tracker.add_transaction("expense", "0.10", "Food", "Snack", "2026-12-01")
    report = tracker.monthly_report(2026, 12)
    assert report.expenses == Decimal("0.30")


def test_sample_data_loads(tracker):
    count = tracker.load_sample_data()
    assert count == 9
    assert len(tracker.list_transactions()) == 9
    assert len(tracker.list_budgets()) == 2
    assert tracker.savings_progress() is not None
