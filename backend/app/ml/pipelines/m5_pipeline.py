from __future__ import annotations

import numpy as np
import pandas as pd


M5_FEATURE_COLUMNS = [
    "day_of_week",
    "day_of_month",
    "month",
    "quarter",
    "week_of_year",
    "is_weekend",
    "sin_dow",
    "cos_dow",
    "sin_month",
    "cos_month",
    "promo_active",
    "is_holiday",
    "sell_price",
    "lag_1",
    "lag_7",
    "lag_14",
    "lag_28",
    "roll_mean_7",
    "roll_mean_14",
    "roll_mean_28",
    "roll_std_7",
    "product_code",
    "warehouse_code_id",
    "category_code_id",
]


def normalize_m5_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and normalize either wide Kaggle M5 format (d_1..d_n) or long demand CSV."""
    work = df.copy()
    work.columns = [str(c).strip() for c in work.columns]

    # Detect wide M5 format with d_1, d_2, ... columns
    day_cols = [c for c in work.columns if c.startswith("d_") and c[2:].isdigit()]
    if day_cols:
        id_cols = [c for c in ["item_id", "dept_id", "cat_id", "store_id", "state_id"] if c in work.columns]
        work = work.melt(id_vars=id_cols, value_vars=day_cols, var_name="d_col", value_name="units_sold")
        day_nums = work["d_col"].str.slice(2).astype(int)
        base_date = pd.Timestamp("2025-01-01")
        work["record_date"] = base_date + pd.to_timedelta(day_nums - 1, unit="D")
        work = work.rename(
            columns={
                "item_id": "sku",
                "store_id": "warehouse_code",
                "cat_id": "category_code",
                "dept_id": "category_code",
            }
        )

    rename_map = {
        "date": "record_date",
        "Date": "record_date",
        "item_id": "sku",
        "product_id": "sku",
        "store_id": "warehouse_code",
        "warehouse": "warehouse_code",
        "sales": "units_sold",
        "demand": "units_sold",
        "quantity": "units_sold",
        "price": "sell_price",
        "category": "category_code",
        "dept_id": "category_code",
        "event_name_1": "event_name",
    }
    for src, dst in rename_map.items():
        if src in work.columns and dst not in work.columns:
            work = work.rename(columns={src: dst})

    required = {"record_date", "sku", "units_sold"}
    missing = required - set(work.columns)
    if missing:
        raise ValueError(f"Demand dataset missing required columns: {sorted(missing)}")

    if "warehouse_code" not in work.columns:
        work["warehouse_code"] = "WH-ORD"
    if "category_code" not in work.columns:
        work["category_code"] = "GENERAL"
    if "sell_price" not in work.columns:
        work["sell_price"] = 100.0
    if "promo_active" not in work.columns:
        work["promo_active"] = 0
    if "is_holiday" not in work.columns:
        if "event_name" in work.columns:
            work["is_holiday"] = work["event_name"].notna().astype(int)
        else:
            work["is_holiday"] = 0

    work["record_date"] = pd.to_datetime(work["record_date"], errors="coerce")
    work = work.dropna(subset=["record_date", "sku"])
    work["sku"] = work["sku"].astype(str).str.strip()
    work["warehouse_code"] = work["warehouse_code"].astype(str).str.strip()
    work["category_code"] = work["category_code"].astype(str).str.strip()

    work["units_sold"] = pd.to_numeric(work["units_sold"], errors="coerce")
    work["sell_price"] = pd.to_numeric(work["sell_price"], errors="coerce")
    work["promo_active"] = pd.to_numeric(work["promo_active"], errors="coerce").fillna(0).clip(0, 1).astype(int)
    work["is_holiday"] = pd.to_numeric(work["is_holiday"], errors="coerce").fillna(0).clip(0, 1).astype(int)

    # Deduplicate on (sku, warehouse_code, record_date)
    work = work.drop_duplicates(subset=["sku", "warehouse_code", "record_date"], keep="last")
    work = work.sort_values(["sku", "warehouse_code", "record_date"]).reset_index(drop=True)

    # Missing value imputation + outlier capping per series
    work["sell_price"] = work.groupby("sku")["sell_price"].transform(lambda s: s.ffill().bfill().fillna(s.median() if not s.dropna().empty else 100.0))
    work["units_sold"] = work.groupby(["sku", "warehouse_code"])["units_sold"].transform(
        lambda s: s.interpolate(method="linear").ffill().bfill().fillna(0.0)
    )
    q99 = work["units_sold"].quantile(0.995)
    if pd.notna(q99) and q99 > 0:
        work["units_sold"] = work["units_sold"].clip(lower=0.0, upper=float(q99 * 1.25))

    if "revenue" not in work.columns:
        work["revenue"] = (work["units_sold"] * work["sell_price"]).round(2)

    return work


def engineer_m5_features(
    df: pd.DataFrame,
    sku_map: dict[str, int] | None = None,
    wh_map: dict[str, int] | None = None,
    cat_map: dict[str, int] | None = None,
) -> tuple[pd.DataFrame, dict[str, dict[str, int]]]:
    """Generate calendar, cyclical, lag, rolling, and encoded features for demand forecasting."""
    work = normalize_m5_dataframe(df)

    if sku_map is None:
        sku_map = {k: i for i, k in enumerate(sorted(work["sku"].unique()))}
    if wh_map is None:
        wh_map = {k: i for i, k in enumerate(sorted(work["warehouse_code"].unique()))}
    if cat_map is None:
        cat_map = {k: i for i, k in enumerate(sorted(work["category_code"].unique()))}

    work["day_of_week"] = work["record_date"].dt.day_of_week
    work["day_of_month"] = work["record_date"].dt.day
    work["month"] = work["record_date"].dt.month
    work["quarter"] = work["record_date"].dt.quarter
    work["week_of_year"] = work["record_date"].dt.isocalendar().week.astype(int)
    work["is_weekend"] = (work["day_of_week"] >= 5).astype(int)

    work["sin_dow"] = np.sin(2 * np.pi * work["day_of_week"] / 7.0)
    work["cos_dow"] = np.cos(2 * np.pi * work["day_of_week"] / 7.0)
    work["sin_month"] = np.sin(2 * np.pi * work["month"] / 12.0)
    work["cos_month"] = np.cos(2 * np.pi * work["month"] / 12.0)

    grp = work.groupby(["sku", "warehouse_code"])["units_sold"]
    work["lag_1"] = grp.shift(1)
    work["lag_7"] = grp.shift(7)
    work["lag_14"] = grp.shift(14)
    work["lag_28"] = grp.shift(28)

    work["roll_mean_7"] = grp.transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    work["roll_mean_14"] = grp.transform(lambda s: s.shift(1).rolling(14, min_periods=1).mean())
    work["roll_mean_28"] = grp.transform(lambda s: s.shift(1).rolling(28, min_periods=1).mean())
    work["roll_std_7"] = grp.transform(lambda s: s.shift(1).rolling(7, min_periods=1).std()).fillna(0.0)

    # Backfill initial lag gaps cleanly using series expanding mean
    for lag_col in ["lag_1", "lag_7", "lag_14", "lag_28"]:
        work[lag_col] = work[lag_col].fillna(work["roll_mean_7"]).fillna(work["units_sold"])
    for roll_col in ["roll_mean_7", "roll_mean_14", "roll_mean_28"]:
        work[roll_col] = work[roll_col].fillna(work["units_sold"])

    work["product_code"] = work["sku"].map(sku_map).fillna(-1).astype(int)
    work["warehouse_code_id"] = work["warehouse_code"].map(wh_map).fillna(-1).astype(int)
    work["category_code_id"] = work["category_code"].map(cat_map).fillna(-1).astype(int)

    encoders = {"sku_map": sku_map, "wh_map": wh_map, "cat_map": cat_map}
    return work, encoders
