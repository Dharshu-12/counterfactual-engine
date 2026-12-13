from pathlib import Path

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from core.demo_data import make_demo_dataset
from core.preprocessing import CleaningOptions, clean_dataframe
from core.quality import readiness_label, readiness_score, run_quality_checks

ROLES = {"date": "order_date", "revenue": "revenue", "profit": "profit", "cost": "cost", "quantity": "quantity", "discount": "discount"}


def _clean_demo():
    df, _ = clean_dataframe(make_demo_dataset(), CleaningOptions(date_columns=["order_date"], fill_numeric="median"))
    return df


def test_clean_demo_is_ready():
    f = run_quality_checks(_clean_demo(), ROLES)
    assert not [x for x in f if x.severity == "fail"]
    assert readiness_score(f) >= 85


def test_uncleaned_demo_is_flagged():
    raw = make_demo_dataset()
    f = run_quality_checks(raw, ROLES)
    kinds = {x.check for x in f}
    assert "Date column" in kinds and "Duplicates" in kinds       # string dates + 25 dups
    assert readiness_score(f) < 85


def test_missing_mapping_and_negative_and_constant():
    df = pd.DataFrame({"a": np.arange(300), "const": 1, "rev": np.r_[-5, np.arange(299)].astype(float)})
    f = run_quality_checks(df, {"revenue": "rev"})
    checks = {(x.check, x.severity) for x in f}
    assert ("Column mapping", "fail") in checks
    assert ("Negative values", "warn") in checks
    assert ("Constant column", "warn") in checks


def test_numeric_text_and_outlier():
    vals = list(np.random.default_rng(0).normal(100, 5, 400)) + [10_000.0] * 10
    df = pd.DataFrame({"x": vals, "t": [str(i) for i in range(410)]})
    f = run_quality_checks(df, {})
    assert any(x.check == "Type problem" for x in f)
    assert any(x.check == "Extreme outliers" and "'x'" in x.detail for x in f)


def test_score_bounds_and_labels():
    assert readiness_label(90) == "Ready" and readiness_label(70) != "Ready" and readiness_label(10) == "Needs work"
    assert readiness_score([]) == 100


def test_page_shows_readiness():
    page = str(Path(__file__).resolve().parents[1] / "pages" / "1_Data_Explorer.py")
    at = AppTest.from_file(page, default_timeout=30).run()
    at.button[0].click().run()
    [b for b in at.button if b.label.startswith("Apply")][0].click().run()
    assert not at.exception
    assert any(m.label == "Readiness score" for m in at.metric)
