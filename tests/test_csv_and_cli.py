"""CSV import/export round-trip and CLI smoke tests."""

import csv
from decimal import Decimal

import pytest

from finance_tracker import FinanceTracker
from finance_tracker.cli import main


def test_csv_export_then_import_round_trip(seeded, tmp_path):
    export_path = tmp_path / "export.csv"
    assert seeded.export_csv(export_path) == 7

    with open(export_path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["date"] == "2026-11-15"  # oldest first
    assert {row["type"] for row in rows} == {"income", "expense"}

    with FinanceTracker(tmp_path / "imported.db") as other:
        assert other.import_csv(export_path) == 7
        original = sorted(
            (tx.date, tx.type, tx.category, tx.description, tx.amount)
            for tx in seeded.list_transactions()
        )
        imported = sorted(
            (tx.date, tx.type, tx.category, tx.description, tx.amount)
            for tx in other.list_transactions()
        )
        assert imported == original
        assert other.monthly_report(2026, 12).net == Decimal("2000.00")


def test_csv_import_rejects_bad_rows_with_line_number(tracker, tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text(
        "date,type,category,description,amount\n"
        "2026-12-01,income,Salary,Pay,1000.00\n"
        "2026-12-02,expense,Food,Groceries,not-a-number\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="line 3"):
        tracker.import_csv(bad)


def test_csv_import_rejects_missing_columns(tracker, tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("date,amount\n2026-12-01,10\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required column"):
        tracker.import_csv(bad)


def test_cli_add_list_report_and_export(tmp_path, capsys):
    db = str(tmp_path / "cli.db")

    assert main(["--db", db, "add", "--type", "income", "--amount", "3500",
                 "--category", "Salary", "--description", "Monthly salary",
                 "--date", "2026-12-01"]) == 0
    assert main(["--db", db, "add", "--type", "expense", "--amount", "200",
                 "--category", "Food", "--description", "Groceries",
                 "--date", "2026-12-03"]) == 0
    out = capsys.readouterr().out
    assert "Added income #1: $3,500.00 (Salary)" in out
    assert "Added expense #2: $200.00 (Food)" in out

    assert main(["--db", db, "list"]) == 0
    out = capsys.readouterr().out
    assert "Groceries" in out and "Monthly salary" in out

    assert main(["--db", db, "report", "monthly",
                 "--year", "2026", "--month", "12"]) == 0
    out = capsys.readouterr().out
    assert "Report for December 2026" in out
    assert "Net:" in out and "$3,300.00" in out

    export_path = tmp_path / "cli-export.csv"
    assert main(["--db", db, "export", str(export_path)]) == 0
    assert "Exported 2 transaction(s)" in capsys.readouterr().out
    assert export_path.exists()


def test_cli_budget_overspend_warning(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert main(["--db", db, "budget", "set",
                 "--category", "Food", "--amount", "100"]) == 0
    assert main(["--db", db, "add", "--type", "expense", "--amount", "150",
                 "--category", "Food", "--description", "Big shop"]) == 0
    out = capsys.readouterr().out
    assert "WARNING: Food budget exceeded" in out

    assert main(["--db", db, "budget", "list"]) == 0
    assert "WARNING: over budget!" in capsys.readouterr().out


def test_cli_goal_and_sample_data(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert main(["--db", db, "sample-data"]) == 0
    assert "Loaded 9 sample transactions" in capsys.readouterr().out

    assert main(["--db", db, "goal", "show"]) == 0
    out = capsys.readouterr().out
    assert "Goal: Emergency fund" in out
    assert "Progress:" in out


def test_cli_delete_missing_id_returns_error(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert main(["--db", db, "delete", "42"]) == 1
    assert "No transaction with id 42" in capsys.readouterr().err


def test_cli_invalid_amount_returns_error(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert main(["--db", db, "add", "--type", "expense",
                 "--amount", "-5", "--category", "Food"]) == 1
    assert "Error:" in capsys.readouterr().err
