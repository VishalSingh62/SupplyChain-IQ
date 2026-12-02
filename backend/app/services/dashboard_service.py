from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.entities import (
    Category,
    DemandForecast,
    DemandHistory,
    Inventory,
    ModelPerformance,
    Order,
    OrderItem,
    Product,
    ReplenishmentRecommendation,
    Shipment,
    Supplier,
    Warehouse,
)


def get_executive_dashboard_summary(db: Session) -> dict[str, Any]:
    # 1. Core KPIs from real DB tables
    total_revenue = float(db.query(func.coalesce(func.sum(Order.total_amount), 0.0)).scalar() or 0.0)
    total_orders = int(db.query(func.count(Order.id)).scalar() or 0)

    inv_val_query = (
        db.query(func.coalesce(func.sum(Inventory.quantity_on_hand * Product.unit_cost), 0.0))
        .join(Product, Inventory.product_id == Product.id)
        .scalar()
    )
    inventory_value = float(inv_val_query or 0.0)

    active_shipments = int(
        db.query(func.count(Shipment.id))
        .filter(Shipment.status.in_(["In Transit", "At Risk", "Preparing"]))
        .scalar()
        or 0
    )

    delivered_ships = db.query(Shipment).filter(Shipment.actual_days.is_not(None)).all()
    if delivered_ships:
        on_time_count = sum(1 for s in delivered_ships if s.actual_days <= s.scheduled_days)
        on_time_delivery_rate = round((on_time_count / len(delivered_ships)) * 100.0, 1)
        avg_delivery_time = round(sum(float(s.actual_days) for s in delivered_ships) / len(delivered_ships), 2)
    else:
        on_time_delivery_rate = 0.0
        avg_delivery_time = 0.0

    predicted_stockouts = int(
        db.query(func.count(Inventory.id))
        .filter(Inventory.risk_level.in_(["Critical", "High"]))
        .scalar()
        or 0
    )

    best_demand_model = (
        db.query(ModelPerformance)
        .filter(ModelPerformance.task_type == "regression", ModelPerformance.is_best.is_(True))
        .first()
    )
    if best_demand_model and best_demand_model.mape is not None:
        demand_forecast_accuracy = round(max(0.0, 100.0 - float(best_demand_model.mape)), 1)
    else:
        demand_forecast_accuracy = 0.0

    # 2. Revenue Trends Chart (last 12 weeks / daily buckets aggregated by week)
    hist_rows = (
        db.query(DemandHistory.record_date, func.sum(DemandHistory.revenue).label("rev"), func.sum(DemandHistory.units_sold).label("units"))
        .group_by(DemandHistory.record_date)
        .order_by(DemandHistory.record_date)
        .all()
    )
    revenue_trends = []
    if hist_rows:
        # Group into 7-day intervals for clean visual trend
        bucket_sum_rev = 0.0
        bucket_sum_units = 0.0
        bucket_start = hist_rows[0].record_date
        for idx, r in enumerate(hist_rows):
            bucket_sum_rev += float(r.rev or 0.0)
            bucket_sum_units += float(r.units or 0.0)
            if (idx + 1) % 7 == 0 or idx == len(hist_rows) - 1:
                revenue_trends.append(
                    {
                        "period": bucket_start.strftime("%b %d"),
                        "revenue": round(bucket_sum_rev, 2),
                        "units": round(bucket_sum_units, 0),
                    }
                )
                bucket_sum_rev = 0.0
                bucket_sum_units = 0.0
                if idx + 1 < len(hist_rows):
                    bucket_start = hist_rows[idx + 1].record_date

    # 3. Historical vs Predicted Demand (last 30 historical days + next 30 forecast days)
    forecast_rows = (
        db.query(
            DemandForecast.forecast_date,
            func.sum(DemandForecast.predicted_demand).label("pred"),
            func.sum(DemandForecast.lower_bound).label("low"),
            func.sum(DemandForecast.upper_bound).label("high"),
        )
        .group_by(DemandForecast.forecast_date)
        .order_by(DemandForecast.forecast_date)
        .all()
    )
    demand_series = []
    for r in hist_rows[-30:]:
        demand_series.append(
            {
                "date": r.record_date.isoformat(),
                "actual": round(float(r.units), 1),
                "predicted": None,
                "lower": None,
                "upper": None,
            }
        )
    for f in forecast_rows:
        demand_series.append(
            {
                "date": f.forecast_date.isoformat(),
                "actual": None,
                "predicted": round(float(f.pred), 1),
                "lower": round(float(f.low), 1),
                "upper": round(float(f.high), 1),
            }
        )

    # 4. Inventory Health Distribution
    inv_status_rows = (
        db.query(Inventory.status, func.count(Inventory.id))
        .group_by(Inventory.status)
        .all()
    )
    inventory_health = [{"status": s, "count": int(c)} for s, c in inv_status_rows]

    # 5. Shipment Status Distribution
    ship_status_rows = (
        db.query(Shipment.status, func.count(Shipment.id))
        .group_by(Shipment.status)
        .all()
    )
    shipment_distribution = [{"status": s, "count": int(c)} for s, c in ship_status_rows]

    # 6. Warehouse Performance Chart
    wh_rows = db.query(Warehouse).all()
    warehouse_performance = []
    for wh in wh_rows:
        wh_inv_val = float(
            db.query(func.coalesce(func.sum(Inventory.quantity_on_hand * Product.unit_cost), 0.0))
            .join(Product, Inventory.product_id == Product.id)
            .filter(Inventory.warehouse_id == wh.id)
            .scalar()
            or 0.0
        )
        wh_at_risk = int(
            db.query(func.count(Inventory.id))
            .filter(Inventory.warehouse_id == wh.id, Inventory.risk_level.in_(["Critical", "High"]))
            .scalar()
            or 0
        )
        warehouse_performance.append(
            {
                "id": wh.id,
                "code": wh.code,
                "name": wh.name,
                "region": wh.region,
                "utilization_pct": wh.current_utilization_pct,
                "on_time_dispatch_rate": wh.on_time_dispatch_rate,
                "inventory_value": round(wh_inv_val, 2),
                "at_risk_skus": wh_at_risk,
            }
        )

    # 7. Top-Selling Products
    top_prod_rows = (
        db.query(
            Product.id,
            Product.sku,
            Product.name,
            Product.abc_class,
            Category.name.label("category"),
            func.sum(DemandHistory.units_sold).label("units"),
            func.sum(DemandHistory.revenue).label("revenue"),
        )
        .join(Product, DemandHistory.product_id == Product.id)
        .join(Category, Product.category_id == Category.id)
        .group_by(Product.id, Product.sku, Product.name, Product.abc_class, Category.name)
        .order_by(func.sum(DemandHistory.revenue).desc())
        .limit(6)
        .all()
    )
    top_products = [
        {
            "id": r.id,
            "sku": r.sku,
            "name": r.name,
            "abc_class": r.abc_class,
            "category": r.category,
            "units_sold": int(round(float(r.units))),
            "revenue": round(float(r.revenue), 2),
        }
        for r in top_prod_rows
    ]

    # 8. Low-Stock Alerts
    low_stock_rows = (
        db.query(Inventory, Product, Warehouse)
        .join(Product, Inventory.product_id == Product.id)
        .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
        .filter(Inventory.risk_level.in_(["Critical", "High"]))
        .order_by(Inventory.risk_score.desc())
        .limit(6)
        .all()
    )
    low_stock_alerts = [
        {
            "inventory_id": inv.id,
            "product_id": prod.id,
            "sku": prod.sku,
            "product_name": prod.name,
            "warehouse_id": wh.id,
            "warehouse_code": wh.code,
            "quantity_on_hand": inv.quantity_on_hand,
            "reorder_level": prod.reorder_level,
            "stockout_probability": inv.stockout_probability,
            "risk_level": inv.risk_level,
            "estimated_stockout_date": inv.estimated_stockout_date.isoformat() if inv.estimated_stockout_date else None,
        }
        for inv, prod, wh in low_stock_rows
    ]

    # 9. Recent Shipment Activity
    recent_ship_rows = (
        db.query(Shipment, Warehouse.code.label("origin_code"))
        .join(Warehouse, Shipment.origin_warehouse_id == Warehouse.id)
        .order_by(Shipment.shipped_at.desc())
        .limit(7)
        .all()
    )
    recent_shipments = [
        {
            "id": s.id,
            "tracking_number": s.tracking_number,
            "origin_code": origin_code,
            "destination": f"{s.destination_city}, {s.destination_country}",
            "carrier": s.carrier,
            "shipping_mode": s.shipping_mode,
            "status": s.status,
            "delay_probability": s.delay_probability,
            "risk_level": s.risk_level,
            "shipped_at": s.shipped_at.isoformat(),
        }
        for s, origin_code in recent_ship_rows
    ]

    # 10. Supply Chain Risk Overview
    avg_inv_risk = float(db.query(func.coalesce(func.avg(Inventory.risk_score), 0.0)).scalar() or 0.0)
    avg_ship_risk = float(db.query(func.coalesce(func.avg(Shipment.delay_probability), 0.0)).scalar() or 0.0) * 100.0
    avg_sup_rel = float(db.query(func.coalesce(func.avg(Supplier.reliability_score), 90.0)).scalar() or 90.0)
    supplier_risk = round(max(0.0, 100.0 - avg_sup_rel) * 2.5, 1)
    demand_volatility = round(
        float(db.query(func.coalesce(func.avg(Inventory.demand_std / func.nullif(Inventory.avg_daily_demand, 0)), 0.15)).scalar() or 0.15) * 100.0,
        1,
    )
    composite_risk = round(avg_inv_risk * 0.35 + avg_ship_risk * 0.35 + supplier_risk * 0.15 + demand_volatility * 0.15, 1)

    risk_overview = {
        "composite_score": min(100.0, composite_risk),
        "inventory_risk": round(avg_inv_risk, 1),
        "logistics_risk": round(avg_ship_risk, 1),
        "supplier_risk": round(min(100.0, supplier_risk), 1),
        "demand_volatility": round(min(100.0, demand_volatility), 1),
    }

    return {
        "kpis": {
            "total_revenue": round(total_revenue, 2),
            "total_orders": total_orders,
            "inventory_value": round(inventory_value, 2),
            "active_shipments": active_shipments,
            "on_time_delivery_rate": on_time_delivery_rate,
            "predicted_stockouts": predicted_stockouts,
            "avg_delivery_time_days": avg_delivery_time,
            "demand_forecast_accuracy": demand_forecast_accuracy,
        },
        "revenue_trends": revenue_trends,
        "demand_comparison": demand_series,
        "inventory_health": inventory_health,
        "shipment_distribution": shipment_distribution,
        "warehouse_performance": warehouse_performance,
        "top_products": top_products,
        "low_stock_alerts": low_stock_alerts,
        "recent_shipments": recent_shipments,
        "risk_overview": risk_overview,
        "data_source_badge": "Synthetic Demonstration Dataset",
    }
