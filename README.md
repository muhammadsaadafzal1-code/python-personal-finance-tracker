# Personal Finance Tracker

A command-line personal finance tracker written in **pure Python using only
the standard library** — no dependencies to install, so it runs anywhere
Python 3.10+ runs. Track income and expenses, set monthly budgets with
overspend warnings, import/export CSV, view monthly and yearly reports with
a category breakdown, and follow progress towards a savings goal.

Data is stored in a local SQLite database file (via the standard library
`sqlite3` module), and the core logic lives in a reusable `finance_tracker`
package, separate from the CLI.

## Features

- **Transactions** — add, list (filter by type, category, or month), search
  by description/category, and delete income & expense entries with amount,
  category, description, and date.
- **Categories** — sensible defaults (`Salary`, `Freelance`, `Housing`,
  `Food`, `Transport`, …); custom category names are always allowed.
- **Monthly budgets** — set a spending limit per category; get an immediate
  warning when an expense pushes you over budget, plus a budget status table.
- **CSV import/export** — move data in and out with a simple, documented
  format; import validates every row and reports the offending line number.
- **Reports** — monthly and yearly income, expenses, net, and savings rate.
- **Category breakdown** — per-category totals with percentages and a text
  bar chart.
- **Savings goal** — set a target (e.g. an emergency fund) and track saved
  amount, remaining amount, and progress percentage with a progress bar.
- **Sample data** — one command loads demo transactions, budgets, and a goal.
- **Exact money handling** — amounts use `decimal.Decimal` and are stored as
  integer cents, so totals never suffer float rounding errors.

## Installation

None needed beyond Python 3.10 or newer. Clone the repository and run it:

```bash
git clone https://github.com/muhammadsaadafzal1-code/python-personal-finance-tracker.git
cd python-personal-finance-tracker
python -m finance_tracker --help
```

> The clone URL above assumes the repository is published under that name;
> if you downloaded the source another way, just run the commands from the
> project directory.

## Quick start

Try it with demo data (dates are anchored to the current month):

```bash
python -m finance_tracker sample-data
python -m finance_tracker report monthly
python -m finance_tracker budget list
```

```
Loaded 9 sample transactions, 2 budgets and a savings goal. Try `report monthly` or `budget list`.
```

```
Report for December 2026
------------------------
Income:           $3,950.00
Expenses:         $1,787.69
Net:              $2,162.31
Savings rate:         54.7%

Expenses by category
--------------------
Housing          $1,200.00   67.1%  |####################----------|
Food               $276.70   15.5%  |#####-------------------------|
Shopping           $120.00    6.7%  |##----------------------------|
Utilities           $85.00    4.8%  |#-----------------------------|
Transport           $60.00    3.4%  |#-----------------------------|
Entertainment       $45.99    2.6%  |#-----------------------------|
```

(The month shown is whatever the current month is when you run it.)

## Usage

The database defaults to `finance.db` in the current directory; pass
`--db PATH` before the subcommand to use a different file, e.g.
`python -m finance_tracker --db ~/money.db list`.

### Add transactions

```bash
python -m finance_tracker add --type income --amount 3500 --category Salary --description "Monthly salary" --date 2026-12-01
python -m finance_tracker add --type expense --amount 1200 --category Housing --description Rent --date 2026-12-02
python -m finance_tracker budget set --category Food --amount 250
python -m finance_tracker add --type expense --amount 276.70 --category Food --description Groceries --date 2026-12-03
```

```
Added income #1: $3,500.00 (Salary) on 2026-12-01 - Monthly salary
Added expense #2: $1,200.00 (Housing) on 2026-12-02 - Rent
Budget set: Food $250.00 per month.
Added expense #3: $276.70 (Food) on 2026-12-03 - Groceries
WARNING: Food budget exceeded - spent $276.70 of $250.00 this month.
```

`--date` is optional (defaults to today) and `--description` is optional.
Amounts accept forms like `1200`, `1200.50`, or `$1,200.50`.

### List, search, delete

```bash
python -m finance_tracker list
python -m finance_tracker list --type expense --month 2026-12
python -m finance_tracker search groceries
python -m finance_tracker delete 3
python -m finance_tracker categories
```

```
  ID  Date        Type     Category              Amount  Description
------------------------------------------------------------------------------
   3  2026-12-03  expense  Food             -   $276.70  Groceries
   2  2026-12-02  expense  Housing          - $1,200.00  Rent
   1  2026-12-01  income   Salary           + $3,500.00  Monthly salary
```

### Budgets

```bash
python -m finance_tracker budget set --category Food --amount 250
python -m finance_tracker budget list --year 2026 --month 12
```

```
Category              Budget        Spent    Remaining  Used
------------------------------------------------------------------
Food                 $250.00      $276.70      -$26.70  110.7%  WARNING: over budget!
```

`budget list` without `--year`/`--month` shows the current month.

### Reports

```bash
python -m finance_tracker report monthly --year 2026 --month 12
python -m finance_tracker report yearly --year 2026
python -m finance_tracker report categories --type expense --year 2026 --month 12
```

```
Report for December 2026
------------------------
Income:           $3,500.00
Expenses:         $1,476.70
Net:              $2,023.30
Savings rate:         57.8%

Expenses by category
--------------------
Housing    $1,200.00   81.3%  |########################------|
Food         $276.70   18.7%  |######------------------------|
```

Savings rate is net savings as a percentage of income for the period.

### Savings goal

```bash
python -m finance_tracker goal set --name "Emergency fund" --target 10000
python -m finance_tracker goal show
```

```
Savings goal set: Emergency fund - $10,000.00.
Goal: Emergency fund
Saved: $2,023.30 of $10,000.00
Remaining: $7,976.70
Progress: 20.2%  |######------------------------|
```

Progress is based on lifetime net savings (total income − total expenses).

### CSV import / export

```bash
python -m finance_tracker export transactions.csv
python -m finance_tracker import transactions.csv
```

Exported format (oldest first):

```csv
date,type,category,description,amount
2026-12-01,income,Salary,Monthly salary,3500.00
2026-12-02,expense,Housing,Rent,1200.00
2026-12-03,expense,Food,Groceries,276.70
```

Import expects the same columns. Each row is validated with the same rules
as manual entry; an invalid row fails with its line number.

### Using it as a library

The CLI is a thin layer over the package, so the same logic can be reused:

```python
from finance_tracker import FinanceTracker

with FinanceTracker("finance.db") as tracker:
    tracker.add_transaction("income", "3500", "Salary", "Monthly salary")
    tracker.add_transaction("expense", "180.50", "Food", "Groceries")
    report = tracker.monthly_report(2026, 12)
    print(report.income, report.expenses, report.net, report.savings_rate)
```

## Running the tests

The application itself has no dependencies; the test suite uses `pytest`:

```bash
pip install pytest
python -m pytest
```

Tests cover core logic: adding/listing/searching/deleting, validation,
monthly and yearly totals, category percentages, budget overspend, savings
goal progress, CSV round-trip and error handling, and CLI behaviour.
Each test runs against a temporary database, so no files are left behind.

## Project structure

```
python-personal-finance-tracker/
├── finance_tracker/
│   ├── __init__.py      # public API re-exports
│   ├── __main__.py      # enables `python -m finance_tracker`
│   ├── models.py        # Transaction, Budget, SavingsGoal, money parsing
│   ├── database.py      # SQLite persistence layer (stdlib sqlite3)
│   ├── tracker.py       # service layer: operations, CSV, budgets, goals
│   ├── reports.py       # monthly/yearly reports, breakdowns, formatting
│   └── cli.py           # argparse CLI with subcommands
├── tests/
│   ├── conftest.py
│   ├── test_tracker.py
│   ├── test_reports_budgets_goals.py
│   └── test_csv_and_cli.py
├── .gitignore
└── README.md
```

## Design decisions

- **Standard library only.** `argparse`, `sqlite3`, `csv`, `decimal`, and
  `dataclasses` cover everything needed. Zero installation friction means
  anyone can clone and run it, and the code demonstrates core Python skills
  rather than framework glue.
- **SQLite for persistence.** It ships with Python, needs no server, keeps
  all data in one portable file, and provides real SQL filtering and
  aggregation (`SUM`, `GROUP BY`) for reports. The database path is
  configurable (`--db`), which also makes testing against a temporary
  database trivial. A JSON file would have been simpler to write but weaker
  for querying and easier to corrupt.
- **Money as `Decimal` + integer cents.** Floats cannot represent values
  like `0.10` exactly, so amounts are parsed into `Decimal`, stored as
  integer cents in SQLite, and converted back on read. Totals are exact to
  the cent.
- **Layered structure.** `models` (domain types and validation) →
  `database` (storage) → `tracker` (business operations) → `reports`
  (aggregation and formatting) → `cli` (argument parsing and printing).
  Each layer is testable in isolation, and the CLI contains no business
  logic.
- **One active savings goal.** Keeping a single goal (replaced when you set
  a new one) matches how most people use a simple tracker and keeps the
  progress calculation unambiguous: lifetime net savings vs. target.
- **Validation at the service boundary.** Every entry point — CLI, CSV
  import, library use — goes through the same checks (positive amounts,
  valid types and dates, non-empty categories), so invalid data cannot
  reach the database.

## Author

**Muhammad Saad Afzal** — [github.com/muhammadsaadafzal1-code](https://github.com/muhammadsaadafzal1-code)
