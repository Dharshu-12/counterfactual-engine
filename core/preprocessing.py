"""Transparent data cleaning. Every change is counted and reported."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass
class CleaningOptions:
    drop_empty: bool = True
    drop_duplicates: bool = True
    parse_dates: bool = True
    date_columns: list[str] = field(default_factory=list)
    fill_numeric: str = "none"       # "none" | "median" | "zero"
    fill_text: bool = False          # fill missing text with "Unknown"


def clean_dataframe(df: pd.DataFrame, opts: CleaningOptions) -> tuple[pd.DataFrame, list[str]]:
    """Return (cleaned copy, human-readable list of what changed). Input is never modified."""
    out = df.copy()
    log: list[str] = []

    renamed = {c: str(c).strip() for c in out.columns if str(c) != str(c).strip()}
    if renamed:
        out = out.rename(columns=renamed)
        log.append(f"Trimmed whitespace in {len(renamed)} column name(s).")

    if opts.drop_empty:
        before_r, before_c = out.shape
        out = out.dropna(axis=0, how="all").dropna(axis=1, how="all")
        dr, dc = before_r - out.shape[0], before_c - out.shape[1]
        if dr or dc:
            log.append(f"Dropped {dr} completely empty row(s) and {dc} completely empty column(s).")

    if opts.drop_duplicates:
        n = int(out.duplicated().sum())
        if n:
            out = out.drop_duplicates().reset_index(drop=True)
            log.append(f"Removed {n} exact duplicate row(s).")

    if opts.parse_dates:
        for col in opts.date_columns:
            if col in out.columns:
                parsed = pd.to_datetime(out[col], errors="coerce", format="mixed")
                bad = int(parsed.isna().sum() - out[col].isna().sum())
                out[col] = parsed
                log.append(
                    f"Converted '{col}' to dates"
                    + (f" ({bad} value(s) could not be read and became empty)." if bad else ".")
                )

    num_cols = out.select_dtypes(include="number").columns
    if opts.fill_numeric != "none" and len(num_cols):
        missing = int(out[num_cols].isna().sum().sum())
        if missing:
            if opts.fill_numeric == "median":
                out[num_cols] = out[num_cols].fillna(out[num_cols].median())
            else:
                out[num_cols] = out[num_cols].fillna(0)
            log.append(f"Filled {missing} missing numeric value(s) using {opts.fill_numeric}.")

    if opts.fill_text:
        txt_cols = out.select_dtypes(include=["object", "string"]).columns
        missing = int(out[txt_cols].isna().sum().sum()) if len(txt_cols) else 0
        if missing:
            out[txt_cols] = out[txt_cols].fillna("Unknown")
            log.append(f"Filled {missing} missing text value(s) with 'Unknown'.")

    if not log:
        log.append("No changes were needed with the selected options.")
    return out, log
