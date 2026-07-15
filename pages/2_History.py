"""
pages/2_History.py
─────────────────────────────────────────────────────────────────────────────
History / Audit Trail page.

Displays every logged action:
  Task Created | Task Updated | Task Deleted | Task Restored | Task Completed

Features
--------
* Search by task name or action
* Date range filter
* Action type filter
* CSV download
* Colour-coded action labels
"""

from __future__ import annotations

import streamlit as st
from datetime import datetime, timezone, timedelta, date

st.set_page_config(
    page_title="History – Todo Manager",
    page_icon="📜",
    layout="wide",
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from crud import get_history
from database import init_db
from logger import get_logger
from utils import export_history_to_csv, format_datetime, show_error

log = get_logger(__name__)

# ── CSS ───────────────────────────────────────────────────────────────────────
PAGE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
html,body,[class*="css"]{font-family:'Inter',sans-serif!important;}
.stApp{background:#0d0d1a;color:#e2e8f0;}
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#0f0f1a,#1a1a2e);border-right:1px solid #2d2d44;}
.stButton>button{border-radius:10px!important;font-weight:600!important;}
.stTextInput>div>div>input,.stSelectbox>div>div,.stDateInput>div>div>input{
    background:#1e1e30!important;color:#e2e8f0!important;border:1px solid #3d3d5c!important;border-radius:10px!important;}
[data-testid="metric-container"]{background:#1e1e30;border:1px solid #2d2d44;border-radius:16px;padding:16px!important;}
hr{border-color:#2d2d44!important;}
::-webkit-scrollbar{width:6px;}::-webkit-scrollbar-track{background:#1a1a2e;}
::-webkit-scrollbar-thumb{background:#4c4c6d;border-radius:4px;}
</style>
"""

# ── Action colour map ─────────────────────────────────────────────────────────
ACTION_COLORS: dict[str, str] = {
    "Task Created":    "#34d399",
    "Task Updated":    "#60a5fa",
    "Task Deleted":    "#f87171",
    "Task Restored":   "#a78bfa",
    "Task Completed":  "#fbbf24",
    "Status → Pending":     "#60a5fa",
    "Status → In Progress": "#a78bfa",
}

ALL_ACTIONS = ["All"] + list(ACTION_COLORS.keys()) + ["Status Changed"]


def _action_badge(action: str) -> str:
    color = ACTION_COLORS.get(action, "#9ca3af")
    return (
        f'<span style="background:{color}22;color:{color};border:1px solid {color}55;'
        f'padding:2px 10px;border-radius:12px;font-size:0.78rem;font-weight:600;">'
        f'{action}</span>'
    )


def _status_pill(status: str | None) -> str:
    if not status:
        return "<span style='color:#4b5563;'>—</span>"
    from config import STATUS_COLORS
    color = STATUS_COLORS.get(status, "#9ca3af")
    return (
        f'<span style="background:{color}22;color:{color};border:1px solid {color}55;'
        f'padding:2px 8px;border-radius:8px;font-size:0.78rem;">{status}</span>'
    )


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
        "📜 Activity History</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='color:#9ca3af;margin-top:-10px;'>Complete audit trail of all task actions.</p>",
        unsafe_allow_html=True,
    )
    st.markdown("---")

    # ── Filters ───────────────────────────────────────────────────────────────
    fc1, fc2, fc3, fc4 = st.columns([3, 2, 2, 2])
    with fc1:
        search_q = st.text_input(
            "🔍 Search", placeholder="Search task name or action…",
            label_visibility="collapsed"
        )
    with fc2:
        action_filter = st.selectbox("Action", ALL_ACTIONS, label_visibility="collapsed")
    with fc3:
        date_from = st.date_input("From", value=date.today() - timedelta(days=30),
                                   label_visibility="collapsed")
    with fc4:
        date_to = st.date_input("To", value=date.today(), label_visibility="collapsed")

    # Convert dates to datetime (UTC)
    dt_from = datetime(date_from.year, date_from.month, date_from.day, tzinfo=timezone.utc)
    dt_to = datetime(date_to.year, date_to.month, date_to.day, 23, 59, 59, tzinfo=timezone.utc)

    # ── Fetch data ────────────────────────────────────────────────────────────
    history = get_history(
        search_query=search_q,
        date_from=dt_from,
        date_to=dt_to,
        action_filter=action_filter if action_filter != "All" else "",
    )

    # ── KPIs ──────────────────────────────────────────────────────────────────
    kc1, kc2, kc3, kc4, kc5 = st.columns(5)
    kc1.metric("Total Events", len(history))
    kc2.metric("Created", sum(1 for h in history if h["action"] == "Task Created"))
    kc3.metric("Updated", sum(1 for h in history if h["action"] == "Task Updated"))
    kc4.metric("Deleted", sum(1 for h in history if h["action"] == "Task Deleted"))
    kc5.metric("Completed", sum(1 for h in history if h["action"] == "Task Completed"))

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Download ──────────────────────────────────────────────────────────────
    col_dl, _ = st.columns([1, 4])
    with col_dl:
        if history:
            csv_bytes = export_history_to_csv(history)
            st.download_button(
                "⬇️ Export CSV", data=csv_bytes,
                file_name="task_history.csv", mime="text/csv",
                use_container_width=True
            )

    st.markdown("---")

    # ── Table ─────────────────────────────────────────────────────────────────
    if not history:
        st.info("No history records found for the selected filters.")
        return

    # Header row
    hdr = st.columns([2, 3, 2, 2, 2])
    for col, label in zip(hdr, ["Timestamp", "Task", "Action", "Previous", "Current"]):
        col.markdown(
            f"<span style='color:#6b7280;font-size:0.78rem;font-weight:700;"
            f"text-transform:uppercase;letter-spacing:0.05em;'>{label}</span>",
            unsafe_allow_html=True,
        )

    st.markdown("<hr style='margin:4px 0 8px;'>", unsafe_allow_html=True)

    # Paginate
    PAGE_SIZE = 25
    total = len(history)
    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)

    if "hist_page" not in st.session_state:
        st.session_state.hist_page = 1

    page = max(1, min(st.session_state.hist_page, total_pages))
    start = (page - 1) * PAGE_SIZE
    page_data = history[start: start + PAGE_SIZE]

    for row in page_data:
        rc = st.columns([2, 3, 2, 2, 2])
        with rc[0]:
            st.markdown(
                f"<span style='color:#6b7280;font-size:0.82rem;'>"
                f"{format_datetime(row.get('timestamp'))}</span>",
                unsafe_allow_html=True,
            )
        with rc[1]:
            title = row.get("task_title") or "—"
            st.markdown(
                f"<span style='color:#e2e8f0;font-weight:600;font-size:0.88rem;'>{title}</span>",
                unsafe_allow_html=True,
            )
        with rc[2]:
            st.markdown(_action_badge(row.get("action", "—")), unsafe_allow_html=True)
        with rc[3]:
            st.markdown(_status_pill(row.get("old_status")), unsafe_allow_html=True)
        with rc[4]:
            st.markdown(_status_pill(row.get("new_status")), unsafe_allow_html=True)

        st.markdown(
            "<hr style='margin:4px 0;border-color:#1f1f32;'>",
            unsafe_allow_html=True,
        )

    # Pagination controls
    if total_pages > 1:
        pc1, pc2, pc3 = st.columns([1, 2, 1])
        with pc1:
            if st.button("◀ Prev", key="hist_prev", disabled=page <= 1):
                st.session_state.hist_page -= 1
                st.rerun()
        with pc2:
            st.markdown(
                f"<div style='text-align:center;color:#9ca3af;padding-top:8px;'>"
                f"Page {page} of {total_pages} · {total} records</div>",
                unsafe_allow_html=True,
            )
        with pc3:
            if st.button("Next ▶", key="hist_next", disabled=page >= total_pages):
                st.session_state.hist_page += 1
                st.rerun()


if __name__ == "__main__":
    main()
