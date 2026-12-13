import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from core.data_loader import DataLoadError, guess_date_columns, load_table, profile_columns, suggest_role_columns
from core.demo_data import make_demo_dataset
from core.preprocessing import CleaningOptions, clean_dataframe


def test_load_csv_latin1_and_semicolon():
    raw = "Name;Sales\nJosé;10\nMüller;20\n".encode("latin-1")
    df = load_table(raw, "x.csv")
    assert list(df.columns) == ["Name", "Sales"] and len(df) == 2


def test_load_xlsx_roundtrip():
    buf = io.BytesIO()
    pd.DataFrame({"a": [1, 2], "b": [3, 4]}).to_excel(buf, index=False)
    assert load_table(buf.getvalue(), "x.xlsx").shape == (2, 2)


@pytest.mark.parametrize("data,name", [(b"", "a.csv"), (b"a,b\n", "a.csv"), (b"x", "a.txt")])
def test_bad_files_raise(data, name):
    with pytest.raises(DataLoadError):
        load_table(data, name)


def test_profile_counts_missing():
    df = pd.DataFrame({"a": [1, None, 3], "b": ["x", "y", "y"]})
    p = profile_columns(df).set_index("column")
    assert p.loc["a", "missing"] == 1 and p.loc["b", "distinct"] == 2


def test_date_detection_ignores_plain_numbers():
    df = pd.DataFrame({"d": ["2023-01-05", "2023-02-07", "2023-03-09"], "n": ["1", "2", "3"]})
    assert guess_date_columns(df) == ["d"]


def test_cleaning_reports_exact_changes_and_keeps_input():
    df = make_demo_dataset()
    before = df.copy()
    out, log = clean_dataframe(df, CleaningOptions(date_columns=["order_date"], fill_numeric="median"))
    assert len(out) == len(df) - 25            # 25 planted duplicates
    assert out["discount"].isna().sum() == 0   # 30 holes filled
    assert pd.api.types.is_datetime64_any_dtype(out["order_date"])
    assert any("25 exact duplicate" in line for line in log)
    pd.testing.assert_frame_equal(df, before)   # input untouched


def test_demo_data_planted_effect_is_real():
    df = make_demo_dataset()
    d = pd.to_datetime(df["order_date"])
    assert df.loc[d >= "2023-07-01", "profit"].mean() < df.loc[d < "2023-07-01", "profit"].mean()
    assert df.loc[d >= "2023-07-01", "discount"].mean() > df.loc[d < "2023-07-01", "discount"].mean()


def test_role_suggestion():
    r = suggest_role_columns(make_demo_dataset())
    assert r["date"] == "order_date" and r["profit"] == "profit"


def test_data_explorer_demo_flow():
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "pages" / "1_Data_Explorer.py"), default_timeout=30).run()
    assert not at.exception
    at.button[0].click().run()                      # load synthetic demo
    assert not at.exception
    assert any("SYNTHETIC" in w.value for w in at.warning)
    assert at.dataframe  # preview and profile tables are shown
    at.button[-1].click().run()                     # remove dataset from session
    assert not at.exception
    assert any("Upload a file" in i.value for i in at.info)


def test_apply_cleaning_button_end_to_end():
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "pages" / "1_Data_Explorer.py"), default_timeout=30).run()
    at.button[0].click().run()
    [b for b in at.button if b.label.startswith("Apply")][0].click().run()
    assert not at.exception
    assert any("Cleaned dataset ready" in s.value for s in at.success)
