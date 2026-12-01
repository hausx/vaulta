"""SQLite storage for the Reseller Profit & Inventory Manager."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    cost          REAL    NOT NULL CHECK (cost >= 0),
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


def connect(path: str | Path = "reseller.db") -> sqlite3.Connection:
    """Open the database, create tables if needed, and return the connection."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn
