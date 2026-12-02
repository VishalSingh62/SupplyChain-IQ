from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.ml.delivery_prediction.trainer import (
    load_delivery_bundle,
    predict_shipment_delay,
    train_delivery_models,
)
from app.models.entities import Order, Shipment, User, Warehouse
from app.schemas.schemas import DelayPredictRequest, DelayPredictResponse
from app.services.auth_service import get_current_user
from app.services.seed_service import _load_shipments_df_from_db, _upsert_model_performance
from app.utils.geo import haversine_km

router = APIRouter(prefix="/api/shipments", tags=["Shipments & Delay Prediction"])


@router.get("")
def list_shipments(
    status: Optional[str] = Query(default=None),
    carrier: Optional[str] = Query(default=None),
    region: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=1, le=300),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = (
        db.query(Shipment, Warehouse, Order)
        .join(Warehouse, Shipment.origin_warehouse_id == Warehouse.id)
        .join(Order, Shipment.order_id == Order.id)
    )
    if status:
        query = query.filter(Shipment.status == status)
    if carrier:
        query = query.filter(Shipment.carrier == carrier)
    if region:
        query = query.filter(Shipment.destination_region == region)
    if risk_level:
        query = query.filter(Shipment.risk_level == risk_level)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (Shipment.tracking_number.ilike(like))
            | (Shipment.destination_city.ilike(like))
            | (Shipment.destination_country.ilike(like))
        )

    total = query.count()
    rows = (
        query.order_by(Shipment.shipped_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = [
        {
            "id": s.id,
            "tracking_number": s.tracking_number,
            "order_number": ord_obj.order_number,
            "order_priority": ord_obj.order_priority,
            "origin_warehouse_id": wh.id,
            "origin_warehouse_name": wh.name,
            "origin_warehouse_code": wh.code,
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
            "processing_time_hours": s.processing_time_hours,
            "scheduled_days": s.scheduled_days,
            "actual_days": s.actual_days,
            "status": s.status,
            "delay_probability": s.delay_probability,
            "predicted_status": s.predicted_status,
            "risk_level": s.risk_level,
            "contributing_factors": (s.contributing_factors_json or {}).get("factors", []),
            "explanation": (s.contributing_factors_json or {}).get("explanation", ""),
            "shipped_at": s.shipped_at.isoformat(),
            "expected_delivery_at": s.expected_delivery_at.isoformat(),
            "delivered_at": s.delivered_at.isoformat() if s.delivered_at else None,
            "is_simulated": s.is_simulated,
        }
        for s, wh, ord_obj in rows
    ]

    warehouses = [
        {
            "id": w.id,
            "name": w.name,
            "code": w.code,
            "region": w.region,
            "city": w.city,
            "country": w.country,
            "latitude": w.latitude,
            "longitude": w.longitude,
            "utilization_pct": w.current_utilization_pct,
        }
        for w in db.query(Warehouse).all()
    ]

    carriers = [c[0] for c in db.query(Shipment.carrier).distinct().all()]
    regions = [r[0] for r in db.query(Shipment.destination_region).distinct().all()]

    return {
        "items": items,
        "warehouses": warehouses,
        "filters": {"carriers": sorted(carriers), "regions": sorted(regions)},
        "pagination": {"page": page, "page_size": page_size, "total": total},
        "tracking_note": "Simulated logistics telemetry & dataset coordinates (not live GPS feed).",
    }


@router.post("/predict-delay", response_model=DelayPredictResponse)
def predict_delay(
    payload: DelayPredictRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    wh = db.query(Warehouse).filter(Warehouse.id == payload.origin_warehouse_id).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Origin warehouse not found")

    settings = get_settings()
    bundle = load_delivery_bundle(settings.artifacts_path)
    if bundle is None:
        ship_df = _load_shipments_df_from_db(db)
        if ship_df.empty:
            raise HTTPException(status_code=400, detail="No shipment training data available")
        bundle = train_delivery_models(ship_df, settings.artifacts_path)
        _upsert_model_performance(db, "classification", bundle)
        db.commit()

    # Use provided coordinates or look up known city coordinates from existing shipments
    d_lat = payload.destination_lat
    d_lng = payload.destination_lng
    if d_lat is None or d_lng is None:
        ref = (
            db.query(Shipment)
            .filter(Shipment.destination_city.ilike(payload.destination_city.strip()))
            .first()
        )
        if ref:
            d_lat, d_lng = ref.destination_lat, ref.destination_lng
        else:
            d_lat, d_lng = 48.8566, 2.3522  # fallback reference hub

    dist_km = haversine_km(wh.latitude, wh.longitude, d_lat, d_lng)
    record_df = pd.DataFrame(
        [
            {
                "warehouse_code": wh.code,
                "origin_lat": wh.latitude,
                "origin_lng": wh.longitude,
                "destination_city": payload.destination_city,
                "destination_country": payload.destination_country,
                "destination_region": payload.destination_region,
                "destination_lat": d_lat,
                "destination_lng": d_lng,
                "distance_km": dist_km,
                "carrier": payload.carrier,
                "shipping_mode": payload.shipping_mode,
                "order_priority": payload.order_priority,
                "processing_time_hours": payload.processing_time_hours,
                "scheduled_days": payload.scheduled_days,
            }
        ]
    )

    pred = predict_shipment_delay(record_df, bundle)
    return DelayPredictResponse(distance_km=dist_km, **pred)
