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


def test_record_sale_marks_item_sold_when_quantity_runs_out(conn):
    item_id = services.add_item(conn, "Vintage lamp", cost=40, quantity=1,
                                purchased_on=date(2026, 1, 5))
    services.record_sale(conn, item_id, sale_price=90, fees=10, shipping=5,
                         sold_on=date(2026, 1, 9))

    items = services.list_items(conn)
    assert items[0]["quantity"] == 0
    assert items[0]["status"] == "sold"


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
