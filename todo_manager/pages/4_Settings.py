"""
pages/4_Settings.py
─────────────────────────────────────────────────────────────────────────────
Settings page.

Sections
--------
* Database Connection Test
* Export Database (tasks + history → CSV)
* Import CSV (bulk-create tasks from CSV)
* Clear Completed Tasks
* Backup Database
* View / Download Existing Backups
* App Info
"""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Settings – Todo Manager",
    page_icon="⚙️",
    layout="wide",
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
from datetime import date, datetime, timezone

from config import CATEGORIES, PRIORITIES, app_config, db_config
from crud import (
    clear_completed_tasks,
    create_task,
    get_all_tasks,
    get_history,
)
from database import init_db, test_connection
from logger import get_logger
from utils import (
    backup_database_to_csv,
    export_history_to_csv,
    export_tasks_to_csv,
    export_tasks_to_excel,
    import_tasks_from_csv,
    list_backups,
    show_error,
    show_info,
    show_success,
    show_warning,
)

log = get_logger(__name__)

# ── CSS ───────────────────────────────────────────────────────────────────────
PAGE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
html,body,[class*="css"]{font-family:'Inter',sans-serif!important;}
.stApp{background:#0d0d1a;color:#e2e8f0;}
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#0f0f1a,#1a1a2e);border-right:1px solid #2d2d44;}
.stButton>button{border-radius:10px!important;font-weight:600!important;transition:all 0.2s!important;}
.stButton>button:hover{transform:translateY(-1px)!important;}
.stTextInput>div>div>input,.stSelectbox>div>div,.stFileUploader>div{
    background:#1e1e30!important;color:#e2e8f0!important;border:1px solid #3d3d5c!important;border-radius:10px!important;}
hr{border-color:#2d2d44!important;}
.settings-card{background:#1a1a2e;border:1px solid #2d2d44;border-radius:16px;padding:24px 28px;margin-bottom:20px;}
::-webkit-scrollbar{width:6px;}::-webkit-scrollbar-track{background:#1a1a2e;}
::-webkit-scrollbar-thumb{background:#4c4c6d;border-radius:4px;}
</style>
"""


def _section_header(icon: str, title: str, desc: str = "") -> None:
    st.markdown(
        f"<h3 style='color:#e2e8f0;font-weight:700;margin-bottom:2px;'>{icon} {title}</h3>",
        unsafe_allow_html=True,
    )
    if desc:
        st.markdown(
            f"<p style='color:#6b7280;font-size:0.85rem;margin-top:0;margin-bottom:12px;'>{desc}</p>",
            unsafe_allow_html=True,
        )


def render_db_test() -> None:
    _section_header("🔌", "Database Connection", "Verify that the app can reach your MySQL server.")
    col, _ = st.columns([1, 3])
    with col:
        if st.button("Test Connection", use_container_width=True, key="test_conn"):
            with st.spinner("Connecting…"):
                ok, msg = test_connection()
            if ok:
                show_success(msg)
            else:
                show_error(msg)

    # Current config (no passwords)
    st.markdown(
        f"""
        <div style='background:#131320;border:1px solid #2d2d44;border-radius:10px;
        padding:14px 18px;font-family:monospace;font-size:0.82rem;color:#9ca3af;margin-top:8px;'>
        Host:     <span style='color:#6366f1;'>{db_config.host}</span><br>
        Port:     <span style='color:#6366f1;'>{db_config.port}</span><br>
        Database: <span style='color:#6366f1;'>{db_config.database}</span><br>
        User:     <span style='color:#6366f1;'>{db_config.user}</span><br>
        Password: <span style='color:#6366f1;'>{'*' * 8}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_export() -> None:
    _section_header("📤", "Export Database", "Download all tasks or history as CSV / Excel.")
    col1, col2, col3 = st.columns(3)

    tasks = get_all_tasks(include_deleted=True)
    history = get_history()

    with col1:
        tasks_csv = export_tasks_to_csv(tasks)
        st.download_button(
            "⬇️ Tasks CSV", data=tasks_csv,
            file_name="tasks_export.csv", mime="text/csv",
            use_container_width=True
        )
    with col2:
        tasks_xlsx = export_tasks_to_excel(tasks)
        st.download_button(
            "⬇️ Tasks Excel", data=tasks_xlsx,
            file_name="tasks_export.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    with col3:
        history_csv = export_history_to_csv(history)
        st.download_button(
            "⬇️ History CSV", data=history_csv,
            file_name="history_export.csv", mime="text/csv",
            use_container_width=True
        )


def render_import() -> None:
    _section_header(
        "📥", "Import Tasks from CSV",
        "Upload a CSV file with at minimum a 'title' column. Optional columns: "
        "description, priority, category, due_date."
    )
    uploaded = st.file_uploader(
        "Choose CSV file", type=["csv"], key="import_csv_file",
        label_visibility="collapsed"
    )
    if uploaded:
        ok, msg, records = import_tasks_from_csv(uploaded)
        if not ok:
            show_error(msg)
            return

        show_info(msg)
        df_preview = pd.DataFrame(records)
        st.dataframe(df_preview.head(10), use_container_width=True)

        if st.button("⬆️ Import All Rows", use_container_width=False, key="do_import"):
            success_count = 0
            fail_count = 0
            errors: list[str] = []
            bar = st.progress(0)
            total = len(records)
            for i, row in enumerate(records, start=1):
                bar.progress(i / total)
                title = str(row.get("title", "")).strip()
                if not title:
                    fail_count += 1
                    continue
                # due_date parsing
                raw_due = row.get("due_date")
                due_dt = None
                if raw_due and str(raw_due).strip() not in ("", "nan", "None"):
                    try:
                        from dateutil import parser as dateutil_parser
                        parsed = dateutil_parser.parse(str(raw_due))
                        due_dt = parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
                    except Exception:  # noqa: BLE001
                        pass

                priority = str(row.get("priority", "Medium")).strip()
                if priority not in PRIORITIES:
                    priority = "Medium"
                category = str(row.get("category", "Other")).strip()
                if category not in CATEGORIES:
                    category = "Other"

                task_ok, task_msg = create_task(
                    title=title,
                    description=str(row.get("description", "")).strip(),
                    priority=priority,
                    category=category,
                    due_date=due_dt,
                )
                if task_ok:
                    success_count += 1
                else:
                    fail_count += 1
                    errors.append(f"Row {i}: {task_msg}")
            bar.empty()
            show_success(f"Imported {success_count} task(s). Skipped/failed: {fail_count}.")
            if errors:
                with st.expander("⚠️ Import Errors"):
                    for e in errors:
                        st.markdown(f"- {e}")
            st.rerun()


def render_clear_completed() -> None:
    _section_header(
        "🧹", "Clear Completed Tasks",
        "Permanently remove all tasks with status 'Completed' from the database."
    )
    if "confirm_clear" not in st.session_state:
        st.session_state.confirm_clear = False

    col, _ = st.columns([1, 3])
    with col:
        if not st.session_state.confirm_clear:
            if st.button("🗑️ Clear Completed", use_container_width=True, key="clear_btn"):
                st.session_state.confirm_clear = True
                st.rerun()
        else:
            st.warning("⚠️ This will permanently delete all completed tasks!")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("✅ Confirm", use_container_width=True, key="clear_confirm"):
                    ok, msg = clear_completed_tasks()
                    if ok:
                        show_success(msg)
                    else:
                        show_error(msg)
                    st.session_state.confirm_clear = False
                    st.rerun()
            with c2:
                if st.button("✖ Cancel", use_container_width=True, key="clear_cancel"):
                    st.session_state.confirm_clear = False
                    st.rerun()


def render_backup() -> None:
    _section_header(
        "💾", "Backup Database",
        f"Saves CSV snapshots of all tables into: `{app_config.backup_dir}`"
    )
    col, _ = st.columns([1, 3])
    with col:
        if st.button("💾 Create Backup", use_container_width=True, key="backup_btn"):
            with st.spinner("Creating backup…"):
                ok, msg = backup_database_to_csv()
            if ok:
                show_success(msg)
            else:
                show_error(msg)

    # List existing backups
    backups = list_backups()
    if backups:
        st.markdown(
            f"<p style='color:#6b7280;font-size:0.83rem;margin-top:10px;'>"
            f"Existing backups ({len(backups)} files):</p>",
            unsafe_allow_html=True,
        )
        for bp in backups[:10]:
            sz = bp.stat().st_size
            st.markdown(
                f"<span style='color:#9ca3af;font-size:0.82rem;'>"
                f"📄 {bp.name} &nbsp;·&nbsp; {sz/1024:.1f} KB</span>",
                unsafe_allow_html=True,
            )


def render_app_info() -> None:
    _section_header("ℹ️", "Application Info")
    st.markdown(
        f"""
        <div style='background:#131320;border:1px solid #2d2d44;border-radius:10px;
        padding:16px 20px;font-size:0.85rem;color:#9ca3af;'>
        <b style='color:#e2e8f0;'>Todo Manager</b> v1.0<br><br>
        Environment: <span style='color:#6366f1;'>{app_config.env}</span><br>
        Export Dir:  <span style='color:#6366f1;'>{app_config.export_dir}</span><br>
        Backup Dir:  <span style='color:#6366f1;'>{app_config.backup_dir}</span><br><br>
        <span style='color:#374151;font-size:0.78rem;'>
        Built with Streamlit · SQLAlchemy · MySQL · Plotly
        </span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    st.markdown(PAGE_CSS, unsafe_allow_html=True)
    try:
        init_db()
    except Exception as exc:  # noqa: BLE001
        st.error(f"Database error: {exc}")
        st.stop()

    st.markdown(
        "<h1 style='font-size:2rem;font-weight:800;"
        "background:linear-gradient(135deg,#6366f1,#8b5cf6);"
        "-webkit-background-clip:text;-webkit-text-fill-color:transparent;'>"
        "⚙️ Settings</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='color:#9ca3af;margin-top:-10px;'>Manage your database, imports, exports, and backups.</p>",
        unsafe_allow_html=True,
    )
    st.markdown("---")

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        ["🔌 Connection", "📤 Export", "📥 Import", "🧹 Maintenance", "ℹ️ Info"]
    )

    with tab1:
        render_db_test()

    with tab2:
        render_export()
        st.markdown("---")
        render_backup()

    with tab3:
        render_import()

    with tab4:
        render_clear_completed()

    with tab5:
        render_app_info()


if __name__ == "__main__":
    main()
