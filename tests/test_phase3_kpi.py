from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from core.demo_data import make_demo_dataset
from core.kpi import KpiError, biggest_monthly_drops, breakdown, compare_periods, headline, monthly_kpis, pct_change, prepare
from core.preprocessing import CleaningOptions, clean_dataframe

ROLES = {"date": "order_date", "revenue": "revenue", "profit": "profit", "cost": "cost", "quantity": "quantity", "discount": "discount"}


@pytest.fixture(scope="module")
def clean():
    df, _ = clean_dataframe(make_demo_dataset(), CleaningOptions(date_columns=["order_date"], fill_numeric="median"))
    return df


def test_monthly_totals_match_raw_sums(clean):
    m = monthly_kpis(prepare(clean, ROLES))
    assert m["revenue"].sum() == pytest.approx(clean["revenue"].sum())
    assert m["profit"].sum() == pytest.approx(clean["profit"].sum())
    assert m["records"].sum() == len(clean)
    row = m.iloc[3]
    assert row["margin_pct"] == pytest.approx(100 * row["profit"] / row["revenue"])


def test_partial_last_month_flagged_and_excluded_from_headline(clean):
    m = monthly_kpis(prepare(clean, ROLES))
    assert m["partial"].iloc[-1]                      # demo ends 21 Dec
    h = headline(m)
    assert h["current"]["month"] == m["month"].iloc[-2]
    assert h["year_ago"] is not None and h["previous"] is not None


def test_planted_failure_visible_in_data(clean):
    m = monthly_kpis(prepare(clean, ROLES))
    before = m[(m["month"] < "2023-07-01")]["margin_pct"].mean()
    after = m[(m["month"] >= "2023-07-01") & ~m["partial"]]["margin_pct"].mean()
    assert after < before - 5


def test_profit_derived_when_not_mapped(clean):
    roles = {**ROLES, "profit": None}
    p = prepare(clean, roles)
    assert p.profit_derived
    assert p.df["_profit"].sum() == pytest.approx((clean["revenue"] - clean["cost"]).sum())


def test_errors_are_readable():
    df = pd.DataFrame({"d": ["2023-01-01"], "r": [1.0]})
    with pytest.raises(KpiError):
        prepare(df, {"date": "d", "revenue": "r"})            # date not converted
    with pytest.raises(KpiError):
        prepare(df, {})


def test_breakdown_shares_sum_to_100(clean):
    b = breakdown(prepare(clean, ROLES), "category")
    assert b["revenue_share_pct"].sum() == pytest.approx(100)
    assert b["revenue"].sum() == pytest.approx(clean["revenue"].sum())


def test_compare_periods(clean):
    p = prepare(clean, ROLES)
    t = compare_periods(p, (pd.Timestamp("2022-01-01"), pd.Timestamp("2022-12-31")), (pd.Timestamp("2023-07-01"), pd.Timestamp("2023-12-31")))
    margin = t.set_index("KPI").loc["Profit margin %"]
    assert margin["Change %"] < 0
    with pytest.raises(KpiError):
        compare_periods(p, (pd.Timestamp("1990-01-01"), pd.Timestamp("1990-02-01")), (pd.Timestamp("2023-07-01"), pd.Timestamp("2023-12-31")))


def test_pct_change_edge_cases():
    assert pct_change(110, 100) == pytest.approx(10)
    assert pct_change(5, 0) is None and pct_change(np.nan, 3) is None


def test_biggest_drops_returns_negative(clean):
    d = biggest_monthly_drops(monthly_kpis(prepare(clean, ROLES)), "profit")
    assert (d["change_pct"] < 0).all()


def test_dashboard_page_flow():
    root = Path(__file__).resolve().parents[1] / "pages"
    at = AppTest.from_file(str(root / "2_Business_Dashboard.py"), default_timeout=60).run()
    assert any("Data Explorer" in i.value for i in at.info)      # no dataset yet
    ex = AppTest.from_file(str(root / "1_Data_Explorer.py"), default_timeout=60).run()
    ex.button[0].click().run()
    [b for b in ex.button if b.label.startswith("Apply")][0].click().run()
    at = AppTest.from_file(str(root / "2_Business_Dashboard.py"), default_timeout=60)
    at.session_state["clean_df"] = ex.session_state["clean_df"]
    at.session_state["column_roles"] = ex.session_state["column_roles"]
    at.session_state["dataset_name"] = "SYNTHETIC demo data"
    at.run()
    assert not at.exception, at.exception
    assert any(m.label == "Revenue" for m in at.metric)
