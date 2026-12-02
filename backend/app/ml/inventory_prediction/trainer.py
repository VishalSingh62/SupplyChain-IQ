from __future__ import annotations

import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

from app.ml.explainability.shap_explainer import (
    build_business_explanation,
    compute_global_shap_summary,
    compute_local_shap_explanation,
)
from app.ml.pipelines.inventory_pipeline import INVENTORY_FEATURE_COLUMNS, engineer_inventory_features


def _build_inventory_training_corpus(base_df: pd.DataFrame) -> pd.DataFrame:
    """
    Augment current inventory snapshots with Monte-Carlo lead-time demand stress scenarios
    grounded in actual SKU demand statistics so classifiers learn genuine stockout dynamics.
    """
    rng = np.random.default_rng(108)
    frames = []
    feat_base = engineer_inventory_features(base_df)
    for mult in [0.45, 0.70, 0.95, 1.0, 1.25, 1.60, 2.0, 2.5]:
        copy_df = feat_base.copy()
        copy_df["quantity_on_hand"] = np.maximum(0, np.round(copy_df["quantity_on_hand"] * rng.uniform(0.35, 1.55, len(copy_df))))
        copy_df["avg_daily_demand"] = np.maximum(0.5, copy_df["avg_daily_demand"] * mult)
        copy_df["demand_std"] = np.maximum(0.2, copy_df["demand_std"] * mult)
        copy_df = engineer_inventory_features(copy_df)

        # Stochastic lead-time demand realization
        lt_demand_realized = rng.normal(
            copy_df["lead_time_demand"],
            np.sqrt(np.maximum(1.0, copy_df["lead_time_days"])) * np.maximum(0.5, copy_df["demand_std"]),
        )
        available = np.maximum(0.0, copy_df["quantity_on_hand"] - copy_df["quantity_reserved"]) + copy_df["quantity_on_order"] * 0.45
        copy_df["stockout_label"] = (lt_demand_realized > available).astype(int)
        frames.append(copy_df)

    return pd.concat(frames, ignore_index=True)


def _eval_binary(y_true: np.ndarray, y_prob: np.ndarray) -> dict[str, float]:
    y_pred = (y_prob >= 0.5).astype(int)
    auc = float(roc_auc_score(y_true, y_prob)) if len(np.unique(y_true)) > 1 else 0.5
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_score": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall_score": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(auc, 4),
    }


def train_inventory_models(
    inventory_df: pd.DataFrame,
    artifacts_dir: Path,
    dataset_source: str = "Synthetic Demonstration Dataset",
) -> dict[str, Any]:
    """Train XGBoost and Random Forest classifiers for inventory stockout risk prediction."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    corpus = _build_inventory_training_corpus(inventory_df)
    X = corpus[INVENTORY_FEATURE_COLUMNS]
    y = corpus["stockout_label"].to_numpy(dtype=int)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.22, random_state=42, stratify=y)

    results = []
    models = {}

    t0 = time.perf_counter()
    xgb = XGBClassifier(
        n_estimators=160,
        max_depth=4,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="logloss",
        random_state=42,
        n_jobs=2,
    )
    xgb.fit(X_train, y_train)
    xgb_prob = xgb.predict_proba(X_test)[:, 1]
    xgb_metrics = _eval_binary(y_test, xgb_prob)
    results.append(
        {
            "model_key": "inventory_xgboost",
            "model_name": "Inventory Shortage - XGBoost",
            "algorithm": "XGBoost Classifier",
            "duration_sec": round(time.perf_counter() - t0, 3),
            **xgb_metrics,
        }
    )
    models["XGBoost Classifier"] = xgb

    t0 = time.perf_counter()
    rf = RandomForestClassifier(n_estimators=160, max_depth=8, random_state=42, n_jobs=2)
    rf.fit(X_train, y_train)
    rf_prob = rf.predict_proba(X_test)[:, 1]
    rf_metrics = _eval_binary(y_test, rf_prob)
    results.append(
        {
            "model_key": "inventory_rf",
            "model_name": "Inventory Shortage - Random Forest",
            "algorithm": "Random Forest Classifier",
            "duration_sec": round(time.perf_counter() - t0, 3),
            **rf_metrics,
        }
    )
    models["Random Forest Classifier"] = rf

    best = max(results, key=lambda r: (r["f1_score"], r["roc_auc"]))
    for r in results:
        r["is_best"] = r["model_key"] == best["model_key"]

    best_model = models[best["algorithm"]]
    shap_summary = compute_global_shap_summary(best_model, X_test, model_kind="tree", top_k=10)

    bundle = {
        "best_algorithm": best["algorithm"],
        "models": models,
        "feature_columns": INVENTORY_FEATURE_COLUMNS,
        "comparison": results,
        "shap_summary": shap_summary,
        "dataset_source": dataset_source,
        "sample_count": len(corpus),
    }
    joblib.dump(bundle, artifacts_dir / "inventory_artifacts.joblib")
    return bundle


def load_inventory_bundle(artifacts_dir: Path) -> dict[str, Any] | None:
    path = artifacts_dir / "inventory_artifacts.joblib"
    if not path.exists():
        return None
    return joblib.load(path)


def score_inventory_dataframe(inventory_df: pd.DataFrame, bundle: dict[str, Any]) -> list[dict[str, Any]]:
    """Score live inventory positions with trained stockout classifier and SHAP explanation."""
    feat_df = engineer_inventory_features(inventory_df)
    model = bundle["models"][bundle["best_algorithm"]]
    X = feat_df[INVENTORY_FEATURE_COLUMNS]
    probs = model.predict_proba(X)[:, 1]

    scored: list[dict[str, Any]] = []
    today = date.today()
    for idx, row in feat_df.iterrows():
        prob = round(float(probs[idx]), 4)
        dos = float(row["days_of_supply"])
        lt = max(1.0, float(row["lead_time_days"]))
        avg_d = max(0.25, float(row["avg_daily_demand"]))
        on_hand = int(row["quantity_on_hand"])
        rop = int(row["reorder_level"])
        safety = int(row["safety_stock"])

        risk_score = round(min(99.5, max(2.0, prob * 78.0 + max(0.0, (lt - dos) / lt) * 22.0)), 1)
        if prob >= 0.72 or on_hand <= safety:
            risk_level = "Critical"
        elif prob >= 0.48 or on_hand <= rop:
            risk_level = "High"
        elif prob >= 0.24:
            risk_level = "Medium"
        else:
            risk_level = "Low"

        est_stockout_date = today + timedelta(days=max(0, int(round(dos)))) if dos < 60 else None
        target_ceiling = int(round(avg_d * (lt + 38.0)))
        excess_units = max(0, on_hand - target_ceiling)

        if risk_level == "Critical":
            status = "Critical"
            action = f"Expedite emergency PO immediately ({max(1, rop - on_hand + safety)} units)"
        elif risk_level == "High":
            status = "Low Stock"
            action = f"Trigger AI replenishment order before {est_stockout_date.isoformat() if est_stockout_date else 'lead-time breach'}"
        elif excess_units > 0:
            status = "Overstocked"
            action = f"Rebalance {excess_units} excess units to higher-velocity hubs"
        else:
            status = "Healthy"
            action = "Maintain automated ROP monitoring"

        scored.append(
            {
                "stockout_probability": prob,
                "risk_score": risk_score,
                "risk_level": risk_level,
                "estimated_stockout_date": est_stockout_date,
                "excess_units": excess_units,
                "status": status,
                "recommended_action": action,
            }
        )
    return scored


def explain_inventory_item(item_df: pd.DataFrame, bundle: dict[str, Any], prob: float, risk_level: str) -> dict[str, Any]:
    feat_df = engineer_inventory_features(item_df)
    model = bundle["models"][bundle["best_algorithm"]]
    local = compute_local_shap_explanation(model, feat_df[INVENTORY_FEATURE_COLUMNS], model_kind="tree", top_k=6)
    summary = f"Predicted stockout probability is {prob * 100:.1f}% ({risk_level} risk)."
    return {
        "contributions": local,
        "business_explanation": build_business_explanation("inventory", local, summary),
    }
