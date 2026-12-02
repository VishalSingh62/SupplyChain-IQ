from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.ml.demand_forecasting.trainer import (
    forecast_future_demand,
    load_demand_bundle,
    train_demand_models,
)
from app.models.entities import Category, DemandHistory, ModelPerformance, Product, User, Warehouse
from app.schemas.schemas import DemandTrainRequest
from app.services.auth_service import get_current_user, require_admin
from app.services.seed_service import _load_demand_df_from_db, _refresh_demand_forecasts, _upsert_model_performance

router = APIRouter(prefix="/api/demand", tags=["Demand Forecasting"])


@router.get("/forecast")
def get_demand_forecast(
    product_id: Optional[int] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    warehouse_id: Optional[int] = Query(default=None),
    horizon_days: int = Query(default=30, ge=7, le=90),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    bundle = load_demand_bundle(settings.artifacts_path)
    if bundle is None:
        full_df = _load_demand_df_from_db(db)
        if full_df.empty:
            raise HTTPException(status_code=404, detail="No demand history available")
        bundle = train_demand_models(full_df, settings.artifacts_path)
        _upsert_model_performance(db, "regression", bundle)
        db.commit()

    query = (
        db.query(
            DemandHistory.record_date,
            Product.sku,
            Product.name.label("product_name"),
            Category.code.label("category_code"),
            Category.name.label("category_name"),
            Warehouse.code.label("warehouse_code"),
            Warehouse.name.label("warehouse_name"),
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
    )
    if product_id is not None:
        query = query.filter(DemandHistory.product_id == product_id)
    if category_id is not None:
        query = query.filter(Product.category_id == category_id)
    if warehouse_id is not None:
        query = query.filter(DemandHistory.warehouse_id == warehouse_id)

    rows = query.all()
    if not rows:
        raise HTTPException(status_code=404, detail="No demand records match the selected filters")

    df = pd.DataFrame(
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
            }
            for r in rows
        ]
    )

    result = forecast_future_demand(df, bundle, horizon_days=horizon_days)

    prod_label = rows[0].product_name if product_id is not None else "All Products Portfolio"
    cat_label = rows[0].category_name if category_id is not None else "All Categories"
    wh_label = rows[0].warehouse_name if warehouse_id is not None else "All Warehouses"
    best_comp = next((c for c in bundle["comparison"] if c.get("is_best")), bundle["comparison"][0])

    # Include filter options for UI
    products = [{"id": p.id, "sku": p.sku, "name": p.name, "category_id": p.category_id} for p in db.query(Product).order_by(Product.sku).all()]
    categories = [{"id": c.id, "name": c.name, "code": c.code} for c in db.query(Category).order_by(Category.name).all()]
    warehouses = [{"id": w.id, "code": w.code, "name": w.name} for w in db.query(Warehouse).order_by(Warehouse.code).all()]

    return {
        "product_id": product_id,
        "product_name": prod_label,
        "category_name": cat_label,
        "warehouse_id": warehouse_id,
        "warehouse_name": wh_label,
        "horizon_days": horizon_days,
        "selected_model": result["selected_model"],
        "dataset_source": bundle.get("dataset_source", rows[0].data_source),
        "metrics": {
            "mae": best_comp.get("mae"),
            "rmse": best_comp.get("rmse"),
            "mape": best_comp.get("mape"),
            "r2_score": best_comp.get("r2_score"),
        },
        "model_comparison": bundle["comparison"],
        "series": [
            {
                "date": pt["date"].isoformat(),
                "actual_demand": pt["actual_demand"],
                "predicted_demand": pt["predicted_demand"],
                "lower_bound": pt["lower_bound"],
                "upper_bound": pt["upper_bound"],
            }
            for pt in result["series"]
        ],
        "shap_summary": bundle.get("shap_summary", []),
        "shap_local": result["shap_local"],
        "business_explanation": result["business_explanation"],
        "filters": {
            "products": products,
            "categories": categories,
            "warehouses": warehouses,
        },
    }


@router.post("/train")
def train_demand(
    _payload: DemandTrainRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    settings = get_settings()
    df = _load_demand_df_from_db(db)
    if df.empty:
        raise HTTPException(status_code=400, detail="Cannot train demand model without demand history")
    source = str(df["data_source"].iloc[0]) if "data_source" in df.columns else "Uploaded Custom Dataset"
    bundle = train_demand_models(df, settings.artifacts_path, dataset_source=source)
    _upsert_model_performance(db, "regression", bundle)
    _refresh_demand_forecasts(db, df, bundle)
    db.commit()
    return {
        "status": "trained",
        "best_algorithm": bundle["best_algorithm"],
        "sample_count": bundle["sample_count"],
        "comparison": bundle["comparison"],
    }
