"""Streamlit dashboard for the Reseller Profit & Inventory Manager.

Run with:  streamlit run app.py
"""

from datetime import date

import pandas as pd
import streamlit as st

from reseller_manager import db, services

st.set_page_config(page_title="Reseller Profit & Inventory", layout="wide")


# Open a fresh connection on each rerun. Streamlit reruns the script in
# different threads, and a cached SQLite connection can't be shared across them.
conn = db.connect("reseller.db")

st.title("Reseller Profit & Inventory Manager")

# ---- Dashboard placeholder ----
# Filled at the end of the script, so totals include anything saved in this run.
metrics_slot = st.empty()

tab_inventory, tab_sales, tab_expenses = st.tabs(["Inventory", "Record a sale", "Expenses"])

# ---- Inventory ----
with tab_inventory:
    st.subheader("Add inventory")
    with st.form("add_item", clear_on_submit=True):
        name = st.text_input("Item name")
        col_a, col_b, col_c = st.columns(3)
        cost = col_a.number_input("Cost per unit", min_value=0.0, step=1.0)
        qty = col_b.number_input("Quantity", min_value=1, step=1, value=1)
        bought = col_c.date_input("Purchase date", value=date.today())
        if st.form_submit_button("Add item"):
            try:
                services.add_item(conn, name, cost, int(qty), bought)
                st.success(f"Added {name.strip()}.")
            except ValueError as err:
                st.error(str(err))

    st.subheader("Items")
    items = services.list_items(conn)
    if items:
        df = pd.DataFrame(items)[["id", "name", "cost", "quantity", "status", "purchased_on"]]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No items yet. Add your first one above.")

# ---- Record a sale ----
with tab_sales:
    st.subheader("Record a sale")
    in_stock = services.list_items(conn, status="in_stock")
    if not in_stock:
        st.info("Nothing in stock to sell.")
    else:
        options = {f"{i['name']} (#{i['id']}, {i['quantity']} left)": i["id"] for i in in_stock}
        with st.form("record_sale", clear_on_submit=True):
            choice = st.selectbox("Item", list(options.keys()))
            col_a, col_b, col_c = st.columns(3)
            price = col_a.number_input("Sale price", min_value=0.0, step=1.0)
            fees = col_b.number_input("Marketplace fees", min_value=0.0, step=1.0)
            shipping = col_c.number_input("Shipping", min_value=0.0, step=1.0)
            sold = st.date_input("Sale date", value=date.today())
            if st.form_submit_button("Record sale"):
                try:
                    item_id = options[choice]
                    services.record_sale(conn, item_id, price, fees, shipping, sold)
                    item = next(i for i in in_stock if i["id"] == item_id)
                    result = services.calculate_profit(item["cost"], price, fees, shipping)
                    st.success(
                        f"Sale recorded. Net profit: ${result.net_profit:,.2f} "
                        f"(ROI {result.roi:.0%})."
                    )
                except ValueError as err:
                    st.error(str(err))

# ---- Expenses ----
with tab_expenses:
    st.subheader("Add a business expense")
    with st.form("add_expense", clear_on_submit=True):
        desc = st.text_input("Description (e.g. packing supplies)")
        col_a, col_b = st.columns(2)
        amount = col_a.number_input("Amount", min_value=0.0, step=1.0)
        spent = col_b.date_input("Date", value=date.today(), key="expense_date")
        if st.form_submit_button("Add expense"):
            if not desc.strip():
                st.error("Description is required.")
            else:
                services.add_expense(conn, desc, amount, spent)
                st.success("Expense added.")


# ---- Dashboard (filled last, after all forms have been handled) ----
with metrics_slot.container():
    totals = services.summary(conn)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Revenue", f"${totals['revenue']:,.2f}")
    c2.metric("Net profit", f"${totals['net_profit']:,.2f}")
    c3.metric("Expenses", f"${totals['expenses']:,.2f}")
    c4.metric("Inventory value (cost)", f"${totals['inventory_value']:,.2f}")
