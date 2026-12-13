"""Read uploaded files into DataFrames and describe them.

No business numbers are invented here: everything is computed from the file.
"""
from __future__ import annotations

import io
from typing import BinaryIO

import pandas as pd

SUPPORTED_EXTENSIONS = (".csv", ".xlsx")
_CSV_ENCODINGS = ("utf-8", "utf-8-sig", "latin-1")  # Superstore, for example, is latin-1


class DataLoadError(Exception):
    """Raised with a message that is safe to show to the user."""


def load_table(file_obj: BinaryIO | bytes, filename: str) -> pd.DataFrame:
    """Load a CSV or XLSX file. Raises DataLoadError with a readable message."""
    name = filename.lower()
    if not name.endswith(SUPPORTED_EXTENSIONS):
        raise DataLoadError(f"Unsupported file type. Please upload one of: {', '.join(SUPPORTED_EXTENSIONS)}")

    raw = file_obj if isinstance(file_obj, bytes) else file_obj.read()
    if not raw:
        raise DataLoadError("The file is empty.")

    try:
        if name.endswith(".csv"):
            df = _read_csv(raw)
        else:
            df = pd.read_excel(io.BytesIO(raw), engine="openpyxl")
    except DataLoadError:
        raise
    except Exception as exc:  # parser errors vary a lot; report them plainly
        raise DataLoadError(f"Could not read the file: {exc}") from exc

    if df.shape[0] == 0 or df.shape[1] == 0:
        raise DataLoadError("The file has no rows or no columns.")
    if df.shape[1] < 2:
        raise DataLoadError("Only one column was found. Check the delimiter or the sheet.")
    return df


def _read_csv(raw: bytes) -> pd.DataFrame:
    last_error: Exception | None = None
    for enc in _CSV_ENCODINGS:
        try:
            # sep=None lets pandas sniff commas, semicolons and tabs.
            return pd.read_csv(io.BytesIO(raw), encoding=enc, sep=None, engine="python")
        except UnicodeDecodeError as exc:
            last_error = exc
    raise DataLoadError(f"Could not decode the CSV with common encodings: {last_error}")


def profile_columns(df: pd.DataFrame) -> pd.DataFrame:
    """One row per column: type, missing values, distinct values, an example."""
    rows = []
    n = len(df)
    for col in df.columns:
        s = df[col]
        non_null = s.dropna()
        rows.append(
            {
                "column": col,
                "type": str(s.dtype),
                "missing": int(s.isna().sum()),
                "missing_%": round(100 * s.isna().sum() / n, 2) if n else 0.0,
                "distinct": int(s.nunique(dropna=True)),
                "example": str(non_null.iloc[0]) if len(non_null) else "",
            }
        )
    return pd.DataFrame(rows)


def guess_date_columns(df: pd.DataFrame, min_parse_rate: float = 0.9) -> list[str]:
    """Text columns where at least `min_parse_rate` of non-empty values parse as dates."""
    found = []
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_datetime64_any_dtype(s):
            found.append(col)
        elif pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s):
            sample = s.dropna().astype(str).head(500)
            if sample.empty or sample.str.fullmatch(r"-?\d+(\.\d+)?").mean() > 0.5:
                continue  # plain numbers are not dates
            parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
            if parsed.notna().mean() >= min_parse_rate:
                found.append(col)
    return found


# Name hints used only to PRE-SELECT a column in the mapping form. The user confirms.
ROLE_HINTS = {
    "date": ("date", "month", "time", "day", "period"),
    "revenue": ("revenue", "sales", "turnover", "income"),
    "profit": ("profit", "margin", "earnings"),
    "cost": ("cost", "expense", "cogs"),
    "quantity": ("quantity", "qty", "units", "orders"),
    "discount": ("discount", "promo"),
    "category": ("category", "segment", "product", "region", "store", "channel"),
    "customer": ("customer", "client", "user"),
}


def suggest_role_columns(df: pd.DataFrame) -> dict[str, str | None]:
    """First column whose lower-cased name contains a hint word, per business role."""
    out: dict[str, str | None] = {}
    for role, hints in ROLE_HINTS.items():
        out[role] = next((c for c in df.columns if any(h in str(c).lower() for h in hints)), None)
    return out
