"""
pages/3_Analytics.py
─────────────────────────────────────────────────────────────────────────────
Analytics & Insights page.

Charts
------
* KPI metrics (total, completed, pending, in_progress, deleted, overdue)
* Completion rate gauge / donut
* Tasks by Category (bar)
* Tasks by Priority (pie)
* Daily created tasks (line)
* Completed vs Pending (stacked bar)
* Monthly Progress (grouped bar)
"""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Analytics – Todo Manager",
    page_icon="📊",
    layout="wide",
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from config import PRIORITY_COLORS, STATUS_COLORS
from crud import get_analytics_data
from database import init_db
from logger import get_logger
from utils import metric_card

log = get_logger(__name__)

# ── CSS ───────────────────────────────────────────────────────────────────────
PAGE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
html,body,[class*="css"]{font-family:'Inter',sans-serif!important;}
.stApp{background:#0d0d1a;color:#e2e8f0;}
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#0f0f1a,#1a1a2e);border-right:1px solid #2d2d44;}
hr{border-color:#2d2d44!important;}
[data-testid="metric-container"]{background:#1e1e30;border:1px solid #2d2d44;border-radius:16px;padding:16px!important;}
::-webkit-scrollbar{width:6px;}::-webkit-scrollbar-track{background:#1a1a2e;}
::-webkit-scrollbar-thumb{background:#4c4c6d;border-radius:4px;}
</style>
"""

# ── Chart theme ───────────────────────────────────────────────────────────────
CHART_THEME = {
    "paper_bgcolor": "#13131f",
    "plot_bgcolor": "#13131f",
    "font_color": "#9ca3af",
    "title_font_color": "#e2e8f0",
    "gridcolor": "#1f1f32",
}


def _apply_theme(fig: go.Figure, title: str = "") -> go.Figure:
    fig.update_layout(
        paper_bgcolor=CHART_THEME["paper_bgcolor"],
        plot_bgcolor=CHART_THEME["plot_bgcolor"],
        font_color=CHART_THEME["font_color"],
        title_font_color=CHART_THEME["title_font_color"],
        title_text=title,
        title_font_size=15,
        margin=dict(l=20, r=20, t=50, b=20),
        legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(gridcolor=CHART_THEME["gridcolor"], zeroline=False)
    fig.update_yaxes(gridcolor=CHART_THEME["gridcolor"], zeroline=False)
    return fig


def _donut_gauge(value: float, label: str) -> go.Figure:
    """Render a completion-rate donut / gauge chart."""
    fig = go.Figure(
        go.Pie(
            values=[value, 100 - value],
            labels=["Completed", "Remaining"],
            hole=0.72,
            marker_colors=["#6366f1", "#1f1f32"],
            textinfo="none",
            hovertemplate="%{label}: %{value:.1f}%<extra></extra>",
        )
    )
    fig.add_annotation(
        text=f"<b>{value}%</b>",
        x=0.5, y=0.5, font_size=28,
        font_color="#e2e8f0", showarrow=False,
    )
    fig.update_layout(
        paper_bgcolor=CHART_THEME["paper_bgcolor"],
        showlegend=False,
        margin=dict(l=10, r=10, t=10, b=10),
        title_text=label,
        title_font_color="#e2e8f0",
        title_font_size=14,
        height=260,
    )
    return fig


def main() -> None:
    st.markdown(PAGE_CSS, unsafe_allow_html=True)
    try:
        init_db()
    except Exception as exc:  # noqa: BLE001
        st.error(f"Database error: {exc}")
        st.stop()

    # ── Header ────────────────────────────────────────────────────────────────
    st.markdown(
        "<h1 style='font-size:2rem;font-weight:800;"
        "background:linear-gradient(135deg,#6366f1,#8b5cf6);"
        "-webkit-background-clip:text;-webkit-text-fill-color:transparent;'>"
        "📊 Analytics & Insights</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='color:#9ca3af;margin-top:-10px;'>Data-driven overview of your productivity.</p>",
        unsafe_allow_html=True,
    )
    st.markdown("---")

    # ── Fetch data ────────────────────────────────────────────────────────────
    with st.spinner("Loading analytics…"):
        data = get_analytics_data()

    if data["total"] == 0:
        st.info("No task data available yet. Create some tasks to see analytics! 🚀")
        return

    # ── KPI Row ───────────────────────────────────────────────────────────────
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("📌 Total", data["total"])
    k2.metric("✅ Completed", data["completed"])
    k3.metric("⏳ Pending", data["pending"])
    k4.metric("🔄 In Progress", data["in_progress"])
    k5.metric("🗑️ Deleted", data["deleted"])
    k6.metric("🚨 Overdue", data["overdue"])

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Row 1: Gauge + By Category + By Priority ──────────────────────────────
    r1c1, r1c2, r1c3 = st.columns([1.2, 2, 2])

    with r1c1:
        gauge = _donut_gauge(data["completion_rate"], "Completion Rate")
        st.plotly_chart(gauge, use_container_width=True)

    with r1c2:
        cat_df: pd.DataFrame = data["tasks_by_category"]
        if not cat_df.empty:
            fig_cat = px.bar(
                cat_df, x="category", y="count",
                color="count",
                color_continuous_scale=["#312e81", "#6366f1", "#a5b4fc"],
                labels={"category": "Category", "count": "Tasks"},
            )
            fig_cat = _apply_theme(fig_cat, "Tasks by Category")
            fig_cat.update_layout(height=280, coloraxis_showscale=False)
            st.plotly_chart(fig_cat, use_container_width=True)

    with r1c3:
        pri_df: pd.DataFrame = data["tasks_by_priority"]
        if not pri_df.empty:
            colors = [PRIORITY_COLORS.get(p, "#9ca3af") for p in pri_df["priority"]]
            fig_pri = go.Figure(
                go.Pie(
                    labels=pri_df["priority"],
                    values=pri_df["count"],
                    hole=0.4,
                    marker_colors=colors,
                    hovertemplate="%{label}: %{value} tasks<extra></extra>",
                )
            )
            fig_pri = _apply_theme(fig_pri, "Tasks by Priority")
            fig_pri.update_layout(height=280)
            st.plotly_chart(fig_pri, use_container_width=True)

    st.markdown("---")

    # ── Row 2: Daily created + Monthly progress ───────────────────────────────
    r2c1, r2c2 = st.columns(2)

    with r2c1:
        daily_df: pd.DataFrame = data["daily_created"]
        if not daily_df.empty:
            fig_daily = px.line(
                daily_df, x="date", y="count",
                labels={"date": "Date", "count": "Tasks Created"},
                line_shape="spline",
                color_discrete_sequence=["#6366f1"],
            )
            fig_daily.update_traces(
                fill="tozeroy",
                fillcolor="rgba(99,102,241,0.15)",
                line_width=2.5,
            )
            fig_daily = _apply_theme(fig_daily, "Daily Task Creation")
            fig_daily.update_layout(height=300)
            st.plotly_chart(fig_daily, use_container_width=True)

    with r2c2:
        monthly_df: pd.DataFrame = data["monthly_progress"]
        if not monthly_df.empty:
            status_color_map = {s: c for s, c in STATUS_COLORS.items()}
            fig_monthly = px.bar(
                monthly_df, x="month", y="count", color="status",
                barmode="group",
                color_discrete_map=status_color_map,
                labels={"month": "Month", "count": "Tasks", "status": "Status"},
            )
            fig_monthly = _apply_theme(fig_monthly, "Monthly Progress by Status")
            fig_monthly.update_layout(height=300)
            st.plotly_chart(fig_monthly, use_container_width=True)

    st.markdown("---")

    # ── Row 3: Completed vs Pending (stacked) + Status doughnut ──────────────
    r3c1, r3c2 = st.columns(2)

    with r3c1:
        # Status distribution donut
        status_labels = ["Pending", "In Progress", "Completed", "Deleted"]
        status_values = [
            data["pending"], data["in_progress"],
            data["completed"], data["deleted"],
        ]
        status_colors = [STATUS_COLORS.get(s, "#9ca3af") for s in status_labels]
        fig_status = go.Figure(
            go.Pie(
                labels=status_labels, values=status_values,
                hole=0.5, marker_colors=status_colors,
                hovertemplate="%{label}: %{value}<extra></extra>",
            )
        )
        fig_status = _apply_theme(fig_status, "Task Status Distribution")
        fig_status.update_layout(height=300)
        st.plotly_chart(fig_status, use_container_width=True)

    with r3c2:
        # Recent trend: completed vs pending per day
        all_tasks: pd.DataFrame = data["all_tasks"]
        if not all_tasks.empty and "status" in all_tasks.columns:
            trend = (
                all_tasks[all_tasks["status"].isin(["Pending", "Completed"])]
                .assign(date=lambda df: pd.to_datetime(df["created_at"]).dt.date)
                .groupby(["date", "status"])
                .size()
                .reset_index(name="count")
            )
            if not trend.empty:
                fig_trend = px.bar(
                    trend, x="date", y="count", color="status",
                    barmode="stack",
                    color_discrete_map=STATUS_COLORS,
                    labels={"date": "Date", "count": "Tasks", "status": "Status"},
                )
                fig_trend = _apply_theme(fig_trend, "Completed vs Pending Over Time")
                fig_trend.update_layout(height=300)
                st.plotly_chart(fig_trend, use_container_width=True)

    # ── Raw data table ─────────────────────────────────────────────────────────
    with st.expander("📋 View Raw Task Data"):
        df_display = all_tasks.copy() if not all_tasks.empty else pd.DataFrame()
        if not df_display.empty:
            for col in ("created_at", "updated_at", "completed_at", "due_date"):
                if col in df_display.columns:
                    df_display[col] = df_display[col].astype(str)
            st.dataframe(
                df_display.drop(columns=["id"], errors="ignore"),
                use_container_width=True,
                height=400,
            )


if __name__ == "__main__":
    main()
