"""Reports, category breakdown, budgets/overspend, savings goal."""

from decimal import Decimal

from finance_tracker import TransactionType
from finance_tracker.reports import format_category_breakdown, format_period_report


def test_monthly_report_totals_and_savings_rate(seeded):
    report = seeded.monthly_report(2026, 12)
    assert report.income == Decimal("4000.00")
    assert report.expenses == Decimal("2000.00")
    assert report.net == Decimal("2000.00")
    assert report.savings_rate == 50.0


def test_yearly_report_includes_all_months(seeded):
    report = seeded.yearly_report(2026)
    assert report.income == Decimal("4000.00")
    # December expenses (2000) + November groceries (999).
    assert report.expenses == Decimal("2999.00")
    assert report.net == Decimal("1001.00")


def test_empty_period_report_is_zero(tracker):
    report = tracker.monthly_report(2026, 12)
    assert report.income == Decimal("0.00")
    assert report.expenses == Decimal("0.00")
    assert report.net == Decimal("0.00")
    assert report.savings_rate == 0.0  # no division-by-zero


def test_category_breakdown_percentages(seeded):
    shares = seeded.category_breakdown(
        TransactionType.EXPENSE, year=2026, month=12
    )
    by_category = {share.category: share for share in shares}
    assert by_category["Housing"].total == Decimal("1200.00")
    assert by_category["Housing"].percent == 60.0
    assert by_category["Food"].total == Decimal("300.00")
    assert by_category["Food"].percent == 15.0
    assert by_category["Shopping"].percent == 25.0
    # Largest first, percentages sum to 100.
    assert shares[0].category == "Housing"
    assert abs(sum(share.percent for share in shares) - 100.0) < 1e-9


def test_category_breakdown_formatting_has_bar_chart(seeded):
    shares = seeded.category_breakdown(TransactionType.EXPENSE, year=2026, month=12)
    text = format_category_breakdown(shares, "Expenses by category")
    assert "Housing" in text
    assert "60.0%" in text
    assert "|" in text and "#" in text


def test_period_report_formatting(seeded):
    text = format_period_report(seeded.monthly_report(2026, 12))
    assert "December 2026" in text
    assert "$4,000.00" in text
    assert "50.0%" in text


def test_budget_status_and_overspend(seeded):
    seeded.set_budget("Food", "250.00")       # spent 300 in December -> over
    seeded.set_budget("Housing", "1500.00")   # spent 1200 -> under
    statuses = {s.category: s for s in seeded.budget_status(2026, 12)}

    food = statuses["Food"]
    assert food.spent == Decimal("300.00")
    assert food.remaining == Decimal("-50.00")
    assert food.percent_used == 120.0
    assert food.is_overspent is True

    housing = statuses["Housing"]
    assert housing.remaining == Decimal("300.00")
    assert housing.is_overspent is False


def test_budget_can_be_updated(seeded):
    seeded.set_budget("Food", "250.00")
    seeded.set_budget("Food", "400.00")
    budgets = seeded.list_budgets()
    assert len(budgets) == 1
    assert budgets[0].monthly_limit == Decimal("400.00")
    assert seeded.budget_status(2026, 12)[0].is_overspent is False


def test_savings_goal_progress(seeded):
    seeded.set_savings_goal("Emergency fund", "4000.00")
    progress = seeded.savings_progress()
    # Lifetime net: 4000 income - 2999 expenses = 1001.
    assert progress.saved == Decimal("1001.00")
    assert progress.remaining == Decimal("2999.00")
    assert progress.percent_complete == 1001 / 4000 * 100
    assert progress.is_reached is False


def test_savings_goal_reached_and_capped_at_100_percent(seeded):
    seeded.set_savings_goal("Small goal", "500.00")
    progress = seeded.savings_progress()
    assert progress.is_reached is True
    assert progress.percent_complete == 100.0
    assert progress.remaining == Decimal("0.00")


def test_no_goal_returns_none(tracker):
    assert tracker.savings_progress() is None
