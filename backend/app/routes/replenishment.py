from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.ml.optimization.replenishment_engine import optimize_replenishment
from app.models.entities import Inventory, Product, ReplenishmentRecommendation, Supplier, User, Warehouse
from app.schemas.schemas import ReplenishmentActionRequest, ReplenishmentOptimizeRequest, ReplenishmentOptimizeResponse
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api/replenishment", tags=["AI Replenishment Optimization"])


@router.get("/recommendations")
def list_replenishment_recommendations(
    warehouse_id: Optional[int] = Query(default=None),
    urgency: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    q = (
        db.query(ReplenishmentRecommendation, Product, Warehouse)
        .join(Product, ReplenishmentRecommendation.product_id == Product.id)
        .join(Warehouse, ReplenishmentRecommendation.warehouse_id == Warehouse.id)
    )
    if warehouse_id is not None:
        q = q.filter(ReplenishmentRecommendation.warehouse_id == warehouse_id)
    if urgency:
        q = q.filter(ReplenishmentRecommendation.urgency == urgency)

    rows = q.order_by(ReplenishmentRecommendation.potential_savings.desc()).all()
    items = [
        {
            "id": rec.id,
            "product_id": prod.id,
            "sku": prod.sku,
            "product_name": prod.name,
            "warehouse_id": wh.id,
            "warehouse_code": wh.code,
            "warehouse_name": wh.name,
            "current_stock": rec.current_stock,
            "optimal_stock": rec.optimal_stock,
            "reorder_point": rec.reorder_point,
            "safety_stock": rec.safety_stock,
            "eoq": rec.eoq,
            "recommended_order_qty": rec.recommended_order_qty,
            "estimated_holding_cost": rec.estimated_holding_cost,
            "estimated_shortage_cost": rec.estimated_shortage_cost,
            "potential_savings": rec.potential_savings,
            "urgency": rec.urgency,
            "reason": rec.reason,
            "status": rec.status,
        }
        for rec, prod, wh in rows
    ]
    return {
        "items": items,
        "total_potential_savings": round(sum(i["potential_savings"] for i in items), 2),
        "products": [{"id": p.id, "sku": p.sku, "name": p.name} for p in db.query(Product).order_by(Product.sku).all()],
        "warehouses": [{"id": w.id, "code": w.code, "name": w.name} for w in db.query(Warehouse).order_by(Warehouse.code).all()],
    }


@router.post("/optimize", response_model=ReplenishmentOptimizeResponse)
def run_replenishment_optimization(
    payload: ReplenishmentOptimizeRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    row = (
        db.query(Inventory, Product, Warehouse, Supplier)
        .join(Product, Inventory.product_id == Product.id)
        .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
        .join(Supplier, Product.supplier_id == Supplier.id)
        .filter(Inventory.product_id == payload.product_id, Inventory.warehouse_id == payload.warehouse_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Product-Warehouse inventory pair not found")

    inv, prod, wh, sup = row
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
        demand_multiplier=payload.demand_multiplier,
        lead_time_delta_days=payload.lead_time_delta_days,
        service_level_target=payload.service_level_target,
        holding_cost_multiplier=payload.holding_cost_multiplier,
    )

    return ReplenishmentOptimizeResponse(
        product_id=prod.id,
        sku=prod.sku,
        product_name=prod.name,
        warehouse_id=wh.id,
        warehouse_name=wh.name,
        current_stock=inv.quantity_on_hand,
        quantity_on_order=inv.quantity_on_order,
        **opt,
    )


@router.patch("/recommendations/{rec_id}")
def update_recommendation_status(
    rec_id: int,
    payload: ReplenishmentActionRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    rec = db.query(ReplenishmentRecommendation).filter(ReplenishmentRecommendation.id == rec_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    rec.status = payload.status
    if payload.status == "Approved" and rec.recommended_order_qty > 0:
        inv = (
            db.query(Inventory)
            .filter(Inventory.product_id == rec.product_id, Inventory.warehouse_id == rec.warehouse_id)
            .first()
        )
        if inv:
            inv.quantity_on_order += rec.recommended_order_qty
    db.commit()
    return {"id": rec.id, "status": rec.status}
