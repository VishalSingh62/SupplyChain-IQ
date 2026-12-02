from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.models.entities import Inventory, Product, ReplenishmentRecommendation, Shipment, Warehouse
from app.services.dashboard_service import get_executive_dashboard_summary


def generate_csv_report(db: Session, report_type: str = "inventory") -> tuple[str, str]:
    """Generate downloadable CSV export from live database & ML predictions."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    if report_type == "shipments":
        writer.writerow(
            [
                "Tracking Number",
                "Origin Hub",
                "Destination",
                "Region",
                "Carrier",
                "Shipping Mode",
                "Status",
                "Predicted Status",
                "Delay Probability",
                "Risk Level",
                "Distance (km)",
                "Scheduled Days",
                "Actual Days",
            ]
        )
        rows = (
            db.query(Shipment, Warehouse.code)
            .join(Warehouse, Shipment.origin_warehouse_id == Warehouse.id)
            .order_by(Shipment.delay_probability.desc())
            .limit(500)
            .all()
        )
        for s, wh_code in rows:
            writer.writerow(
                [
                    s.tracking_number,
                    wh_code,
                    f"{s.destination_city}, {s.destination_country}",
                    s.destination_region,
                    s.carrier,
                    s.shipping_mode,
                    s.status,
                    s.predicted_status,
                    f"{s.delay_probability:.2%}",
                    s.risk_level,
                    s.distance_km,
                    s.scheduled_days,
                    s.actual_days if s.actual_days is not None else "",
                ]
            )
        filename = f"supplychain_iq_shipments_{datetime.utcnow().strftime('%Y%m%d')}.csv"
    elif report_type == "replenishment":
        writer.writerow(
            [
                "SKU",
                "Product Name",
                "Warehouse",
                "Current Stock",
                "Optimal Stock",
                "Reorder Point",
                "Safety Stock",
                "EOQ",
                "Recommended Order Qty",
                "Est Holding Cost ($)",
                "Est Shortage Cost ($)",
                "Potential Savings ($)",
                "Urgency",
                "Status",
            ]
        )
        rows = (
            db.query(ReplenishmentRecommendation, Product, Warehouse)
            .join(Product, ReplenishmentRecommendation.product_id == Product.id)
            .join(Warehouse, ReplenishmentRecommendation.warehouse_id == Warehouse.id)
            .all()
        )
        for r, p, w in rows:
            writer.writerow(
                [
                    p.sku,
                    p.name,
                    w.name,
                    r.current_stock,
                    r.optimal_stock,
                    r.reorder_point,
                    r.safety_stock,
                    r.eoq,
                    r.recommended_order_qty,
                    r.estimated_holding_cost,
                    r.estimated_shortage_cost,
                    r.potential_savings,
                    r.urgency,
                    r.status,
                ]
            )
        filename = f"supplychain_iq_replenishment_{datetime.utcnow().strftime('%Y%m%d')}.csv"
    else:
        writer.writerow(
            [
                "SKU",
                "Product Name",
                "ABC Class",
                "Warehouse",
                "On Hand",
                "Reserved",
                "On Order",
                "Avg Daily Demand",
                "Reorder Level",
                "Stockout Probability",
                "Risk Score",
                "Risk Level",
                "Status",
                "Estimated Stockout Date",
                "Excess Units",
            ]
        )
        rows = (
            db.query(Inventory, Product, Warehouse)
            .join(Product, Inventory.product_id == Product.id)
            .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
            .order_by(Inventory.risk_score.desc())
            .all()
        )
        for inv, p, w in rows:
            writer.writerow(
                [
                    p.sku,
                    p.name,
                    p.abc_class,
                    w.name,
                    inv.quantity_on_hand,
                    inv.quantity_reserved,
                    inv.quantity_on_order,
                    inv.avg_daily_demand,
                    p.reorder_level,
                    f"{inv.stockout_probability:.2%}",
                    inv.risk_score,
                    inv.risk_level,
                    inv.status,
                    inv.estimated_stockout_date.isoformat() if inv.estimated_stockout_date else "",
                    inv.excess_units,
                ]
            )
        filename = f"supplychain_iq_inventory_{datetime.utcnow().strftime('%Y%m%d')}.csv"

    return buf.getvalue(), filename


def generate_pdf_executive_report(db: Session) -> tuple[bytes, str]:
    """Generate a clean enterprise PDF executive brief using ReportLab."""
    summary = get_executive_dashboard_summary(db)
    kpis = summary["kpis"]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    elements: list[Any] = []

    elements.append(Paragraph("SupplyChain IQ — Executive Operations & AI Risk Report", styles["Title"]))
    elements.append(
        Paragraph(
            f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')} | Source: {summary['data_source_badge']}",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Executive KPI Summary", styles["Heading2"]))
    kpi_table_data = [
        ["Metric", "Value", "Metric", "Value"],
        ["Total Revenue", f"${kpis['total_revenue']:,.2f}", "Total Orders", f"{kpis['total_orders']:,}"],
        ["Inventory Value", f"${kpis['inventory_value']:,.2f}", "Active Shipments", f"{kpis['active_shipments']:,}"],
        ["On-Time Delivery Rate", f"{kpis['on_time_delivery_rate']}%", "Predicted Stockouts", f"{kpis['predicted_stockouts']}"],
        ["Avg Delivery Time", f"{kpis['avg_delivery_time_days']} days", "Forecast Accuracy", f"{kpis['demand_forecast_accuracy']}%"],
    ]
    t_kpi = Table(kpi_table_data, colWidths=[140, 115, 140, 115])
    t_kpi.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(t_kpi)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("High-Risk Inventory Alerts", styles["Heading2"]))
    alert_data = [["SKU", "Product", "Warehouse", "On Hand", "Risk Level", "Stockout Prob"]]
    for a in summary["low_stock_alerts"]:
        alert_data.append(
            [
                a["sku"],
                a["product_name"][:28],
                a["warehouse_code"],
                str(a["quantity_on_hand"]),
                a["risk_level"],
                f"{a['stockout_probability']*100:.1f}%",
            ]
        )
    if len(alert_data) == 1:
        alert_data.append(["-", "No critical alerts detected", "-", "-", "-", "-"])

    t_alert = Table(alert_data, colWidths=[70, 175, 70, 60, 70, 75])
    t_alert.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(t_alert)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Warehouse Performance Snapshot", styles["Heading2"]))
    wh_data = [["Hub", "Region", "Utilization", "On-Time Dispatch", "Inventory Value ($)", "At-Risk SKUs"]]
    for w in summary["warehouse_performance"]:
        wh_data.append(
            [
                w["code"],
                w["region"],
                f"{w['utilization_pct']:.1f}%",
                f"{w['on_time_dispatch_rate']:.1f}%",
                f"${w['inventory_value']:,.0f}",
                str(w["at_risk_skus"]),
            ]
        )
    t_wh = Table(wh_data, colWidths=[65, 95, 75, 95, 110, 75])
    t_wh.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(t_wh)

    doc.build(elements)
    filename = f"supplychain_iq_executive_report_{datetime.utcnow().strftime('%Y%m%d')}.pdf"
    return buf.getvalue(), filename
