import sqlite3
from datetime import date

import pytest

from reseller_manager import db, services


@pytest.fixture
def conn(tmp_path):
    connection = db.connect(tmp_path / "test.db")
    yield connection
    connection.close()


def test_calculate_profit_matches_example():
    # $120 cost, $225 sale, $27 fees, $12 shipping -> $66 net profit
    result = services.calculate_profit(cost=120, sale_price=225, fees=27, shipping=12)
    assert result.net_profit == 66
    assert result.roi == pytest.approx(0.55)


def test_calculate_profit_zero_cost_does_not_divide_by_zero():
    result = services.calculate_profit(cost=0, sale_price=10)
    assert result.roi == 0.0


def test_add_item_rejects_blank_name(conn):
    with pytest.raises(ValueError):
        services.add_item(conn, "   ", cost=5)


def test_unknown_cost_is_not_the_same_as_a_free_item(conn):
    unknown = services.add_item(conn, "Mystery box", cost=None)
    free = services.add_item(conn, "Free sample", cost=0)
    assert services.get_item(conn, unknown)["cost_known"] == 0
    assert services.get_item(conn, free)["cost_known"] == 1


def test_record_sale_marks_item_sold_when_quantity_runs_out(conn):
    item_id = services.add_item(conn, "Vintage lamp", cost=40, quantity=1,
                                purchased_on=date(2026, 1, 5))
    services.record_sale(conn, item_id, sale_price=90, fees=10, shipping=5,
                         sold_on=date(2026, 1, 9))
    item = services.get_item(conn, item_id)
    assert item["quantity"] == 0
    assert item["status"] == "sold"


def test_cannot_sell_item_with_no_units_left(conn):
    item_id = services.add_item(conn, "Board game", cost=15, quantity=1)
    services.record_sale(conn, item_id, sale_price=30)
    with pytest.raises(ValueError):
        services.record_sale(conn, item_id, sale_price=30)


def test_summary_totals(conn):
    item_id = services.add_item(conn, "Collectible", cost=120, quantity=1)
    services.record_sale(conn, item_id, sale_price=225, fees=27, shipping=12)
    services.add_expense(conn, "Packing tape", amount=6)
    services.add_item(conn, "Spare part", cost=30, quantity=2)  # still in stock

    s = services.summary(conn)
    assert s["revenue"] == 225
    assert s["cost_of_goods"] == 120
    assert s["sale_costs"] == 39
    assert s["expenses"] == 6
    assert s["net_profit"] == 60          # 225 - 120 - 39 - 6
    assert s["inventory_value"] == 60     # 30 x 2 units
    assert s["net_proceeds"] == 186       # 225 - 27 fees - 12 shipping, before cost


def test_monthly_totals_groups_sales_by_month(conn):
    lamp = services.add_item(conn, "Lamp", cost=40)
    chair = services.add_item(conn, "Chair", cost=40)
    services.record_sale(conn, lamp, sale_price=90, fees=10, shipping=5, sold_on=date(2026, 1, 9))
    services.record_sale(conn, chair, sale_price=100, sold_on=date(2026, 2, 3))

    rows = services.monthly_totals(conn)
    assert [r["month"] for r in rows] == ["2026-01", "2026-02"]
    assert [r["revenue"] for r in rows] == [90, 100]
    assert [r["profit"] for r in rows] == [35, 60]
    assert [r["cogs"] for r in rows] == [40, 40]
    assert [r["sale_costs"] for r in rows] == [15, 0]


def test_sales_missing_cost_counts_only_unknown_costs(conn):
    unknown = services.add_item(conn, "Mystery box", cost=None)
    known_free = services.add_item(conn, "Free sample", cost=0)
    services.record_sale(conn, unknown, sale_price=20)
    services.record_sale(conn, known_free, sale_price=20)
    assert services.sales_missing_cost(conn) == 1


def test_update_item_edits_the_existing_record(conn):
    item_id = services.add_item(conn, "Lamp", cost=None, quantity=1)
    services.update_item(conn, item_id, "Desk lamp", 40.0, 1, date(2026, 1, 5))
    items = services.list_items(conn)
    assert len(items) == 1                       # no duplicate created
    assert items[0]["id"] == item_id
    assert items[0]["name"] == "Desk lamp"
    assert items[0]["cost"] == 40.0
    assert items[0]["cost_known"] == 1


def test_adding_a_cost_later_recalculates_profit_and_clears_the_warning(conn):
    item_id = services.add_item(conn, "Lamp", cost=None, quantity=1)
    services.record_sale(conn, item_id, sale_price=90, fees=10, shipping=5)
    s = services.summary(conn)
    assert s["net_profit"] is None           # no profit figure while a cost is missing
    assert s["missing_cost_sales"] == 1
    assert services.sales_missing_cost(conn) == 1

    services.update_item(conn, item_id, "Lamp", 40.0, 0, date(2026, 1, 5))  # sold out, cost now known
    assert services.summary(conn)["net_profit"] == 35     # 90 - 40 - 15
    assert services.sales_missing_cost(conn) == 0


def test_update_item_rejects_invalid_values(conn):
    item_id = services.add_item(conn, "Lamp", cost=10)
    with pytest.raises(ValueError):
        services.update_item(conn, item_id, "   ", 10, 1, date(2026, 1, 1))
    with pytest.raises(ValueError):
        services.update_item(conn, item_id, "Lamp", -5, 1, date(2026, 1, 1))
    with pytest.raises(ValueError):
        services.update_item(conn, item_id, "Lamp", 10, -1, date(2026, 1, 1))


def test_update_item_rejects_missing_item(conn):
    with pytest.raises(ValueError):
        services.update_item(conn, 999, "Ghost", 5, 1, date(2026, 1, 1))


def test_migration_marks_existing_zero_cost_items_as_unknown(tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript("""
        CREATE TABLE items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            cost REAL NOT NULL CHECK (cost >= 0),
            quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity >= 0),
            status TEXT NOT NULL DEFAULT 'in_stock' CHECK (status IN ('in_stock', 'sold')),
            purchased_on TEXT NOT NULL
        );
        INSERT INTO items (name, cost, quantity, purchased_on)
            VALUES ('Old free', 0, 1, '2026-01-01'), ('Old paid', 25, 1, '2026-01-01');
    """)
    old.commit()
    old.close()

    conn = db.connect(path)
    flags = {i["name"]: i["cost_known"] for i in services.list_items(conn)}
    conn.close()
    assert flags == {"Old free": 0, "Old paid": 1}


def test_item_changes_detects_cost_and_other_edits():
    item = {"name": "Lamp", "cost": 40.0, "cost_known": 1, "quantity": 1, "purchased_on": "2026-01-05"}
    same = services.item_changes(item, "Lamp", False, 40.0, 1, date(2026, 1, 5))
    assert same == {"cost": False, "other": False, "any": False}
    assert services.item_changes(item, "Lamp", False, 41.0, 1, date(2026, 1, 5))["cost"]
    assert services.item_changes(item, "Lamp", True, 40.0, 1, date(2026, 1, 5))["cost"]  # now unknown
    assert services.item_changes(item, "Desk lamp", False, 40.0, 1, date(2026, 1, 5))["other"]
    assert services.item_changes(item, "Lamp", False, 40.0, 2, date(2026, 1, 5))["any"]


def test_item_changes_treats_unknown_to_unknown_as_no_cost_change():
    item = {"name": "Mystery", "cost": 0.0, "cost_known": 0, "quantity": 1, "purchased_on": "2026-01-05"}
    assert services.item_changes(item, "Mystery", True, 0.0, 1, date(2026, 1, 5))["cost"] is False
    assert services.item_changes(item, "Mystery", False, 0.0, 1, date(2026, 1, 5))["cost"] is True


def test_list_sales_shows_profit_only_when_cost_is_known(conn):
    known = services.add_item(conn, "Lamp", cost=40)
    unknown = services.add_item(conn, "Mystery box", cost=None)
    services.record_sale(conn, known, sale_price=90, fees=10, shipping=5, sold_on=date(2026, 1, 9))
    services.record_sale(conn, unknown, sale_price=50, sold_on=date(2026, 2, 3))

    sales = services.list_sales(conn)
    assert [s["name"] for s in sales] == ["Mystery box", "Lamp"]  # newest first
    assert sales[0]["net_profit"] is None and sales[0]["cost_known"] is False
    assert sales[1]["net_profit"] == 35 and sales[1]["sale_costs"] == 15
    assert all(s["quantity"] == 1 for s in sales)


def test_add_expense_rejects_blank_description_and_non_positive_amounts(conn):
    with pytest.raises(ValueError):
        services.add_expense(conn, "   ", amount=5)
    with pytest.raises(ValueError):
        services.add_expense(conn, "Tape", amount=0)
    with pytest.raises(ValueError):
        services.add_expense(conn, "Tape", amount=-3)
    assert services.list_expenses(conn) == []


def test_multiple_sales_flow_through_history_and_totals(conn):
    a = services.add_item(conn, "Lamp", cost=40)
    b = services.add_item(conn, "Mug", cost=10)
    c = services.add_item(conn, "Chair", cost=25)
    services.record_sale(conn, a, sale_price=90, fees=10, shipping=5, sold_on=date(2026, 1, 9))
    services.record_sale(conn, b, sale_price=30, fees=3, sold_on=date(2026, 2, 3))
    services.record_sale(conn, c, sale_price=60, fees=6, shipping=4, sold_on=date(2026, 2, 14))
    services.add_expense(conn, "Packing tape", amount=6)

    history = services.list_sales(conn)
    assert [h["name"] for h in history] == ["Chair", "Mug", "Lamp"]
    assert [h["net_profit"] for h in history] == [25, 17, 35]
    s = services.summary(conn)
    assert s["revenue"] == 180
    assert s["net_proceeds"] == 152          # 180 - 28 fees and shipping
    assert s["net_profit"] == 71             # 77 from sales - 6 expense
    months = services.monthly_totals(conn)
    assert [(m["month"], m["revenue"]) for m in months] == [("2026-01", 90), ("2026-02", 90)]


def test_record_sale_rejects_invalid_amounts(conn):
    item_id = services.add_item(conn, "Vase", cost=5, quantity=3)
    with pytest.raises(ValueError):
        services.record_sale(conn, item_id, sale_price=0)
    with pytest.raises(ValueError):
        services.record_sale(conn, item_id, sale_price=-10)
    with pytest.raises(ValueError):
        services.record_sale(conn, item_id, sale_price=20, fees=-1)
    with pytest.raises(ValueError):
        services.record_sale(conn, item_id, sale_price=20, shipping=-2)
    assert services.summary(conn)["revenue"] == 0
    assert services.get_item(conn, item_id)["quantity"] == 3


def test_summary_hides_net_profit_until_every_cost_is_known(conn):
    unknown = services.add_item(conn, "Mystery box", cost=None, quantity=1)
    services.record_sale(conn, unknown, sale_price=50)
    s = services.summary(conn)
    assert s["net_profit"] is None
    assert s["missing_cost_sales"] == 1
    assert s["revenue"] == 50
