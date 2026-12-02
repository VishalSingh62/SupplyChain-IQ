from __future__ import annotations

import logging
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from app.ml.explainability.shap_explainer import (
    build_business_explanation,
    compute_global_shap_summary,
    compute_local_shap_explanation,
)
from app.ml.pipelines.m5_pipeline import M5_FEATURE_COLUMNS, engineer_m5_features

logger = logging.getLogger("supplychain_iq.ml.demand")

try:
    from prophet import Prophet
    PROPHET_AVAILABLE = True
except Exception:
    PROPHET_AVAILABLE = False


def _safe_mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    denom = np.maximum(np.abs(y_true), 1.0)
    return float(np.mean(np.abs(y_true - y_pred) / denom) * 100.0)


def _eval_regression(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mape = _safe_mape(y_true, y_pred)
    r2 = float(r2_score(y_true, y_pred)) if len(y_true) > 1 else 0.0
    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "mape": round(mape, 2),
        "r2_score": round(r2, 4),
    }


def _train_prophet_baseline(agg_df: pd.DataFrame, cutoff_date: pd.Timestamp) -> tuple[dict[str, float], Any, float]:
    """Train Prophet on total daily demand series and evaluate on chronological holdout."""
    t0 = time.perf_counter()
    daily = (
        agg_df.groupby("record_date", as_index=False)
        .agg({"units_sold": "sum", "promo_active": "max", "is_holiday": "max"})
        .sort_values("record_date")
    )
    train_d = daily[daily["record_date"] <= cutoff_date]
    test_d = daily[daily["record_date"] > cutoff_date]
    if len(train_d) < 20 or len(test_d) < 5 or not PROPHET_AVAILABLE:
        return {"mae": 9999.0, "rmse": 9999.0, "mape": 99.0, "r2_score": 0.0}, None, 0.0

    p_train = train_d.rename(columns={"record_date": "ds", "units_sold": "y"})[["ds", "y", "promo_active", "is_holiday"]]
    p_test = test_d.rename(columns={"record_date": "ds", "units_sold": "y"})[["ds", "y", "promo_active", "is_holiday"]]

    model = Prophet(weekly_seasonality=True, yearly_seasonality=False, daily_seasonality=False, interval_width=0.90)
    model.add_regressor("promo_active")
    model.add_regressor("is_holiday")
    model.fit(p_train)

    forecast_test = model.predict(p_test[["ds", "promo_active", "is_holiday"]])
    y_true = p_test["y"].to_numpy(dtype=float)
    y_pred = np.maximum(0.0, forecast_test["yhat"].to_numpy(dtype=float))
    # Scale metrics down to per-series average ratio so comparison is fair or store aggregate
    n_series = max(1, agg_df.groupby(["sku", "warehouse_code"]).ngroups)
    metrics = _eval_regression(y_true / n_series, y_pred / n_series)
    duration = round(time.perf_counter() - t0, 3)
    return metrics, model, duration


def train_demand_models(
    df: pd.DataFrame,
    artifacts_dir: Path,
    dataset_source: str = "Synthetic Demonstration Dataset",
) -> dict[str, Any]:
    """
    Train and chronologically evaluate XGBoost Regressor, Prophet, and Neural MLP/HistGB
    on M5-engineered demand features, save the winning artifact, and compute SHAP summary.
    """
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    feat_df, encoders = engineer_m5_features(df)

    unique_dates = np.sort(feat_df["record_date"].unique())
    split_idx = max(1, int(len(unique_dates) * 0.80))
    cutoff_date = pd.Timestamp(unique_dates[split_idx - 1])

    train_df = feat_df[feat_df["record_date"] <= cutoff_date]
    test_df = feat_df[feat_df["record_date"] > cutoff_date]
    if test_df.empty:
        test_df = train_df.iloc[-max(1, len(train_df) // 5):]

    X_train = train_df[M5_FEATURE_COLUMNS]
    y_train = train_df["units_sold"].to_numpy(dtype=float)
    X_test = test_df[M5_FEATURE_COLUMNS]
    y_test = test_df["units_sold"].to_numpy(dtype=float)

    results: list[dict[str, Any]] = []
    trained_models: dict[str, Any] = {}

    # 1. XGBoost Regressor
    t0 = time.perf_counter()
    xgb = XGBRegressor(
        n_estimators=180,
        max_depth=5,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        n_jobs=2,
    )
    xgb.fit(X_train, y_train)
    xgb_pred = np.maximum(0.0, xgb.predict(X_test))
    xgb_metrics = _eval_regression(y_test, xgb_pred)
    xgb_dur = round(time.perf_counter() - t0, 3)
    results.append(
        {
            "model_key": "demand_xgboost",
            "model_name": "Demand Forecaster - XGBoost",
            "algorithm": "XGBoost Regressor",
            "duration_sec": xgb_dur,
            **xgb_metrics,
        }
    )
    trained_models["XGBoost Regressor"] = {
        "model": xgb,
        "residual_std": float(np.std(y_test - xgb_pred)) if len(y_test) else 2.5,
    }

    # 2. HistGradientBoosting Regressor
    t0 = time.perf_counter()
    hgb = HistGradientBoostingRegressor(max_iter=180, max_depth=5, learning_rate=0.06, random_state=42)
    hgb.fit(X_train, y_train)
    hgb_pred = np.maximum(0.0, hgb.predict(X_test))
    hgb_metrics = _eval_regression(y_test, hgb_pred)
    hgb_dur = round(time.perf_counter() - t0, 3)
    results.append(
        {
            "model_key": "demand_histgb",
            "model_name": "Demand Forecaster - HistGB",
            "algorithm": "HistGradientBoosting Regressor",
            "duration_sec": hgb_dur,
            **hgb_metrics,
        }
    )
    trained_models["HistGradientBoosting Regressor"] = {
        "model": hgb,
        "residual_std": float(np.std(y_test - hgb_pred)) if len(y_test) else 2.8,
    }

    # 3. Sequential Neural Forecaster (MLP on lag/rolling sequences)
    t0 = time.perf_counter()
    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc = scaler.transform(X_test)
    mlp = MLPRegressor(hidden_layer_sizes=(64, 32), max_iter=160, early_stopping=True, random_state=42)
    mlp.fit(X_train_sc, y_train)
    mlp_pred = np.maximum(0.0, mlp.predict(X_test_sc))
    mlp_metrics = _eval_regression(y_test, mlp_pred)
    mlp_dur = round(time.perf_counter() - t0, 3)
    results.append(
        {
            "model_key": "demand_neural_mlp",
            "model_name": "Demand Forecaster - Sequential MLP",
            "algorithm": "Sequential Neural MLP",
            "duration_sec": mlp_dur,
            **mlp_metrics,
        }
    )
    trained_models["Sequential Neural MLP"] = {
        "model": mlp,
        "scaler": scaler,
        "residual_std": float(np.std(y_test - mlp_pred)) if len(y_test) else 3.0,
    }

    # 4. Prophet (if available)
    prophet_model = None
    if PROPHET_AVAILABLE:
        try:
            p_metrics, prophet_model, p_dur = _train_prophet_baseline(feat_df, cutoff_date)
            if prophet_model is not None:
                results.append(
                    {
                        "model_key": "demand_prophet",
                        "model_name": "Demand Forecaster - Prophet",
                        "algorithm": "Prophet",
                        "duration_sec": p_dur,
                        **p_metrics,
                    }
                )
        except Exception as exc:
            logger.warning("Prophet training skipped due to runtime issue: %s", exc)

    # Select best tree/regressor model for granular SKU-warehouse autoregressive predictions
    tabular_candidates = [r for r in results if r["algorithm"] != "Prophet"]
    best_tabular = min(tabular_candidates, key=lambda r: r["rmse"])
    overall_best = min(results, key=lambda r: r["rmse"])

    for r in results:
        r["is_best"] = r["model_key"] == overall_best["model_key"]

    shap_summary = compute_global_shap_summary(xgb, X_test, model_kind="tree", top_k=10)

    bundle = {
        "best_algorithm": overall_best["algorithm"],
        "best_tabular_algorithm": best_tabular["algorithm"],
        "models": trained_models,
        "prophet_model": prophet_model,
        "xgb_for_shap": xgb,
        "encoders": encoders,
        "feature_columns": M5_FEATURE_COLUMNS,
        "comparison": results,
        "shap_summary": shap_summary,
        "dataset_source": dataset_source,
        "sample_count": len(feat_df),
    }
    joblib.dump(bundle, artifacts_dir / "demand_artifacts.joblib")
    return bundle


def load_demand_bundle(artifacts_dir: Path) -> dict[str, Any] | None:
    path = artifacts_dir / "demand_artifacts.joblib"
    if not path.exists():
        return None
    return joblib.load(path)


def forecast_future_demand(
    history_df: pd.DataFrame,
    bundle: dict[str, Any],
    horizon_days: int = 30,
) -> dict[str, Any]:
    """
    Generate autoregressive multi-step future forecasts across the selected SKU/warehouse series
    alongside historical actuals, confidence intervals, and SHAP explanation.
    """
    feat_df, _ = engineer_m5_features(
        history_df,
        sku_map=bundle["encoders"]["sku_map"],
        wh_map=bundle["encoders"]["wh_map"],
        cat_map=bundle["encoders"]["cat_map"],
    )

    algo = bundle["best_tabular_algorithm"]
    model_entry = bundle["models"][algo]
    model = model_entry["model"]
    scaler = model_entry.get("scaler")
    residual_std = max(1.0, float(model_entry.get("residual_std", 2.5)))

    # Predict in-sample/validation fit for historical comparison
    X_hist = feat_df[M5_FEATURE_COLUMNS]
    if scaler is not None:
        hist_pred = np.maximum(0.0, model.predict(scaler.transform(X_hist)))
    else:
        hist_pred = np.maximum(0.0, model.predict(X_hist))

    feat_df = feat_df.copy()
    feat_df["predicted_demand"] = hist_pred

    hist_daily = (
        feat_df.groupby("record_date", as_index=False)
        .agg({"units_sold": "sum", "predicted_demand": "sum"})
        .sort_values("record_date")
    )

    # Autoregressive step-by-step forecast per (sku, warehouse_code)
    future_records: list[dict[str, Any]] = []
    last_date = feat_df["record_date"].max()
    grouped = feat_df.groupby(["sku", "warehouse_code"])

    series_buffers: dict[tuple[str, str], dict[str, Any]] = {}
    for key, g in grouped:
        g_sorted = g.sort_values("record_date")
        series_buffers[key] = {
            "history": list(g_sorted["units_sold"].to_numpy(dtype=float)[-30:]),
            "sell_price": float(g_sorted["sell_price"].iloc[-1]),
            "product_code": int(g_sorted["product_code"].iloc[-1]),
            "warehouse_code_id": int(g_sorted["warehouse_code_id"].iloc[-1]),
            "category_code_id": int(g_sorted["category_code_id"].iloc[-1]),
        }

    last_feature_rows: list[pd.DataFrame] = []
    for h in range(1, horizon_days + 1):
        target_date = last_date + timedelta(days=h)
        dow = target_date.weekday()
        month = target_date.month
        quarter = (month - 1) // 3 + 1
        week_of_year = int(target_date.isocalendar().week)
        is_weekend = int(dow >= 5)
        is_holiday = int((month == 11 and target_date.day in (24, 25, 26)) or (month == 12 and target_date.day in (24, 25)))
        promo_active = int((h % 21 in (3, 4, 5)) or (is_holiday == 1))

        batch_rows = []
        keys_order = list(series_buffers.keys())
        for key in keys_order:
            buf = series_buffers[key]
            hist = buf["history"]
            lag_1 = hist[-1]
            lag_7 = hist[-7] if len(hist) >= 7 else float(np.mean(hist))
            lag_14 = hist[-14] if len(hist) >= 14 else float(np.mean(hist))
            lag_28 = hist[-28] if len(hist) >= 28 else float(np.mean(hist))
            roll_7 = float(np.mean(hist[-7:]))
            roll_14 = float(np.mean(hist[-14:]))
            roll_28 = float(np.mean(hist[-28:]))
            roll_std_7 = float(np.std(hist[-7:])) if len(hist) >= 2 else 0.0

            batch_rows.append(
                {
                    "day_of_week": dow,
                    "day_of_month": target_date.day,
                    "month": month,
                    "quarter": quarter,
                    "week_of_year": week_of_year,
                    "is_weekend": is_weekend,
                    "sin_dow": np.sin(2 * np.pi * dow / 7.0),
                    "cos_dow": np.cos(2 * np.pi * dow / 7.0),
                    "sin_month": np.sin(2 * np.pi * month / 12.0),
                    "cos_month": np.cos(2 * np.pi * month / 12.0),
                    "promo_active": promo_active,
                    "is_holiday": is_holiday,
                    "sell_price": buf["sell_price"],
                    "lag_1": lag_1,
                    "lag_7": lag_7,
                    "lag_14": lag_14,
                    "lag_28": lag_28,
                    "roll_mean_7": roll_7,
                    "roll_mean_14": roll_14,
                    "roll_mean_28": roll_28,
                    "roll_std_7": roll_std_7,
                    "product_code": buf["product_code"],
                    "warehouse_code_id": buf["warehouse_code_id"],
                    "category_code_id": buf["category_code_id"],
                }
            )

        X_step = pd.DataFrame(batch_rows, columns=M5_FEATURE_COLUMNS)
        if h == 1:
            last_feature_rows.append(X_step.iloc[[0]])
        if scaler is not None:
            preds = np.maximum(0.0, model.predict(scaler.transform(X_step)))
        else:
            preds = np.maximum(0.0, model.predict(X_step))

        for idx, key in enumerate(keys_order):
            series_buffers[key]["history"].append(float(preds[idx]))

        n_series = max(1, len(keys_order))
        total_pred = float(np.sum(preds))
        margin = float(1.645 * residual_std * np.sqrt(n_series) * np.sqrt(1.0 + h / 30.0))
        future_records.append(
            {
                "date": target_date.date(),
                "actual_demand": None,
                "predicted_demand": float(round(total_pred, 2)),
                "lower_bound": float(round(max(0.0, total_pred - margin), 2)),
                "upper_bound": float(round(total_pred + margin, 2)),
            }
        )

    series = []
    # Include last 45 days of historical actual vs fitted + future horizon
    recent_hist = hist_daily.tail(45)
    for _, row in recent_hist.iterrows():
        series.append(
            {
                "date": row["record_date"].date(),
                "actual_demand": round(float(row["units_sold"]), 2),
                "predicted_demand": round(float(row["predicted_demand"]), 2),
                "lower_bound": None,
                "upper_bound": None,
            }
        )
    series.extend(future_records)

    # Local SHAP explanation for representative next-day forecast
    local_shap = []
    if last_feature_rows and "xgb_for_shap" in bundle:
        local_shap = compute_local_shap_explanation(bundle["xgb_for_shap"], last_feature_rows[0], model_kind="tree", top_k=6)

    avg_future = float(np.mean([r["predicted_demand"] for r in future_records])) if future_records else 0.0
    avg_hist = float(recent_hist["units_sold"].mean()) if not recent_hist.empty else 0.0
    delta_pct = ((avg_future - avg_hist) / max(1.0, avg_hist)) * 100.0
    summary_text = (
        f"{algo} projects an average daily demand of {avg_future:,.1f} units over the next {horizon_days} days "
        f"({delta_pct:+.1f}% vs trailing 45-day baseline)."
    )
    explanation = build_business_explanation("demand", local_shap, summary_text)

    return {
        "series": series,
        "selected_model": bundle["best_algorithm"],
        "shap_local": local_shap,
        "business_explanation": explanation,
    }
