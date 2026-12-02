from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from streamlit_ui.api_client import ApiError, api_download, api_request, api_upload_csv
from streamlit_ui.styles import apply_plotly_theme, build_shap_figure, render_kpi_card


def _is_admin() -> bool:
    return (st.session_state.get("current_user") or {}).get("role") == "admin"


def page_executive_dashboard() -> None:
    dash = api_request("GET", "/api/dashboard/summary")
    ai = api_request("GET", "/api/ai/insights")
    kpis = dash["kpis"]

    st.caption(f"Live Backend Telemetry • Provenance: **{dash.get('data_source_badge', 'Live Backend')}**")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Total Revenue", f"${kpis['total_revenue'] / 1_000_000:.2f}M", f"${kpis['total_revenue']:,.0f} gross", "Live MySQL", "blue")
    with c2:
        render_kpi_card("Total Orders", f"{kpis['total_orders']:,}", "Enterprise order volume", "", "cyan")
    with c3:
        render_kpi_card("Inventory Value", f"${kpis['inventory_value'] / 1_000_000:.2f}M", f"${kpis['inventory_value']:,.0f} across hubs", "", "emerald")
    with c4:
        render_kpi_card("Active Shipments", f"{kpis['active_shipments']:,}", "In-transit & at-risk lanes", "", "blue")

    st.write("")
    c5, c6, c7, c8 = st.columns(4)
    with c5:
        tone = "emerald" if kpis["on_time_delivery_rate"] >= 85 else "amber"
        render_kpi_card("On-Time Delivery", f"{kpis['on_time_delivery_rate']}%", "Delivered within SLA", "", tone)
    with c6:
        render_kpi_card("Predicted Stockouts", f"{kpis['predicted_stockouts']}", "Critical & high-risk SKUs", "ML Classifier", "red" if kpis["predicted_stockouts"] > 0 else "emerald")
    with c7:
        render_kpi_card("Avg Delivery Time", f"{kpis['avg_delivery_time_days']} days", "Mean transit duration", "", "cyan")
    with c8:
        render_kpi_card("Forecast Accuracy", f"{kpis['demand_forecast_accuracy']}%", "Validation (100 - MAPE)", "Best Model", "emerald")

    st.markdown("---")
    col_a, col_b = st.columns(2)

    with col_a:
        rev_df = pd.DataFrame(dash["revenue_trends"])
        fig_rev = go.Figure(
            go.Scatter(
                x=rev_df["period"],
                y=rev_df["revenue"],
                mode="lines",
                fill="tozeroy",
                line=dict(color="#3B82F6", width=2.5),
                fillcolor="rgba(59, 130, 246, 0.18)",
                name="Revenue",
            )
        )
        st.plotly_chart(apply_plotly_theme(fig_rev, 310, "Revenue Trends (Weekly Rollup)"), use_container_width=True)

    with col_b:
        dem_df = pd.DataFrame(dash["demand_comparison"])
        fig_dem = go.Figure()
        if not dem_df.empty:
            fig_dem.add_trace(go.Scatter(x=dem_df["date"], y=dem_df["upper"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
            fig_dem.add_trace(go.Scatter(x=dem_df["date"], y=dem_df["lower"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(6, 182, 212, 0.16)", name="90% CI"))
            fig_dem.add_trace(go.Scatter(x=dem_df["date"], y=dem_df["actual"], mode="lines", line=dict(color="#3B82F6", width=2.2), name="Actual"))
            fig_dem.add_trace(go.Scatter(x=dem_df["date"], y=dem_df["predicted"], mode="lines", line=dict(color="#06B6D4", width=2.2, dash="dash"), name="ML Forecast"))
        st.plotly_chart(apply_plotly_theme(fig_dem, 310, "Historical vs Predicted Demand"), use_container_width=True)

    col_c, col_d, col_e = st.columns(3)
    with col_c:
        ih_df = pd.DataFrame(dash["inventory_health"])
        color_map = {"Healthy": "#10B981", "Low Stock": "#F59E0B", "Critical": "#EF4444", "Overstocked": "#3B82F6"}
        fig_ih = px.pie(ih_df, names="status", values="count", hole=0.55, color="status", color_discrete_map=color_map)
        st.plotly_chart(apply_plotly_theme(fig_ih, 280, "Inventory Health"), use_container_width=True)

    with col_d:
        sh_df = pd.DataFrame(dash["shipment_distribution"])
        sh_colors = {"Delivered": "#10B981", "In Transit": "#3B82F6", "At Risk": "#F59E0B", "Delayed": "#EF4444", "Preparing": "#8B5CF6"}
        fig_sh = go.Figure(
            go.Bar(
                x=sh_df["status"],
                y=sh_df["count"],
                marker_color=[sh_colors.get(s, "#3B82F6") for s in sh_df["status"]],
            )
        )
        st.plotly_chart(apply_plotly_theme(fig_sh, 280, "Shipment Status Distribution"), use_container_width=True)

    with col_e:
        risk = dash["risk_overview"]
        render_kpi_card("Composite Risk Index", f"{risk['composite_score']} / 100", "Multi-factor risk score", "Monitor", "amber")
        st.write("")
        st.progress(min(100, int(risk["inventory_risk"])) / 100, text=f"Inventory Risk: {risk['inventory_risk']}%")
        st.progress(min(100, int(risk["logistics_risk"])) / 100, text=f"Logistics Delay Risk: {risk['logistics_risk']}%")
        st.progress(min(100, int(risk["supplier_risk"])) / 100, text=f"Supplier Variance: {risk['supplier_risk']}%")
        st.progress(min(100, int(risk["demand_volatility"])) / 100, text=f"Demand Volatility: {risk['demand_volatility']}%")

    col_f, col_g = st.columns(2)
    with col_f:
        wh_df = pd.DataFrame(dash["warehouse_performance"])
        fig_wh = go.Figure()
        fig_wh.add_trace(go.Bar(x=wh_df["code"], y=wh_df["utilization_pct"], name="Utilization %", marker_color="#3B82F6"))
        fig_wh.add_trace(go.Bar(x=wh_df["code"], y=wh_df["on_time_dispatch_rate"], name="On-Time Dispatch %", marker_color="#10B981"))
        fig_wh.update_layout(barmode="group")
        st.plotly_chart(apply_plotly_theme(fig_wh, 290, "Warehouse Performance"), use_container_width=True)

    with col_g:
        st.subheader("Top-Selling Products")
        st.dataframe(pd.DataFrame(dash["top_products"])[["sku", "name", "abc_class", "units_sold", "revenue"]], use_container_width=True, hide_index=True)

    col_h, col_i, col_j = st.columns(3)
    with col_h:
        st.subheader("Low-Stock Alerts")
        st.dataframe(pd.DataFrame(dash["low_stock_alerts"])[["sku", "warehouse_code", "quantity_on_hand", "risk_level", "stockout_probability"]], use_container_width=True, hide_index=True)
    with col_i:
        st.subheader("AI Business Insights")
        for ins in ai.get("insights", [])[:3]:
            st.markdown(
                f"""<div class="sciq-narrative" style="margin-bottom:10px;">
                    <strong>{ins['title']}</strong><br/>
                    <span style="font-size:0.8rem;color:#CBD5E1;">{ins['summary']}</span><br/>
                    <span style="color:#34D399;font-weight:600;">{ins['estimated_impact']}</span>
                </div>""",
                unsafe_allow_html=True,
            )
    with col_j:
        st.subheader("Recent Shipments")
        st.dataframe(pd.DataFrame(dash["recent_shipments"])[["tracking_number", "origin_code", "destination", "status", "delay_probability"]], use_container_width=True, hide_index=True)


def page_demand_forecasting() -> None:
    base = api_request("GET", "/api/demand/forecast", params={"horizon_days": 30})
    filters = base["filters"]

    col1, col2, col3, col4 = st.columns(4)
    prod_opts = [("", "All Products Portfolio")] + [(str(p["id"]), f"{p['sku']} — {p['name']}") for p in filters["products"]]
    cat_opts = [("", "All Categories")] + [(str(c["id"]), c["name"]) for c in filters["categories"]]
    wh_opts = [("", "All Warehouses")] + [(str(w["id"]), f"{w['code']} — {w['name']}") for w in filters["warehouses"]]

    with col1:
        sel_prod = st.selectbox("Product SKU", prod_opts, format_func=lambda x: x[1])[0]
    with col2:
        sel_cat = st.selectbox("Category", cat_opts, format_func=lambda x: x[1])[0]
    with col3:
        sel_wh = st.selectbox("Warehouse Hub", wh_opts, format_func=lambda x: x[1])[0]
    with col4:
        horizon = st.radio("Forecast Horizon", [7, 30, 90], index=1, horizontal=True)

    params: dict[str, str | int] = {"horizon_days": horizon}
    if sel_prod:
        params["product_id"] = sel_prod
    elif sel_cat:
        params["category_id"] = sel_cat
    if sel_wh:
        params["warehouse_id"] = sel_wh

    data = api_request("GET", "/api/demand/forecast", params=params)

    if _is_admin():
        if st.button("Retrain Demand Models (Admin)", type="primary"):
            with st.spinner("Training Prophet, XGBoost, HistGB & Neural MLP..."):
                res = api_request("POST", "/api/demand/train", json_body={"horizon_days": horizon}, timeout=120.0)
            st.success(f"Models retrained. Champion: {res['best_algorithm']}")
            st.rerun()

    m1, m2, m3, m4, m5 = st.columns(5)
    m = data["metrics"]
    with m1:
        render_kpi_card("Champion Model", data["selected_model"], data["dataset_source"], "Selected", "blue")
    with m2:
        render_kpi_card("MAE", f"{m['mae']}", "Mean Absolute Error", "", "cyan")
    with m3:
        render_kpi_card("RMSE", f"{m['rmse']}", "Root Mean Sq Error", "", "blue")
    with m4:
        render_kpi_card("MAPE", f"{m['mape']}%", "Mean Abs % Error", "", "emerald")
    with m5:
        render_kpi_card("R² Score", f"{m['r2_score']}", "Chronological Holdout", "", "emerald")

    df_s = pd.DataFrame(data["series"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df_s["date"], y=df_s["upper_bound"], mode="lines", line=dict(width=0), showlegend=False))
    fig.add_trace(go.Scatter(x=df_s["date"], y=df_s["lower_bound"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(59, 130, 246, 0.18)", name="90% Confidence Band"))
    fig.add_trace(go.Scatter(x=df_s["date"], y=df_s["actual_demand"], mode="lines", line=dict(color="#10B981", width=2.2), name="Actual Demand"))
    fig.add_trace(go.Scatter(x=df_s["date"], y=df_s["predicted_demand"], mode="lines", line=dict(color="#3B82F6", width=2.2), name="Predicted Demand"))
    st.plotly_chart(apply_plotly_theme(fig, 360, f"Forecast: {data['product_name']} ({data['warehouse_name']})"), use_container_width=True)

    st.markdown(f'<div class="sciq-narrative"><strong>Explainable AI Forecast Narrative:</strong> {data["business_explanation"]}</div>', unsafe_allow_html=True)
    st.write("")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Model Benchmark Comparison")
        st.dataframe(pd.DataFrame(data["model_comparison"])[["algorithm", "mae", "rmse", "mape", "r2_score", "is_best"]], use_container_width=True, hide_index=True)
    with c2:
        st.subheader("Global SHAP Demand Drivers")
        st.plotly_chart(build_shap_figure(data["shap_summary"], mode="global", height=290), use_container_width=True)


def page_inventory_intelligence() -> None:
    init = api_request("GET", "/api/inventory/overview", params={"page": 1, "page_size": 50})
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        search = st.text_input("Search SKU or Product", placeholder="e.g. SKU-1001 or Servo")
    with c2:
        wh_opts = [("", "All Warehouses")] + [(str(w["id"]), f"{w['code']} — {w['name']}") for w in init["warehouses"]]
        wh_id = st.selectbox("Warehouse", wh_opts, format_func=lambda x: x[1])[0]
    with c3:
        risk_lvl = st.selectbox("Risk Level", ["", "Critical", "High", "Medium", "Low"])

    params: dict[str, str | int] = {"page": 1, "page_size": 50}
    if search.strip():
        params["search"] = search.strip()
    if wh_id:
        params["warehouse_id"] = wh_id
    if risk_lvl:
        params["risk_level"] = risk_lvl

    data = api_request("GET", "/api/inventory/overview", params=params)
    s = data["summary"]

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Tracked SKUs", str(s["total_skus"]), "", "", "blue")
    with k2:
        render_kpi_card("Critical Stockout", str(s["critical_count"]), "", "", "red")
    with k3:
        render_kpi_card("High Risk", str(s["high_risk_count"]), "", "", "amber")
    with k4:
        render_kpi_card("Overstocked", str(s["overstocked_count"]), "", "", "cyan")
    with k5:
        render_kpi_card("Avg Turnover", f"{s['avg_turnover']}x", "", "", "emerald")

    st.write("")
    if st.button("Re-score Inventory Shortage Classifier"):
        with st.spinner("Running XGBoost / Random Forest inventory classifier..."):
            res = api_request("POST", "/api/inventory/predict", json_body={"retrain": True}, timeout=90.0)
        st.success(f"Inventory rescored using {res['model_used']}")
        st.rerun()

    col_left, col_right = st.columns([1, 2])
    with col_left:
        abc_df = pd.DataFrame(data["abc_breakdown"])
        fig_abc = go.Figure(go.Bar(x=abc_df["abc_class"], y=abc_df["inventory_value"], marker_color="#3B82F6", name="Inventory Value"))
        st.plotly_chart(apply_plotly_theme(fig_abc, 280, "ABC Pareto Classification"), use_container_width=True)

    with col_right:
        items = data["items"]
        if items:
            df_inv = pd.DataFrame(items)[["sku", "product_name", "warehouse_code", "quantity_on_hand", "avg_daily_demand", "days_of_supply", "stockout_probability", "risk_level", "estimated_stockout_date", "recommended_action"]]
            st.dataframe(df_inv, use_container_width=True, hide_index=True, height=280)
        else:
            st.info("No matching inventory records found.")

    if data["items"]:
        st.subheader("SHAP Local Stockout Explanation")
        options = {f"{i['sku']} @ {i['warehouse_code']} ({i['risk_level']} — {i['stockout_probability']*100:.1f}%)": i for i in data["items"]}
        chosen_label = st.selectbox("Inspect SKU Position", list(options.keys()))
        chosen = options[chosen_label]
        if st.button("Explain Selected Stockout Risk via SHAP"):
            expl = api_request("POST", "/api/inventory/predict", json_body={"product_id": chosen["product_id"], "warehouse_id": chosen["warehouse_id"]})
            st.markdown(f'<div class="sciq-narrative">{expl["business_explanation"]}</div>', unsafe_allow_html=True)
            st.plotly_chart(build_shap_figure(expl["shap_explanation"], mode="local", height=260), use_container_width=True)


def page_ai_replenishment() -> None:
    recs_data = api_request("GET", "/api/replenishment/recommendations")
    products = recs_data["products"]
    warehouses = recs_data["warehouses"]

    st.subheader("SciPy Replenishment & What-If Scenario Simulator")
    left, right = st.columns([1, 2])
    with left:
        prod = st.selectbox("Product SKU", products, format_func=lambda p: f"{p['sku']} — {p['name']}")
        wh = st.selectbox("Warehouse Hub", warehouses, format_func=lambda w: f"{w['code']} — {w['name']}")
        demand_mult = st.slider("Demand Shock Multiplier", 0.5, 2.0, 1.0, 0.05)
        lt_delta = st.slider("Supplier Lead-Time Delta (days)", -3, 14, 0, 1)
        sla = st.slider("Target Service Level (SLA)", 0.85, 0.995, 0.95, 0.005)

    sim = api_request(
        "POST",
        "/api/replenishment/optimize",
        json_body={
            "product_id": prod["id"],
            "warehouse_id": wh["id"],
            "demand_multiplier": demand_mult,
            "lead_time_delta_days": lt_delta,
            "service_level_target": sla,
            "holding_cost_multiplier": 1.0,
        },
    )

    with right:
        s1, s2, s3, s4 = st.columns(4)
        with s1:
            render_kpi_card("Order Qty", f"{sim['recommended_order_qty']}", f"On hand: {sim['current_stock']}", sim["urgency"], "blue")
        with s2:
            render_kpi_card("Optimal EOQ", f"{sim['eoq']}", f"Ceiling: {sim['optimal_stock']}", "", "cyan")
        with s3:
            render_kpi_card("ROP / Safety", f"{sim['reorder_point']} / {sim['safety_stock']}", f"{sim['effective_lead_time_days']}d lead", "", "amber")
        with s4:
            render_kpi_card("Annual Savings", f"${sim['potential_savings']:,.0f}", f"vs static ${sim['baseline_policy_cost']:,.0f}", "", "emerald")

        st.markdown(f'<div class="sciq-narrative" style="margin-top:10px;">{sim["reason"]}</div>', unsafe_allow_html=True)

        cc_df = pd.DataFrame(sim["cost_curve"])
        fig_cc = go.Figure()
        fig_cc.add_trace(go.Scatter(x=cc_df["order_qty"], y=cc_df["total_cost"], name="Total Cost", line=dict(color="#3B82F6", width=2.5)))
        fig_cc.add_trace(go.Scatter(x=cc_df["order_qty"], y=cc_df["holding_cost"], name="Holding Cost", line=dict(color="#10B981", width=1.8)))
        fig_cc.add_trace(go.Scatter(x=cc_df["order_qty"], y=cc_df["ordering_cost"], name="Ordering Cost", line=dict(color="#F59E0B", width=1.8)))
        st.plotly_chart(apply_plotly_theme(fig_cc, 260, "EOQ Total Annual Cost Curve"), use_container_width=True)

    st.markdown("---")
    st.subheader(f"Automated Purchase Order Recommendations (Total Potential Savings: ${recs_data['total_potential_savings']:,.2f})")
    items = recs_data["items"]
    if items:
        st.dataframe(pd.DataFrame(items)[["sku", "product_name", "warehouse_code", "current_stock", "reorder_point", "eoq", "recommended_order_qty", "potential_savings", "urgency", "status"]], use_container_width=True, hide_index=True)
        pending = [r for r in items if r["status"] == "Pending"]
        if pending:
            c_act1, c_act2, c_act3 = st.columns([2, 1, 1])
            with c_act1:
                sel_rec = st.selectbox("Select Pending Recommendation", pending, format_func=lambda r: f"#{r['id']} — {r['sku']} @ {r['warehouse_code']} ({r['recommended_order_qty']} units)")
            with c_act2:
                if st.button("Approve PO", type="primary"):
                    api_request("PATCH", f"/api/replenishment/recommendations/{sel_rec['id']}", json_body={"status": "Approved"})
                    st.success("PO Approved")
                    st.rerun()
            with c_act3:
                if st.button("Dismiss PO"):
                    api_request("PATCH", f"/api/replenishment/recommendations/{sel_rec['id']}", json_body={"status": "Dismissed"})
                    st.info("PO Dismissed")
                    st.rerun()


def page_shipment_tracking() -> None:
    import folium
    from streamlit_folium import st_folium

    init = api_request("GET", "/api/shipments", params={"page": 1, "page_size": 45})
    st.caption(init["tracking_note"])

    f1, f2, f3, f4 = st.columns(4)
    with f1:
        status = st.selectbox("Status", ["", "In Transit", "At Risk", "Delayed", "Delivered", "Preparing"])
    with f2:
        carrier = st.selectbox("Carrier", [""] + init["filters"]["carriers"])
    with f3:
        region = st.selectbox("Region", [""] + init["filters"]["regions"])
    with f4:
        risk_lvl = st.selectbox("Risk Level", ["", "Critical", "High", "Medium", "Low"])

    params: dict[str, str | int] = {"page": 1, "page_size": 45}
    if status:
        params["status"] = status
    if carrier:
        params["carrier"] = carrier
    if region:
        params["region"] = region
    if risk_lvl:
        params["risk_level"] = risk_lvl

    data = api_request("GET", "/api/shipments", params=params)

    m = folium.Map(location=[26.0, 5.0], zoom_start=2, tiles="OpenStreetMap")
    for wh in data["warehouses"]:
        folium.CircleMarker(
            location=[wh["latitude"], wh["longitude"]],
            radius=8,
            color="#38BDF8",
            fill=True,
            fill_color="#0284C7",
            fill_opacity=0.9,
            popup=f"<b>{wh['name']} ({wh['code']})</b><br/>Util: {wh['utilization_pct']}%",
        ).add_to(m)

    for s in data["items"][:40]:
        is_risk = s["status"] in ("At Risk", "Delayed") or s["delay_probability"] >= 0.5
        color = "#EF4444" if s["status"] == "Delayed" else "#F59E0B" if is_risk else "#10B981" if s["status"] == "Delivered" else "#3B82F6"
        folium.PolyLine(
            locations=[[s["origin_lat"], s["origin_lng"]], [s["destination_lat"], s["destination_lng"]]],
            color=color,
            weight=2,
            opacity=0.65,
            dash_array="5, 5" if is_risk else None,
        ).add_to(m)
        folium.CircleMarker(
            location=[s["destination_lat"], s["destination_lng"]],
            radius=5,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.85,
            popup=f"<b>{s['tracking_number']}</b> ({s['status']})<br/>{s['carrier']} • Risk: {s['delay_probability']*100:.1f}%",
        ).add_to(m)

    st_folium(m, width=None, height=430, returned_objects=[])
    if data["items"]:
        st.dataframe(pd.DataFrame(data["items"])[["tracking_number", "origin_warehouse_code", "destination_city", "destination_country", "carrier", "shipping_mode", "distance_km", "delay_probability", "risk_level", "status"]], use_container_width=True, hide_index=True)


def page_delivery_prediction() -> None:
    ships = api_request("GET", "/api/shipments", params={"page": 1, "page_size": 10})
    warehouses = ships["warehouses"]
    carriers = ships["filters"]["carriers"] or ["DHL Global", "FedEx Freight", "Maersk Logistics", "UPS Supply Chain", "Kuehne+Nagel"]

    left, right = st.columns([1, 1.4])
    with left:
        with st.form("delay_predict_form"):
            st.subheader("Simulate Shipment Transit Risk")
            wh = st.selectbox("Origin Warehouse", warehouses, format_func=lambda w: f"{w['code']} — {w['name']}")
            dest_city = st.text_input("Destination City", value="London")
            dest_country = st.text_input("Destination Country", value="United Kingdom")
            dest_region = st.selectbox("Destination Region", ["Europe", "North America", "APAC", "LATAM"])
            carrier = st.selectbox("Carrier", carriers)
            mode = st.selectbox("Shipping Mode", ["Standard Class", "Second Class", "First Class", "Same Day", "Air Freight"])
            priority = st.selectbox("Order Priority", ["Medium", "High", "Critical", "Low"])
            proc_hrs = st.slider("Warehouse Processing Time (hours)", 2.0, 72.0, 36.0, 1.0)
            sched_days = st.slider("Scheduled Transit Days", 1.0, 14.0, 5.0, 0.5)
            submitted = st.form_submit_button("Predict Delivery Risk & SHAP Drivers", type="primary", use_container_width=True)

    with right:
        if submitted:
            pred = api_request(
                "POST",
                "/api/shipments/predict-delay",
                json_body={
                    "origin_warehouse_id": wh["id"],
                    "destination_city": dest_city,
                    "destination_country": dest_country,
                    "destination_region": dest_region,
                    "carrier": carrier,
                    "shipping_mode": mode,
                    "order_priority": priority,
                    "processing_time_hours": proc_hrs,
                    "scheduled_days": sched_days,
                },
            )
            p1, p2, p3, p4 = st.columns(4)
            with p1:
                render_kpi_card("Delay Prob", f"{pred['delay_probability']*100:.1f}%", "", pred["risk_level"], "red" if pred["delay_probability"] >= 0.6 else "amber" if pred["delay_probability"] >= 0.35 else "emerald")
            with p2:
                render_kpi_card("Status", pred["predicted_status"], "", "", "blue")
            with p3:
                render_kpi_card("Est. Transit", f"{pred['expected_delivery_days']}d", f"{pred['distance_km']:,.0f} km", "", "cyan")
            with p4:
                render_kpi_card("Model", pred["model_used"], "", "Champion", "blue")

            st.plotly_chart(build_shap_figure(pred["contributing_factors"], mode="local", height=270), use_container_width=True)
            st.markdown(f'<div class="sciq-narrative">{pred["business_explanation"]}</div>', unsafe_allow_html=True)
        else:
            st.info("Configure lane parameters on the left and click **Predict Delivery Risk & SHAP Drivers** to run live ML inference.")


def page_risk_and_warehouses() -> None:
    risk = api_request("GET", "/api/analytics/risk")
    wh = api_request("GET", "/api/analytics/warehouse")

    r1, r2, r3, r4 = st.columns(4)
    with r1:
        render_kpi_card("Overall Risk Index", f"{risk['overall_risk_index']} / 100", "", "", "amber")
    for idx, dim in enumerate(risk["dimensions"][:3]):
        with [r2, r3, r4][idx]:
            render_kpi_card(dim["dimension"], f"{dim['score']}%", "", "", "red" if dim["score"] > 45 else "blue")

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Supplier Reliability & Lead-Time Variance")
        st.dataframe(pd.DataFrame(risk["supplier_performance"])[["name", "country", "on_time_rate", "avg_lead_time_days", "lead_time_std_days", "defect_rate", "risk_score"]], use_container_width=True, hide_index=True)
    with c2:
        reg_df = pd.DataFrame(risk["regional_risk"])
        fig_reg = go.Figure(go.Bar(x=reg_df["region"], y=reg_df["risk_score"], marker_color="#F59E0B"))
        st.plotly_chart(apply_plotly_theme(fig_reg, 290, "Regional Delay Risk Exposure (%)"), use_container_width=True)

    st.markdown("---")
    c3, c4 = st.columns(2)
    with c3:
        wh_df = pd.DataFrame(wh["warehouses"])
        fig_w = go.Figure()
        fig_w.add_trace(go.Bar(x=wh_df["code"], y=wh_df["utilization_pct"], name="Utilization %", marker_color="#3B82F6"))
        fig_w.add_trace(go.Bar(x=wh_df["code"], y=wh_df["on_time_dispatch_rate"], name="On-Time Dispatch %", marker_color="#10B981"))
        fig_w.update_layout(barmode="group")
        st.plotly_chart(apply_plotly_theme(fig_w, 300, "Warehouse Utilization vs Dispatch SLA"), use_container_width=True)
    with c4:
        cat_df = pd.DataFrame(wh["category_turnover"])
        fig_c = go.Figure(go.Bar(x=cat_df["turnover_ratio"], y=cat_df["category"], orientation="h", marker_color="#06B6D4"))
        st.plotly_chart(apply_plotly_theme(fig_c, 300, "Inventory Turnover by Category"), use_container_width=True)


def page_ai_insights_and_models() -> None:
    ai = api_request("GET", "/api/ai/insights")
    mp = api_request("GET", "/api/models/performance")

    st.subheader("AI-Generated Executive Recommendations")
    cols = st.columns(2)
    for idx, ins in enumerate(ai["insights"]):
        with cols[idx % 2]:
            st.markdown(
                f"""<div class="sciq-card" style="margin-bottom:12px;">
                    <span class="sciq-badge sciq-badge-blue">{ins['domain']}</span>
                    <span class="sciq-badge sciq-badge-emerald" style="float:right;">Conf: {ins['confidence']*100:.0f}%</span>
                    <h4 style="margin:10px 0 6px 0;color:#F8FAFC;">{ins['title']}</h4>
                    <p style="font-size:0.82rem;color:#CBD5E1;">{ins['summary']}</p>
                    <p style="font-size:0.8rem;color:#94A3B8;margin-bottom:4px;"><strong>Action:</strong> {ins['recommended_action']}</p>
                    <span style="color:#34D399;font-size:0.82rem;font-weight:700;">{ins['estimated_impact']}</span>
                </div>""",
                unsafe_allow_html=True,
            )

    st.markdown("---")
    st.subheader("Global SHAP Explainability Across ML Engines")
    x1, x2, x3 = st.columns(3)
    with x1:
        st.plotly_chart(apply_plotly_theme(build_shap_figure(ai["explainability"]["demand_shap"], "global", 280), 280, "Demand Drivers"), use_container_width=True)
    with x2:
        st.plotly_chart(apply_plotly_theme(build_shap_figure(ai["explainability"]["inventory_shap"], "global", 280), 280, "Stockout Drivers"), use_container_width=True)
    with x3:
        st.plotly_chart(apply_plotly_theme(build_shap_figure(ai["explainability"]["delivery_shap"], "global", 280), 280, "Delay Drivers"), use_container_width=True)

    st.markdown("---")
    st.subheader("Model Evaluation Benchmarks")
    if _is_admin() and st.button("Retrain All ML Models (Admin)", type="primary"):
        with st.spinner("Retraining Demand, Inventory & Delivery ML pipelines..."):
            api_request("POST", "/api/models/retrain-all", timeout=180.0)
        st.success("All models retrained and artifacts refreshed.")
        st.rerun()

    st.markdown("**Demand Forecasting (Regression Metrics)**")
    st.dataframe(pd.DataFrame(mp["regression_models"])[["model_name", "algorithm", "is_best", "mae", "rmse", "mape", "r2_score", "sample_count", "last_trained_at"]], use_container_width=True, hide_index=True)

    st.markdown("**Inventory Shortage & Delivery Delay (Classification Metrics)**")
    st.dataframe(pd.DataFrame(mp["classification_models"])[["model_name", "algorithm", "is_best", "accuracy", "precision_score", "recall_score", "f1_score", "roc_auc", "last_trained_at"]], use_container_width=True, hide_index=True)


def page_reports_and_settings() -> None:
    st.subheader("Downloadable Reports & Custom Dataset Ingestion")
    b1, b2, b3, b4 = st.columns(4)
    with b1:
        if st.button("Prepare Executive PDF", use_container_width=True):
            pdf_bytes = api_download("/api/reports/export/pdf")
            st.download_button("Download PDF Report", data=pdf_bytes, file_name="supplychain_iq_executive_report.pdf", mime="application/pdf", use_container_width=True)
    with b2:
        if st.button("Prepare Inventory CSV", use_container_width=True):
            csv_bytes = api_download("/api/reports/export/csv?report_type=inventory")
            st.download_button("Download Inventory CSV", data=csv_bytes, file_name="supplychain_iq_inventory.csv", mime="text/csv", use_container_width=True)
    with b3:
        if st.button("Prepare Shipments CSV", use_container_width=True):
            csv_bytes = api_download("/api/reports/export/csv?report_type=shipments")
            st.download_button("Download Shipments CSV", data=csv_bytes, file_name="supplychain_iq_shipments.csv", mime="text/csv", use_container_width=True)
    with b4:
        if st.button("Prepare Replenishment CSV", use_container_width=True):
            csv_bytes = api_download("/api/reports/export/csv?report_type=replenishment")
            st.download_button("Download Replenishment CSV", data=csv_bytes, file_name="supplychain_iq_replenishment.csv", mime="text/csv", use_container_width=True)

    with st.form("csv_upload_form"):
        st.markdown("**Upload Custom M5 Demand or DataCo Shipment CSV**")
        uploaded = st.file_uploader("Choose CSV file", type=["csv"])
        ds_type = st.selectbox("Pipeline Schema", ["auto", "demand", "shipments"])
        retrain = st.checkbox("Retrain ML models after ingestion", value=False)
        submit_upload = st.form_submit_button("Upload & Ingest Dataset", type="primary")
        if submit_upload:
            if not uploaded:
                st.warning("Select a CSV file first.")
            else:
                with st.spinner("Validating, cleaning, and ingesting CSV into MySQL..."):
                    res = api_upload_csv("/api/datasets/upload", uploaded.name, uploaded.getvalue(), ds_type, retrain)
                st.success(f"Ingested {res['rows_processed']} rows ({res['rows_inserted']} inserted) via {res['dataset_type']} pipeline.")

    st.markdown("---")
    c_notif, c_set = st.columns(2)
    with c_notif:
        st.subheader("Notifications Center")
        notifs = api_request("GET", "/api/notifications")
        st.caption(f"Unread alerts: {notifs['unread_count']}")
        if notifs["unread_count"] > 0 and st.button("Mark All Notifications Read"):
            api_request("POST", "/api/notifications/read-all")
            st.rerun()
        for n in notifs["items"][:8]:
            st.markdown(f"- **[{n['severity'].upper()}] {n['title']}** — {n['message']}")

    with c_set:
        st.subheader("System Thresholds & Settings")
        settings_res = api_request("GET", "/api/settings")
        for s in settings_res["settings"]:
            st.text_input(s["setting_key"], value=s["setting_value"], disabled=True, help=s.get("description") or "")
