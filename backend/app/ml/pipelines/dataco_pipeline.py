from __future__ import annotations

import numpy as np
import pandas as pd

from app.utils.geo import haversine_km


DATACO_FEATURE_COLUMNS = [
    "distance_km",
    "processing_time_hours",
    "scheduled_days",
    "shipping_mode_code",
    "carrier_code",
    "order_priority_code",
    "destination_region_code",
    "is_cross_region",
    "processing_to_schedule_ratio",
]


def normalize_dataco_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and normalize DataCo Smart Supply Chain or custom shipment CSV datasets."""
    work = df.copy()
    work.columns = [str(c).strip() for c in work.columns]

    column_aliases = {
        "Order Id": "order_number",
        "order_id": "order_number",
        "Shipping Mode": "shipping_mode",
        "Days for shipping (real)": "actual_days",
        "Days for shipment (scheduled)": "scheduled_days",
        "Order Region": "destination_region",
        "Order Country": "destination_country",
        "Order City": "destination_city",
        "Latitude": "destination_lat",
        "Longitude": "destination_lng",
        "Late_delivery_risk": "late_delivery_risk",
        "Carrier": "carrier",
        "Order Priority": "order_priority",
        "Processing Time": "processing_time_hours",
        "order date (DateOrders)": "order_date",
        "shipping date (DateOrders)": "shipped_at",
    }
    for src, dst in column_aliases.items():
        if src in work.columns and dst not in work.columns:
            work.rename(columns={src: dst}, inplace=True)

    defaults = {
        "carrier": "DHL Global",
        "shipping_mode": "Standard Class",
        "order_priority": "Medium",
        "destination_region": "North America",
        "destination_country": "United States",
        "destination_city": "Atlanta",
        "origin_lat": 41.8781,
        "origin_lng": -87.6298,
        "destination_lat": 33.7490,
        "destination_lng": -84.3880,
        "processing_time_hours": 18.0,
        "scheduled_days": 4.0,
        "warehouse_code": "WH-ORD",
    }
    for col, val in defaults.items():
        if col not in work.columns:
            work[col] = val

    if "tracking_number" in work.columns:
        work = work.drop_duplicates(subset=["tracking_number"], keep="last")
    elif "order_number" in work.columns:
        work = work.drop_duplicates(subset=["order_number"], keep="last")

    numeric_cols = [
        "origin_lat",
        "origin_lng",
        "destination_lat",
        "destination_lng",
        "processing_time_hours",
        "scheduled_days",
        "actual_days",
        "distance_km",
    ]
    for col in numeric_cols:
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")

    work["origin_lat"] = work["origin_lat"].fillna(41.8781)
    work["origin_lng"] = work["origin_lng"].fillna(-87.6298)
    work["destination_lat"] = work["destination_lat"].fillna(33.7490)
    work["destination_lng"] = work["destination_lng"].fillna(-84.3880)
    work["processing_time_hours"] = work["processing_time_hours"].fillna(work["processing_time_hours"].median()).clip(1.0, 168.0)
    work["scheduled_days"] = work["scheduled_days"].fillna(4.0).clip(0.5, 45.0)

    if "distance_km" not in work.columns or work["distance_km"].isna().any():
        work["distance_km"] = [
            haversine_km(olat, olng, dlat, dlng)
            for olat, olng, dlat, dlng in zip(
                work["origin_lat"], work["origin_lng"], work["destination_lat"], work["destination_lng"]
            )
        ]

    if "late_delivery_risk" not in work.columns:
        if "actual_days" in work.columns:
            work["late_delivery_risk"] = (work["actual_days"].fillna(work["scheduled_days"]) > work["scheduled_days"]).astype(int)
        else:
            work["late_delivery_risk"] = 0
    else:
        work["late_delivery_risk"] = pd.to_numeric(work["late_delivery_risk"], errors="coerce").fillna(0).clip(0, 1).astype(int)

    for cat_col in ["shipping_mode", "carrier", "order_priority", "destination_region", "warehouse_code"]:
        work[cat_col] = work[cat_col].fillna("Unknown").astype(str).str.strip()

    return work.reset_index(drop=True)


def engineer_dataco_features(
    df: pd.DataFrame,
    encoders: dict[str, dict[str, int]] | None = None,
) -> tuple[pd.DataFrame, dict[str, dict[str, int]]]:
    """Encode shipment attributes and engineer logistics risk features."""
    work = normalize_dataco_dataframe(df)

    if encoders is None:
        encoders = {
            "shipping_mode": {k: i for i, k in enumerate(sorted(work["shipping_mode"].unique()))},
            "carrier": {k: i for i, k in enumerate(sorted(work["carrier"].unique()))},
            "order_priority": {"Critical": 3, "High": 2, "Medium": 1, "Low": 0},
            "destination_region": {k: i for i, k in enumerate(sorted(work["destination_region"].unique()))},
        }

    wh_region_lookup = {
        "WH-ORD": "North America",
        "WH-EWR": "North America",
        "WH-DFW": "North America",
        "WH-RTM": "Europe",
        "WH-SIN": "APAC",
    }
    origin_regions = work["warehouse_code"].map(wh_region_lookup).fillna("North America")

    work["shipping_mode_code"] = work["shipping_mode"].map(encoders["shipping_mode"]).fillna(0).astype(int)
    work["carrier_code"] = work["carrier"].map(encoders["carrier"]).fillna(0).astype(int)
    work["order_priority_code"] = work["order_priority"].map(encoders["order_priority"]).fillna(1).astype(int)
    work["destination_region_code"] = work["destination_region"].map(encoders["destination_region"]).fillna(0).astype(int)
    work["is_cross_region"] = (origin_regions != work["destination_region"]).astype(int)
    work["processing_to_schedule_ratio"] = np.round(
        (work["processing_time_hours"] / 24.0) / np.maximum(work["scheduled_days"], 0.5),
        4,
    )

    return work, encoders
