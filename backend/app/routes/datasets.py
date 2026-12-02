import io
from datetime import datetime

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.ml.delivery_prediction.trainer import train_delivery_models
from app.ml.demand_forecasting.trainer import train_demand_models
from app.ml.pipelines.dataco_pipeline import normalize_dataco_dataframe
from app.ml.pipelines.m5_pipeline import normalize_m5_dataframe
from app.models.entities import (
    Category,
    DemandHistory,
    Notification,
    Order,
    OrderItem,
    Product,
    Shipment,
    Supplier,
    SystemSetting,
    User,
    Warehouse,
)
from app.services.auth_service import get_current_user
from app.services.seed_service import (
    _load_demand_df_from_db,
    _load_shipments_df_from_db,
    _refresh_demand_forecasts,
    _score_active_shipments,
    _upsert_model_performance,
)

router = APIRouter(prefix="/api/datasets", tags=["Dataset Upload & Ingestion"])


@router.post("/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    dataset_type: str = Form(default="auto"),
    retrain_models: bool = Form(default=True),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported")

    raw_bytes = await file.read()
    if len(raw_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="CSV file exceeds 15MB upload limit")

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV file: {exc}") from exc

    if df.empty:
        raise HTTPException(status_code=400, detail="Uploaded CSV contains zero rows")

    cols = set(df.columns)
    detected_type = dataset_type
    if dataset_type == "auto":
        if {"Shipping Mode", "shipping_mode", "Late_delivery_risk", "carrier", "tracking_number"} & cols:
            detected_type = "shipments"
        else:
            detected_type = "demand"

    settings = get_settings()
    settings.datasets_path.mkdir(parents=True, exist_ok=True)
    saved_path = settings.datasets_path / f"uploaded_{detected_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    saved_path.write_bytes(raw_bytes)

    label = f"Uploaded Custom Dataset ({file.filename})"
    inserted = 0

    if detected_type == "demand":
        try:
            clean_df = normalize_m5_dataframe(df)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        default_cat = db.query(Category).first()
        default_sup = db.query(Supplier).first()
        default_wh = db.query(Warehouse).first()
        wh_by_code = {w.code: w for w in db.query(Warehouse).all()}
        prod_by_sku = {p.sku: p for p in db.query(Product).all()}
        cat_by_code = {c.code: c for c in db.query(Category).all()}

        for row in clean_df.itertuples(index=False):
            sku = str(row.sku)
            wh_code = str(row.warehouse_code)
            wh = wh_by_code.get(wh_code, default_wh)
            prod = prod_by_sku.get(sku)
            if prod is None:
                cat = cat_by_code.get(str(row.category_code), default_cat)
                prod = Product(
                    sku=sku,
                    name=str(getattr(row, "product_name", f"Custom Product {sku}")),
                    category_id=cat.id,
                    supplier_id=default_sup.id,
                    unit_price=float(row.sell_price),
                    unit_cost=round(float(row.sell_price) * 0.62, 2),
                    is_synthetic=False,
                )
                db.add(prod)
                db.flush()
                prod_by_sku[sku] = prod

            rec_date = row.record_date.date() if hasattr(row.record_date, "date") else pd.to_datetime(row.record_date).date()
            existing = (
                db.query(DemandHistory)
                .filter(
                    DemandHistory.product_id == prod.id,
                    DemandHistory.warehouse_id == wh.id,
                    DemandHistory.record_date == rec_date,
                )
                .first()
            )
            if existing:
                existing.units_sold = float(row.units_sold)
                existing.revenue = float(row.revenue)
                existing.sell_price = float(row.sell_price)
                existing.promo_active = bool(row.promo_active)
                existing.is_holiday = bool(row.is_holiday)
                existing.data_source = label
            else:
                db.add(
                    DemandHistory(
                        product_id=prod.id,
                        warehouse_id=wh.id,
                        record_date=rec_date,
                        units_sold=float(row.units_sold),
                        revenue=float(row.revenue),
                        promo_active=bool(row.promo_active),
                        is_holiday=bool(row.is_holiday),
                        sell_price=float(row.sell_price),
                        data_source=label,
                    )
                )
                inserted += 1
        db.commit()

        retrained_algo = None
        if retrain_models:
            full_df = _load_demand_df_from_db(db)
            bundle = train_demand_models(full_df, settings.artifacts_path, dataset_source=label)
            _upsert_model_performance(db, "regression", bundle)
            _refresh_demand_forecasts(db, full_df, bundle)
            retrained_algo = bundle["best_algorithm"]

        db.add(
            Notification(
                title="Custom Demand Dataset Ingested",
                message=f"Processed {len(clean_df)} rows from {file.filename}.",
                severity="info",
                category="system",
            )
        )
        setting = db.query(SystemSetting).filter(SystemSetting.setting_key == "active_dataset_source").first()
        if setting:
            setting.setting_value = label
        db.commit()

        return {
            "status": "success",
            "dataset_type": "demand",
            "rows_processed": len(clean_df),
            "rows_inserted": inserted,
            "retrained_model": retrained_algo,
            "dataset_source": label,
        }

    # Shipments (DataCo) pipeline
    try:
        clean_ship = normalize_dataco_dataframe(df)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid shipments CSV: {exc}") from exc

    wh_by_code = {w.code: w for w in db.query(Warehouse).all()}
    default_wh = db.query(Warehouse).first()
    default_prod = db.query(Product).first()

    for idx, row in clean_ship.iterrows():
        wh = wh_by_code.get(str(row["warehouse_code"]), default_wh)
        trk = str(row.get("tracking_number") or f"TRK-UPL-{datetime.utcnow().strftime('%H%M%S')}-{idx}")
        if db.query(Shipment).filter(Shipment.tracking_number == trk).first():
            continue
        ord_num = str(row.get("order_number") or f"ORD-UPL-{datetime.utcnow().strftime('%H%M%S')}-{idx}")
        order_obj = db.query(Order).filter(Order.order_number == ord_num).first()
        if not order_obj:
            order_obj = Order(
                order_number=ord_num,
                warehouse_id=wh.id,
                order_date=datetime.utcnow(),
                order_priority=str(row["order_priority"]),
                status="Processing",
                total_amount=float(default_prod.unit_price * 5) if default_prod else 500.0,
                customer_region=str(row["destination_region"]),
                customer_country=str(row["destination_country"]),
                customer_city=str(row["destination_city"]),
                data_source=label,
            )
            db.add(order_obj)
            db.flush()
            if default_prod:
                db.add(
                    OrderItem(
                        order_id=order_obj.id,
                        product_id=default_prod.id,
                        quantity=5,
                        unit_price=default_prod.unit_price,
                        discount_pct=0.0,
                        line_total=round(default_prod.unit_price * 5, 2),
                    )
                )

        ship = Shipment(
            tracking_number=trk,
            order_id=order_obj.id,
            origin_warehouse_id=wh.id,
            carrier=str(row["carrier"]),
            shipping_mode=str(row["shipping_mode"]),
            origin_lat=float(row["origin_lat"]),
            origin_lng=float(row["origin_lng"]),
            destination_city=str(row["destination_city"]),
            destination_country=str(row["destination_country"]),
            destination_region=str(row["destination_region"]),
            destination_lat=float(row["destination_lat"]),
            destination_lng=float(row["destination_lng"]),
            distance_km=float(row["distance_km"]),
            processing_time_hours=float(row["processing_time_hours"]),
            scheduled_days=float(row["scheduled_days"]),
            actual_days=float(row["actual_days"]) if pd.notna(row.get("actual_days")) else None,
            status="In Transit",
            delay_probability=0.5 if int(row["late_delivery_risk"]) == 1 else 0.15,
            predicted_status="At Risk" if int(row["late_delivery_risk"]) == 1 else "On-Time",
            risk_level="High" if int(row["late_delivery_risk"]) == 1 else "Low",
            shipped_at=datetime.utcnow(),
            expected_delivery_at=datetime.utcnow(),
            is_simulated=False,
        )
        db.add(ship)
        inserted += 1

    db.commit()
    retrained_algo = None
    if retrain_models:
        full_ship = _load_shipments_df_from_db(db)
        bundle = train_delivery_models(full_ship, settings.artifacts_path, dataset_source=label)
        _upsert_model_performance(db, "classification", bundle)
        _score_active_shipments(db, bundle)
        retrained_algo = bundle["best_algorithm"]
        db.commit()

    return {
        "status": "success",
        "dataset_type": "shipments",
        "rows_processed": len(clean_ship),
        "rows_inserted": inserted,
        "retrained_model": retrained_algo,
        "dataset_source": label,
    }
