from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap


HUMAN_FEATURE_LABELS = {
    "day_of_week": "Day of Week",
    "day_of_month": "Day of Month",
    "month": "Month Seasonality",
    "quarter": "Quarter",
    "week_of_year": "Week of Year",
    "is_weekend": "Weekend Pattern",
    "sin_dow": "Weekly Cycle (Sin)",
    "cos_dow": "Weekly Cycle (Cos)",
    "sin_month": "Annual Cycle (Sin)",
    "cos_month": "Annual Cycle (Cos)",
    "promo_active": "Promotional Campaign",
    "is_holiday": "Holiday Indicator",
    "sell_price": "Unit Selling Price",
    "lag_1": "Prior Day Demand (t-1)",
    "lag_7": "Prior Week Demand (t-7)",
    "lag_14": "2-Week Lag Demand (t-14)",
    "lag_28": "4-Week Lag Demand (t-28)",
    "roll_mean_7": "7-Day Rolling Avg Demand",
    "roll_mean_14": "14-Day Rolling Avg Demand",
    "roll_mean_28": "28-Day Rolling Avg Demand",
    "roll_std_7": "7-Day Demand Volatility",
    "product_code": "Product Identity",
    "warehouse_code_id": "Warehouse Hub",
    "category_code_id": "Product Category",
    "quantity_on_hand": "Current Stock On Hand",
    "quantity_on_order": "Incoming Stock On Order",
    "avg_daily_demand": "Average Daily Demand",
    "demand_std": "Demand Variability (Std)",
    "lead_time_days": "Supplier Lead Time (Days)",
    "reorder_level": "Reorder Point Threshold",
    "safety_stock": "Safety Stock Buffer",
    "days_of_supply": "Days of Inventory Supply",
    "demand_cv": "Demand Coefficient of Variation",
    "lead_time_demand": "Lead-Time Demand Exposure",
    "stock_to_rop_ratio": "Stock-to-Reorder Ratio",
    "effective_coverage_days": "Effective Stock Coverage",
    "distance_km": "Route Distance (km)",
    "processing_time_hours": "Warehouse Processing Time (hrs)",
    "scheduled_days": "Scheduled Transit Window (days)",
    "shipping_mode_code": "Shipping Mode Tier",
    "carrier_code": "Logistics Carrier",
    "order_priority_code": "Order Priority Level",
    "destination_region_code": "Destination Region",
    "is_cross_region": "Cross-Region Customs/Handoff",
    "processing_to_schedule_ratio": "Processing vs Schedule Ratio",
}


def _extract_shap_matrix(model: Any, X_sample: pd.DataFrame, model_kind: str = "tree") -> np.ndarray:
    """Compute 2D SHAP value matrix (n_samples, n_features) safely for binary/regression models."""
    if model_kind == "linear":
        explainer = shap.LinearExplainer(model, X_sample)
        vals = explainer.shap_values(X_sample)
    else:
        explainer = shap.TreeExplainer(model)
        vals = explainer.shap_values(X_sample)

    if isinstance(vals, list):
        # Binary classifier list output -> class 1 (positive/risk)
        arr = np.asarray(vals[-1], dtype=float)
    else:
        arr = np.asarray(vals, dtype=float)

    if arr.ndim == 3:
        # (n_samples, n_features, n_classes) -> class 1
        arr = arr[:, :, -1]
    return arr


def compute_global_shap_summary(
    model: Any,
    X_sample: pd.DataFrame,
    model_kind: str = "tree",
    top_k: int = 10,
) -> list[dict[str, Any]]:
    """Compute global SHAP importance and directionality for display in Explainable AI charts."""
    if X_sample.empty:
        return []
    sample = X_sample.iloc[: min(len(X_sample), 200)].copy()
    shap_matrix = _extract_shap_matrix(model, sample, model_kind=model_kind)
    mean_abs = np.mean(np.abs(shap_matrix), axis=0)
    mean_signed = np.mean(shap_matrix, axis=0)

    total = float(np.sum(mean_abs)) or 1.0
    items: list[dict[str, Any]] = []
    for idx, col in enumerate(sample.columns):
        importance = float(mean_abs[idx])
        signed = float(mean_signed[idx])
        items.append(
            {
                "feature": col,
                "label": HUMAN_FEATURE_LABELS.get(col, col.replace("_", " ").title()),
                "mean_abs_shap": round(importance, 5),
                "importance_pct": round((importance / total) * 100.0, 2),
                "mean_signed_shap": round(signed, 5),
                "direction": "increases_risk" if signed >= 0 else "reduces_risk",
            }
        )
    items.sort(key=lambda x: x["mean_abs_shap"], reverse=True)
    return items[:top_k]


def compute_local_shap_explanation(
    model: Any,
    X_row: pd.DataFrame,
    model_kind: str = "tree",
    top_k: int = 6,
) -> list[dict[str, Any]]:
    """Compute per-prediction SHAP contributions for one observation."""
    shap_matrix = _extract_shap_matrix(model, X_row, model_kind=model_kind)
    row_vals = shap_matrix[0]
    features = list(X_row.columns)
    contributions: list[dict[str, Any]] = []
    for idx, col in enumerate(features):
        val = float(X_row.iloc[0, idx])
        sv = float(row_vals[idx])
        contributions.append(
            {
                "feature": col,
                "label": HUMAN_FEATURE_LABELS.get(col, col.replace("_", " ").title()),
                "feature_value": round(val, 3),
                "shap_value": round(sv, 5),
                "abs_shap": round(abs(sv), 5),
                "impact": "positive" if sv >= 0 else "negative",
            }
        )
    contributions.sort(key=lambda x: x["abs_shap"], reverse=True)
    return contributions[:top_k]


def build_business_explanation(
    domain: str,
    contributions: list[dict[str, Any]],
    prediction_summary: str,
) -> str:
    """Translate SHAP contributions into clear, executive-friendly business language."""
    if not contributions:
        return prediction_summary
    top_pos = [c for c in contributions if c["shap_value"] > 0][:2]
    top_neg = [c for c in contributions if c["shap_value"] < 0][:2]

    parts = [prediction_summary]
    if domain == "demand":
        if top_pos:
            drivers = ", ".join(f"{c['label']} ({c['feature_value']})" for c in top_pos)
            parts.append(f"Upward demand pressure is primarily driven by {drivers}.")
        if top_neg:
            drags = ", ".join(f"{c['label']} ({c['feature_value']})" for c in top_neg)
            parts.append(f"Moderating factors include {drags}.")
    elif domain == "inventory":
        if top_pos:
            drivers = ", ".join(f"{c['label']} ({c['feature_value']})" for c in top_pos)
            parts.append(f"Shortage risk is elevated mainly due to {drivers}.")
        if top_neg:
            buffers = ", ".join(f"{c['label']} ({c['feature_value']})" for c in top_neg)
            parts.append(f"Risk is partially mitigated by {buffers}.")
    else:
        if top_pos:
            drivers = ", ".join(f"{c['label']} ({c['feature_value']})" for c in top_pos)
            parts.append(f"Late delivery risk increases because of {drivers}.")
        if top_neg:
            buffers = ", ".join(f"{c['label']} ({c['feature_value']})" for c in top_neg)
            parts.append(f"On-time probability is supported by {buffers}.")
    return " ".join(parts)
