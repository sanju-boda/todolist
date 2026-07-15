"""
pages/1_Task_Manager.py
─────────────────────────────────────────────────────────────────────────────
Task Manager page – the primary CRUD interface.

Features
--------
* Add / Edit / Delete / Restore tasks
* Mark Complete / Pending / In Progress
* Search, Filter, Sort
* Priority & Status badges
* Overdue indicators
* Pagination
* Export to CSV and Excel
"""

from __future__ import annotations

import streamlit as st
from datetime import date, datetime, timezone

st.set_page_config(
    page_title="Task Manager – Todo Manager",
    page_icon="📋",
    layout="wide",
)

# ── Imports after page config ─────────────────────────────────────────────────
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import CATEGORIES, PRIORITIES, STATUSES, STATUS_COLORS, PRIORITY_COLORS
from crud import (
    create_task,
    delete_task,
    get_all_tasks,
    hard_delete_task,
    restore_task,
    search_tasks,
    set_task_status,
    update_task,
)
from database import init_db
from logger import get_logger
from utils import (
    export_tasks_to_csv,
    export_tasks_to_excel,
    format_datetime,
    is_overdue,
    overdue_badge,
    paginate,
    priority_badge,
    render_pagination,
    show_error,
    show_success,
    show_warning,
    status_badge,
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
.stButton>button:hover{transform:translateY(-1px)!important;box-shadow:0 4px 20px rgba(99,102,241,.4)!important;}
.stTextInput>div>div>input,.stTextArea>div>div>textarea,.stSelectbox>div>div,.stDateInput>div>div>input{
    background:#1e1e30!important;color:#e2e8f0!important;border:1px solid #3d3d5c!important;border-radius:10px!important;}
.stTabs [data-baseweb="tab-list"]{background:#1a1a2e;border-radius:12px;padding:4px;}
.stTabs [data-baseweb="tab"]{border-radius:8px;color:#9ca3af;font-weight:500;}
.stTabs [aria-selected="true"]{background:#6366f1!important;color:#fff!important;}
[data-testid="metric-container"]{background:#1e1e30;border:1px solid #2d2d44;border-radius:16px;padding:16px!important;}
::-webkit-scrollbar{width:6px;height:6px;}::-webkit-scrollbar-track{background:#1a1a2e;}
::-webkit-scrollbar-thumb{background:#4c4c6d;border-radius:4px;}::-webkit-scrollbar-thumb:hover{background:#6366f1;}
.task-card{background:#1a1a2e;border:1px solid #2d2d44;border-radius:14px;padding:16px 20px;margin-bottom:10px;transition:border-color 0.2s;}
.task-card:hover{border-color:#6366f144;}
hr{border-color:#2d2d44!important;}
.stAlert{border-radius:12px!important;}
</style>
"""


# ── Init ──────────────────────────────────────────────────────────────────────

def _init() -> None:
    try:
        init_db()
    except Exception as exc:  # noqa: BLE001
        st.error(f"Database error: {exc}")
        st.stop()

    # Session-state defaults
    for key, val in {
        "show_add_form": False,
        "edit_task_id": None,
        "confirm_delete_id": None,
        "confirm_hard_delete_id": None,
        "page": 1,
        "tm_search": "",
        "tm_status_filter": "All",
        "tm_priority_filter": "All",
        "tm_category_filter": "All",
        "tm_sort_by": "created_at",
        "tm_sort_dir": "desc",
        "tm_include_deleted": False,
    }.items():
        if key not in st.session_state:
            st.session_state[key] = val


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_due_date(val) -> datetime | None:
    """Convert a date/datetime/None from the date_input widget to UTC datetime."""
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.replace(tzinfo=timezone.utc) if val.tzinfo is None else val
    if isinstance(val, date):
        return datetime(val.year, val.month, val.day, tzinfo=timezone.utc)
    return None


def _validate_due_date(val) -> str | None:
    """Return an error string if due date is in the past, else None."""
    dt = _parse_due_date(val)
    if dt and dt < datetime.now(timezone.utc):
        return "Due date cannot be in the past."
    return None


# ── Add Task Form ─────────────────────────────────────────────────────────────

def render_add_form() -> None:
    with st.expander("➕ Add New Task", expanded=st.session_state.show_add_form):
        with st.form("add_task_form", clear_on_submit=True):
            st.markdown("#### Create a New Task")
            c1, c2 = st.columns(2)
            with c1:
                title = st.text_input("Title *", placeholder="Enter task title…", max_chars=255)
                priority = st.selectbox("Priority", PRIORITIES, index=1)
                due_raw = st.date_input("Due Date (optional)", value=None, min_value=date.today())
            with c2:
                category = st.selectbox("Category", CATEGORIES)
                description = st.text_area("Description", placeholder="Task details…", height=112)

            submitted = st.form_submit_button("✅ Create Task", use_container_width=True)
            if submitted:
                err = _validate_due_date(due_raw)
                if err:
                    show_error(err)
                else:
                    ok, msg = create_task(
                        title=title,
                        description=description,
                        priority=priority,
                        category=category,
                        due_date=_parse_due_date(due_raw),
                    )
                    if ok:
                        show_success("Task created successfully!")
                        st.session_state.show_add_form = False
                        st.session_state.page = 1
                        st.rerun()
                    else:
                        show_error(msg)


# ── Edit Task Form ────────────────────────────────────────────────────────────

def render_edit_form(task: dict) -> None:
    """Inline edit form rendered inside an expander."""
    st.markdown(f"#### ✏️ Editing: *{task['title']}*")
    with st.form(f"edit_form_{task['id']}", clear_on_submit=False):
        c1, c2 = st.columns(2)
        with c1:
            new_title = st.text_input("Title *", value=task.get("title", ""))
            new_priority = st.selectbox(
                "Priority",
                PRIORITIES,
                index=PRIORITIES.index(task.get("priority", "Medium")),
            )
            # Due date
            raw_due = task.get("due_date")
            if isinstance(raw_due, datetime):
                default_due = raw_due.date()
            elif isinstance(raw_due, date):
                default_due = raw_due
            else:
                default_due = None

            new_due = st.date_input("Due Date", value=default_due)

        with c2:
            new_category = st.selectbox(
                "Category",
                CATEGORIES,
                index=CATEGORIES.index(task.get("category", "Other")),
            )
            new_description = st.text_area(
                "Description", value=task.get("description", ""), height=112
            )

        col_save, col_cancel = st.columns(2)
        with col_save:
            save = st.form_submit_button("💾 Save Changes", use_container_width=True)
        with col_cancel:
            cancel = st.form_submit_button("✖ Cancel", use_container_width=True)

        if save:
            err = _validate_due_date(new_due)
            if err:
                show_error(err)
            else:
                ok, msg = update_task(
                    task_id=task["id"],
                    title=new_title,
                    description=new_description,
                    priority=new_priority,
                    category=new_category,
                    due_date=_parse_due_date(new_due),
                )
                if ok:
                    show_success(msg)
                    st.session_state.edit_task_id = None
                    st.rerun()
                else:
                    show_error(msg)
        if cancel:
            st.session_state.edit_task_id = None
            st.rerun()


# ── Filter / Search Bar ───────────────────────────────────────────────────────

def render_filters() -> None:
    with st.container():
        c1, c2, c3, c4, c5, c6 = st.columns([3, 2, 2, 2, 2, 1])
        with c1:
            st.session_state.tm_search = st.text_input(
                "🔍 Search", value=st.session_state.tm_search,
                placeholder="Search tasks…", label_visibility="collapsed"
            )
        with c2:
            st.session_state.tm_status_filter = st.selectbox(
                "Status", ["All"] + STATUSES,
                index=(["All"] + STATUSES).index(st.session_state.tm_status_filter),
                label_visibility="collapsed",
            )
        with c3:
            st.session_state.tm_priority_filter = st.selectbox(
                "Priority", ["All"] + PRIORITIES,
                index=(["All"] + PRIORITIES).index(st.session_state.tm_priority_filter),
                label_visibility="collapsed",
            )
        with c4:
            st.session_state.tm_category_filter = st.selectbox(
                "Category", ["All"] + CATEGORIES,
                index=(["All"] + CATEGORIES).index(st.session_state.tm_category_filter),
                label_visibility="collapsed",
            )
        with c5:
            sort_options = {
                "Newest First": ("created_at", "desc"),
                "Oldest First": ("created_at", "asc"),
                "Due Date": ("due_date", "asc"),
                "Priority": ("priority", "asc"),
                "Title A→Z": ("title", "asc"),
            }
            sort_label = st.selectbox("Sort", list(sort_options.keys()), label_visibility="collapsed")
            st.session_state.tm_sort_by, st.session_state.tm_sort_dir = sort_options[sort_label]
        with c6:
            st.session_state.tm_include_deleted = st.checkbox(
                "🗑️", value=st.session_state.tm_include_deleted,
                help="Include deleted tasks"
            )


# ── Task Card ─────────────────────────────────────────────────────────────────

def render_task_card(task: dict, idx: int) -> None:
    """Render one task as a styled card with action buttons."""
    task_id = task["id"]
    title = task.get("title", "Untitled")
    description = task.get("description") or ""
    status = task.get("status", "Pending")
    priority = task.get("priority", "Medium")
    category = task.get("category", "Other")
    due_date = task.get("due_date")
    created_at = task.get("created_at")
    overdue = is_overdue(due_date, status)

    # Border colour based on priority
    border_color = PRIORITY_COLORS.get(priority, "#2d2d44")

    is_editing = st.session_state.edit_task_id == task_id
    is_confirming_delete = st.session_state.confirm_delete_id == task_id
    is_confirming_hard = st.session_state.confirm_hard_delete_id == task_id

    container_style = (
        f"background:#1a1a2e;border-left:4px solid {border_color};"
        "border-top:1px solid #2d2d44;border-right:1px solid #2d2d44;"
        "border-bottom:1px solid #2d2d44;border-radius:14px;"
        "padding:16px 20px;margin-bottom:10px;"
    )

    st.markdown(f"<div style='{container_style}'>", unsafe_allow_html=True)

    col_info, col_actions = st.columns([5, 2])

    with col_info:
        # Title row
        title_html = f"<span style='font-size:1.05rem;font-weight:700;color:#e2e8f0;'>{title}</span>"
        if overdue:
            title_html += f"&nbsp;&nbsp;{overdue_badge()}"
        st.markdown(title_html, unsafe_allow_html=True)

        # Badges row
        badges = (
            f"{status_badge(status)}&nbsp;&nbsp;"
            f"{priority_badge(priority)}&nbsp;&nbsp;"
            f"<span style='color:#9ca3af;font-size:0.8rem;'>📂 {category}</span>"
        )
        if due_date:
            badges += f"&nbsp;&nbsp;<span style='color:#9ca3af;font-size:0.8rem;'>📅 {format_datetime(due_date, '%Y-%m-%d')}</span>"
        st.markdown(badges, unsafe_allow_html=True)

        # Description (truncated)
        if description:
            short = description[:160] + ("…" if len(description) > 160 else "")
            st.markdown(
                f"<p style='color:#6b7280;font-size:0.83rem;margin-top:6px;margin-bottom:0;'>{short}</p>",
                unsafe_allow_html=True,
            )

        # Created
        st.markdown(
            f"<p style='color:#374151;font-size:0.75rem;margin-top:4px;margin-bottom:0;'>"
            f"Created: {format_datetime(created_at)}</p>",
            unsafe_allow_html=True,
        )

    with col_actions:
        st.markdown("<div style='display:flex;flex-direction:column;gap:4px;'>", unsafe_allow_html=True)

        if status != "Deleted":
            # Complete / Pending toggle
            if status != "Completed":
                if st.button("✅ Complete", key=f"complete_{task_id}_{idx}", use_container_width=True):
                    ok, msg = set_task_status(task_id, "Completed")
                    if ok: show_success(msg)
                    else: show_error(msg)
                    st.rerun()
            else:
                if st.button("🔄 Re-open", key=f"reopen_{task_id}_{idx}", use_container_width=True):
                    ok, msg = set_task_status(task_id, "Pending")
                    if ok: show_success(msg)
                    else: show_error(msg)
                    st.rerun()

            # In-progress
            if status not in ("In Progress", "Completed"):
                if st.button("▶ In Progress", key=f"inprog_{task_id}_{idx}", use_container_width=True):
                    ok, msg = set_task_status(task_id, "In Progress")
                    if ok: show_success(msg)
                    else: show_error(msg)
                    st.rerun()

            # Edit
            if st.button("✏️ Edit", key=f"edit_{task_id}_{idx}", use_container_width=True):
                st.session_state.edit_task_id = (
                    None if st.session_state.edit_task_id == task_id else task_id
                )
                st.rerun()

            # Soft delete
            if not is_confirming_delete:
                if st.button("🗑️ Delete", key=f"del_{task_id}_{idx}", use_container_width=True):
                    st.session_state.confirm_delete_id = task_id
                    st.rerun()
            else:
                st.warning("Confirm delete?")
                cc1, cc2 = st.columns(2)
                with cc1:
                    if st.button("Yes", key=f"del_yes_{task_id}_{idx}", use_container_width=True):
                        ok, msg = delete_task(task_id)
                        if ok: show_success("Task deleted (can be restored).")
                        else: show_error(msg)
                        st.session_state.confirm_delete_id = None
                        st.rerun()
                with cc2:
                    if st.button("No", key=f"del_no_{task_id}_{idx}", use_container_width=True):
                        st.session_state.confirm_delete_id = None
                        st.rerun()

        else:
            # Deleted task – Restore button
            if st.button("♻️ Restore", key=f"restore_{task_id}_{idx}", use_container_width=True):
                ok, msg = restore_task(task_id)
                if ok: show_success("Task restored!")
                else: show_error(msg)
                st.rerun()

            # Hard delete
            if not is_confirming_hard:
                if st.button("☠️ Remove", key=f"hard_{task_id}_{idx}", use_container_width=True):
                    st.session_state.confirm_hard_delete_id = task_id
                    st.rerun()
            else:
                st.error("Permanently delete?")
                hc1, hc2 = st.columns(2)
                with hc1:
                    if st.button("Yes", key=f"hard_yes_{task_id}_{idx}", use_container_width=True):
                        ok, msg = hard_delete_task(task_id)
                        if ok: show_success(msg)
                        else: show_error(msg)
                        st.session_state.confirm_hard_delete_id = None
                        st.rerun()
                with hc2:
                    if st.button("No", key=f"hard_no_{task_id}_{idx}", use_container_width=True):
                        st.session_state.confirm_hard_delete_id = None
                        st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)

    # Render inline edit form below the card
    if is_editing:
        with st.container():
            render_edit_form(task)


# ── Main page ─────────────────────────────────────────────────────────────────

def main() -> None:
    st.markdown(PAGE_CSS, unsafe_allow_html=True)
    _init()

    # Page header
    st.markdown(
        "<h1 style='font-size:2rem;font-weight:800;"
        "background:linear-gradient(135deg,#6366f1,#8b5cf6);"
        "-webkit-background-clip:text;-webkit-text-fill-color:transparent;'>"
        "📋 Task Manager</h1>",
        unsafe_allow_html=True,
    )

    # Top action bar
    header_cols = st.columns([1, 1, 1, 1, 2])
    with header_cols[0]:
        if st.button("➕ New Task", use_container_width=True, key="top_new"):
            st.session_state.show_add_form = not st.session_state.show_add_form
    with header_cols[4]:
        # Export buttons
        tasks_all = get_all_tasks(include_deleted=st.session_state.tm_include_deleted)
        exp_csv = export_tasks_to_csv(tasks_all)
        exp_xlsx = export_tasks_to_excel(tasks_all)
        ec1, ec2 = st.columns(2)
        with ec1:
            st.download_button(
                "⬇️ CSV", data=exp_csv, file_name="tasks.csv",
                mime="text/csv", use_container_width=True, key="dl_csv"
            )
        with ec2:
            st.download_button(
                "⬇️ Excel", data=exp_xlsx, file_name="tasks.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True, key="dl_xlsx"
            )

    st.markdown("---")

    # Add form
    render_add_form()
    st.markdown("<br>", unsafe_allow_html=True)

    # Filters
    render_filters()
    st.markdown("---")

    # Fetch tasks
    query = st.session_state.tm_search.strip()
    if query:
        tasks = search_tasks(query, include_deleted=st.session_state.tm_include_deleted)
        # Apply additional filters post-search
        if st.session_state.tm_status_filter != "All":
            tasks = [t for t in tasks if t["status"] == st.session_state.tm_status_filter]
        if st.session_state.tm_priority_filter != "All":
            tasks = [t for t in tasks if t["priority"] == st.session_state.tm_priority_filter]
        if st.session_state.tm_category_filter != "All":
            tasks = [t for t in tasks if t["category"] == st.session_state.tm_category_filter]
    else:
        tasks = get_all_tasks(
            status_filter=st.session_state.tm_status_filter,
            priority_filter=st.session_state.tm_priority_filter,
            category_filter=st.session_state.tm_category_filter,
            sort_by=st.session_state.tm_sort_by,
            sort_dir=st.session_state.tm_sort_dir,
            include_deleted=st.session_state.tm_include_deleted,
        )

    # Summary counts
    mc1, mc2, mc3, mc4 = st.columns(4)
    mc1.metric("Total", len(tasks))
    mc2.metric("Completed", sum(1 for t in tasks if t["status"] == "Completed"))
    mc3.metric("Pending", sum(1 for t in tasks if t["status"] == "Pending"))
    mc4.metric("Overdue", sum(1 for t in tasks if is_overdue(t.get("due_date"), t.get("status", ""))))

    st.markdown("<br>", unsafe_allow_html=True)

    if not tasks:
        st.info("No tasks found. Create your first task above! 🚀")
        return

    # Paginate
    page_data, current_page, total_pages = paginate(tasks, page_size=10)

    for idx, task in enumerate(page_data):
        render_task_card(task, idx)

    if total_pages > 1:
        st.markdown("---")
        render_pagination(total_pages)


if __name__ == "__main__":
    main()
