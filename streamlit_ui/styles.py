from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st


CONTROL_TOWER_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background: radial-gradient(circle at 15% 10%, rgba(59, 130, 246, 0.10), transparent 35%),
                radial-gradient(circle at 85% 85%, rgba(6, 182, 212, 0.08), transparent 40%),
                #060B18;
    color: #F1F5F9;
}

section[data-testid="stSidebar"] {
    background-color: #080F1E;
    border-right: 1px solid rgba(148, 163, 184, 0.12);
}

.sciq-card {
    background: linear-gradient(180deg, rgba(17, 28, 51, 0.78) 0%, rgba(13, 21, 38, 0.96) 100%);
    border: 1px solid rgba(148, 163, 184, 0.14);
    border-radius: 16px;
    padding: 16px 18px;
    box-shadow: 0 10px 30px -18px rgba(2, 6, 23, 0.85);
}

.sciq-kpi-label {
    font-size: 0.74rem;
    font-weight: 600;
    color: #94A3B8;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}

.sciq-kpi-value {
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 1.65rem;
    font-weight: 800;
    color: #F8FAFC;
    margin-top: 6px;
    font-variant-numeric: tabular-nums;
}

.sciq-kpi-sub {
    font-size: 0.75rem;
    color: #64748B;
    margin-top: 4px;
}

.sciq-badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 999px;
    font-size: 0.70rem;
    font-weight: 600;
    border: 1px solid;
}

.sciq-badge-blue { background: rgba(59,130,246,0.12); color: #60A5FA; border-color: rgba(59,130,246,0.3); }
.sciq-badge-emerald { background: rgba(16,185,129,0.12); color: #34D399; border-color: rgba(16,185,129,0.3); }
.sciq-badge-amber { background: rgba(245,158,11,0.12); color: #FBBF24; border-color: rgba(245,158,11,0.3); }
.sciq-badge-red { background: rgba(239,68,68,0.12); color: #F87171; border-color: rgba(239,68,68,0.3); }
.sciq-badge-cyan { background: rgba(6,182,212,0.12); color: #22D3EE; border-color: rgba(6,182,212,0.3); }

.sciq-narrative {
    background: rgba(59, 130, 246, 0.08);
    border: 1px solid rgba(59, 130, 246, 0.25);
    border-radius: 12px;
    padding: 12px 14px;
    font-size: 0.86rem;
    color: #E2E8F0;
    line-height: 1.5;
}
</style>
"""


def inject_styles() -> None:
    st.markdown(CONTROL_TOWER_CSS, unsafe_allow_html=True)


def render_kpi_card(label: str, value: str, sublabel: str = "", badge: str = "", tone: str = "blue") -> None:
    badge_html = f'<span class="sciq-badge sciq-badge-{tone}" style="float:right">{badge}</span>' if badge else ""
    st.markdown(
        f"""
        <div class="sciq-card">
            <div>{badge_html}<span class="sciq-kpi-label">{label}</span></div>
            <div class="sciq-kpi-value">{value}</div>
            <div class="sciq-kpi-sub">{sublabel}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_plotly_theme(fig: go.Figure, height: int = 320, title: str = "") -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#E2E8F0")) if title else None,
        height=height,
        margin=dict(l=12, r=12, t=38 if title else 16, b=14),
        paper_bgcolor="rgba(13, 21, 38, 0.0)",
        plot_bgcolor="rgba(13, 21, 38, 0.35)",
        font=dict(family="Inter, sans-serif", color="#94A3B8", size=11),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(gridcolor="rgba(148,163,184,0.10)", zeroline=False),
        yaxis=dict(gridcolor="rgba(148,163,184,0.10)", zeroline=False),
    )
    return fig


def build_shap_figure(items: list[dict[str, Any]], mode: str = "global", height: int = 300) -> go.Figure:
    top = list(reversed(items[:8]))
    labels = [i.get("label", i.get("feature", "")) for i in top]
    if mode == "local":
        values = [float(i.get("shap_value", 0.0)) for i in top]
        colors = ["#F59E0B" if v >= 0 else "#10B981" for v in values]
        x_title = "SHAP Contribution (Log-Odds / Impact)"
    else:
        values = [float(i.get("importance_pct", i.get("mean_abs_shap", 0.0))) for i in top]
        colors = [
            "#3B82F6" if i.get("direction") == "increases_risk" else "#06B6D4"
            for i in top
        ]
        x_title = "Relative Feature Importance (%)"

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(color=colors, line=dict(width=0)),
            text=[f"{v:+.3f}" if mode == "local" else f"{v:.1f}%" for v in values],
            textposition="outside",
        )
    )
    fig.update_xaxes(title_text=x_title)
    return apply_plotly_theme(fig, height=height)
