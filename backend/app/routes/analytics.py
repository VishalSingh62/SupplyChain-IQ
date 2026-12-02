from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Category, Inventory, Order, Product, Shipment, Supplier, User, Warehouse
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["Warehouse & Risk Analytics"])


@router.get("/warehouse")
def warehouse_analytics(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    warehouses = db.query(Warehouse).all()
    wh_metrics = []
    for wh in warehouses:
        inv_rows = (
            db.query(Inventory, Product)
            .join(Product, Inventory.product_id == Product.id)
            .filter(Inventory.warehouse_id == wh.id)
            .all()
        )
        total_units = sum(inv.quantity_on_hand for inv, _ in inv_rows)
        inv_value = sum(inv.quantity_on_hand * prod.unit_cost for inv, prod in inv_rows)
        annual_cogs = sum(inv.avg_daily_demand * 365.0 * prod.unit_cost for inv, prod in inv_rows)
        turnover = round(annual_cogs / max(1.0, inv_value), 2)
        at_risk = sum(1 for inv, _ in inv_rows if inv.risk_level in ("Critical", "High"))
        overstocked = sum(1 for inv, _ in inv_rows if inv.excess_units > 0)

        ship_rows = db.query(Shipment).filter(Shipment.origin_warehouse_id == wh.id).all()
        ship_count = len(ship_rows)
        avg_proc = round(sum(s.processing_time_hours for s in ship_rows) / max(1, ship_count), 1)
        delayed_count = sum(1 for s in ship_rows if s.status in ("Delayed", "At Risk"))

        wh_metrics.append(
            {
                "id": wh.id,
                "name": wh.name,
                "code": wh.code,
                "region": wh.region,
                "country": wh.country,
                "city": wh.city,
                "capacity_units": wh.capacity_units,
                "utilization_pct": wh.current_utilization_pct,
                "operating_cost_per_day": wh.operating_cost_per_day,
                "on_time_dispatch_rate": wh.on_time_dispatch_rate,
                "total_units": total_units,
                "inventory_value": round(inv_value, 2),
                "inventory_turnover": turnover,
                "at_risk_skus": at_risk,
                "overstocked_skus": overstocked,
                "total_shipments": ship_count,
                "avg_processing_hours": avg_proc,
                "delayed_or_at_risk_shipments": delayed_count,
            }
        )

    # Category utilization & turnover across network
    cat_rows = db.query(Category).all()
    category_turnover = []
    for cat in cat_rows:
        c_inv = (
            db.query(Inventory, Product)
            .join(Product, Inventory.product_id == Product.id)
            .filter(Product.category_id == cat.id)
            .all()
        )
        c_val = sum(inv.quantity_on_hand * prod.unit_cost for inv, prod in c_inv)
        c_cogs = sum(inv.avg_daily_demand * 365.0 * prod.unit_cost for inv, prod in c_inv)
        category_turnover.append(
            {
                "category": cat.name,
                "inventory_value": round(c_val, 2),
                "turnover_ratio": round(c_cogs / max(1.0, c_val), 2),
                "sku_positions": len(c_inv),
            }
        )

    return {
        "warehouses": wh_metrics,
        "category_turnover": category_turnover,
    }


@router.get("/risk")
def risk_analytics(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    suppliers = db.query(Supplier).order_by(Supplier.reliability_score.asc()).all()
    supplier_scores = [
        {
            "id": s.id,
            "name": s.name,
            "code": s.code,
            "country": s.country,
            "city": s.city,
            "reliability_score": s.reliability_score,
            "avg_lead_time_days": s.avg_lead_time_days,
            "lead_time_std_days": s.lead_time_std_days,
            "on_time_rate": s.on_time_rate,
            "defect_rate": s.defect_rate,
            "risk_score": round(max(5.0, (100.0 - s.reliability_score) * 2.2 + s.defect_rate * 4.0), 1),
        }
        for s in suppliers
    ]

    # Regional logistics risk breakdown
    region_rows = (
        db.query(
            Shipment.destination_region,
            func.count(Shipment.id).label("total"),
            func.avg(Shipment.delay_probability).label("avg_delay_prob"),
        )
        .group_by(Shipment.destination_region)
        .all()
    )
    regional_risk = [
        {
            "region": r.destination_region,
            "shipment_count": int(r.total),
            "avg_delay_probability": round(float(r.avg_delay_prob or 0.0), 4),
            "risk_score": round(float(r.avg_delay_prob or 0.0) * 100.0, 1),
        }
        for r in region_rows
    ]

    # Top critical inventory risks
    top_inv_risks = (
        db.query(Inventory, Product, Warehouse)
        .join(Product, Inventory.product_id == Product.id)
        .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
        .order_by(Inventory.risk_score.desc())
        .limit(12)
        .all()
    )
    inventory_risks = [
        {
            "id": inv.id,
            "sku": prod.sku,
            "product_name": prod.name,
            "warehouse_code": wh.code,
            "quantity_on_hand": inv.quantity_on_hand,
            "stockout_probability": inv.stockout_probability,
            "risk_score": inv.risk_score,
            "risk_level": inv.risk_level,
            "estimated_stockout_date": inv.estimated_stockout_date.isoformat() if inv.estimated_stockout_date else None,
        }
        for inv, prod, wh in top_inv_risks
    ]

    # Top shipment risks
    top_ship_risks = (
        db.query(Shipment, Warehouse.code)
        .join(Warehouse, Shipment.origin_warehouse_id == Warehouse.id)
        .filter(Shipment.status.in_(["In Transit", "At Risk", "Preparing", "Delayed"]))
        .order_by(Shipment.delay_probability.desc())
        .limit(12)
        .all()
    )
    shipment_risks = [
        {
            "id": s.id,
            "tracking_number": s.tracking_number,
            "origin_code": wh_code,
            "destination": f"{s.destination_city}, {s.destination_country}",
            "carrier": s.carrier,
            "shipping_mode": s.shipping_mode,
            "delay_probability": s.delay_probability,
            "risk_level": s.risk_level,
            "status": s.status,
        }
        for s, wh_code in top_ship_risks
    ]

    avg_inv_risk = float(db.query(func.coalesce(func.avg(Inventory.risk_score), 0.0)).scalar() or 0.0)
    avg_ship_risk = float(db.query(func.coalesce(func.avg(Shipment.delay_probability), 0.0)).scalar() or 0.0) * 100.0
    avg_sup_risk = sum(s["risk_score"] for s in supplier_scores) / max(1, len(supplier_scores))
    overall_score = round(avg_inv_risk * 0.38 + avg_ship_risk * 0.37 + avg_sup_risk * 0.25, 1)

    return {
        "overall_risk_index": min(100.0, overall_score),
        "dimensions": [
            {"dimension": "Inventory Stockout Risk", "score": round(avg_inv_risk, 1)},
            {"dimension": "Logistics Delay Risk", "score": round(avg_ship_risk, 1)},
            {"dimension": "Supplier Reliability Risk", "score": round(avg_sup_risk, 1)},
        ],
        "supplier_performance": supplier_scores,
        "regional_risk": regional_risk,
        "inventory_risks": inventory_risks,
        "shipment_risks": shipment_risks,
    }
