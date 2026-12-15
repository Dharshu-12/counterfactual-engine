"""Phase 3 - business KPI analysis and dashboard."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.config import APP_NAME, COLORS
from core.database import init_db, log_analysis
from core.kpi import KpiError, biggest_monthly_drops, breakdown, compare_periods, headline, monthly_kpis, pct_change, prepare
from core.state import get_clean, get_name, get_roles
from core.theme import apply_theme

st.set_page_config(page_title=f"Business Dashboard - {APP_NAME}", page_icon="🧭", layout="wide")
apply_theme()
init_db()
st.title("Business KPI Dashboard")
st.caption("Phase 3: what happened to the business? Every number below is computed from your cleaned data.")

clean = get_clean()
if clean is None:
    st.info("Load and clean a dataset in **Data Explorer** first.")
    st.stop()
name = get_name() or "dataset"
if name.startswith("SYNTHETIC"):
    st.warning("SYNTHETIC demo data: results describe a simulation, not a real business.")

try:
    prep = prepare(clean, get_roles())
    monthly = monthly_kpis(prep)
except KpiError as exc:
    st.error(str(exc))
    st.stop()

if prep.profit_derived:
    st.info("Profit was not mapped, so it is DERIVED as revenue minus cost.")
if monthly["partial"].any():
    st.caption("Months with incomplete data coverage are marked on the charts and left out of headline comparisons.")


def style(fig: go.Figure, title: str, yfmt: str | None = None) -> go.Figure:
    fig.update_layout(
        title=title, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=50, b=10), height=330, legend=dict(orientation="h", y=-0.2),
    )
    fig.update_xaxes(gridcolor=COLORS["border"])
    fig.update_yaxes(gridcolor=COLORS["border"], tickformat=yfmt)
    return fig


def line_chart(cols: list[tuple[str, str, str]], title: str, yfmt: str | None = None) -> go.Figure:
    fig = go.Figure()
    for col, label, color in cols:
        fig.add_scatter(x=monthly["month"], y=monthly[col], mode="lines+markers", name=label, line=dict(color=color, width=2))
    part = monthly[monthly["partial"]]
    if not part.empty:
        fig.add_scatter(x=part["month"], y=part[cols[0][0]], mode="markers", name="Partial month",
                        marker=dict(symbol="x", size=11, color="#F87171"))
    return style(fig, title, yfmt)


# ------------------------------------------------------------ headline
st.subheader("Headline: latest complete month")
h = headline(monthly)
if not h:
    st.warning("No complete month is available yet.")
else:
    cur, prev, yoy = h["current"], h["previous"], h["year_ago"]
    st.caption(f"Month: **{cur['month']:%B %Y}**. Arrows compare with the previous month and, where available, the same month last year.")
    tiles = [(k, lab, fmt) for k, lab, fmt in (
        ("revenue", "Revenue", "{:,.0f}"), ("profit", "Profit", "{:,.0f}"), ("margin_pct", "Profit margin %", "{:.1f}"),
        ("quantity", "Quantity", "{:,.0f}"), ("discount", "Avg discount", "{:.3f}"), ("records", "Records", "{:,.0f}"),
    ) if k in monthly.columns]
    cols = st.columns(min(len(tiles), 6))
    for col, (k, lab, fmt) in zip(cols, tiles):
        mom = pct_change(cur[k], prev[k]) if prev is not None else None
        yo = pct_change(cur[k], yoy[k]) if yoy is not None else None
        delta = f"{mom:+.1f}% vs prev month" if mom is not None else None
        col.metric(lab, fmt.format(cur[k]), delta, delta_color="off" if k in ("discount", "records") else "normal")
        if yo is not None:
            col.caption(f"{yo:+.1f}% vs same month last year")

# ------------------------------------------------------------ trends
st.subheader("Trends")
c1, c2 = st.columns(2)
money = [(c, l, col) for c, l, col in (("revenue", "Revenue", COLORS["teal"]), ("profit", "Profit", COLORS["gold"])) if c in monthly.columns]
c1.plotly_chart(line_chart(money, "Revenue and profit by month", ",.0f"), width="stretch")
if "margin_pct" in monthly.columns:
    c2.plotly_chart(line_chart([("margin_pct", "Profit margin %", COLORS["teal"])], "Profit margin % by month"), width="stretch")
d1, d2 = st.columns(2)
if "discount" in monthly.columns:
    d1.plotly_chart(line_chart([("discount", "Average discount", COLORS["gold"])], "Average discount by month"), width="stretch")
if "cost" in monthly.columns:
    d2.plotly_chart(line_chart([("cost", "Cost", "#F87171")], "Cost by month", ",.0f"), width="stretch")

watch = "profit" if "profit" in monthly.columns else "revenue"
drops = biggest_monthly_drops(monthly, watch)
if not drops.empty:
    st.markdown(f"**Largest month-over-month falls in {watch}** (descriptive only; Phases 4-7 investigate why)")
    st.dataframe(drops.rename(columns={"change_pct": "change %"}), hide_index=True, width="stretch")

# ------------------------------------------------------------ breakdown
st.subheader("Where is the money made and lost?")
cat_options = [c for c in clean.columns if clean[c].dtype == object or str(clean[c].dtype) in ("str", "string", "category")]
cat_options = [c for c in cat_options if 1 < clean[c].nunique() <= 50]
if cat_options:
    by = st.selectbox("Break down by", cat_options)
    bt = breakdown(prep, by)
    value_col = "profit" if "profit" in bt.columns else "revenue"
    fig = go.Figure(go.Bar(x=bt[by].astype(str), y=bt[value_col], marker_color=COLORS["teal"]))
    st.plotly_chart(style(fig, f"Total {value_col} by {by}", ",.0f"), width="stretch")
    st.dataframe(bt.round(2), hide_index=True, width="stretch")
else:
    st.caption("No text column with 2-50 distinct values to break down by.")

# ------------------------------------------------------------ compare
st.subheader("Compare two periods")
st.caption("Choose a 'before' (A) and 'after' (B) window, for example before and after a decision or incident.")
dmin, dmax = prep.df["_date"].min().date(), prep.df["_date"].max().date()
mid = dmin + (dmax - dmin) / 2
ca, cb = st.columns(2)
a_range = ca.date_input("Period A", (dmin, mid), min_value=dmin, max_value=dmax, key="a_rng")
b_range = cb.date_input("Period B", (mid, dmax), min_value=dmin, max_value=dmax, key="b_rng")
if len(a_range) == 2 and len(b_range) == 2:
    try:
        cmp_df = compare_periods(prep, tuple(map(pd.Timestamp, a_range)), tuple(map(pd.Timestamp, b_range)))
        st.dataframe(cmp_df.round(3), hide_index=True, width="stretch")
        st.caption("For 'Profit margin %' the change is in percentage points. A difference between periods is a "
                   "description, not proof that a particular action caused it.")
    except KpiError as exc:
        st.warning(str(exc))
else:
    st.caption("Pick both a start and an end date for each period.")

if st.button("Save dashboard snapshot to history"):
    if h:
        log_analysis("kpi_dashboard", name, f"Latest complete month {h['current']['month']:%Y-%m}; "
                     + ", ".join(f"{k}={h['current'][k]:.2f}" for k in ("revenue", "profit", "margin_pct") if k in monthly.columns))
        st.toast("Saved to Analysis History")
