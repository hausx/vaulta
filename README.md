# VAULTA

**Inventory & Business Intelligence for resellers.**

A Python web app that helps resellers track inventory, sales, expenses, and profit in one place. It calculates net profit and ROI for every sale and shows the overall picture on a single dashboard.

Built with Python, SQLite, and Streamlit.

Built with AI assistance. The design decisions, business rules, and tests were reviewed and are maintained by the author.

## Features

- **Inventory:** add items with a purchase cost (or mark the cost as unknown), and edit any item later. Items are marked sold out when no units remain.
- **Sales:** record each sale with marketplace fees and shipping, and see the net profit and ROI for that sale.
- **Expenses:** log business costs such as packing supplies.
- **Dashboard:** revenue, net profit, expenses, and inventory value at cost, plus a monthly chart of revenue and sales profit.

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
- **Plotly** for charts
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

The suite has 21 tests covering profit math, inventory and sales rules, unknown purchase costs, editing, expense validation, multiple-sale history, monthly reporting, dashboard totals, and migration of older databases.

| Area | Tests |
|---|---|
| Profit math | `test_calculate_profit_matches_example`, `test_calculate_profit_zero_cost_does_not_divide_by_zero` |
| Inventory and sales | `test_add_item_rejects_blank_name`, `test_record_sale_marks_item_sold_when_quantity_runs_out`, `test_cannot_sell_item_with_no_units_left`, `test_list_sales_shows_profit_only_when_cost_is_known`, `test_multiple_sales_flow_through_history_and_totals` |
| Unknown vs. free costs | `test_unknown_cost_is_not_the_same_as_a_free_item`, `test_sales_missing_cost_counts_only_unknown_costs` |
| Editing items | `test_update_item_edits_the_existing_record`, `test_adding_a_cost_later_recalculates_profit_and_clears_the_warning`, `test_update_item_rejects_invalid_values`, `test_update_item_rejects_missing_item`, `test_item_changes_detects_cost_and_other_edits`, `test_item_changes_treats_unknown_to_unknown_as_no_cost_change` |
| Expenses | `test_add_expense_rejects_blank_description_and_non_positive_amounts` |
| Sales validation and reporting | `test_record_sale_rejects_invalid_amounts`, `test_summary_hides_net_profit_until_every_cost_is_known` |
| Reporting | `test_monthly_totals_groups_sales_by_month`, `test_summary_totals` |
| Database upgrades | `test_migration_marks_existing_zero_cost_items_as_unknown` |

Run them with `pytest -v`.

## Screenshots

Sample data for illustration (the app runs on your own local database).

| Dashboard | Inventory |
|---|---|
| ![Dashboard with revenue, net proceeds, charts, and monthly breakdown](docs/screenshots/dashboard.png) | ![Inventory list with stock status and edit controls](docs/screenshots/inventory.png) |

| Record a sale | Expenses |
|---|---|
| ![Sales form with sales history and per-sale profit](docs/screenshots/sales.png) | ![Expense form with running total and history](docs/screenshots/expenses.png) |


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
.streamlit/config.toml       Dark theme settings
requirements.txt            Python dependencies
```

## Design notes

- **Logic is separate from the interface.** Profit and inventory rules live in `services.py`, not in the Streamlit code, so they can be tested without opening a browser.
- **Data is validated in the database.** Costs, fees, and quantities can't be negative, and each sale is tied to a real item.
- **Totals reflect the latest save.** The dashboard is drawn after the forms are processed, so a new expense or sale shows up right away.
- **A fresh database connection is opened on each run.** Streamlit runs each refresh in a different thread, and SQLite connections can't be shared across threads.

## Limitations

- Single-user, local app. There is no login or multi-user support.
- Items can be edited but not yet deleted.
- Sales tax and income tax are not calculated.

## Roadmap

- Delete items
- Import sales from a CSV file
- Export reports
- Add tests for the Streamlit interface
