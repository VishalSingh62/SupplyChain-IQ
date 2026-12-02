from __future__ import annotations

import numpy as np
import pandas as pd


INVENTORY_FEATURE_COLUMNS = [
    "quantity_on_hand",
    "quantity_on_order",
    "avg_daily_demand",
    "demand_std",
    "lead_time_days",
    "reorder_level",
    "safety_stock",
    "days_of_supply",
    "demand_cv",
    "lead_time_demand",
    "stock_to_rop_ratio",
    "effective_coverage_days",
]


def engineer_inventory_features(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and compute inventory shortage prediction features."""
    work = df.copy()
    numeric_cols = [
        "quantity_on_hand",
        "quantity_reserved",
        "quantity_on_order",
        "avg_daily_demand",
        "demand_std",
        "lead_time_days",
        "reorder_level",
        "safety_stock",
    ]
    for col in numeric_cols:
        if col not in work.columns:
            work[col] = 0.0
        work[col] = pd.to_numeric(work[col], errors="coerce").fillna(0.0).clip(lower=0.0)

    safe_demand = np.maximum(work["avg_daily_demand"], 0.25)
    available = np.maximum(work["quantity_on_hand"] - work["quantity_reserved"], 0.0)

    work["days_of_supply"] = np.round(available / safe_demand, 2)
    work["demand_cv"] = np.round(work["demand_std"] / safe_demand, 4)
    work["lead_time_demand"] = np.round(safe_demand * np.maximum(work["lead_time_days"], 1.0), 2)
    work["stock_to_rop_ratio"] = np.round(available / np.maximum(work["reorder_level"], 1.0), 4)
    work["effective_coverage_days"] = np.round((available + work["quantity_on_order"] * 0.65) / safe_demand, 2)
    return work
