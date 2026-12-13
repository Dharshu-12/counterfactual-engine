"""Data-quality checks and a transparent readiness score.

The score is a simple rule-based heuristic (starts at 100, fixed penalties per
finding). It tells you how ready the data is for the later phases; it is not a
statistical guarantee. Every penalty is listed so nothing is hidden.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

PENALTY = {"fail": 15, "warn": 5}


@dataclass
class Finding:
    check: str
    severity: str      # "fail" | "warn" | "info"
    detail: str

    @property
    def penalty(self) -> int:
        return PENALTY.get(self.severity, 0)


def _iqr_outliers(s: pd.Series) -> int:
    s = s.dropna()
    if len(s) < 20:
        return 0
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    if iqr == 0:
        return 0
    return int(((s < q1 - 3 * iqr) | (s > q3 + 3 * iqr)).sum())   # 3*IQR = extreme only


def run_quality_checks(df: pd.DataFrame, roles: dict[str, str | None]) -> list[Finding]:
    f: list[Finding] = []
    n = len(df)
    if n < 200:
        f.append(Finding("Row count", "warn", f"Only {n} rows; models and causal estimates will be unstable."))

    # --- missing values
    for col in df.columns:
        pct = 100 * df[col].isna().mean()
        if pct > 50:
            f.append(Finding("Missing values", "fail", f"'{col}' is {pct:.0f}% empty."))
        elif pct > 20:
            f.append(Finding("Missing values", "warn", f"'{col}' is {pct:.0f}% empty."))

    # --- constant columns carry no information
    for col in df.columns:
        if df[col].nunique(dropna=True) <= 1:
            f.append(Finding("Constant column", "warn", f"'{col}' has a single value and cannot explain anything."))

    # --- numbers stored as text
    for col in df.select_dtypes(include=["object", "string"]).columns:
        sample = df[col].dropna().astype(str).head(500)
        if len(sample) and pd.to_numeric(sample, errors="coerce").notna().mean() > 0.9:
            f.append(Finding("Type problem", "warn", f"'{col}' looks numeric but is stored as text."))

    # --- extreme outliers (reported, never silently removed)
    for col in df.select_dtypes(include="number").columns:
        k = _iqr_outliers(df[col])
        if k and k / n > 0.01:
            f.append(Finding("Extreme outliers", "warn", f"'{col}': {k} values ({100 * k / n:.1f}%) beyond 3x IQR."))
        elif k:
            f.append(Finding("Extreme outliers", "info", f"'{col}': {k} value(s) beyond 3x IQR."))

    # --- impossible values in mapped columns
    for role in ("revenue", "quantity", "cost"):
        col = roles.get(role)
        if col and col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
            neg = int((df[col] < 0).sum())
            if neg:
                f.append(Finding("Negative values", "warn", f"'{col}' ({role}) has {neg} negative value(s); check for returns or errors."))

    # --- required role mapping
    if not roles.get("date"):
        f.append(Finding("Column mapping", "fail", "No date column mapped; the timeline phases need one."))
    if not (roles.get("revenue") or roles.get("profit")):
        f.append(Finding("Column mapping", "fail", "Neither revenue nor profit is mapped; KPI analysis needs at least one."))
    for role in ("revenue", "profit", "cost", "quantity", "discount"):
        col = roles.get(role)
        if col and col in df.columns and not pd.api.types.is_numeric_dtype(df[col]):
            f.append(Finding("Column mapping", "fail", f"'{col}' is mapped as {role} but is not numeric."))

    # --- date coverage
    dcol = roles.get("date")
    if dcol and dcol in df.columns:
        if not pd.api.types.is_datetime64_any_dtype(df[dcol]):
            f.append(Finding("Date column", "fail", f"'{dcol}' is not a date type; convert it in the cleaning form."))
        else:
            d = df[dcol].dropna()
            if d.empty:
                f.append(Finding("Date column", "fail", f"'{dcol}' has no valid dates."))
            else:
                months = d.dt.to_period("M")
                full = pd.period_range(months.min(), months.max(), freq="M")
                missing = len(full) - months.nunique()
                f.append(Finding("Date coverage", "info", f"{d.min().date()} to {d.max().date()} ({len(full)} months)."))
                if len(full) < 12:
                    f.append(Finding("Date coverage", "warn", f"Only {len(full)} months of history; trends and breaks are hard to detect."))
                if missing:
                    f.append(Finding("Date gaps", "warn", f"{missing} calendar month(s) have no records."))

    remaining_dups = int(df.duplicated().sum())
    if remaining_dups:
        f.append(Finding("Duplicates", "warn", f"{remaining_dups} exact duplicate rows remain."))
    return f


def readiness_score(findings: list[Finding]) -> int:
    return max(0, 100 - sum(x.penalty for x in findings))


def readiness_label(score: int) -> str:
    if score >= 85:
        return "Ready"
    if score >= 60:
        return "Usable with caution"
    return "Needs work"
