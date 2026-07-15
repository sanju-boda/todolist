"""
utils.py
─────────────────────────────────────────────────────────────────────────────
Reusable helper utilities for the Todo Manager:

  * UUID / datetime helpers
  * CSV export / import
  * Excel export
  * Database backup (CSV-based)
  * Streamlit UI helpers (badges, cards, notifications)
"""

from __future__ import annotations

import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from config import PRIORITY_COLORS, STATUS_COLORS, app_config
from logger import get_logger

log = get_logger(__name__)


# ── UUID / Datetime ───────────────────────────────────────────────────────────

def new_uuid() -> str:
    """Return a fresh UUID-4 string."""
    return str(uuid.uuid4())


def utcnow() -> datetime:
    """Current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


def format_datetime(dt: datetime | None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """Format a datetime to a human-readable string, or return '—' if None."""
    if dt is None:
        return "—"
    if hasattr(dt, "tzinfo") and dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.strftime(fmt)


def is_overdue(due_date: datetime | None, status: str) -> bool:
    """Return True if the task is overdue (due in the past and not completed/deleted)."""
    if due_date is None or status in ("Completed", "Deleted"):
        return False
    if hasattr(due_date, "tzinfo") and due_date.tzinfo is None:
        due_date = due_date.replace(tzinfo=timezone.utc)
    return due_date < utcnow()


# ── CSV Export ────────────────────────────────────────────────────────────────

def export_tasks_to_csv(tasks: list[dict]) -> bytes:
    """Convert a list of task dicts to CSV bytes for Streamlit download."""
    df = pd.DataFrame(tasks)
    return df.to_csv(index=False).encode("utf-8")


def export_tasks_to_excel(tasks: list[dict]) -> bytes:
    """Convert a list of task dicts to Excel bytes for Streamlit download."""
    df = pd.DataFrame(tasks)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Tasks")
    return buf.getvalue()


def export_history_to_csv(history: list[dict]) -> bytes:
    """Convert a list of history dicts to CSV bytes for Streamlit download."""
    df = pd.DataFrame(history)
    return df.to_csv(index=False).encode("utf-8")


# ── CSV Import ────────────────────────────────────────────────────────────────

def import_tasks_from_csv(uploaded_file) -> tuple[bool, str, list[dict]]:
    """
    Parse an uploaded CSV file.

    Returns (success, message, list_of_dicts).
    """
    required_columns = {"title"}
    try:
        df = pd.read_csv(uploaded_file)
        missing = required_columns - set(df.columns.str.lower())
        if missing:
            return False, f"Missing required columns: {missing}", []
        df.columns = df.columns.str.lower().str.strip()
        records = df.to_dict(orient="records")
        return True, f"Parsed {len(records)} row(s) successfully.", records
    except Exception as exc:  # noqa: BLE001
        log.error("import_tasks_from_csv failed: %s", exc)
        return False, str(exc), []


# ── Database Backup ───────────────────────────────────────────────────────────

def backup_database_to_csv() -> tuple[bool, str]:
    """
    Dump all tasks and history rows to CSV files in the backup directory.
    Returns (success, message).
    """
    try:
        from crud import get_all_tasks, get_history

        ts = utcnow().strftime("%Y%m%d_%H%M%S")
        tasks = get_all_tasks(include_deleted=True)
        history = get_history()

        tasks_path = app_config.backup_dir / f"tasks_backup_{ts}.csv"
        history_path = app_config.backup_dir / f"history_backup_{ts}.csv"

        pd.DataFrame(tasks).to_csv(tasks_path, index=False)
        pd.DataFrame(history).to_csv(history_path, index=False)

        msg = f"Backup saved: {tasks_path.name}, {history_path.name}"
        log.info(msg)
        return True, msg
    except Exception as exc:  # noqa: BLE001
        log.error("backup_database_to_csv failed: %s", exc)
        return False, str(exc)


def list_backups() -> list[Path]:
    """Return a sorted list of CSV backup files."""
    return sorted(app_config.backup_dir.glob("*.csv"), reverse=True)


# ── Streamlit UI Helpers ──────────────────────────────────────────────────────

def priority_badge(priority: str) -> str:
    """Return an HTML span badge coloured by priority."""
    color = PRIORITY_COLORS.get(priority, "#9ca3af")
    return (
        f'<span style="background:{color};color:#111;padding:2px 8px;'
        f'border-radius:12px;font-size:0.78rem;font-weight:600;">{priority}</span>'
    )


def status_badge(status: str) -> str:
    """Return an HTML span badge coloured by status."""
    color = STATUS_COLORS.get(status, "#9ca3af")
    return (
        f'<span style="background:{color};color:#111;padding:2px 8px;'
        f'border-radius:12px;font-size:0.78rem;font-weight:600;">{status}</span>'
    )


def overdue_badge() -> str:
    """Return a red 'OVERDUE' badge."""
    return (
        '<span style="background:#ef4444;color:#fff;padding:2px 8px;'
        'border-radius:12px;font-size:0.75rem;font-weight:700;">OVERDUE</span>'
    )


def metric_card(label: str, value: Any, delta: str = "", color: str = "#6366f1") -> str:
    """Return an HTML metric card string for st.markdown(..., unsafe_allow_html=True)."""
    delta_html = (
        f'<div style="font-size:0.8rem;margin-top:4px;color:#9ca3af;">{delta}</div>'
        if delta
        else ""
    )
    return f"""
    <div style="
        background:linear-gradient(135deg,{color}22,{color}11);
        border:1px solid {color}44;
        border-radius:16px;
        padding:20px 24px;
        text-align:center;
        min-height:110px;
        display:flex;flex-direction:column;justify-content:center;
    ">
        <div style="font-size:0.85rem;color:#9ca3af;letter-spacing:0.05em;text-transform:uppercase;">{label}</div>
        <div style="font-size:2.4rem;font-weight:800;color:{color};line-height:1.1;">{value}</div>
        {delta_html}
    </div>"""


def show_success(msg: str) -> None:
    st.success(f"✅ {msg}")


def show_error(msg: str) -> None:
    st.error(f"❌ {msg}")


def show_warning(msg: str) -> None:
    st.warning(f"⚠️ {msg}")


def show_info(msg: str) -> None:
    st.info(f"ℹ️ {msg}")


# ── Pagination ────────────────────────────────────────────────────────────────

def paginate(data: list, page_size: int = 20) -> tuple[list, int, int]:
    """
    Paginate a list using Streamlit session state.

    Returns (page_data, current_page, total_pages).
    """
    total = len(data)
    total_pages = max(1, (total + page_size - 1) // page_size)

    if "page" not in st.session_state:
        st.session_state.page = 1

    page = st.session_state.page
    page = max(1, min(page, total_pages))
    st.session_state.page = page

    start = (page - 1) * page_size
    end = start + page_size
    return data[start:end], page, total_pages


def render_pagination(total_pages: int) -> None:
    """Render Previous / Next buttons for pagination."""
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if st.button("◀ Prev", disabled=st.session_state.get("page", 1) <= 1):
            st.session_state.page -= 1
            st.rerun()
    with col2:
        st.markdown(
            f"<div style='text-align:center;color:#9ca3af;'>"
            f"Page {st.session_state.get('page', 1)} of {total_pages}</div>",
            unsafe_allow_html=True,
        )
    with col3:
        if st.button("Next ▶", disabled=st.session_state.get("page", 1) >= total_pages):
            st.session_state.page += 1
            st.rerun()
