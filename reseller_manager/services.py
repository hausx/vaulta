"""Business logic: inventory, sales, expenses, and profit calculations."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class ProfitResult:
    gross: float      # sale price
    total_cost: float # item cost plus fees and shipping
    net_profit: float
    roi: float        # net profit as a fraction of item cost (0.55 = 55%)


def calculate_profit(cost: float, sale_price: float, fees: float = 0.0,
                     shipping: float = 0.0) -> ProfitResult:
    """Net profit = sale price - item cost - fees - shipping.
    ROI = net profit / item cost. ROI is 0 when cost is 0 to avoid dividing by zero."""
    total_cost = cost + fees + shipping
    net = sale_price - total_cost
    roi = net / cost if cost > 0 else 0.0
    return ProfitResult(gross=sale_price, total_cost=total_cost,
                        net_profit=round(net, 2), roi=round(roi, 4))


def add_item(conn: sqlite3.Connection, name: str, cost: float, quantity: int = 1,
             purchased_on: date | None = None) -> int:
    if not name.strip():
        raise ValueError("Item name is required.")
    cur = conn.execute(
        "INSERT INTO items (name, cost, quantity, purchased_on) VALUES (?, ?, ?, ?)",
        (name.strip(), cost, quantity, (purchased_on or date.today()).isoformat()),
    )
    conn.commit()
    return cur.lastrowid


def list_items(conn: sqlite3.Connection, status: str | None = None) -> list[dict]:
    if status:
        rows = conn.execute("SELECT * FROM items WHERE status = ? ORDER BY id", (status,))
    else:
        rows = conn.execute("SELECT * FROM items ORDER BY id")
    return [dict(r) for r in rows]


def record_sale(conn: sqlite3.Connection, item_id: int, sale_price: float,
                fees: float = 0.0, shipping: float = 0.0,
                sold_on: date | None = None) -> int:
    """Record a sale for one unit. Decrements quantity and marks the item sold
    when no units remain."""
    item = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if item is None:
        raise ValueError(f"No item with id {item_id}.")
    if item["quantity"] < 1:
        raise ValueError(f"'{item['name']}' has no units left to sell.")

    cur = conn.execute(
        "INSERT INTO sales (item_id, sale_price, fees, shipping, sold_on) "
        "VALUES (?, ?, ?, ?, ?)",
        (item_id, sale_price, fees, shipping, (sold_on or date.today()).isoformat()),
    )
    new_qty = item["quantity"] - 1
    new_status = "sold" if new_qty == 0 else "in_stock"
    conn.execute("UPDATE items SET quantity = ?, status = ? WHERE id = ?",
                 (new_qty, new_status, item_id))
    conn.commit()
    return cur.lastrowid


def add_expense(conn: sqlite3.Connection, description: str, amount: float,
                spent_on: date | None = None) -> int:
    cur = conn.execute(
        "INSERT INTO expenses (description, amount, spent_on) VALUES (?, ?, ?)",
        (description.strip(), amount, (spent_on or date.today()).isoformat()),
    )
    conn.commit()
    return cur.lastrowid


def summary(conn: sqlite3.Connection) -> dict:
    """Totals for the dashboard."""
    sales = conn.execute(
        """SELECT COALESCE(SUM(s.sale_price), 0) AS revenue,
                  COALESCE(SUM(s.fees + s.shipping), 0) AS sale_costs,
                  COALESCE(SUM(i.cost), 0) AS cogs
           FROM sales s JOIN items i ON i.id = s.item_id"""
    ).fetchone()
    expenses = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses"
    ).fetchone()["total"]
    inventory_value = conn.execute(
        "SELECT COALESCE(SUM(cost * quantity), 0) AS value FROM items WHERE status = 'in_stock'"
    ).fetchone()["value"]

    revenue = sales["revenue"]
    net = revenue - sales["cogs"] - sales["sale_costs"] - expenses
    return {
        "revenue": round(revenue, 2),
        "cost_of_goods": round(sales["cogs"], 2),
        "sale_costs": round(sales["sale_costs"], 2),
        "expenses": round(expenses, 2),
        "net_profit": round(net, 2),
        "inventory_value": round(inventory_value, 2),
    }
