"""SYNTHETIC demo data - clearly NOT real business data.

Purpose: let you test every page without downloading a dataset, and later
check whether our causal methods can recover a cause we planted ourselves.

Planted story (the "ground truth", known only because we wrote it):
  * From 2023-07 onward discounts become deeper (a promotion strategy change).
  * From 2023-07 onward unit cost rises by about 12% (a supplier change).
  * Both reduce profit; demand rises only slightly with discounts.
Random noise, a few missing values and a few duplicate rows are added on purpose.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRUTH_START = pd.Timestamp("2023-07-01")


def make_demo_dataset(seed: int = 42, n_rows: int = 6000) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.to_datetime("2022-01-01") + pd.to_timedelta(rng.integers(0, 24 * 30, n_rows), unit="D")
    region = rng.choice(["North", "South", "East", "West"], n_rows)
    category = rng.choice(["Electronics", "Furniture", "Office Supplies"], n_rows, p=[0.3, 0.25, 0.45])

    base_price = pd.Series(category).map({"Electronics": 300, "Furniture": 220, "Office Supplies": 40}).to_numpy()
    after = dates >= TRUTH_START
    discount = np.clip(rng.normal(0.08, 0.04, n_rows) + after * 0.14, 0, 0.6)
    unit_cost = base_price * 0.62 * (1 + after * 0.12) * rng.normal(1, 0.03, n_rows)
    quantity = np.maximum(1, rng.poisson(3 + 4 * discount, n_rows))
    revenue = base_price * (1 - discount) * quantity
    profit = revenue - unit_cost * quantity

    df = pd.DataFrame(
        {
            "order_date": dates.strftime("%Y-%m-%d"),
            "region": region,
            "category": category,
            "quantity": quantity,
            "discount": discount.round(3),
            "revenue": revenue.round(2),
            "cost": (unit_cost * quantity).round(2),
            "profit": profit.round(2),
        }
    )
    # Deliberate data-quality problems so the cleaning step has something to do.
    holes = rng.choice(n_rows, 60, replace=False)
    df.loc[holes[:30], "discount"] = np.nan
    df.loc[holes[30:], "region"] = np.nan
    df = pd.concat([df, df.sample(25, random_state=seed)], ignore_index=True)
    return df
