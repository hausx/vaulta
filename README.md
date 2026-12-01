# Reseller Profit & Inventory Manager

A Python web app that helps resellers track inventory, sales, expenses, and profit in one place. It calculates net profit and ROI for every sale and shows the overall picture on a single dashboard.

Built with Python, SQLite, and Streamlit.

## Features

- **Inventory:** add items with a cost and quantity. An item is marked as sold when its quantity reaches zero.
- **Sales:** record each sale with marketplace fees and shipping, and see the net profit and ROI for that sale.
- **Expenses:** log business costs such as packing supplies.
- **Dashboard:** revenue, net profit, expenses, and inventory value at cost.

## How profit is calculated

```
Net profit (per sale) = sale price − item cost − fees − shipping
ROI                   = net profit ÷ item cost
```

Example: a $120 item sold for $225 with $27 in fees and $12 in shipping gives **$66 net profit** and **55% ROI**.

The dashboard's net profit is revenue minus the cost of items sold, minus sale fees and shipping, minus business expenses.

## Tech stack

- **Python** for application logic
- **SQLite** (standard library `sqlite3`) for storage
- **Streamlit** for the web interface
- **pandas** for tables
- **pytest** for automated tests

## Getting started

Requires Python 3.10 or newer. Tested with Python 3.10 and 3.13.

```bash
git clone https://github.com/hausx/reseller-manager.git
cd reseller-manager
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Run the tests:

```bash
pytest -v
```

Start the app:

```bash
streamlit run app.py
```

Then open http://localhost:8501 in your browser. The app creates a `reseller.db` file in the project folder the first time it runs. That file stays on your computer and is excluded from Git.

## Tests

The test suite has six tests. They cover profit math, inventory and sales rules, and dashboard totals.

| Test | What it checks |
|---|---|
| `test_calculate_profit_matches_example` | A $120 item sold for $225 with $27 in fees and $12 in shipping gives $66 net profit. |
| `test_calculate_profit_zero_cost_does_not_divide_by_zero` | ROI is 0 instead of an error when the item cost is $0. |
| `test_add_item_rejects_blank_name` | An item must have a name. |
| `test_record_sale_marks_item_sold_when_quantity_runs_out` | Recording the last unit's sale sets the quantity to 0 and marks the item as sold. |
| `test_cannot_sell_item_with_no_units_left` | Selling an item with no units left raises an error. |
| `test_summary_totals` | Revenue, cost of goods, sale costs, expenses, net profit, and inventory value add up correctly. |

## Screenshots

*Coming soon.*

## Project structure

```
app.py                      Streamlit dashboard and forms
reseller_manager/
    db.py                   Database connection and schema
    services.py             Inventory, sales, expenses, and profit logic
tests/
    test_services.py        Automated tests
docs/screenshots/           Screenshots for this README
pytest.ini                  Test configuration
requirements.txt            Python dependencies
```

## Design notes

- **Logic is separate from the interface.** Profit and inventory rules live in `services.py`, not in the Streamlit code, so they can be tested without opening a browser.
- **Data is validated in the database.** Costs, fees, and quantities can't be negative, and each sale is tied to a real item.
- **Totals reflect the latest save.** The dashboard is drawn after the forms are processed, so a new expense or sale shows up right away.
- **A fresh database connection is opened on each run.** Streamlit runs each refresh in a different thread, and SQLite connections can't be shared across threads.

## Limitations

- Single-user, local app. There is no login or multi-user support.
- Items can be added but not yet edited or deleted.
- Sales tax and income tax are not calculated.

## Roadmap

- Edit and delete items
- Import sales from a CSV file
- Export reports
- Add tests for the Streamlit interface
