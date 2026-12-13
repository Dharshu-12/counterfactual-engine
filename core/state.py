"""Shared dataset state, so every page sees the same data."""
from __future__ import annotations

import pandas as pd
import streamlit as st

_KEYS = ("raw_df", "clean_df", "dataset_name", "clean_log", "column_roles")


def set_dataset(raw: pd.DataFrame, name: str) -> None:
    st.session_state["raw_df"] = raw
    st.session_state["dataset_name"] = name
    st.session_state.pop("clean_df", None)
    st.session_state.pop("clean_log", None)
    st.session_state.pop("column_roles", None)


def set_clean(clean: pd.DataFrame, log: list[str], roles: dict[str, str | None]) -> None:
    st.session_state["clean_df"] = clean
    st.session_state["clean_log"] = log
    st.session_state["column_roles"] = roles


def get_raw() -> pd.DataFrame | None:
    return st.session_state.get("raw_df")


def get_clean() -> pd.DataFrame | None:
    return st.session_state.get("clean_df")


def get_name() -> str | None:
    return st.session_state.get("dataset_name")


def get_roles() -> dict[str, str | None]:
    return st.session_state.get("column_roles", {})


def clear_all() -> None:
    for k in _KEYS:
        st.session_state.pop(k, None)
