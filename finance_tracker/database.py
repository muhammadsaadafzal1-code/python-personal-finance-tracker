"""SQLite persistence layer (standard library ``sqlite3`` only).

SQLite was chosen because it ships with Python, needs no server or
installation, stores everything in a single portable file, and gives
real SQL queries (filtering, aggregation) for free.  The database
path is configurable, which also makes the code easy to test against
a temporary database.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path

from .models import (
    Budget,
    SavingsGoal,
    Transaction,
    TransactionType,
    from_cents,
    to_cents,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    type        TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    category    TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    date        TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions (date);
CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions (category);

CREATE TABLE IF NOT EXISTS budgets (
    category     TEXT PRIMARY KEY,
    limit_cents  INTEGER NOT NULL CHECK (limit_cents > 0)
);

CREATE TABLE IF NOT EXISTS savings_goals (
    id           INTEGER PRIMARY KEY CHECK (id = 1),
    name         TEXT    NOT NULL,
    target_cents INTEGER NOT NULL CHECK (target_cents > 0)
);
"""


class Database:
    """Thin wrapper around a SQLite connection.

    Parameters
    ----------
    path:
        Where the database file lives.  Use ``":memory:"`` for tests.
        Parent directories are created automatically.
    """

    def __init__(self, path: str | Path = "finance.db") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            parent = Path(self.path).expanduser().parent
            if str(parent):
                parent.mkdir(parents=True, exist_ok=True)
            self.path = str(Path(self.path).expanduser())
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # -- lifecycle -----------------------------------------------------
    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # -- transactions --------------------------------------------------
    def insert_transaction(self, transaction: Transaction) -> Transaction:
        cursor = self._conn.execute(
            "INSERT INTO transactions (type, amount_cents, category, description, date)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                transaction.type.value,
                to_cents(transaction.amount),
                transaction.category.strip(),
                transaction.description.strip(),
                transaction.date.isoformat(),
            ),
        )
        self._conn.commit()
        return Transaction(
            id=cursor.lastrowid,
            type=transaction.type,
            amount=transaction.amount,
            category=transaction.category.strip(),
            description=transaction.description.strip(),
            date=transaction.date,
        )

    def fetch_transactions(
        self,
        *,
        type: TransactionType | None = None,
        category: str | None = None,
        month: str | None = None,
        limit: int | None = None,
    ) -> list[Transaction]:
        """Return transactions, newest first, with optional filters.

        ``month`` is a ``YYYY-MM`` string.
        """
        clauses: list[str] = []
        params: list[object] = []
        if type is not None:
            clauses.append("type = ?")
            params.append(type.value)
        if category is not None:
            clauses.append("category = ? COLLATE NOCASE")
            params.append(category)
        if month is not None:
            clauses.append("substr(date, 1, 7) = ?")
            params.append(month)
        sql = "SELECT * FROM transactions"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY date DESC, id DESC"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_transaction(row) for row in rows]

    def search_transactions(self, query: str) -> list[Transaction]:
        """Case-insensitive substring search over description and category."""
        pattern = f"%{query.strip()}%"
        rows = self._conn.execute(
            "SELECT * FROM transactions"
            " WHERE description LIKE ? COLLATE NOCASE"
            "    OR category LIKE ? COLLATE NOCASE"
            " ORDER BY date DESC, id DESC",
            (pattern, pattern),
        ).fetchall()
        return [self._row_to_transaction(row) for row in rows]

    def delete_transaction(self, transaction_id: int) -> bool:
        """Delete by id.  Returns True if a row was removed."""
        cursor = self._conn.execute(
            "DELETE FROM transactions WHERE id = ?", (transaction_id,)
        )
        self._conn.commit()
        return cursor.rowcount > 0

    def totals(
        self, *, start: date | None = None, end: date | None = None
    ) -> dict[TransactionType, Decimal]:
        """Total income and expenses, optionally within a date range."""
        clauses: list[str] = []
        params: list[object] = []
        if start is not None:
            clauses.append("date >= ?")
            params.append(start.isoformat())
        if end is not None:
            clauses.append("date <= ?")
            params.append(end.isoformat())
        sql = (
            "SELECT type, COALESCE(SUM(amount_cents), 0) AS total"
            " FROM transactions"
        )
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " GROUP BY type"
        result = {
            TransactionType.INCOME: Decimal("0.00"),
            TransactionType.EXPENSE: Decimal("0.00"),
        }
        for row in self._conn.execute(sql, params):
            result[TransactionType(row["type"])] = from_cents(row["total"])
        return result

    def category_totals(
        self,
        type: TransactionType,
        *,
        start: date | None = None,
        end: date | None = None,
    ) -> list[tuple[str, Decimal]]:
        """Per-category totals for one type, largest first."""
        clauses = ["type = ?"]
        params: list[object] = [type.value]
        if start is not None:
            clauses.append("date >= ?")
            params.append(start.isoformat())
        if end is not None:
            clauses.append("date <= ?")
            params.append(end.isoformat())
        sql = (
            "SELECT category, SUM(amount_cents) AS total FROM transactions"
            " WHERE " + " AND ".join(clauses)
            + " GROUP BY category COLLATE NOCASE ORDER BY total DESC"
        )
        return [
            (row["category"], from_cents(row["total"]))
            for row in self._conn.execute(sql, params)
        ]

    # -- budgets -------------------------------------------------------
    def upsert_budget(self, budget: Budget) -> Budget:
        self._conn.execute(
            "INSERT INTO budgets (category, limit_cents) VALUES (?, ?)"
            " ON CONFLICT(category) DO UPDATE SET limit_cents = excluded.limit_cents",
            (budget.category.strip(), to_cents(budget.monthly_limit)),
        )
        self._conn.commit()
        return Budget(budget.category.strip(), budget.monthly_limit)

    def fetch_budgets(self) -> list[Budget]:
        rows = self._conn.execute(
            "SELECT category, limit_cents FROM budgets ORDER BY category"
        ).fetchall()
        return [Budget(row["category"], from_cents(row["limit_cents"])) for row in rows]

    # -- savings goal --------------------------------------------------
    def upsert_savings_goal(self, goal: SavingsGoal) -> SavingsGoal:
        # A single active goal is kept (id is fixed at 1).
        self._conn.execute(
            "INSERT INTO savings_goals (id, name, target_cents) VALUES (1, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET name = excluded.name,"
            " target_cents = excluded.target_cents",
            (goal.name.strip(), to_cents(goal.target_amount)),
        )
        self._conn.commit()
        return SavingsGoal(goal.name.strip(), goal.target_amount)

    def fetch_savings_goal(self) -> SavingsGoal | None:
        row = self._conn.execute(
            "SELECT name, target_cents FROM savings_goals WHERE id = 1"
        ).fetchone()
        if row is None:
            return None
        return SavingsGoal(row["name"], from_cents(row["target_cents"]))

    # -- helpers -------------------------------------------------------
    @staticmethod
    def _row_to_transaction(row: sqlite3.Row) -> Transaction:
        return Transaction(
            id=row["id"],
            type=TransactionType(row["type"]),
            amount=from_cents(row["amount_cents"]),
            category=row["category"],
            description=row["description"],
            date=date.fromisoformat(row["date"]),
        )
