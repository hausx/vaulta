"""VAULTA: inventory and business intelligence for resellers.

Run with:  streamlit run app.py
"""

import os
from contextlib import closing
from datetime import date, datetime
from html import escape

import plotly.graph_objects as go
import streamlit as st

from reseller_manager import db, services

# Set VAULTA_DB to use another file (for example, demo data for screenshots).
DB_PATH = os.environ.get("VAULTA_DB", "reseller.db")

# ---- Palette: deep charcoal, warm ivory, muted sage -------------------------
CHARCOAL = "#121412"   # background
SIDEBAR = "#0E100E"
PANEL = "#1A1D1A"      # cards and forms
BORDER = "#2A2E2A"
IVORY = "#F1ECDD"      # primary text, net profit
MUTED = "#9C9B8C"      # secondary text
SAGE = "#8A9A6B"       # accent, revenue, primary actions
OLIVE = "#55634A"      # cost of goods
MOSS = "#3B4636"       # fees and shipping
CLAY = "#B5806A"       # expenses, unknown values
SAND = "#A9A595"       # inventory
PROCEEDS = "#CFC8B2"   # net proceeds (before purchase cost)
GRID = "#222622"

st.set_page_config(page_title="VAULTA", layout="wide")

# Defaults for form fields. Callbacks reset them after a successful save.
DEFAULTS = {
    "nav": "Dashboard",
    "item_name": "", "item_cost": 0.0, "item_unknown": False, "item_qty": 1, "item_date": date.today(),
    "sale_price": 0.0, "sale_fees": 0.0, "sale_shipping": 0.0, "sale_date": date.today(),
    "exp_desc": "", "exp_amount": 0.0, "exp_date": date.today(),
}
for _key, _default in DEFAULTS.items():
    st.session_state.setdefault(_key, _default)


def flash(kind: str, text: str) -> None:
    st.session_state["flash"] = (kind, text)


def show_flash() -> None:
    message = st.session_state.pop("flash", None)
    if message:
        kind, text = message
        {"success": st.success, "error": st.error, "warning": st.warning}[kind](text)


CSS = f"""
<style>
html, body, [class*="css"] {{ font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
.block-container {{ padding-top: 2.5rem; padding-bottom: 3rem; max-width: 1240px; }}
footer {{ visibility: hidden; }}
#MainMenu, [data-testid="stAppDeployButton"] {{ display: none; }}
/* Keep the button that reopens a collapsed sidebar visible */
[data-testid="collapsedControl"] {{ display: flex !important; visibility: visible !important; color: {IVORY}; }}
[data-testid="collapsedControl"] svg {{ fill: {IVORY}; color: {IVORY}; }}

/* Sidebar */
[data-testid="stSidebar"] {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
.brand {{ display: flex; align-items: center; gap: 12px; padding: 6px 6px 26px; }}
.brand-name {{ color: {IVORY}; font-weight: 600; font-size: 1.05rem; letter-spacing: 0.22em; line-height: 1.1; }}
.brand-desc {{ color: {MUTED}; font-size: 0.72rem; letter-spacing: 0.02em; margin-top: 4px; }}
[data-testid="stSidebar"] [role="radiogroup"] {{ gap: 4px; }}
[data-testid="stSidebar"] [data-baseweb="radio"] > div:not(:has(input)),
[data-testid="stSidebar"] [role="radiogroup"] > label > div:first-child {{ display: none !important; }}
[data-testid="stSidebar"] [role="radiogroup"] > label {{ position: relative; padding: 10px 14px; border-radius: 8px;
         width: 100%; margin: 0; cursor: pointer; transition: background .15s; }}
[data-testid="stSidebar"] [role="radiogroup"] > label:hover {{ background: #161916; }}
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) {{ background: {PANEL}; }}
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked)::before {{
    content: ""; position: absolute; left: 0; top: 22%; bottom: 22%; width: 2px; border-radius: 2px; background: {SAGE}; }}
[data-testid="stSidebar"] [role="radiogroup"] > label p {{ color: {MUTED}; font-weight: 500; font-size: 0.92rem; letter-spacing: 0.01em; }}
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) p {{ color: {IVORY}; }}
.side-foot {{ color: {MUTED}; font-size: 0.76rem; margin-top: 32px; padding: 0 6px; line-height: 1.55; opacity: 0.8; }}

/* Page header */
.page-title {{ font-size: 1.6rem; font-weight: 600; color: {IVORY}; letter-spacing: -0.01em; }}
.page-sub {{ color: {MUTED}; font-size: 0.95rem; margin: 0.3rem 0 1.2rem; }}
.section-title {{ color: {IVORY}; font-weight: 600; font-size: 0.95rem; margin: 0.2rem 0 0.4rem; letter-spacing: 0.02em; }}

/* Bordered panels for charts and lists */
[data-testid="stVerticalBlockBorderWrapper"] {{ background: {PANEL}; border: 1px solid {BORDER} !important; border-radius: 14px !important; }}

/* KPI cards */
.kpi {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 12px; padding: 20px 22px 18px;
       position: relative; height: 100%; }}
.kpi::before {{ content: ""; position: absolute; left: 22px; top: 0; width: 28px; height: 2px; background: var(--accent); }}
.kpi .label {{ color: {MUTED}; font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.12em; font-weight: 600; }}
.kpi .value {{ color: {IVORY}; font-size: 1.75rem; font-weight: 500; margin-top: 8px; font-variant-numeric: tabular-nums; }}
.kpi .hint {{ color: {MUTED}; font-size: 0.8rem; margin-top: 6px; }}
.delta {{ display: inline-block; font-size: 0.75rem; font-weight: 600; padding: 2px 8px; border-radius: 6px; margin-left: 8px; vertical-align: middle; }}
.delta.up {{ background: rgba(138,154,107,0.16); color: {SAGE}; }}
.delta.down {{ background: rgba(181,128,106,0.16); color: {CLAY}; }}

/* Lists */
.th {{ color: {MUTED}; font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.12em; font-weight: 600; }}
.td {{ color: {IVORY}; font-size: 0.93rem; }}
.td-strong {{ color: {IVORY}; font-size: 0.95rem; font-weight: 500; }}
.unknown {{ color: {CLAY}; font-size: 0.85rem; font-weight: 500; }}
[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stHorizontalBlock"] {{ align-items: center; padding: 8px 0; border-bottom: 1px solid #1F231E; }}
[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stHorizontalBlock"]:last-child {{ border-bottom: none; }}
.table-wrap {{ overflow-x: auto; background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px; }}
.tbl {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
.tbl th {{ text-align: left; color: {MUTED}; font-weight: 600; font-size: 0.68rem; text-transform: uppercase;
          letter-spacing: 0.12em; padding: 14px 18px; border-bottom: 1px solid {BORDER}; white-space: nowrap; }}
.tbl td {{ padding: 13px 18px; border-bottom: 1px solid #1F231E; color: {IVORY}; white-space: nowrap; }}
.tbl tr:last-child td {{ border-bottom: none; }}
.tbl .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
.pill {{ display: inline-block; padding: 3px 10px; border-radius: 6px; font-size: 0.74rem; font-weight: 600; }}
.pill-in {{ background: rgba(138,154,107,0.16); color: {SAGE}; }}
.pill-sold {{ background: rgba(169,165,149,0.14); color: {SAND}; }}

/* Buttons and forms */
.stButton > button, .stFormSubmitButton > button {{
    background: {SAGE}; color: {CHARCOAL}; border: none; border-radius: 8px;
    font-weight: 600; padding: 0.55rem 1.3rem; letter-spacing: 0.01em; }}
.stButton > button:hover, .stFormSubmitButton > button:hover {{ background: #9AAA7B; color: {CHARCOAL}; border: none; }}
button[data-testid="stBaseButton-tertiary"] {{ color: {SAGE} !important; background: transparent !important; padding: 0.3rem 0.4rem; font-weight: 600; }}
button[data-testid="stBaseButton-tertiary"]:hover {{ color: {IVORY} !important; }}
.stButton > button:disabled {{ background: #262A26 !important; color: {MUTED} !important; opacity: 1; }}
[role="dialog"] button[data-testid="stBaseButton-tertiary"] {{ color: {MUTED} !important; }}
[data-testid="InputInstructions"] {{ display: none !important; }}
div[data-testid="stForm"] {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px; padding: 1.4rem 1.4rem 0.6rem; }}
div[data-baseweb="input"] > div, div[data-baseweb="select"] > div {{ background: {CHARCOAL} !important; border-color: {BORDER} !important; }}

@media (max-width: 768px) {{
  .block-container {{ padding-left: 1rem; padding-right: 1rem; padding-top: 1.25rem; }}
  .page-title {{ font-size: 1.3rem; }}
  .kpi .value {{ font-size: 1.45rem; }}
}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

MONOGRAM = (f'<svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">'
            f'<path d="M4 5 L13 22 L22 5" fill="none" stroke="{IVORY}" stroke-width="2" '
            f'stroke-linejoin="miter" stroke-linecap="square"/></svg>')


# ---- Helpers ----------------------------------------------------------------
def money(value: float) -> str:
    return f"-${abs(value):,.2f}" if value < 0 else f"${value:,.2f}"


def page_header(title: str, subtitle: str) -> None:
    st.markdown(f'<div class="page-title">{escape(title)}</div>'
                f'<div class="page-sub">{escape(subtitle)}</div>', unsafe_allow_html=True)


def kpi_card(label: str, value: str, accent: str, hint: str, delta: tuple[str, bool] | None = None) -> str:
    delta_html = ""
    if delta:
        text, up = delta
        delta_html = f'<span class="delta {"up" if up else "down"}">{escape(text)}</span>'
    return (f'<div class="kpi" style="--accent:{accent}">'
            f'<div class="label">{escape(label)}</div>'
            f'<div class="value">{value}{delta_html}</div>'
            f'<div class="hint">{escape(hint)}</div></div>')


def month_over_month(monthly: list[dict]) -> tuple[str, bool] | None:
    """Revenue change from the previous sale month to the latest one."""
    if len(monthly) < 2 or monthly[-2]["revenue"] == 0:
        return None
    prev, last = monthly[-2]["revenue"], monthly[-1]["revenue"]
    pct = (last - prev) / prev * 100
    return (f"{pct:+.1f}% vs. last month", pct >= 0)


def expenses_table(expenses: list[dict]) -> str:
    rows = "".join(
        f"<tr><td>{escape(e['description'])}</td>"
        f"<td>{escape(e['spent_on'])}</td>"
        f"<td class='num'>{money(e['amount'])}</td></tr>"
        for e in expenses)
    return ('<div class="table-wrap"><table class="tbl"><thead><tr>'
            '<th>Description</th><th>Date</th><th class="num">Amount</th>'
            f'</tr></thead><tbody>{rows}</tbody></table></div>')


def sales_table(sales: list[dict]) -> str:
    rows = []
    for s in sales:
        if s["cost_known"]:
            cogs = f"<td class='num'>{money(s['cost'])}</td>"
            profit = f"<td class='num'>{money(s['net_profit'])}</td>"
        else:
            cogs = "<td class='num'><span class='unknown'>Unknown</span></td>"
            profit = "<td class='num'><span class='unknown'>Needs cost</span></td>"
        rows.append(
            f"<tr><td>{escape(s['name'])}</td>"
            f"<td>{escape(s['sold_on'])}</td>"
            f"<td class='num'>{s['quantity']}</td>"
            f"<td class='num'>{money(s['sale_price'])}</td>"
            f"<td class='num'>{money(s['sale_costs'])}</td>"
            f"{cogs}{profit}</tr>")
    return ('<div class="table-wrap"><table class="tbl"><thead><tr>'
            '<th>Item</th><th>Sold</th><th class="num">Qty</th><th class="num">Sale price</th>'
            '<th class="num">Fees &amp; shipping</th><th class="num">Cost of goods</th>'
            '<th class="num">Net profit</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def base_layout(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=34, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=MUTED), hoverlabel=dict(bgcolor=PANEL, font_color=IVORY, bordercolor=BORDER),
        legend=dict(orientation="h", y=1.14, x=0, font=dict(color=IVORY)),
    )
    return fig


def month_label(ym: str) -> str:
    return datetime.strptime(ym, "%Y-%m").strftime("%b %Y")


def revenue_trend_chart(monthly: list[dict]) -> go.Figure:
    labels = [month_label(m["month"]) for m in monthly]
    revenue = [m["revenue"] for m in monthly]
    fig = go.Figure()
    if len(monthly) < 3:
        # Too few months for a trend line: show clear bars instead
        fig.add_bar(x=labels, y=revenue, name="Revenue", marker_color=SAGE, width=0.5)
        slots = max(6, len(labels))
        fig.update_xaxes(range=[-0.5, slots - 0.5])
    else:
        fig.add_scatter(
            x=labels, y=revenue, mode="lines+markers", name="Revenue",
            line=dict(color=SAGE, width=2.2, shape="spline"),
            marker=dict(size=8, color=SAGE, line=dict(color=CHARCOAL, width=2)),
            fill="tozeroy", fillcolor="rgba(138,154,107,0.12)",
            hovertemplate="%{x}<br>$%{y:,.2f}<extra></extra>",
        )
    base_layout(fig, 240)
    fig.update_layout(showlegend=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickprefix="$", rangemode="tozero")
    fig.update_xaxes(type="category", showgrid=False, zeroline=False)
    return fig


def revenue_split_chart(totals: dict, missing_cost: int) -> go.Figure:
    if missing_cost:
        # Without every purchase cost, show only fees and net proceeds
        parts = [
            ("Fees and shipping", totals["sale_costs"], MOSS),
            ("Net proceeds", totals["net_proceeds"], PROCEEDS),
        ]
    else:
        parts = [
            ("Cost of goods", totals["cost_of_goods"], OLIVE),
            ("Fees and shipping", totals["sale_costs"], MOSS),
            ("Expenses", totals["expenses"], CLAY),
            ("Net profit", max(totals["net_profit"], 0), IVORY),
        ]
    parts = [p for p in parts if p[1] > 0]
    fig = go.Figure(go.Pie(
        labels=[p[0] for p in parts], values=[p[1] for p in parts],
        marker=dict(colors=[p[2] for p in parts], line=dict(color=PANEL, width=2)),
        hole=0.74, sort=False, textinfo="none",
        hovertemplate="%{label}<br>$%{value:,.2f}<extra></extra>",
    ))
    base_layout(fig, 240)
    fig.update_layout(
        margin=dict(l=0, r=0, t=10, b=0),
        legend=dict(orientation="h", y=-0.08, x=0.5, xanchor="center", font=dict(color=IVORY)),
        annotations=[dict(text=f"<span style='font-size:12px;color:{MUTED}'>Revenue</span><br>"
                               f"<b>{money(totals['revenue'])}</b>",
                          showarrow=False, font=dict(size=18, color=IVORY))],
    )
    return fig


def monthly_breakdown_chart(monthly: list[dict]) -> go.Figure:
    """Each month is stacked to its revenue. Months where every purchase cost is recorded show
    net profit and cost of goods; other months show net proceeds instead."""
    labels = [month_label(m["month"]) for m in monthly]
    known = [m["missing_cost"] == 0 for m in monthly]
    fig = go.Figure()
    fig.add_bar(x=labels, y=[m["profit"] if k else None for m, k in zip(monthly, known)],
                name="Net profit (cost recorded)", marker_color=IVORY, width=0.5)
    if not all(known):
        fig.add_bar(x=labels, y=[None if k else m["revenue"] - m["sale_costs"] for m, k in zip(monthly, known)],
                    name="Net proceeds", marker_color=PROCEEDS, width=0.5)
    if any(k and m["cogs"] for m, k in zip(monthly, known)):
        fig.add_bar(x=labels, y=[m["cogs"] if k else None for m, k in zip(monthly, known)],
                    name="Cost of goods", marker_color=OLIVE, width=0.5)
    if any(m["sale_costs"] for m in monthly):
        fig.add_bar(x=labels, y=[m["sale_costs"] for m in monthly],
                    name="Fees and shipping", marker_color=MOSS, width=0.5)
    base_layout(fig, 260)
    slots = max(6, len(labels))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickprefix="$")
    fig.update_xaxes(type="category", range=[-0.5, slots - 0.5], showgrid=False, zeroline=False)
    return fig


# ---- Sidebar navigation -----------------------------------------------------
with st.sidebar:
    st.markdown(
        f'<div class="brand">{MONOGRAM}<div>'
        f'<div class="brand-name">VAULTA</div>'
        f'<div class="brand-desc">Inventory &amp; Business Intelligence</div>'
        f'</div></div>',
        unsafe_allow_html=True)
    page = st.radio("Navigate", ["Dashboard", "Inventory", "Sales", "Expenses"],
                    key="nav", label_visibility="collapsed")
    st.markdown('<div class="side-foot">Your data is stored in a local database file on this computer.</div>',
                unsafe_allow_html=True)

# Open a fresh connection on each rerun. Streamlit runs each refresh in a
# different thread, and SQLite connections can't be shared across threads.
conn = db.connect(DB_PATH)


# ---- Form callbacks: run before the page redraws, so validation errors keep your input ----
def _save_item() -> None:
    name = st.session_state["item_name"]
    cost = None if st.session_state["item_unknown"] else st.session_state["item_cost"]
    try:
        with closing(db.connect(DB_PATH)) as c:
            services.add_item(c, name, cost, int(st.session_state["item_qty"]), st.session_state["item_date"])
    except ValueError as err:
        flash("error", str(err))
        return
    st.session_state.update(item_name="", item_cost=0.0, item_unknown=False, item_qty=1, item_date=date.today())
    flash("success", f"Added {name.strip()}.")


def _record_sale() -> None:
    item_id = st.session_state["sale_item"]
    price = st.session_state["sale_price"]
    fees = st.session_state["sale_fees"]
    shipping = st.session_state["sale_shipping"]
    try:
        with closing(db.connect(DB_PATH)) as c:
            item = services.get_item(c, item_id)
            services.record_sale(c, item_id, price, fees, shipping, st.session_state["sale_date"])
    except (ValueError, TypeError) as err:
        flash("error", str(err) if isinstance(err, ValueError) else "Choose an item to sell.")
        return
    result = services.calculate_profit(item["cost"], price, fees, shipping)
    st.session_state.update(sale_price=0.0, sale_fees=0.0, sale_shipping=0.0, sale_date=date.today())
    if not item["cost_known"]:
        flash("warning", "Sale recorded, but this item's purchase cost is unknown, so profit is overstated.")
    else:
        flash("success", f"Sale recorded. Net profit {money(result.net_profit)} · ROI {result.roi:.0%}.")


def _go_to_inventory() -> None:
    st.session_state["nav"] = "Inventory"


def _save_expense() -> None:
    desc = st.session_state["exp_desc"]
    try:
        with closing(db.connect(DB_PATH)) as c:
            services.add_expense(c, desc, st.session_state["exp_amount"], st.session_state["exp_date"])
    except ValueError as err:
        flash("error", str(err))  # keeps what you typed so you can fix it
        return
    st.session_state.update(exp_desc="", exp_amount=0.0, exp_date=date.today())
    flash("success", "Expense added.")


# ---- Edit item (modal) ------------------------------------------------------
@st.dialog("Edit item")
def edit_item_dialog(item_id: int) -> None:
    # Dialogs rerun on their own, so they open their own database connection.
    with closing(db.connect(DB_PATH)) as c:
        item = services.get_item(c, item_id)
        sales = services.item_sale_count(c, item_id)
    if item is None:
        st.error("This item no longer exists.")
        return

    k = f"edit_{item_id}"
    name = st.text_input("Item name", value=item["name"], key=f"{k}_name")
    unknown = st.checkbox("Purchase cost is unknown", value=not item["cost_known"], key=f"{k}_unknown")
    cost = st.number_input("Cost per unit", value=float(item["cost"]), min_value=0.0, step=1.0,
                           format="%.2f", disabled=unknown, key=f"{k}_cost")
    c1, c2 = st.columns(2)
    qty = c1.number_input("Units in stock", value=int(item["quantity"]), min_value=0, step=1, key=f"{k}_qty")
    bought = c2.date_input("Purchase date", value=date.fromisoformat(item["purchased_on"]), key=f"{k}_date")

    # Save only enables when something changed; cost changes on sold items need confirmation
    changes = services.item_changes(item, name, unknown, cost, int(qty), bought)
    cost_changed, changed = changes["cost"], changes["any"]

    confirmed = True
    if cost_changed and sales:
        st.info(f"This item has {sales} sale(s). Changing its cost recalculates their profit and the dashboard.")
        confirmed = st.checkbox("I understand this changes past profit figures", key=f"{k}_confirm")
    elif not changed:
        st.caption("No changes yet.")

    save_col, cancel_col, _ = st.columns([1.5, 1, 2.5])
    save_clicked = save_col.button("Save changes", type="primary", key=f"{k}_save",
                                   disabled=not changed or not confirmed)
    if cancel_col.button("Cancel", type="tertiary", key=f"{k}_cancel"):
        st.rerun()  # rerunning without the Edit click closes the modal and discards edits

    if save_clicked:
        try:
            with closing(db.connect(DB_PATH)) as c:
                services.update_item(c, item_id, name, None if unknown else cost, int(qty), bought)
        except ValueError as err:
            st.error(str(err))
            return
        flash("success", f"Saved {name.strip()}.")
        st.rerun()


# ---- Pages ------------------------------------------------------------------
def render_dashboard() -> None:
    page_header("Dashboard", "Know your numbers.")
    totals = services.summary(conn)
    monthly = services.monthly_totals(conn)
    missing_cost = services.sales_missing_cost(conn)

    if missing_cost:
        st.warning(f"Purchase cost is missing for {missing_cost} sold item{'s' if missing_cost != 1 else ''}. "
                   "Net profit may be overstated. Update the item's purchase cost for accurate reporting.")

    cards = st.columns(5)
    cards[0].markdown(kpi_card("Revenue", money(totals["revenue"]), SAGE, "All-time sales",
                               delta=month_over_month(monthly)), unsafe_allow_html=True)
    cards[1].markdown(kpi_card("Net proceeds", money(totals["net_proceeds"]), PROCEEDS,
                               "Revenue less fees & shipping"), unsafe_allow_html=True)
    if missing_cost:
        profit_card = kpi_card("Net profit", "—", MUTED, "Needs purchase cost")
    else:
        profit_card = kpi_card("Net profit", money(totals["net_profit"]), IVORY,
                               "After cost & expenses")
    cards[2].markdown(profit_card, unsafe_allow_html=True)
    cards[3].markdown(kpi_card("Expenses", money(totals["expenses"]), CLAY, "Business costs"),
                      unsafe_allow_html=True)
    cards[4].markdown(kpi_card("Inventory at cost", money(totals["inventory_value"]), SAND,
                               "Unsold stock"), unsafe_allow_html=True)
    st.markdown('<div style="height:0.9rem"></div>', unsafe_allow_html=True)

    if not monthly:
        st.info("Record your first sale to see the charts here.")
        return

    left, right = st.columns([2, 1])
    with left:
        with st.container(border=True):
            st.markdown('<div class="section-title">Revenue by month</div>', unsafe_allow_html=True)
            st.plotly_chart(revenue_trend_chart(monthly), config={"displayModeBar": False})
    with right:
        with st.container(border=True):
            st.markdown('<div class="section-title">Where revenue goes</div>', unsafe_allow_html=True)
            st.caption("Net proceeds are revenue minus fees and shipping. They still have to cover "
                       "inventory cost, so they are not profit.")
            st.plotly_chart(revenue_split_chart(totals, missing_cost), config={"displayModeBar": False})

    st.markdown('<div style="height:0.9rem"></div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown('<div class="section-title">Monthly breakdown</div>', unsafe_allow_html=True)
        st.plotly_chart(monthly_breakdown_chart(monthly), config={"displayModeBar": False})
        if any(m["missing_cost"] for m in monthly):
            st.caption("Months shown as net proceeds include a sale with no purchase cost, "
                       "so net profit isn't available for that month.")


def render_inventory() -> None:
    page_header("Inventory", "Add stock, keep records accurate, and track what's still unsold.")
    show_flash()
    with st.form("add_item"):
        st.text_input("Item name", key="item_name", placeholder="e.g. Vintage lamp")
        c1, c2, c3 = st.columns(3)
        c1.number_input("Cost per unit", key="item_cost", min_value=0.0, step=1.0, format="%.2f")
        c2.number_input("Quantity", key="item_qty", min_value=1, step=1)
        c3.date_input("Purchase date", key="item_date")
        st.checkbox("Purchase cost is unknown", key="item_unknown",
                    help="Leave unchecked and enter $0 for an item you got for free.")
        st.form_submit_button("Add item", on_click=_save_item)

    items = services.list_items(conn)
    units = sum(i["quantity"] for i in items if i["status"] == "in_stock")
    sold = sum(1 for i in items if i["status"] == "sold")
    totals = services.summary(conn)
    cards = st.columns(3)
    cards[0].markdown(kpi_card("Units in stock", f"{units:,}", SAND, "Ready to sell"), unsafe_allow_html=True)
    cards[1].markdown(kpi_card("Inventory at cost", money(totals["inventory_value"]), SAND,
                               "Value of unsold stock"), unsafe_allow_html=True)
    cards[2].markdown(kpi_card("Items sold out", f"{sold:,}", SAGE, "No units left"), unsafe_allow_html=True)

    st.markdown('<div class="section-title" style="margin-top:1.1rem">All items</div>', unsafe_allow_html=True)
    if not items:
        st.info("No items yet. Add your first one above.")
        return

    widths = [3.2, 1.4, 0.8, 1.3, 1.4, 0.9]
    with st.container(border=True):
        for col, label in zip(st.columns(widths), ["Item", "Cost", "Qty", "Status", "Purchased", ""]):
            col.markdown(f'<div class="th">{label}</div>', unsafe_allow_html=True)
        for item in items:
            row = st.columns(widths)
            row[0].markdown(f'<div class="td-strong">{escape(item["name"])}</div>', unsafe_allow_html=True)
            if item["cost_known"]:
                row[1].markdown(f'<div class="td">{money(item["cost"])}</div>', unsafe_allow_html=True)
            else:
                row[1].markdown('<div class="unknown">Unknown</div>', unsafe_allow_html=True)
            row[2].markdown(f'<div class="td">{item["quantity"]}</div>', unsafe_allow_html=True)
            if item["status"] == "in_stock":
                pill = '<span class="pill pill-in">In stock</span>'
            else:
                pill = '<span class="pill pill-sold">Sold out</span>'
            row[3].markdown(pill, unsafe_allow_html=True)
            row[4].markdown(f'<div class="td">{escape(item["purchased_on"])}</div>', unsafe_allow_html=True)
            if row[5].button("Edit", key=f"edit_btn_{item['id']}", type="tertiary"):
                edit_item_dialog(item["id"])


def render_sales() -> None:
    page_header("Record a sale", "Log a sale to see its profit and update your inventory.")
    show_flash()
    in_stock = services.list_items(conn, status="in_stock")
    if in_stock:
        by_id = {i["id"]: i for i in in_stock}

        def label(item_id: int) -> str:
            item = by_id[item_id]
            text = f"{item['name']}  ·  {item['quantity']} left"
            return text if item["cost_known"] else text + "  ·  cost unknown"

        with st.form("record_sale"):
            st.selectbox("Item", list(by_id.keys()), key="sale_item", format_func=label)
            c1, c2, c3 = st.columns(3)
            c1.number_input("Sale price", key="sale_price", min_value=0.0, step=1.0, format="%.2f")
            c2.number_input("Marketplace fees", key="sale_fees", min_value=0.0, step=1.0, format="%.2f")
            c3.number_input("Shipping", key="sale_shipping", min_value=0.0, step=1.0, format="%.2f")
            st.date_input("Sale date", key="sale_date")
            st.form_submit_button("Record sale", on_click=_record_sale)
    else:
        st.info("Nothing in stock to sell. Add inventory first.")
        st.button("Go to Inventory", type="primary", key="go_inventory", on_click=_go_to_inventory)

    st.markdown('<div class="section-title" style="margin-top:1.4rem">Sales history</div>', unsafe_allow_html=True)
    sales = services.list_sales(conn)
    if sales:
        st.markdown(sales_table(sales), unsafe_allow_html=True)
    else:
        st.info("No sales recorded yet.")


def render_expenses() -> None:
    page_header("Expenses", "Log business costs such as packing supplies and software.")
    show_flash()
    with st.form("add_expense"):
        st.text_input("Description", key="exp_desc", placeholder="e.g. Packing supplies")
        c1, c2 = st.columns(2)
        c1.number_input("Amount", key="exp_amount", step=1.0, format="%.2f")
        c2.date_input("Date", key="exp_date")
        st.form_submit_button("Add expense", on_click=_save_expense)

    expenses = services.list_expenses(conn)
    total = sum(e["amount"] for e in expenses)
    st.markdown(kpi_card("Total expenses", money(total), CLAY, f"{len(expenses)} logged"),
                unsafe_allow_html=True)
    st.markdown('<div class="section-title" style="margin-top:1.1rem">History</div>', unsafe_allow_html=True)
    if expenses:
        st.markdown(expenses_table(expenses), unsafe_allow_html=True)
    else:
        st.info("No expenses logged yet.")


PAGES = {
    "Dashboard": render_dashboard,
    "Inventory": render_inventory,
    "Sales": render_sales,
    "Expenses": render_expenses,
}
try:
    PAGES[page]()
finally:
    conn.close()
