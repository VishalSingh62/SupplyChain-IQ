from __future__ import annotations

from datetime import datetime, timezone
import logging
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ml.data_generator import (
    CATEGORIES_SPEC,
    PRODUCTS_SPEC,
    SUPPLIERS_SPEC,
    SYNTHETIC_LABEL,
    WAREHOUSES_SPEC,
    generate_synthetic_datasets,
)
from app.ml.delivery_prediction.trainer import (
    load_delivery_bundle,
    predict_shipment_delay,
    train_delivery_models,
)
from app.ml.demand_forecasting.trainer import (
    forecast_future_demand,
    load_demand_bundle,
    train_demand_models,
)
from app.ml.inventory_prediction.trainer import (
    load_inventory_bundle,
    score_inventory_dataframe,
    train_inventory_models,
)
from app.ml.optimization.replenishment_engine import optimize_replenishment
from app.models.entities import (
    Category,
    DemandForecast,
    DemandHistory,
    Inventory,
    ModelPerformance,
    Notification,
    Order,
    OrderItem,
    Product,
    ReplenishmentRecommendation,
    Shipment,
    Supplier,
    SystemSetting,
    User,
    Warehouse,
)
from app.services.auth_service import hash_password

logger = logging.getLogger("supplychain_iq.seed")


def _opt_float(val: Any) -> float | None:
    if val is None:
        return None
    f = float(val)
    return None if math.isnan(f) or math.isinf(f) else f


def _safe_float(val: Any, default: float = 0.0) -> float:
    f = _opt_float(val)
    return default if f is None else f


def _upsert_model_performance(db: Session, task_type: str, bundle: dict[str, Any]) -> None:
    for comp in bundle["comparison"]:
        existing = db.query(ModelPerformance).filter(ModelPerformance.model_key == comp["model_key"]).first()
        if existing is None:
            existing = ModelPerformance(model_key=comp["model_key"])
            db.add(existing)
        existing.model_name = comp["model_name"]
        existing.task_type = task_type
        existing.algorithm = comp["algorithm"]
        existing.is_best = bool(comp.get("is_best", False))
        existing.training_status = "Trained"
        existing.dataset_source = bundle.get("dataset_source", SYNTHETIC_LABEL)
        existing.sample_count = int(bundle.get("sample_count", 0))
        existing.mae = _opt_float(comp.get("mae"))
        existing.rmse = _opt_float(comp.get("rmse"))
        existing.mape = _opt_float(comp.get("mape"))
        existing.r2_score = _opt_float(comp.get("r2_score"))
        existing.accuracy = _opt_float(comp.get("accuracy"))
        existing.precision_score = _opt_float(comp.get("precision_score"))
        existing.recall_score = _opt_float(comp.get("recall_score"))
        existing.f1_score = _opt_float(comp.get("f1_score"))
        existing.roc_auc = _opt_float(comp.get("roc_auc"))
        existing.feature_importance_json = bundle.get("shap_summary", [])
        existing.training_duration_sec = _safe_float(comp.get("duration_sec"), 0.0)
        existing.last_trained_at = datetime.now(timezone.utc).replace(tzinfo=None)


def ensure_seeded_and_trained(db: Session, force_retrain: bool = False) -> dict[str, Any]:
    """
    Populate reference tables, synthetic demonstration datasets (if empty),
    train ML models & save artifacts, and compute initial predictions & notifications.
    """
    settings = get_settings()
    artifacts_dir = settings.artifacts_path
    datasets_dir = settings.datasets_path
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    datasets_dir.mkdir(parents=True, exist_ok=True)

    # 1. Seed default Admin & Analyst users if none exist
    if db.query(User).count() == 0:
        db.add_all(
            [
                User(
                    email="admin@supplychainiq.ai",
                    full_name="Elena Vance (VP Operations)",
                    hashed_password=hash_password("Admin@1234"),
                    role="admin",
                    theme_preference="dark",
                ),
                User(
                    email="analyst@supplychainiq.ai",
                    full_name="Marcus Chen (Lead Analyst)",
                    hashed_password=hash_password("Analyst@1234"),
                    role="analyst",
                    theme_preference="dark",
                ),
            ]
        )
        db.commit()

    # 2. Seed System Settings
    if db.query(SystemSetting).count() == 0:
        db.add_all(
            [
                SystemSetting(
                    setting_key="service_level_target",
                    setting_value="0.95",
                    description="Default target service level (SLA) for AI replenishment optimization",
                ),
                SystemSetting(
                    setting_key="critical_risk_threshold",
                    setting_value="0.72",
                    description="Stockout and delay probability threshold for critical notifications",
                ),
                SystemSetting(
                    setting_key="forecast_horizon_default",
                    setting_value="30",
                    description="Default demand forecast horizon in days (7, 30, or 90)",
                ),
                SystemSetting(
                    setting_key="active_dataset_source",
                    setting_value=SYNTHETIC_LABEL,
                    description="Active dataset provenance label shown across dashboards",
                ),
            ]
        )
        db.commit()

    # 3. Seed Entities & Synthetic Datasets if database is fresh
    if db.query(Product).count() == 0:
        logger.info("Seeding SupplyChain IQ entities and synthetic demonstration datasets...")
        cat_map: dict[str, Category] = {}
        for name, code, desc, hold_rate in CATEGORIES_SPEC:
            cat = Category(name=name, code=code, description=desc, holding_cost_rate=hold_rate)
            db.add(cat)
            cat_map[code] = cat

        sup_map: dict[str, Supplier] = {}
        for name, code, country, city, rel, lt, lt_std, otr, def_rate, email in SUPPLIERS_SPEC:
            sup = Supplier(
                name=name,
                code=code,
                country=country,
                city=city,
                reliability_score=rel,
                avg_lead_time_days=lt,
                lead_time_std_days=lt_std,
                on_time_rate=otr,
                defect_rate=def_rate,
                contact_email=email,
            )
            db.add(sup)
            sup_map[code] = sup

        wh_map: dict[str, Warehouse] = {}
        for name, code, region, country, city, lat, lng, cap, util, op_cost, otd in WAREHOUSES_SPEC:
            wh = Warehouse(
                name=name,
                code=code,
                region=region,
                country=country,
                city=city,
                latitude=lat,
                longitude=lng,
                capacity_units=cap,
                current_utilization_pct=util,
                operating_cost_per_day=op_cost,
                on_time_dispatch_rate=otd,
            )
            db.add(wh)
            wh_map[code] = wh
        db.flush()

        prod_map: dict[str, Product] = {}
        for sku, name, cat_code, sup_code, price, cost, ord_cost, hold_cost, short_cost, lt_days, abc, base_dem in PRODUCTS_SPEC:
            rop = int(round((base_dem / 4.2) * (lt_days + 3.5)))
            ss = int(round((base_dem / 4.2) * 3.0))
            p = Product(
                sku=sku,
                name=name,
                category_id=cat_map[cat_code].id,
                supplier_id=sup_map[sup_code].id,
                unit_price=price,
                unit_cost=cost,
                ordering_cost=ord_cost,
                holding_cost_per_unit_year=hold_cost,
                shortage_cost_per_unit=short_cost,
                lead_time_days=lt_days,
                reorder_level=rop,
                safety_stock=ss,
                abc_class=abc,
                is_synthetic=True,
            )
            db.add(p)
            prod_map[sku] = p
        db.flush()

        gen_info = generate_synthetic_datasets(datasets_dir, days_history=150)
        demand_df = pd.read_csv(gen_info["demand_csv"])
        ship_df = pd.read_csv(gen_info["shipments_csv"])

        # Insert DemandHistory in bulk
        demand_records = [
            DemandHistory(
                product_id=prod_map[row.sku].id,
                warehouse_id=wh_map[row.warehouse_code].id,
                record_date=datetime.strptime(row.record_date, "%Y-%m-%d").date(),
                units_sold=float(row.units_sold),
                revenue=float(row.revenue),
                promo_active=bool(row.promo_active),
                is_holiday=bool(row.is_holiday),
                sell_price=float(row.sell_price),
                data_source=SYNTHETIC_LABEL,
            )
            for row in demand_df.itertuples(index=False)
        ]
        db.bulk_save_objects(demand_records)

        # Insert Inventory positions grounded in recent 30-day demand statistics
        rng = np.random.default_rng(77)
        inv_rows_for_ml = []
        recent_demand = demand_df.sort_values("record_date").groupby(["sku", "warehouse_code"]).tail(30)
        stats = recent_demand.groupby(["sku", "warehouse_code"])["units_sold"].agg(["mean", "std"]).reset_index()

        inv_objects = []
        for idx, row in stats.iterrows():
            prod = prod_map[row["sku"]]
            wh = wh_map[row["warehouse_code"]]
            avg_d = max(1.0, float(row["mean"]))
            std_d = max(0.5, float(row["std"]) if pd.notna(row["std"]) else avg_d * 0.2)

            # Create realistic mix: ~18% critical/low, ~15% overstocked, ~67% healthy
            bucket = idx % 11
            if bucket in (0, 1):
                days_cov = float(rng.uniform(1.8, 4.8))
                on_order = 0 if bucket == 0 else int(avg_d * 6)
            elif bucket == 2:
                days_cov = float(rng.uniform(5.5, max(6.5, prod.lead_time_days * 0.9)))
                on_order = int(avg_d * 8)
            elif bucket == 3:
                days_cov = float(rng.uniform(55.0, 82.0))
                on_order = 0
            else:
                days_cov = float(rng.uniform(15.0, 34.0))
                on_order = int(avg_d * 10) if rng.random() < 0.35 else 0

            on_hand = max(2, int(round(avg_d * days_cov)))
            reserved = int(round(min(on_hand * 0.25, avg_d * 1.1)))
            inv = Inventory(
                product_id=prod.id,
                warehouse_id=wh.id,
                quantity_on_hand=on_hand,
                quantity_reserved=reserved,
                quantity_on_order=on_order,
                avg_daily_demand=round(avg_d, 2),
                demand_std=round(std_d, 2),
            )
            inv_objects.append(inv)
            inv_rows_for_ml.append(
                {
                    "quantity_on_hand": on_hand,
                    "quantity_reserved": reserved,
                    "quantity_on_order": on_order,
                    "avg_daily_demand": avg_d,
                    "demand_std": std_d,
                    "lead_time_days": prod.lead_time_days,
                    "reorder_level": prod.reorder_level,
                    "safety_stock": prod.safety_stock,
                }
            )
        db.add_all(inv_objects)
        db.flush()

        # Insert Orders, OrderItems, and Shipments in batches for fast cloud DB seeding
        order_objs: list[Order] = []
        ship_meta: list[tuple[Any, Product, Warehouse, datetime, datetime, datetime, datetime | None, float]] = []
        for row in ship_df.itertuples(index=False):
            prod = prod_map[row.sku]
            wh = wh_map[row.warehouse_code]
            order_dt = datetime.fromisoformat(row.order_date)
            shipped_dt = datetime.fromisoformat(row.shipped_at)
            expected_dt = datetime.fromisoformat(row.expected_delivery_at)
            delivered_dt = datetime.fromisoformat(row.delivered_at) if isinstance(row.delivered_at, str) and row.delivered_at else None
            line_total = round(float(row.quantity) * float(row.unit_price), 2)

            order = Order(
                order_number=row.order_number,
                warehouse_id=wh.id,
                order_date=order_dt,
                order_priority=row.order_priority,
                status="Delivered" if delivered_dt else "Processing",
                total_amount=line_total,
                customer_region=row.destination_region,
                customer_country=row.destination_country,
                customer_city=row.destination_city,
                data_source=SYNTHETIC_LABEL,
            )
            order_objs.append(order)
            ship_meta.append((row, prod, wh, order_dt, shipped_dt, expected_dt, delivered_dt, line_total))

        db.add_all(order_objs)
        db.flush()

        order_items = []
        shipments = []
        for order, (row, prod, wh, _odt, shipped_dt, expected_dt, delivered_dt, line_total) in zip(order_objs, ship_meta):
            order_items.append(
                OrderItem(
                    order_id=order.id,
                    product_id=prod.id,
                    quantity=int(row.quantity),
                    unit_price=float(row.unit_price),
                    discount_pct=0.0,
                    line_total=line_total,
                )
            )
            shipments.append(
                Shipment(
                    tracking_number=row.tracking_number,
                    order_id=order.id,
                    origin_warehouse_id=wh.id,
                    carrier=row.carrier,
                    shipping_mode=row.shipping_mode,
                    origin_lat=float(row.origin_lat),
                    origin_lng=float(row.origin_lng),
                    destination_city=row.destination_city,
                    destination_country=row.destination_country,
                    destination_region=row.destination_region,
                    destination_lat=float(row.destination_lat),
                    destination_lng=float(row.destination_lng),
                    distance_km=float(row.distance_km),
                    processing_time_hours=float(row.processing_time_hours),
                    scheduled_days=float(row.scheduled_days),
                    actual_days=float(row.actual_days) if pd.notna(row.actual_days) and str(row.actual_days) != "" else None,
                    status=row.status,
                    delay_probability=0.72 if int(row.late_delivery_risk) == 1 else 0.14,
                    predicted_status="Delayed" if int(row.late_delivery_risk) == 1 else "On-Time",
                    risk_level="High" if int(row.late_delivery_risk) == 1 else "Low",
                    shipped_at=shipped_dt,
                    expected_delivery_at=expected_dt,
                    delivered_at=delivered_dt,
                    is_simulated=True,
                )
            )
        db.bulk_save_objects(order_items)
        db.bulk_save_objects(shipments)

        db.commit()
        logger.info("Initial data seeded successfully.")

    # 4. Load or train ML models and ensure DB metrics & predictions are populated
    def _safe_load(loader):
        if force_retrain:
            return None
        try:
            return loader(artifacts_dir)
        except Exception as exc:
            logger.warning("Artifact load failed (%s); retraining from database.", exc)
            return None

    demand_bundle = _safe_load(load_demand_bundle)
    demand_trained = False
    if demand_bundle is None:
        demand_df = _load_demand_df_from_db(db)
        if not demand_df.empty:
            demand_bundle = train_demand_models(demand_df, artifacts_dir, dataset_source=SYNTHETIC_LABEL)
            demand_trained = True
    if demand_bundle is not None and (demand_trained or db.query(ModelPerformance).filter(ModelPerformance.task_type == "regression").count() == 0):
        _upsert_model_performance(db, "regression", demand_bundle)
    if demand_bundle is not None and (demand_trained or db.query(DemandForecast).count() == 0):
        try:
            demand_df = _load_demand_df_from_db(db)
            if not demand_df.empty:
                _refresh_demand_forecasts(db, demand_df, demand_bundle)
        except Exception as exc:
            db.rollback()
            logger.exception("Pre-computing demand forecast cache failed (non-fatal): %s", exc)

    inv_bundle = _safe_load(load_inventory_bundle)
    inv_trained = False
    if inv_bundle is None:
        inv_df = _load_inventory_df_from_db(db)
        if not inv_df.empty:
            inv_bundle = train_inventory_models(inv_df, artifacts_dir, dataset_source=SYNTHETIC_LABEL)
            inv_trained = True
    if inv_bundle is not None and (inv_trained or db.query(ModelPerformance).filter(ModelPerformance.model_key == "inventory_xgboost").count() == 0):
        _upsert_model_performance(db, "classification", inv_bundle)
    if inv_bundle is not None and (inv_trained or db.query(ReplenishmentRecommendation).count() == 0):
        _score_and_persist_inventory(db, inv_bundle)
        _generate_initial_replenishment(db)

    deliv_bundle = _safe_load(load_delivery_bundle)
    deliv_trained = False
    if deliv_bundle is None:
        ship_df = _load_shipments_df_from_db(db)
        if not ship_df.empty:
            deliv_bundle = train_delivery_models(ship_df, artifacts_dir, dataset_source=SYNTHETIC_LABEL)
            deliv_trained = True
    if deliv_bundle is not None and (deliv_trained or db.query(ModelPerformance).filter(ModelPerformance.model_key == "delivery_xgboost").count() == 0):
        _upsert_model_performance(db, "classification", deliv_bundle)
        _score_active_shipments(db, deliv_bundle)

    if db.query(Notification).count() == 0:
        _generate_risk_notifications(db)

    db.commit()
    return {"status": "ready", "models_trained": db.query(ModelPerformance).count()}


def _load_demand_df_from_db(db: Session) -> pd.DataFrame:
    rows = (
        db.query(
            DemandHistory.record_date,
            Product.sku,
            Product.name.label("product_name"),
            Category.code.label("category_code"),
            Warehouse.code.label("warehouse_code"),
            DemandHistory.units_sold,
            DemandHistory.sell_price,
            DemandHistory.revenue,
            DemandHistory.promo_active,
            DemandHistory.is_holiday,
            DemandHistory.data_source,
        )
        .join(Product, DemandHistory.product_id == Product.id)
        .join(Category, Product.category_id == Category.id)
        .join(Warehouse, DemandHistory.warehouse_id == Warehouse.id)
        .all()
    )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(
        [
            {
                "record_date": r.record_date.isoformat(),
                "sku": r.sku,
                "product_name": r.product_name,
                "category_code": r.category_code,
                "warehouse_code": r.warehouse_code,
                "units_sold": r.units_sold,
                "sell_price": r.sell_price,
                "revenue": r.revenue,
                "promo_active": int(r.promo_active),
                "is_holiday": int(r.is_holiday),
                "data_source": r.data_source,
            }
            for r in rows
        ]
    )


def _load_inventory_df_from_db(db: Session) -> pd.DataFrame:
    rows = (
        db.query(Inventory, Product)
        .join(Product, Inventory.product_id == Product.id)
        .all()
    )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(
        [
            {
                "inventory_id": inv.id,
                "quantity_on_hand": inv.quantity_on_hand,
                "quantity_reserved": inv.quantity_reserved,
                "quantity_on_order": inv.quantity_on_order,
                "avg_daily_demand": inv.avg_daily_demand,
                "demand_std": inv.demand_std,
                "lead_time_days": prod.lead_time_days,
                "reorder_level": prod.reorder_level,
                "safety_stock": prod.safety_stock,
            }
            for inv, prod in rows
        ]
    )


def _load_shipments_df_from_db(db: Session) -> pd.DataFrame:
    rows = (
        db.query(Shipment, Warehouse.code.label("warehouse_code"), Order.order_priority)
        .join(Warehouse, Shipment.origin_warehouse_id == Warehouse.id)
        .join(Order, Shipment.order_id == Order.id)
        .all()
    )
    if not rows:
        return pd.DataFrame()
    records = []
    for s, wh_code, prio in rows:
        late = 1 if (s.actual_days is not None and s.actual_days > s.scheduled_days) or s.status == "Delayed" else 0
        records.append(
            {
                "tracking_number": s.tracking_number,
                "warehouse_code": wh_code,
                "origin_lat": s.origin_lat,
                "origin_lng": s.origin_lng,
                "destination_city": s.destination_city,
                "destination_country": s.destination_country,
                "destination_region": s.destination_region,
                "destination_lat": s.destination_lat,
                "destination_lng": s.destination_lng,
                "distance_km": s.distance_km,
                "carrier": s.carrier,
                "shipping_mode": s.shipping_mode,
                "order_priority": prio,
                "processing_time_hours": s.processing_time_hours,
                "scheduled_days": s.scheduled_days,
                "actual_days": s.actual_days if s.actual_days is not None else s.scheduled_days,
                "late_delivery_risk": late,
                "shipped_at": s.shipped_at.isoformat(),
            }
        )
    return pd.DataFrame(records)


def _score_and_persist_inventory(db: Session, inv_bundle: dict[str, Any]) -> None:
    rows = db.query(Inventory, Product).join(Product, Inventory.product_id == Product.id).all()
    if not rows:
        return
    inv_df = pd.DataFrame(
        [
            {
                "quantity_on_hand": inv.quantity_on_hand,
                "quantity_reserved": inv.quantity_reserved,
                "quantity_on_order": inv.quantity_on_order,
                "avg_daily_demand": inv.avg_daily_demand,
                "demand_std": inv.demand_std,
                "lead_time_days": prod.lead_time_days,
                "reorder_level": prod.reorder_level,
                "safety_stock": prod.safety_stock,
            }
            for inv, prod in rows
        ]
    )
    scored = score_inventory_dataframe(inv_df, inv_bundle)
    for (inv, _prod), res in zip(rows, scored):
        inv.stockout_probability = _safe_float(res["stockout_probability"])
        inv.risk_score = _safe_float(res["risk_score"])
        inv.risk_level = str(res["risk_level"])
        inv.estimated_stockout_date = res["estimated_stockout_date"]
        inv.excess_units = int(res["excess_units"])
        inv.status = str(res["status"])
    db.flush()


def _refresh_demand_forecasts(db: Session, demand_df: pd.DataFrame, demand_bundle: dict[str, Any]) -> None:
    db.query(DemandForecast).delete()
    # Persist 30-day aggregate forecasts per product (warehouse_id=None denotes network-wide rollup)
    products = db.query(Product).order_by(Product.id).all()
    forecast_rows: list[DemandForecast] = []
    for prod in products:
        sub = demand_df[demand_df["sku"] == prod.sku]
        if sub.empty:
            continue
        res = forecast_future_demand(sub, demand_bundle, horizon_days=30)
        for pt in res["series"]:
            if pt["actual_demand"] is None:
                pred_val = _safe_float(pt.get("predicted_demand"), 0.0)
                low_val = _safe_float(pt.get("lower_bound"), 0.0)
                high_val = _safe_float(pt.get("upper_bound"), pred_val)
                forecast_rows.append(
                    DemandForecast(
                        product_id=int(prod.id),
                        warehouse_id=None,
                        forecast_date=pt["date"],
                        horizon_days=30,
                        model_name=str(res["selected_model"])[:64],
                        predicted_demand=pred_val,
                        lower_bound=low_val,
                        upper_bound=max(low_val, high_val),
                    )
                )
    if forecast_rows:
        db.bulk_save_objects(forecast_rows)
    db.flush()


def _generate_initial_replenishment(db: Session) -> None:
    db.query(ReplenishmentRecommendation).delete()
    rows = (
        db.query(Inventory, Product, Supplier)
        .join(Product, Inventory.product_id == Product.id)
        .join(Supplier, Product.supplier_id == Supplier.id)
        .all()
    )
    for inv, prod, sup in rows:
        opt = optimize_replenishment(
            current_stock=inv.quantity_on_hand,
            quantity_on_order=inv.quantity_on_order,
            avg_daily_demand=inv.avg_daily_demand,
            demand_std=inv.demand_std,
            lead_time_days=prod.lead_time_days,
            lead_time_std_days=sup.lead_time_std_days,
            ordering_cost=prod.ordering_cost,
            holding_cost_per_unit_year=prod.holding_cost_per_unit_year,
            shortage_cost_per_unit=prod.shortage_cost_per_unit,
        )
        if opt["recommended_order_qty"] > 0 or opt["urgency"] in ("Critical", "High"):
            db.add(
                ReplenishmentRecommendation(
                    product_id=int(prod.id),
                    warehouse_id=int(inv.warehouse_id),
                    current_stock=int(inv.quantity_on_hand),
                    optimal_stock=int(opt["optimal_stock"]),
                    reorder_point=int(opt["reorder_point"]),
                    safety_stock=int(opt["safety_stock"]),
                    eoq=int(opt["eoq"]),
                    recommended_order_qty=int(opt["recommended_order_qty"]),
                    estimated_holding_cost=_safe_float(opt["estimated_holding_cost"]),
                    estimated_shortage_cost=_safe_float(opt["estimated_shortage_cost"]),
                    potential_savings=_safe_float(opt["potential_savings"]),
                    urgency=str(opt["urgency"]),
                    reason=str(opt["reason"]),
                    status="Pending",
                )
            )
    db.flush()


def _score_active_shipments(db: Session, deliv_bundle: dict[str, Any]) -> None:
    active_rows = (
        db.query(Shipment, Warehouse.code.label("warehouse_code"), Order.order_priority)
        .join(Warehouse, Shipment.origin_warehouse_id == Warehouse.id)
        .join(Order, Shipment.order_id == Order.id)
        .filter(Shipment.status.in_(["In Transit", "At Risk", "Preparing"]))
        .all()
    )
    for s, wh_code, prio in active_rows:
        row_df = pd.DataFrame(
            [
                {
                    "warehouse_code": wh_code,
                    "origin_lat": s.origin_lat,
                    "origin_lng": s.origin_lng,
                    "destination_city": s.destination_city,
                    "destination_country": s.destination_country,
                    "destination_region": s.destination_region,
                    "destination_lat": s.destination_lat,
                    "destination_lng": s.destination_lng,
                    "distance_km": s.distance_km,
                    "carrier": s.carrier,
                    "shipping_mode": s.shipping_mode,
                    "order_priority": prio,
                    "processing_time_hours": s.processing_time_hours,
                    "scheduled_days": s.scheduled_days,
                }
            ]
        )
        pred = predict_shipment_delay(row_df, deliv_bundle)
        s.delay_probability = _safe_float(pred["delay_probability"])
        s.predicted_status = str(pred["predicted_status"])
        s.risk_level = str(pred["risk_level"])
        s.contributing_factors_json = {"factors": pred["contributing_factors"], "explanation": pred["business_explanation"]}
        if s.status != "Preparing" and _safe_float(pred["delay_probability"]) >= 0.55:
            s.status = "At Risk"
    db.flush()


def _generate_risk_notifications(db: Session) -> None:
    crit_inv = (
        db.query(Inventory, Product, Warehouse)
        .join(Product, Inventory.product_id == Product.id)
        .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
        .filter(Inventory.risk_level == "Critical")
        .order_by(Inventory.risk_score.desc())
        .limit(5)
        .all()
    )
    for inv, prod, wh in crit_inv:
        db.add(
            Notification(
                title=f"Critical Stockout Risk: {prod.sku}",
                message=f"{prod.name} at {wh.name} has {inv.quantity_on_hand} units on hand ({inv.stockout_probability*100:.0f}% stockout probability).",
                severity="critical",
                category="inventory",
                entity_type="inventory",
                entity_id=inv.id,
            )
        )

    risk_ships = (
        db.query(Shipment)
        .filter(Shipment.status.in_(["At Risk", "Delayed"]))
        .order_by(Shipment.delay_probability.desc())
        .limit(4)
        .all()
    )
    for s in risk_ships:
        db.add(
            Notification(
                title=f"Delivery Delay Alert: {s.tracking_number}",
                message=f"Shipment to {s.destination_city}, {s.destination_country} via {s.carrier} flagged at {s.delay_probability*100:.0f}% delay risk.",
                severity="warning" if s.delay_probability < 0.78 else "critical",
                category="shipment",
                entity_type="shipment",
                entity_id=s.id,
            )
        )
    db.flush()
