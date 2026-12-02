from __future__ import annotations

import streamlit as st

from streamlit_ui.api_client import (
    ApiError,
    BackendUnavailableError,
    api_request,
    check_backend_health,
    resolve_api_base_url,
)
from streamlit_ui.pages import (
    page_ai_insights_and_models,
    page_ai_replenishment,
    page_delivery_prediction,
    page_demand_forecasting,
    page_executive_dashboard,
    page_inventory_intelligence,
    page_reports_and_settings,
    page_risk_and_warehouses,
    page_shipment_tracking,
)
from streamlit_ui.styles import inject_styles


st.set_page_config(
    page_title="SupplyChain IQ — AI Logistics Control Tower",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_styles()


def render_auth_screen() -> None:
    st.markdown(
        """
        <div class="sciq-card" style="max-width:780px;margin:1.5rem auto;padding:28px;">
            <span class="sciq-badge sciq-badge-blue">AI LOGISTICS CONTROL TOWER</span>
            <h1 style="margin:10px 0 6px 0;font-family:'Plus Jakarta Sans',sans-serif;">SupplyChain <span style="color:#3B82F6;">IQ</span></h1>
            <p style="color:#94A3B8;font-size:0.9rem;margin-bottom:0;">
                Connects directly to the SupplyChain IQ FastAPI + MySQL + ML Engine for demand forecasting,
                stockout prediction, SciPy replenishment optimization, and SHAP explainability.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, center, _ = st.columns([1, 2, 1])
    with center:
        healthy, status_msg = check_backend_health()
        if healthy:
            st.success(f"Backend API: {status_msg}")
        else:
            st.error(f"Backend API: {status_msg}")
            override = st.text_input("Override API Base URL", value=resolve_api_base_url())
            if st.button("Retry Backend Connection"):
                st.session_state["api_base_url"] = override.strip()
                st.rerun()

        tab_login, tab_reg = st.tabs(["Sign In", "Create Analyst Account"])
        with tab_login:
            d1, d2 = st.columns(2)
            if d1.button("Fill Admin Demo", use_container_width=True):
                st.session_state["login_email"] = "admin@supplychainiq.ai"
                st.session_state["login_pw"] = "Admin@1234"
            if d2.button("Fill Analyst Demo", use_container_width=True):
                st.session_state["login_email"] = "analyst@supplychainiq.ai"
                st.session_state["login_pw"] = "Analyst@1234"

            with st.form("login_form"):
                email = st.text_input("Work Email", value=st.session_state.get("login_email", "admin@supplychainiq.ai"))
                password = st.text_input("Password", type="password", value=st.session_state.get("login_pw", ""))
                submitted = st.form_submit_button("Enter Control Tower", type="primary", use_container_width=True)
                if submitted:
                    try:
                        res = api_request("POST", "/api/auth/login", json_body={"email": email, "password": password})
                        st.session_state["auth_token"] = res["access_token"]
                        st.session_state["current_user"] = res["user"]
                        st.rerun()
                    except (BackendUnavailableError, ApiError) as exc:
                        st.error(str(exc))

        with tab_reg:
            with st.form("register_form"):
                reg_name = st.text_input("Full Name")
                reg_email = st.text_input("Email")
                reg_pw = st.text_input("Password (min 6 chars)", type="password")
                reg_sub = st.form_submit_button("Register & Sign In", type="primary", use_container_width=True)
                if reg_sub:
                    try:
                        res = api_request(
                            "POST",
                            "/api/auth/register",
                            json_body={"email": reg_email, "full_name": reg_name, "password": reg_pw, "role": "analyst"},
                        )
                        st.session_state["auth_token"] = res["access_token"]
                        st.session_state["current_user"] = res["user"]
                        st.rerun()
                    except (BackendUnavailableError, ApiError) as exc:
                        st.error(str(exc))


PAGES = {
    "Executive Dashboard": page_executive_dashboard,
    "Demand Forecasting": page_demand_forecasting,
    "Inventory Intelligence": page_inventory_intelligence,
    "AI Replenishment": page_ai_replenishment,
    "Shipment Tracking": page_shipment_tracking,
    "Delivery Prediction": page_delivery_prediction,
    "Risk & Warehouse Analytics": page_risk_and_warehouses,
    "AI Insights & Models": page_ai_insights_and_models,
    "Reports, Datasets & Settings": page_reports_and_settings,
}


def main() -> None:
    if not st.session_state.get("auth_token"):
        render_auth_screen()
        return

    user = st.session_state.get("current_user") or {}
    with st.sidebar:
        st.markdown("### 🧠 SupplyChain IQ")
        st.caption("Enterprise AI Control Tower")
        healthy, status_msg = check_backend_health()
        if healthy:
            st.success(status_msg)
        else:
            st.error(status_msg)

        page_name = st.radio("Navigation", list(PAGES.keys()), label_visibility="collapsed")

        st.markdown("---")
        st.markdown(f"**{user.get('full_name', 'Operator')}**")
        st.caption(f"Role: `{str(user.get('role', 'analyst')).upper()}`")
        if st.button("Sign Out", use_container_width=True):
            st.session_state.pop("auth_token", None)
            st.session_state.pop("current_user", None)
            st.rerun()

    st.title(page_name)
    try:
        PAGES[page_name]()
    except BackendUnavailableError as exc:
        st.error(str(exc))
        if st.button("Retry Connection"):
            st.rerun()
    except ApiError as exc:
        st.error(f"API Error ({exc.status_code}): {exc}")
        if exc.status_code == 401:
            st.rerun()


if __name__ == "__main__":
    main()
