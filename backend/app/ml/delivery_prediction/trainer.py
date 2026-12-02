from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from app.ml.explainability.shap_explainer import (
    build_business_explanation,
    compute_global_shap_summary,
    compute_local_shap_explanation,
)
from app.ml.pipelines.dataco_pipeline import DATACO_FEATURE_COLUMNS, engineer_dataco_features


def _eval_clf(y_true: np.ndarray, y_prob: np.ndarray) -> dict[str, float]:
    y_pred = (y_prob >= 0.5).astype(int)
    auc = float(roc_auc_score(y_true, y_prob)) if len(np.unique(y_true)) > 1 else 0.5
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_score": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall_score": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(auc, 4),
    }


def train_delivery_models(
    df: pd.DataFrame,
    artifacts_dir: Path,
    dataset_source: str = "Synthetic Demonstration Dataset",
) -> dict[str, Any]:
    """
    Train and compare XGBoost Classifier, Random Forest, and Logistic Regression baseline
    for shipment late-delivery prediction using chronological split when timestamps exist.
    """
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    feat_df, encoders = engineer_dataco_features(df)
    if "shipped_at" in feat_df.columns:
        feat_df = feat_df.sort_values("shipped_at").reset_index(drop=True)

    split_idx = max(1, int(len(feat_df) * 0.80))
    train_df = feat_df.iloc[:split_idx]
    test_df = feat_df.iloc[split_idx:]
    if test_df.empty:
        test_df = feat_df

    X_train = train_df[DATACO_FEATURE_COLUMNS]
    y_train = train_df["late_delivery_risk"].to_numpy(dtype=int)
    X_test = test_df[DATACO_FEATURE_COLUMNS]
    y_test = test_df["late_delivery_risk"].to_numpy(dtype=int)

    results = []
    models: dict[str, Any] = {}

    # 1. XGBoost Classifier
    t0 = time.perf_counter()
    xgb = XGBClassifier(
        n_estimators=180,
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
    results.append(
        {
            "model_key": "delivery_xgboost",
            "model_name": "Delivery Delay - XGBoost",
            "algorithm": "XGBoost Classifier",
            "duration_sec": round(time.perf_counter() - t0, 3),
            **_eval_clf(y_test, xgb_prob),
        }
    )
    models["XGBoost Classifier"] = {"model": xgb, "scaler": None, "kind": "tree"}

    # 2. Random Forest Classifier
    t0 = time.perf_counter()
    rf = RandomForestClassifier(n_estimators=180, max_depth=8, random_state=42, n_jobs=2)
    rf.fit(X_train, y_train)
    rf_prob = rf.predict_proba(X_test)[:, 1]
    results.append(
        {
            "model_key": "delivery_rf",
            "model_name": "Delivery Delay - Random Forest",
            "algorithm": "Random Forest Classifier",
            "duration_sec": round(time.perf_counter() - t0, 3),
            **_eval_clf(y_test, rf_prob),
        }
    )
    models["Random Forest Classifier"] = {"model": rf, "scaler": None, "kind": "tree"}

    # 3. Logistic Regression Baseline
    t0 = time.perf_counter()
    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc = scaler.transform(X_test)
    lr = LogisticRegression(max_iter=500, random_state=42)
    lr.fit(X_train_sc, y_train)
    lr_prob = lr.predict_proba(X_test_sc)[:, 1]
    results.append(
        {
            "model_key": "delivery_logreg",
            "model_name": "Delivery Delay - Logistic Regression",
            "algorithm": "Logistic Regression",
            "duration_sec": round(time.perf_counter() - t0, 3),
            **_eval_clf(y_test, lr_prob),
        }
    )
    models["Logistic Regression"] = {"model": lr, "scaler": scaler, "kind": "linear"}

    best = max(results, key=lambda r: (r["roc_auc"], r["f1_score"]))
    for r in results:
        r["is_best"] = r["model_key"] == best["model_key"]

    best_entry = models[best["algorithm"]]
    X_shap = pd.DataFrame(best_entry["scaler"].transform(X_test), columns=DATACO_FEATURE_COLUMNS) if best_entry["scaler"] else X_test
    shap_summary = compute_global_shap_summary(best_entry["model"], X_shap, model_kind=best_entry["kind"], top_k=9)

    bundle = {
        "best_algorithm": best["algorithm"],
        "models": models,
        "encoders": encoders,
        "feature_columns": DATACO_FEATURE_COLUMNS,
        "comparison": results,
        "shap_summary": shap_summary,
        "dataset_source": dataset_source,
        "sample_count": len(feat_df),
    }
    joblib.dump(bundle, artifacts_dir / "delivery_artifacts.joblib")
    return bundle


def load_delivery_bundle(artifacts_dir: Path) -> dict[str, Any] | None:
    path = artifacts_dir / "delivery_artifacts.joblib"
    if not path.exists():
        return None
    return joblib.load(path)


def predict_shipment_delay(record_df: pd.DataFrame, bundle: dict[str, Any]) -> dict[str, Any]:
    """Predict delay probability, expected delivery duration, and SHAP explanation for a shipment."""
    feat_df, _ = engineer_dataco_features(record_df, encoders=bundle["encoders"])
    algo = bundle["best_algorithm"]
    entry = bundle["models"][algo]
    model = entry["model"]
    scaler = entry.get("scaler")
    kind = entry.get("kind", "tree")

    X = feat_df[DATACO_FEATURE_COLUMNS]
    X_in = pd.DataFrame(scaler.transform(X), columns=DATACO_FEATURE_COLUMNS) if scaler is not None else X
    prob = float(model.predict_proba(X_in)[0, 1])

    sched_days = float(feat_df["scheduled_days"].iloc[0])
    if prob >= 0.65:
        pred_status = "Delayed"
        risk_level = "Critical" if prob >= 0.80 else "High"
        expected_days = round(sched_days + 1.2 + (prob - 0.5) * 4.5, 1)
    elif prob >= 0.38:
        pred_status = "At Risk"
        risk_level = "Medium"
        expected_days = round(sched_days + 0.4 + prob * 1.4, 1)
    else:
        pred_status = "On-Time"
        risk_level = "Low"
        expected_days = round(max(0.5, sched_days - 0.3 * (1.0 - prob)), 1)

    factors = compute_local_shap_explanation(model, X_in.iloc[[0]], model_kind=kind, top_k=6)
    summary = (
        f"{algo} estimates a {prob * 100:.1f}% late-delivery probability "
        f"({pred_status}, expected transit {expected_days} days vs {sched_days} scheduled)."
    )
    explanation = build_business_explanation("delivery", factors, summary)

    return {
        "delay_probability": round(prob, 4),
        "predicted_status": pred_status,
        "expected_delivery_days": expected_days,
        "risk_level": risk_level,
        "model_used": algo,
        "contributing_factors": factors,
        "business_explanation": explanation,
    }
