import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.ml.data_generator import generate_synthetic_datasets
from app.ml.delivery_prediction.trainer import predict_shipment_delay, train_delivery_models
from app.ml.demand_forecasting.trainer import forecast_future_demand, train_demand_models
from app.ml.inventory_prediction.trainer import score_inventory_dataframe, train_inventory_models
from app.ml.optimization.replenishment_engine import optimize_replenishment
from app.ml.pipelines.dataco_pipeline import DATACO_FEATURE_COLUMNS, engineer_dataco_features
from app.ml.pipelines.inventory_pipeline import INVENTORY_FEATURE_COLUMNS, engineer_inventory_features
from app.ml.pipelines.m5_pipeline import M5_FEATURE_COLUMNS, engineer_m5_features, normalize_m5_dataframe


def test_m5_wide_and_long_preprocessing(tmp_path: Path):
    wide_df = pd.DataFrame(
        {
            "item_id": ["SKU-A", "SKU-A"],
            "dept_id": ["CAT-1", "CAT-1"],
            "store_id": ["WH-1", "WH-1"],
            "d_1": [10, 10],  # duplicate row intentionally
            "d_2": [np.nan, 14],
            "d_3": [16, 16],
        }
    )
    cleaned = normalize_m5_dataframe(wide_df)
    assert len(cleaned) == 3
    assert cleaned["units_sold"].isna().sum() == 0

    feats, encoders = engineer_m5_features(cleaned)
    for col in M5_FEATURE_COLUMNS:
        assert col in feats.columns
    assert "SKU-A" in encoders["sku_map"]


def test_dataco_preprocessing_and_delay_model(tmp_path: Path):
    gen = generate_synthetic_datasets(tmp_path / "datasets", days_history=60)
    ship_df = pd.read_csv(gen["shipments_csv"])
    feats, _ = engineer_dataco_features(ship_df)
    for col in DATACO_FEATURE_COLUMNS:
        assert col in feats.columns

    bundle = train_delivery_models(ship_df.head(300), tmp_path / "artifacts")
    assert bundle["best_algorithm"] in {"XGBoost Classifier", "Random Forest Classifier", "Logistic Regression"}
    assert len(bundle["shap_summary"]) > 0

    pred = predict_shipment_delay(ship_df.iloc[[0]], bundle)
    assert 0.0 <= pred["delay_probability"] <= 1.0
    assert pred["predicted_status"] in {"On-Time", "At Risk", "Delayed"}
    assert len(pred["contributing_factors"]) > 0


def test_demand_and_inventory_ml_and_optimization(tmp_path: Path):
    gen = generate_synthetic_datasets(tmp_path / "datasets", days_history=70)
    demand_df = pd.read_csv(gen["demand_csv"])
    sub_df = demand_df[demand_df["sku"].isin(["SKU-1001", "SKU-1002"])].copy()

    bundle = train_demand_models(sub_df, tmp_path / "artifacts")
    assert len(bundle["comparison"]) >= 3
    fc = forecast_future_demand(sub_df[sub_df["sku"] == "SKU-1001"], bundle, horizon_days=14)
    future_pts = [p for p in fc["series"] if p["actual_demand"] is None]
    assert len(future_pts) == 14
    for pt in future_pts:
        assert type(pt["predicted_demand"]) is float
        assert type(pt["lower_bound"]) is float
        assert type(pt["upper_bound"]) is float

    inv_df = pd.DataFrame(
        [
            {"quantity_on_hand": 15, "quantity_reserved": 3, "quantity_on_order": 0, "avg_daily_demand": 8.0, "demand_std": 2.1, "lead_time_days": 8, "reorder_level": 80, "safety_stock": 25},
            {"quantity_on_hand": 650, "quantity_reserved": 10, "quantity_on_order": 0, "avg_daily_demand": 5.0, "demand_std": 1.0, "lead_time_days": 5, "reorder_level": 40, "safety_stock": 15},
            {"quantity_on_hand": 120, "quantity_reserved": 5, "quantity_on_order": 50, "avg_daily_demand": 6.0, "demand_std": 1.4, "lead_time_days": 7, "reorder_level": 60, "safety_stock": 20},
        ]
    )
    inv_feats = engineer_inventory_features(inv_df)
    for col in INVENTORY_FEATURE_COLUMNS:
        assert col in inv_feats.columns

    inv_bundle = train_inventory_models(inv_df, tmp_path / "artifacts")
    scored = score_inventory_dataframe(inv_df, inv_bundle)
    assert scored[0]["risk_level"] in {"Critical", "High"}
    assert scored[1]["excess_units"] > 0

    opt = optimize_replenishment(
        current_stock=15,
        quantity_on_order=0,
        avg_daily_demand=8.0,
        demand_std=2.1,
        lead_time_days=8,
        lead_time_std_days=1.5,
        ordering_cost=95.0,
        holding_cost_per_unit_year=14.5,
        shortage_cost_per_unit=68.0,
    )
    assert opt["eoq"] > 0
    assert opt["reorder_point"] > opt["safety_stock"]
    assert opt["recommended_order_qty"] > 0
    assert len(opt["cost_curve"]) == 16


def test_end_to_end_api_workflows(tmp_path: Path, monkeypatch):
    # Isolated database & artifact paths for fast deterministic API verification
    db_file = tmp_path / "test_supplychain.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    monkeypatch.setenv("DATASETS_DIR", str(tmp_path / "datasets"))

    from app.config import get_settings
    get_settings.cache_clear()

    # Re-bind engine/SessionLocal for isolated test DB
    import app.database as db_mod
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker

    test_engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(test_engine, "before_cursor_execute")
    def _reject_numpy_scalars(_conn, _cursor, _stmt, parameters, _ctx, executemany):
        rows = parameters if executemany else [parameters]
        for row in rows:
            vals = row.values() if isinstance(row, dict) else (row if isinstance(row, (list, tuple)) else [row])
            for val in vals:
                assert not isinstance(val, np.generic), f"Unadapted NumPy scalar {type(val)} passed to DB!"

    db_mod.engine = test_engine
    db_mod.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    import app.main as main_mod
    main_mod.engine = test_engine
    main_mod.SessionLocal = db_mod.SessionLocal

    with TestClient(main_mod.app) as client:
        # 1. Health check
        assert client.get("/api/health").status_code == 200

        # 2. Protected route rejects unauthenticated requests
        assert client.get("/api/dashboard/summary").status_code == 401

        # 3. Login as Analyst & verify RBAC on Admin-only endpoints
        analyst_login = client.post(
            "/api/auth/login",
            json={"email": "analyst@supplychainiq.ai", "password": "Analyst@1234"},
        )
        assert analyst_login.status_code == 200
        analyst_token = analyst_login.json()["access_token"]
        analyst_headers = {"Authorization": f"Bearer {analyst_token}"}

        assert client.post("/api/demand/train", json={"horizon_days": 30}, headers=analyst_headers).status_code == 403

        # 4. Login as Admin
        admin_login = client.post(
            "/api/auth/login",
            json={"email": "admin@supplychainiq.ai", "password": "Admin@1234"},
        )
        assert admin_login.status_code == 200
        admin_token = admin_login.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_token}"}

        # 5. Executive Dashboard
        dash = client.get("/api/dashboard/summary", headers=headers)
        assert dash.status_code == 200
        d_json = dash.json()
        assert d_json["kpis"]["total_orders"] > 0
        assert len(d_json["warehouse_performance"]) == 5

        # 6. Demand Forecast
        dem = client.get("/api/demand/forecast?horizon_days=7", headers=headers)
        assert dem.status_code == 200
        assert dem.json()["horizon_days"] == 7

        # 7. Inventory & Replenishment
        inv = client.get("/api/inventory/overview", headers=headers)
        assert inv.status_code == 200
        first_item = inv.json()["items"][0]

        opt = client.post(
            "/api/replenishment/optimize",
            json={
                "product_id": first_item["product_id"],
                "warehouse_id": first_item["warehouse_id"],
                "demand_multiplier": 1.2,
                "service_level_target": 0.96,
            },
            headers=headers,
        )
        assert opt.status_code == 200
        assert opt.json()["reorder_point"] > 0

        # 8. Input validation check
        bad_opt = client.post(
            "/api/replenishment/optimize",
            json={"product_id": 1, "warehouse_id": 1, "service_level_target": 1.5},
            headers=headers,
        )
        assert bad_opt.status_code == 422

        # 9. Shipments & Delay Prediction
        ships = client.get("/api/shipments", headers=headers)
        assert ships.status_code == 200
        wh_id = ships.json()["warehouses"][0]["id"]
        delay_pred = client.post(
            "/api/shipments/predict-delay",
            json={
                "origin_warehouse_id": wh_id,
                "destination_city": "London",
                "destination_country": "United Kingdom",
                "destination_region": "Europe",
                "carrier": "DHL Global",
                "shipping_mode": "Standard Class",
                "order_priority": "Medium",
                "processing_time_hours": 36.0,
                "scheduled_days": 5.0,
            },
            headers=headers,
        )
        assert delay_pred.status_code == 200
        assert len(delay_pred.json()["contributing_factors"]) > 0

        # 10. Analytics, AI Insights, Model Performance, Reports
        assert client.get("/api/analytics/warehouse", headers=headers).status_code == 200
        assert client.get("/api/analytics/risk", headers=headers).status_code == 200
        assert client.get("/api/ai/insights", headers=headers).status_code == 200
        assert client.get("/api/models/performance", headers=headers).status_code == 200

        csv_resp = client.get("/api/reports/export/csv?report_type=inventory", headers=headers)
        assert csv_resp.status_code == 200
        assert "SKU" in csv_resp.text

        pdf_resp = client.get("/api/reports/export/pdf", headers=headers)
        assert pdf_resp.status_code == 200
        assert pdf_resp.content[:4] == b"%PDF"

        # 11. CSV Upload endpoint
        sample_csv = "record_date,sku,warehouse_code,units_sold,sell_price\n2026-11-28,SKU-1001,WH-ORD,25,420.0\n"
        up_resp = client.post(
            "/api/datasets/upload",
            files={"file": ("custom_demand.csv", io.BytesIO(sample_csv.encode()), "text/csv")},
            data={"dataset_type": "demand", "retrain_models": "false"},
            headers=headers,
        )
        assert up_resp.status_code == 200
        assert up_resp.json()["rows_processed"] == 1

        # 12. Idempotent seed & strict native-Python-type verification (PostgreSQL safe)
        from app.models.entities import DemandForecast, Inventory, Product, ReplenishmentRecommendation, Shipment
        from app.services.seed_service import ensure_seeded_and_trained
        with db_mod.SessionLocal() as db:
            prod_count_before = db.query(Product).count()
            fc_count_before = db.query(DemandForecast).count()
            assert fc_count_before == prod_count_before * 30
            ensure_seeded_and_trained(db, force_retrain=False)
            assert db.query(Product).count() == prod_count_before
            assert db.query(DemandForecast).count() == fc_count_before

            for fc_row in db.query(DemandForecast).limit(50).all():
                assert type(fc_row.predicted_demand) is float
                assert type(fc_row.lower_bound) is float
                assert type(fc_row.upper_bound) is float
            for inv_row in db.query(Inventory).limit(20).all():
                assert type(inv_row.stockout_probability) is float
                assert type(inv_row.risk_score) is float
            for rec_row in db.query(ReplenishmentRecommendation).limit(20).all():
                assert type(rec_row.potential_savings) is float
                assert type(rec_row.eoq) is int
            for ship_row in db.query(Shipment).limit(20).all():
                assert type(ship_row.delay_probability) is float
