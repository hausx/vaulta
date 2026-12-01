"""Business logic: inventory, sales, expenses, and profit calculations.

An item's purchase cost is either known (cost_known = 1) or unknown (cost_known = 0).
Unknown is not the same as $0: an item acquired for free has a known cost of $0.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class ProfitResult:
    gross: float       # sale price
    total_cost: float  # item cost plus fees and shipping
    net_profit: float
    roi: float         # net profit as a fraction of item cost (0.55 = 55%)


def calculate_profit(cost: float, sale_price: float, fees: float = 0.0,
                     shipping: float = 0.0) -> ProfitResult:
    """Net profit = sale price - item cost - fees - shipping.
    ROI = net profit / item cost. ROI is 0 when cost is 0 to avoid dividing by zero."""
    total_cost = cost + fees + shipping
    net = sale_price - total_cost
    roi = net / cost if cost > 0 else 0.0
    return ProfitResult(gross=sale_price, total_cost=total_cost,
                        net_profit=round(net, 2), roi=round(roi, 4))


def _validate_item(name: str, cost: float | None, quantity: int) -> None:
    if not name or not name.strip():
        raise ValueError("Item name is required.")
    if cost is not None and cost < 0:
        raise ValueError("Cost can't be negative.")
    if quantity < 0:
        raise ValueError("Units in stock can't be negative.")


def add_item(conn: sqlite3.Connection, name: str, cost: float | None, quantity: int = 1,
             purchased_on: date | None = None) -> int:
    """Add inventory. Pass cost=None when the purchase cost is unknown."""
    _validate_item(name, cost, quantity)
    if quantity < 1:
        raise ValueError("A new item needs at least one unit.")
    known = cost is not None
    cur = conn.execute(
        "INSERT INTO items (name, cost, cost_known, quantity, status, purchased_on) "
        "VALUES (?, ?, ?, ?, 'in_stock', ?)",
        (name.strip(), cost if known else 0.0, 1 if known else 0, quantity,
         (purchased_on or date.today()).isoformat()),
    )
    conn.commit()
    return cur.lastrowid


def get_item(conn: sqlite3.Connection, item_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    return dict(row) if row else None


def list_items(conn: sqlite3.Connection, status: str | None = None) -> list[dict]:
    if status:
        rows = conn.execute("SELECT * FROM items WHERE status = ? ORDER BY id", (status,))
    else:
        rows = conn.execute("SELECT * FROM items ORDER BY id")
    return [dict(r) for r in rows]


def item_sale_count(conn: sqlite3.Connection, item_id: int) -> int:
    return conn.execute("SELECT COUNT(*) AS n FROM sales WHERE item_id = ?", (item_id,)).fetchone()["n"]


def update_item(conn: sqlite3.Connection, item_id: int, name: str, cost: float | None,
                quantity: int, purchased_on: date) -> None:
    """Edit an existing item in place. Sales read the item's cost live, so their profit
    and the dashboard update automatically. Zero units means sold out."""
    if get_item(conn, item_id) is None:
        raise ValueError("That item no longer exists.")
    _validate_item(name, cost, quantity)
    known = cost is not None
    conn.execute(
        "UPDATE items SET name = ?, cost = ?, cost_known = ?, quantity = ?, status = ?, "
        "purchased_on = ? WHERE id = ?",
        (name.strip(), cost if known else 0.0, 1 if known else 0, quantity,
         "in_stock" if quantity > 0 else "sold", purchased_on.isoformat(), item_id),
    )
    conn.commit()


def item_changes(item: dict, name: str, cost_unknown: bool, cost: float,
                 quantity: int, purchased_on: date) -> dict:
    """Compare edited values with the saved item. Used to enable Save only when something changed."""
    new_known = not cost_unknown
    cost_changed = (bool(item["cost_known"]) != new_known) or (
        new_known and abs(float(item["cost"]) - cost) > 1e-9)
    other_changed = (name.strip() != item["name"] or quantity != item["quantity"]
                     or purchased_on.isoformat() != item["purchased_on"])
    return {"cost": cost_changed, "other": other_changed, "any": cost_changed or other_changed}


def record_sale(conn: sqlite3.Connection, item_id: int, sale_price: float,
                fees: float = 0.0, shipping: float = 0.0,
                sold_on: date | None = None) -> int:
    """Record a sale for one unit. Decrements quantity and marks the item sold when none remain."""
    if sale_price is None or sale_price <= 0:
        raise ValueError("Sale price must be greater than $0.")
    if fees is None or fees < 0:
        raise ValueError("Marketplace fees can't be negative.")
    if shipping is None or shipping < 0:
        raise ValueError("Shipping can't be negative.")
    item = get_item(conn, item_id)
    if item is None:
        raise ValueError(f"No item with id {item_id}.")
    if item["quantity"] < 1:
        raise ValueError(f"'{item['name']}' has no units left to sell.")

    cur = conn.execute(
        "INSERT INTO sales (item_id, sale_price, fees, shipping, sold_on) VALUES (?, ?, ?, ?, ?)",
        (item_id, sale_price, fees, shipping, (sold_on or date.today()).isoformat()),
    )
    new_qty = item["quantity"] - 1
    conn.execute("UPDATE items SET quantity = ?, status = ? WHERE id = ?",
                 (new_qty, "sold" if new_qty == 0 else "in_stock", item_id))
    conn.commit()
    return cur.lastrowid


def list_sales(conn: sqlite3.Connection) -> list[dict]:
    """Recorded sales, newest first. Each sale is one unit. Net profit is None when the
    item's purchase cost is unknown, rather than a misleading figure."""
    rows = conn.execute(
        """SELECT s.sale_price, s.fees, s.shipping, s.sold_on,
                  i.name, i.cost, i.cost_known
           FROM sales s JOIN items i ON i.id = s.item_id
           ORDER BY s.sold_on DESC, s.id DESC"""
    ).fetchall()
    sales = []
    for r in rows:
        sale_costs = round(r["fees"] + r["shipping"], 2)
        sales.append({
            "name": r["name"],
            "sold_on": r["sold_on"],
            "quantity": 1,
            "sale_price": round(r["sale_price"], 2),
            "sale_costs": sale_costs,
            "cost": round(r["cost"], 2),
            "cost_known": bool(r["cost_known"]),
            "net_profit": (round(r["sale_price"] - r["cost"] - sale_costs, 2)
                           if r["cost_known"] else None),
        })
    return sales


def add_expense(conn: sqlite3.Connection, description: str, amount: float,
                spent_on: date | None = None) -> int:
    if not description or not description.strip():
        raise ValueError("Description is required.")
    if amount is None or amount <= 0:
        raise ValueError("Amount must be greater than $0.")
    cur = conn.execute(
        "INSERT INTO expenses (description, amount, spent_on) VALUES (?, ?, ?)",
        (description.strip(), amount, (spent_on or date.today()).isoformat()),
    )
    conn.commit()
    return cur.lastrowid


def list_expenses(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM expenses ORDER BY spent_on DESC, id DESC")
    return [dict(r) for r in rows]


def sales_missing_cost(conn: sqlite3.Connection) -> int:
    """Number of sales made from items whose purchase cost is unknown."""
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM sales s JOIN items i ON i.id = s.item_id WHERE i.cost_known = 0"
    ).fetchone()
    return row["n"]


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
    # Net proceeds: what sales bring in after fees and shipping, before purchase cost.
    proceeds = revenue - sales["sale_costs"]
    # Net profit: also subtracts purchase cost and business expenses.
    # Net profit is only reported when every sold item has a known purchase cost.
    missing = sales_missing_cost(conn)
    net = None if missing else proceeds - sales["cogs"] - expenses
    return {
        "revenue": round(revenue, 2),
        "net_proceeds": round(proceeds, 2),
        "cost_of_goods": round(sales["cogs"], 2),
        "sale_costs": round(sales["sale_costs"], 2),
        "expenses": round(expenses, 2),
        "net_profit": None if net is None else round(net, 2),
        "missing_cost_sales": missing,
        "inventory_value": round(inventory_value, 2),
    }


def monthly_totals(conn: sqlite3.Connection) -> list[dict]:
    """Per sale month: revenue, cost of goods, fees and shipping, sales profit, and how many
    sales that month used an item with an unknown cost. Expenses are not tied to sales."""
    rows = conn.execute(
        """SELECT substr(s.sold_on, 1, 7) AS month,
                  SUM(s.sale_price) AS revenue,
                  SUM(i.cost) AS cogs,
                  SUM(s.fees + s.shipping) AS sale_costs,
                  SUM(s.sale_price - i.cost - s.fees - s.shipping) AS profit,
                  SUM(CASE WHEN i.cost_known = 0 THEN 1 ELSE 0 END) AS missing_cost
           FROM sales s JOIN items i ON i.id = s.item_id
           GROUP BY month ORDER BY month"""
    ).fetchall()
    return [{"month": r["month"], "revenue": round(r["revenue"], 2),
             "cogs": round(r["cogs"], 2), "sale_costs": round(r["sale_costs"], 2),
             "profit": round(r["profit"], 2), "missing_cost": r["missing_cost"]} for r in rows]
