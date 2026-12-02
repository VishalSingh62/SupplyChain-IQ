from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.ml.inventory_prediction.trainer import (
    explain_inventory_item,
    load_inventory_bundle,
    score_inventory_dataframe,
    train_inventory_models,
)
from app.models.entities import Category, Inventory, Product, Supplier, User, Warehouse
from app.schemas.schemas import InventoryPredictRequest
from app.services.auth_service import get_current_user
from app.services.seed_service import _load_inventory_df_from_db, _score_and_persist_inventory, _upsert_model_performance

router = APIRouter(prefix="/api/inventory", tags=["Inventory Intelligence"])


@router.get("/overview")
def inventory_overview(
    warehouse_id: Optional[int] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = (
        db.query(Inventory, Product, Category, Warehouse, Supplier)
        .join(Product, Inventory.product_id == Product.id)
        .join(Category, Product.category_id == Category.id)
        .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
        .join(Supplier, Product.supplier_id == Supplier.id)
    )
    if warehouse_id is not None:
        query = query.filter(Inventory.warehouse_id == warehouse_id)
    if category_id is not None:
        query = query.filter(Product.category_id == category_id)
    if risk_level:
        query = query.filter(Inventory.risk_level == risk_level)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter((Product.name.ilike(like)) | (Product.sku.ilike(like)))

    all_rows = query.order_by(Inventory.risk_score.desc()).all()
    total = len(all_rows)
    start = (page - 1) * page_size
    paged = all_rows[start : start + page_size]

    items = []
    for inv, prod, cat, wh, sup in paged:
        available = max(0, inv.quantity_on_hand - inv.quantity_reserved)
        dos = round(available / max(0.25, inv.avg_daily_demand), 1)
        inv_val = round(inv.quantity_on_hand * prod.unit_cost, 2)
        annual_cogs = inv.avg_daily_demand * 365.0 * prod.unit_cost
        turnover = round(annual_cogs / max(1.0, inv_val), 2)

        if inv.risk_level == "Critical":
            action = f"Expedite emergency PO ({max(1, prod.reorder_level - inv.quantity_on_hand + prod.safety_stock)} units)"
        elif inv.risk_level == "High":
            action = "Schedule AI replenishment batch immediately"
        elif inv.excess_units > 0:
            action = f"Transfer {inv.excess_units} excess units to active hubs"
        else:
            action = "Maintain automated ROP threshold"

        items.append(
            {
                "id": inv.id,
                "product_id": prod.id,
                "sku": prod.sku,
                "product_name": prod.name,
                "category_name": cat.name,
                "abc_class": prod.abc_class,
                "warehouse_id": wh.id,
                "warehouse_name": wh.name,
                "warehouse_code": wh.code,
                "supplier_name": sup.name,
                "lead_time_days": prod.lead_time_days,
                "quantity_on_hand": inv.quantity_on_hand,
                "quantity_reserved": inv.quantity_reserved,
                "quantity_on_order": inv.quantity_on_order,
                "reorder_level": prod.reorder_level,
                "safety_stock": prod.safety_stock,
                "avg_daily_demand": inv.avg_daily_demand,
                "demand_std": inv.demand_std,
                "days_of_supply": dos,
                "inventory_value": inv_val,
                "turnover_ratio": turnover,
                "stockout_probability": inv.stockout_probability,
                "risk_score": inv.risk_score,
                "risk_level": inv.risk_level,
                "estimated_stockout_date": inv.estimated_stockout_date.isoformat() if inv.estimated_stockout_date else None,
                "excess_units": inv.excess_units,
                "status": inv.status,
                "recommended_action": action,
            }
        )

    # Aggregate summary metrics across filtered rows
    summary = {
        "total_skus": total,
        "critical_count": sum(1 for inv, *_ in all_rows if inv.risk_level == "Critical"),
        "high_risk_count": sum(1 for inv, *_ in all_rows if inv.risk_level == "High"),
        "overstocked_count": sum(1 for inv, *_ in all_rows if inv.excess_units > 0),
        "healthy_count": sum(1 for inv, *_ in all_rows if inv.status == "Healthy"),
        "total_inventory_value": round(sum(inv.quantity_on_hand * prod.unit_cost for inv, prod, *_ in all_rows), 2),
        "avg_turnover": round(
            sum((inv.avg_daily_demand * 365.0) / max(1.0, inv.quantity_on_hand) for inv, *_ in all_rows) / max(1, total),
            2,
        ),
    }

    # ABC Pareto breakdown
    abc_summary = []
    for cls in ("A", "B", "C"):
        cls_rows = [(inv, prod) for inv, prod, *_ in all_rows if prod.abc_class == cls]
        abc_summary.append(
            {
                "abc_class": cls,
                "sku_count": len(cls_rows),
                "inventory_value": round(sum(inv.quantity_on_hand * prod.unit_cost for inv, prod in cls_rows), 2),
                "at_risk": sum(1 for inv, _ in cls_rows if inv.risk_level in ("Critical", "High")),
            }
        )

    return {
        "summary": summary,
        "abc_breakdown": abc_summary,
        "items": items,
        "pagination": {"page": page, "page_size": page_size, "total": total},
        "warehouses": [{"id": w.id, "code": w.code, "name": w.name} for w in db.query(Warehouse).all()],
        "categories": [{"id": c.id, "name": c.name} for c in db.query(Category).all()],
    }


@router.post("/predict")
def predict_inventory_shortages(
    payload: InventoryPredictRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    bundle = load_inventory_bundle(settings.artifacts_path)
    if bundle is None or payload.retrain:
        inv_df = _load_inventory_df_from_db(db)
        if inv_df.empty:
            raise HTTPException(status_code=400, detail="No inventory records found")
        bundle = train_inventory_models(inv_df, settings.artifacts_path)
        _upsert_model_performance(db, "classification", bundle)

    _score_and_persist_inventory(db, bundle)
    db.commit()

    # If a specific product + warehouse was requested, return detailed local SHAP explanation
    if payload.product_id is not None:
        q = db.query(Inventory, Product).join(Product, Inventory.product_id == Product.id).filter(Inventory.product_id == payload.product_id)
        if payload.warehouse_id is not None:
            q = q.filter(Inventory.warehouse_id == payload.warehouse_id)
        row = q.first()
        if not row:
            raise HTTPException(status_code=404, detail="Inventory position not found")
        inv, prod = row
        item_df = pd.DataFrame(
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
            ]
        )
        scored = score_inventory_dataframe(item_df, bundle)[0]
        expl = explain_inventory_item(item_df, bundle, scored["stockout_probability"], scored["risk_level"])
        return {
            "model_used": bundle["best_algorithm"],
            "prediction": scored,
            "shap_explanation": expl["contributions"],
            "business_explanation": expl["business_explanation"],
        }

    return {
        "status": "scored",
        "model_used": bundle["best_algorithm"],
        "comparison": bundle["comparison"],
        "shap_summary": bundle.get("shap_summary", []),
    }
