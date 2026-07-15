"""
app.py
─────────────────────────────────────────────────────────────────────────────
Todo Manager – Streamlit entry point.

Run with:
    streamlit run app.py
"""

from __future__ import annotations

import streamlit as st
from pathlib import Path

# ── Bootstrap ─────────────────────────────────────────────────────────────────
# Must be the very first Streamlit call in the process
st.set_page_config(
    page_title="Todo Manager",
    page_icon="✅",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://github.com",
        "Report a bug": "https://github.com",
        "About": "**Todo Manager** – Professional Task Management System",
    },
)

from database import init_db, test_connection   # noqa: E402  (after set_page_config)
from logger import get_logger                   # noqa: E402
from config import app_config                   # noqa: E402

log = get_logger(__name__)

# ── Global CSS ────────────────────────────────────────────────────────────────
GLOBAL_CSS = """
<style>
/* ── Google Font ─────────────────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

/* ── Base ────────────────────────────────────────────────── */
html, body, [class*="css"] {
    font-family: 'Inter', sans-serif !important;
}

/* ── Sidebar ─────────────────────────────────────────────── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f0f1a 0%, #1a1a2e 100%);
    border-right: 1px solid #2d2d44;
}
section[data-testid="stSidebar"] * {
    color: #e2e8f0 !important;
}

/* ── Main background ─────────────────────────────────────── */
.stApp {
    background: #0d0d1a;
    color: #e2e8f0;
}

/* ── Buttons ─────────────────────────────────────────────── */
.stButton > button {
    border-radius: 10px !important;
    font-weight: 600 !important;
    transition: all 0.2s ease !important;
}
.stButton > button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 20px rgba(99,102,241,0.4) !important;
}

/* ── Inputs ──────────────────────────────────────────────── */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div,
.stDateInput > div > div > input {
    background: #1e1e30 !important;
    color: #e2e8f0 !important;
    border: 1px solid #3d3d5c !important;
    border-radius: 10px !important;
}

/* ── Tabs ─────────────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    background: #1a1a2e;
    border-radius: 12px;
    padding: 4px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px;
    color: #9ca3af;
    font-weight: 500;
}
.stTabs [aria-selected="true"] {
    background: #6366f1 !important;
    color: #fff !important;
}

/* ── Metric cards ─────────────────────────────────────────── */
[data-testid="metric-container"] {
    background: #1e1e30;
    border: 1px solid #2d2d44;
    border-radius: 16px;
    padding: 16px !important;
}

/* ── DataFrames ───────────────────────────────────────────── */
.dataframe {
    border-radius: 10px !important;
    overflow: hidden !important;
}

/* ── Scrollbar ────────────────────────────────────────────── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #1a1a2e; }
::-webkit-scrollbar-thumb { background: #4c4c6d; border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: #6366f1; }

/* ── Expander ─────────────────────────────────────────────── */
.streamlit-expanderHeader {
    background: #1e1e30 !important;
    border-radius: 10px !important;
    border: 1px solid #2d2d44 !important;
    color: #e2e8f0 !important;
}

/* ── Alerts ───────────────────────────────────────────────── */
.stAlert {
    border-radius: 12px !important;
}

/* ── Divider ──────────────────────────────────────────────── */
hr {
    border-color: #2d2d44 !important;
}
</style>
"""

# ── Sidebar logo / navigation ────────────────────────────────────────────────
LOGO_PATH = Path(__file__).parent / "assets" / "logo.png"


def render_sidebar() -> None:
    with st.sidebar:
        # Logo
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), width=200)
        else:
            st.markdown(
                "<h1 style='font-size:1.6rem;font-weight:800;"
                "background:linear-gradient(135deg,#6366f1,#8b5cf6);"
                "-webkit-background-clip:text;-webkit-text-fill-color:transparent;'>"
                "✅ Todo Manager</h1>",
                unsafe_allow_html=True,
            )

        st.markdown("---")

        st.markdown(
            "<p style='color:#6b7280;font-size:0.78rem;letter-spacing:0.08em;"
            "text-transform:uppercase;margin-bottom:8px;'>Navigation</p>",
            unsafe_allow_html=True,
        )
        st.page_link("app.py", label="🏠 Dashboard", icon=None)
        st.page_link("pages/1_Task_Manager.py", label="📋 Task Manager", icon=None)
        st.page_link("pages/2_History.py", label="📜 History", icon=None)
        st.page_link("pages/3_Analytics.py", label="📊 Analytics", icon=None)
        st.page_link("pages/4_Settings.py", label="⚙️ Settings", icon=None)

        st.markdown("---")

        # Quick stats in sidebar
        try:
            from crud import get_all_tasks
            tasks = get_all_tasks()
            total = len(tasks)
            done = sum(1 for t in tasks if t["status"] == "Completed")
            pending = sum(1 for t in tasks if t["status"] == "Pending")

            st.markdown(
                f"""
                <div style='background:#1e1e30;border:1px solid #2d2d44;border-radius:12px;padding:14px;'>
                    <p style='color:#6b7280;font-size:0.75rem;margin-bottom:8px;text-transform:uppercase;letter-spacing:0.05em;'>Quick Stats</p>
                    <div style='display:flex;justify-content:space-between;margin-bottom:6px;'>
                        <span style='color:#9ca3af;font-size:0.85rem;'>Total</span>
                        <span style='color:#6366f1;font-weight:700;'>{total}</span>
                    </div>
                    <div style='display:flex;justify-content:space-between;margin-bottom:6px;'>
                        <span style='color:#9ca3af;font-size:0.85rem;'>Completed</span>
                        <span style='color:#34d399;font-weight:700;'>{done}</span>
                    </div>
                    <div style='display:flex;justify-content:space-between;'>
                        <span style='color:#9ca3af;font-size:0.85rem;'>Pending</span>
                        <span style='color:#f59e0b;font-weight:700;'>{pending}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        except Exception:  # noqa: BLE001
            pass

        st.markdown("---")
        st.markdown(
            "<p style='color:#374151;font-size:0.7rem;text-align:center;'>"
            "Todo Manager v1.0 · Built with Streamlit</p>",
            unsafe_allow_html=True,
        )


# ── Dashboard page ────────────────────────────────────────────────────────────

def render_dashboard() -> None:
    st.markdown(
        "<h1 style='font-size:2.2rem;font-weight:800;"
        "background:linear-gradient(135deg,#6366f1,#8b5cf6,#ec4899);"
        "-webkit-background-clip:text;-webkit-text-fill-color:transparent;'>"
        "📋 Todo Manager Dashboard</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='color:#9ca3af;margin-top:-10px;margin-bottom:24px;'>"
        "Your professional task management hub</p>",
        unsafe_allow_html=True,
    )

    # ── KPI Row ──────────────────────────────────────────────────────────────
    try:
        from crud import get_analytics_data
        from utils import is_overdue

        data = get_analytics_data()
        c1, c2, c3, c4, c5, c6 = st.columns(6)

        with c1:
            st.metric("📌 Total Tasks", data["total"])
        with c2:
            st.metric("✅ Completed", data["completed"])
        with c3:
            st.metric("⏳ Pending", data["pending"])
        with c4:
            st.metric("🔄 In Progress", data["in_progress"])
        with c5:
            st.metric("🗑️ Deleted", data["deleted"])
        with c6:
            st.metric("🎯 Completion %", f"{data['completion_rate']}%")

    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not load stats: {exc}")

    st.markdown("---")

    # ── Recent Activity ───────────────────────────────────────────────────────
    col_left, col_right = st.columns([2, 1])

    with col_left:
        st.markdown("### 🕐 Recent Activity")
        try:
            from crud import get_history
            import pandas as pd
            from utils import format_datetime

            history = get_history()[:10]
            if history:
                for h in history:
                    old_s = h.get("old_status") or "—"
                    new_s = h.get("new_status") or "—"
                    ts = format_datetime(h.get("timestamp"))
                    st.markdown(
                        f"""
                        <div style='background:#1e1e30;border:1px solid #2d2d44;
                        border-radius:10px;padding:10px 16px;margin-bottom:8px;
                        display:flex;justify-content:space-between;align-items:center;'>
                            <div>
                                <span style='color:#e2e8f0;font-weight:600;'>{h.get("task_title","—")}</span>
                                <span style='color:#9ca3af;font-size:0.82rem;margin-left:8px;'>{h.get("action","—")}</span>
                            </div>
                            <div style='text-align:right;'>
                                <span style='color:#6b7280;font-size:0.78rem;'>{ts}</span>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            else:
                st.info("No recent activity. Start by creating a task!")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Could not load history: {exc}")

    with col_right:
        st.markdown("### 🚀 Quick Actions")
        if st.button("➕ New Task", use_container_width=True, key="dash_new"):
            st.switch_page("pages/1_Task_Manager.py")
        if st.button("📊 View Analytics", use_container_width=True, key="dash_analytics"):
            st.switch_page("pages/3_Analytics.py")
        if st.button("📜 View History", use_container_width=True, key="dash_history"):
            st.switch_page("pages/2_History.py")
        if st.button("⚙️ Settings", use_container_width=True, key="dash_settings"):
            st.switch_page("pages/4_Settings.py")

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("### 📅 Overdue Tasks")
        try:
            from crud import get_all_tasks
            from utils import is_overdue, format_datetime
            tasks = get_all_tasks()
            overdue = [
                t for t in tasks
                if is_overdue(t.get("due_date"), t.get("status", ""))
            ]
            if overdue:
                for t in overdue[:5]:
                    st.markdown(
                        f"""
                        <div style='background:#2d1515;border:1px solid #ef444444;
                        border-radius:8px;padding:8px 12px;margin-bottom:6px;'>
                            <span style='color:#fca5a5;font-size:0.85rem;font-weight:600;'>
                            ⚠️ {t["title"]}</span><br>
                            <span style='color:#6b7280;font-size:0.75rem;'>
                            Due: {format_datetime(t.get("due_date"))}</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            else:
                st.success("No overdue tasks! 🎉")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Error: {exc}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

    # Initialise DB (idempotent)
    try:
        init_db()
    except Exception as exc:  # noqa: BLE001
        st.error(
            f"⚠️ **Database connection failed.** Please check your `.env` settings.\n\n```\n{exc}\n```"
        )
        st.stop()

    render_sidebar()
    render_dashboard()


if __name__ == "__main__":
    main()
