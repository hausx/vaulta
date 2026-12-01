"""SQLite storage for the Reseller Profit & Inventory Manager."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    cost          REAL    NOT NULL DEFAULT 0 CHECK (cost >= 0),
    cost_known    INTEGER NOT NULL DEFAULT 1 CHECK (cost_known IN (0, 1)),
    quantity      INTEGER NOT NULL DEFAULT 1 CHECK (quantity >= 0),
    status        TEXT    NOT NULL DEFAULT 'in_stock'
                  CHECK (status IN ('in_stock', 'sold')),
    purchased_on  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS sales (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id     INTEGER NOT NULL REFERENCES items(id),
    sale_price  REAL    NOT NULL CHECK (sale_price >= 0),
    fees        REAL    NOT NULL DEFAULT 0 CHECK (fees >= 0),
    shipping    REAL    NOT NULL DEFAULT 0 CHECK (shipping >= 0),
    sold_on     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    description  TEXT    NOT NULL,
    amount       REAL    NOT NULL CHECK (amount >= 0),
    spent_on     TEXT    NOT NULL
);
"""


def _migrate(conn: sqlite3.Connection) -> None:
    """Bring databases created by earlier versions up to date."""
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(items)")}
    if "cost_known" not in columns:
        conn.execute("ALTER TABLE items ADD COLUMN cost_known INTEGER NOT NULL DEFAULT 1")
        # Earlier versions saved $0 when no cost was entered, so treat existing $0 items as unknown.
        conn.execute("UPDATE items SET cost_known = 0 WHERE cost = 0")
        conn.commit()


def connect(path: str | Path = "reseller.db") -> sqlite3.Connection:
    """Open the database, create tables if needed, migrate old files, and return the connection."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn
