"""Business KPI calculations. Everything is computed from the user's data.

Roles come from the column mapping made in Phase 2 (date, revenue, profit,
cost, quantity, discount). If profit is not mapped but revenue and cost are,
profit is DERIVED as revenue - cost and flagged as derived.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


class KpiError(Exception):
    """Message is safe to show to the user."""


@dataclass
class Prepared:
    df: pd.DataFrame          # working copy with canonical columns
    date: str
    has: dict[str, bool]      # which measures exist
    profit_derived: bool


def prepare(df: pd.DataFrame, roles: dict[str, str | None]) -> Prepared:
    date = roles.get("date")
    if not date or date not in df.columns:
        raise KpiError("Map a date column in Data Explorer first.")
    if not pd.api.types.is_datetime64_any_dtype(df[date]):
        raise KpiError(f"'{date}' is not a date column. Convert it in Data Explorer.")

    out = df.dropna(subset=[date]).copy()
    cols: dict[str, str] = {}
    for role in ("revenue", "profit", "cost", "quantity", "discount"):
        c = roles.get(role)
        if c and c in out.columns and pd.api.types.is_numeric_dtype(out[c]):
            cols[role] = c

    derived = False
    if "profit" not in cols and "revenue" in cols and "cost" in cols:
        out["_profit"] = out[cols["revenue"]] - out[cols["cost"]]
        cols["profit"] = "_profit"
        derived = True
    if "revenue" not in cols and "profit" not in cols:
        raise KpiError("Map at least a numeric revenue or profit column in Data Explorer.")

    out["_date"] = out[date]
    for role, c in cols.items():
        out[f"_{role}"] = out[c]
    return Prepared(out, "_date", {r: (r in cols) for r in ("revenue", "profit", "cost", "quantity", "discount")}, derived)




def monthly_kpis(p: Prepared) -> pd.DataFrame:
    """One row per calendar month, with a flag for months not fully covered by the data."""
    d = p.df
    month = d["_date"].dt.to_period("M")
    agg: dict[str, tuple[str, str]] = {"records": ("_date", "size")}
    for role, how in (("revenue", "sum"), ("profit", "sum"), ("cost", "sum"), ("quantity", "sum"), ("discount", "mean")):
        if p.has[role]:
            agg[role] = (f"_{role}", how)
    m = d.groupby(month).agg(**agg)
    m.index = m.index.to_timestamp()
    m.index.name = "month"

    if p.has["revenue"] and p.has["profit"]:
        m["margin_pct"] = np.where(m["revenue"] != 0, 100 * m["profit"] / m["revenue"], np.nan)
    if p.has["revenue"]:
        m["avg_record_value"] = m["revenue"] / m["records"]

    first, last = d["_date"].min(), d["_date"].max()
    m["partial"] = False
    if len(m):
        if first.day > 3:
            m.iloc[0, m.columns.get_loc("partial")] = True
        if last < last.to_period("M").end_time.normalize() - pd.Timedelta(days=3):
            m.iloc[-1, m.columns.get_loc("partial")] = True
    return m.reset_index()


def headline(m: pd.DataFrame) -> dict:
    """Latest COMPLETE month vs the month before and vs the same month a year earlier."""
    full = m[~m["partial"]].reset_index(drop=True)
    if full.empty:
        return {}
    cur = full.iloc[-1]
    prev = full.iloc[-2] if len(full) > 1 else None
    yoy_date = cur["month"] - pd.DateOffset(years=1)
    yoy_rows = full[full["month"] == yoy_date]
    yoy = yoy_rows.iloc[0] if len(yoy_rows) else None
    return {"current": cur, "previous": prev, "year_ago": yoy}


def pct_change(new: float, old: float) -> float | None:
    if old is None or pd.isna(old) or old == 0 or pd.isna(new):
        return None
    return 100 * (new - old) / abs(old)


def breakdown(p: Prepared, by: str) -> pd.DataFrame:
    d = p.df
    if by not in d.columns:
        raise KpiError(f"Column '{by}' not found.")
    agg: dict[str, tuple[str, str]] = {"records": ("_date", "size")}
    for role in ("revenue", "profit", "cost"):
        if p.has[role]:
            agg[role] = (f"_{role}", "sum")
    if p.has["discount"]:
        agg["avg_discount"] = ("_discount", "mean")
    t = d.groupby(by, dropna=False).agg(**agg)
    if "revenue" in t:
        t["revenue_share_pct"] = 100 * t["revenue"] / t["revenue"].sum()
    if "revenue" in t and "profit" in t:
        t["margin_pct"] = np.where(t["revenue"] != 0, 100 * t["profit"] / t["revenue"], np.nan)
    sort_by = "profit" if "profit" in t else "revenue"
    return t.sort_values(sort_by, ascending=False).reset_index()


def compare_periods(p: Prepared, a: tuple[pd.Timestamp, pd.Timestamp], b: tuple[pd.Timestamp, pd.Timestamp]) -> pd.DataFrame:
    """KPI table for period A vs period B (inclusive dates), with % change A -> B."""
    d = p.df

    def slice_(rng):
        return d[(d["_date"] >= rng[0]) & (d["_date"] <= rng[1] + pd.Timedelta(days=1) - pd.Timedelta(seconds=1))]

    rows = []
    sa, sb = slice_(a), slice_(b)
    if sa.empty or sb.empty:
        raise KpiError("One of the two periods contains no records.")
    measures = [("Records", lambda s: float(len(s)))]
    for role, label, fn in (
        ("revenue", "Revenue", "sum"), ("profit", "Profit", "sum"), ("cost", "Cost", "sum"),
        ("quantity", "Quantity", "sum"), ("discount", "Average discount", "mean"),
    ):
        if p.has[role]:
            measures.append((label, (lambda s, r=role, f=fn: float(getattr(s[f"_{r}"], f)()))))
    for label, fn in measures:
        va, vb = fn(sa), fn(sb)
        rows.append({"KPI": label, "Period A": va, "Period B": vb, "Change %": pct_change(vb, va)})
    if p.has["revenue"] and p.has["profit"]:
        ma = 100 * sa["_profit"].sum() / sa["_revenue"].sum()
        mb = 100 * sb["_profit"].sum() / sb["_revenue"].sum()
        rows.append({"KPI": "Profit margin %", "Period A": ma, "Period B": mb, "Change %": mb - ma})
    return pd.DataFrame(rows)


def biggest_monthly_drops(m: pd.DataFrame, column: str, n: int = 3) -> pd.DataFrame:
    """Largest month-over-month % falls in a column, complete months only. Descriptive, not a diagnosis."""
    full = m[~m["partial"]][["month", column]].copy()
    full["change_pct"] = full[column].pct_change() * 100
    return full.dropna().nsmallest(n, "change_pct")
