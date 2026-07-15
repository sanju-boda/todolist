"""
crud.py
─────────────────────────────────────────────────────────────────────────────
All Create / Read / Update / Delete operations for the Todo Manager.

Every mutating function also writes a corresponding audit row to the
`history` table so that a complete trail is always available.

Public API
----------
Task operations
  create_task        – insert a new task
  get_task           – fetch one task by id
  get_all_tasks      – fetch tasks with optional filters / sorting
  update_task        – update editable fields
  delete_task        – soft-delete (status → "Deleted")
  restore_task       – undo soft-delete
  complete_task      – mark a task complete
  set_task_status    – generic status transition
  search_tasks       – full-text search across multiple columns

History operations
  get_history        – fetch audit rows with optional date filter / search
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_session
from logger import get_logger
from models import History, Task

log = get_logger(__name__)


# ── Internal helpers ─────────────────────────────────────────────────────────

def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_uuid() -> str:
    return str(uuid.uuid4())


def _log_history(
    session: Session,
    task: Task,
    action: str,
    old_status: str | None = None,
    new_status: str | None = None,
) -> None:
    """Insert one history row inside the current session (not committed yet)."""
    row = History(
        task_id=task.id,
        task_title=task.title,
        action=action,
        old_status=old_status,
        new_status=new_status,
        timestamp=_utcnow(),
    )
    session.add(row)


# ═══════════════════════════════════════════════════════════════════════════════
# TASK OPERATIONS
# ═══════════════════════════════════════════════════════════════════════════════

def create_task(
    title: str,
    description: str = "",
    priority: str = "Medium",
    category: str = "Other",
    due_date: datetime | None = None,
) -> tuple[bool, str]:
    """
    Create a new task.

    Returns (True, task_id) on success, (False, error_message) on failure.
    """
    title = title.strip()
    if not title:
        return False, "Title cannot be empty."

    try:
        with get_session() as session:
            # Duplicate title check (case-insensitive)
            existing = (
                session.query(Task)
                .filter(Task.title.ilike(title), Task.status != "Deleted")
                .first()
            )
            if existing:
                return False, f"A task with title '{title}' already exists."

            task = Task(
                id=_new_uuid(),
                title=title,
                description=description.strip(),
                priority=priority,
                category=category,
                status="Pending",
                created_at=_utcnow(),
                updated_at=_utcnow(),
                due_date=due_date,
            )
            session.add(task)
            session.flush()  # obtain id before logging

            _log_history(
                session,
                task,
                action="Task Created",
                old_status=None,
                new_status="Pending",
            )

        log.info("Created task: %s (%s)", title, task.id)
        return True, task.id

    except SQLAlchemyError as exc:
        log.error("create_task failed: %s", exc)
        return False, str(exc)


# ─────────────────────────────────────────────────────────────────────────────

def get_task(task_id: str) -> Task | None:
    """Fetch a single task by its UUID. Returns None if not found."""
    try:
        with get_session() as session:
            task = session.query(Task).filter(Task.id == task_id).first()
            if task:
                session.expunge(task)
            return task
    except SQLAlchemyError as exc:
        log.error("get_task failed: %s", exc)
        return None


# ─────────────────────────────────────────────────────────────────────────────

def get_all_tasks(
    status_filter: str | None = None,
    priority_filter: str | None = None,
    category_filter: str | None = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    include_deleted: bool = False,
) -> list[dict]:
    """
    Return tasks as a list of dicts (safe to use outside the session).

    Parameters
    ----------
    status_filter   : filter on status column  (e.g. "Pending")
    priority_filter : filter on priority column
    category_filter : filter on category column
    sort_by         : column name to order by
    sort_dir        : "asc" | "desc"
    include_deleted : when False, "Deleted" tasks are excluded by default
    """
    try:
        with get_session() as session:
            q = session.query(Task)

            if not include_deleted:
                q = q.filter(Task.status != "Deleted")
            if status_filter and status_filter != "All":
                q = q.filter(Task.status == status_filter)
            if priority_filter and priority_filter != "All":
                q = q.filter(Task.priority == priority_filter)
            if category_filter and category_filter != "All":
                q = q.filter(Task.category == category_filter)

            # Dynamic sort
            sort_column = getattr(Task, sort_by, Task.created_at)
            if sort_dir == "desc":
                q = q.order_by(sort_column.desc())
            else:
                q = q.order_by(sort_column.asc())

            return [t.to_dict() for t in q.all()]
    except SQLAlchemyError as exc:
        log.error("get_all_tasks failed: %s", exc)
        return []


# ─────────────────────────────────────────────────────────────────────────────

def update_task(
    task_id: str,
    title: str | None = None,
    description: str | None = None,
    priority: str | None = None,
    category: str | None = None,
    due_date: Any = "__UNCHANGED__",
) -> tuple[bool, str]:
    """
    Update editable fields of a task.

    Pass ``due_date=None`` to explicitly clear the due date.
    Omit the argument (or pass ``"__UNCHANGED__"``) to leave it unchanged.
    """
    try:
        with get_session() as session:
            task = session.query(Task).filter(Task.id == task_id).first()
            if not task:
                return False, "Task not found."

            if title is not None:
                title = title.strip()
                if not title:
                    return False, "Title cannot be empty."
                # Duplicate check (excluding self)
                dup = (
                    session.query(Task)
                    .filter(
                        Task.title.ilike(title),
                        Task.id != task_id,
                        Task.status != "Deleted",
                    )
                    .first()
                )
                if dup:
                    return False, f"Another task with title '{title}' already exists."
                task.title = title

            if description is not None:
                task.description = description.strip()
            if priority is not None:
                task.priority = priority
            if category is not None:
                task.category = category
            if due_date != "__UNCHANGED__":
                task.due_date = due_date

            task.updated_at = _utcnow()

            _log_history(session, task, action="Task Updated",
                         old_status=task.status, new_status=task.status)

        log.info("Updated task: %s", task_id)
        return True, "Task updated successfully."
    except SQLAlchemyError as exc:
        log.error("update_task failed: %s", exc)
        return False, str(exc)


# ─────────────────────────────────────────────────────────────────────────────

def delete_task(task_id: str) -> tuple[bool, str]:
    """Soft-delete a task (status → "Deleted")."""
    return _transition(task_id, "Deleted", "Task Deleted")


def restore_task(task_id: str) -> tuple[bool, str]:
    """Restore a soft-deleted task (status → "Pending")."""
    return _transition(task_id, "Pending", "Task Restored")


def complete_task(task_id: str) -> tuple[bool, str]:
    """Mark a task as completed and record completed_at timestamp."""
    try:
        with get_session() as session:
            task = session.query(Task).filter(Task.id == task_id).first()
            if not task:
                return False, "Task not found."
            old_status = task.status
            task.status = "Completed"
            task.completed_at = _utcnow()
            task.updated_at = _utcnow()
            _log_history(session, task, "Task Completed", old_status, "Completed")
        return True, "Task marked as completed."
    except SQLAlchemyError as exc:
        log.error("complete_task failed: %s", exc)
        return False, str(exc)


def set_task_status(task_id: str, new_status: str) -> tuple[bool, str]:
    """Generic status transition used from the UI."""
    action_map = {
        "Pending": "Status → Pending",
        "In Progress": "Status → In Progress",
        "Completed": "Task Completed",
        "Deleted": "Task Deleted",
    }
    return _transition(task_id, new_status, action_map.get(new_status, "Status Changed"))


def _transition(task_id: str, new_status: str, action: str) -> tuple[bool, str]:
    """Internal helper for simple status transitions."""
    try:
        with get_session() as session:
            task = session.query(Task).filter(Task.id == task_id).first()
            if not task:
                return False, "Task not found."
            old_status = task.status
            task.status = new_status
            task.updated_at = _utcnow()
            if new_status == "Completed":
                task.completed_at = _utcnow()
            elif new_status == "Pending":
                task.completed_at = None  # clear when re-opening
            _log_history(session, task, action, old_status, new_status)
        log.info("%s: task %s", action, task_id)
        return True, f"{action} successfully."
    except SQLAlchemyError as exc:
        log.error("_transition failed: %s", exc)
        return False, str(exc)


# ─────────────────────────────────────────────────────────────────────────────

def search_tasks(
    query: str,
    include_deleted: bool = False,
) -> list[dict]:
    """
    Search tasks across title, description, category, status, and priority.
    Returns a list of dicts.
    """
    if not query or not query.strip():
        return get_all_tasks(include_deleted=include_deleted)

    pattern = f"%{query.strip()}%"
    try:
        with get_session() as session:
            q = session.query(Task).filter(
                or_(
                    Task.title.ilike(pattern),
                    Task.description.ilike(pattern),
                    Task.category.ilike(pattern),
                    Task.status.ilike(pattern),
                    Task.priority.ilike(pattern),
                )
            )
            if not include_deleted:
                q = q.filter(Task.status != "Deleted")
            return [t.to_dict() for t in q.order_by(Task.created_at.desc()).all()]
    except SQLAlchemyError as exc:
        log.error("search_tasks failed: %s", exc)
        return []


# ─────────────────────────────────────────────────────────────────────────────

def hard_delete_task(task_id: str) -> tuple[bool, str]:
    """Permanently remove a task and its history rows from the database."""
    try:
        with get_session() as session:
            task = session.query(Task).filter(Task.id == task_id).first()
            if not task:
                return False, "Task not found."
            title = task.title
            session.delete(task)
        log.info("Hard-deleted task: %s (%s)", title, task_id)
        return True, f"Task '{title}' permanently deleted."
    except SQLAlchemyError as exc:
        log.error("hard_delete_task failed: %s", exc)
        return False, str(exc)


def clear_completed_tasks() -> tuple[bool, str]:
    """Hard-delete all tasks whose status is 'Completed'."""
    try:
        with get_session() as session:
            tasks = session.query(Task).filter(Task.status == "Completed").all()
            count = len(tasks)
            for t in tasks:
                session.delete(t)
        log.info("Cleared %d completed tasks.", count)
        return True, f"Cleared {count} completed task(s)."
    except SQLAlchemyError as exc:
        log.error("clear_completed_tasks failed: %s", exc)
        return False, str(exc)


# ═══════════════════════════════════════════════════════════════════════════════
# HISTORY OPERATIONS
# ═══════════════════════════════════════════════════════════════════════════════

def get_history(
    search_query: str = "",
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    action_filter: str = "All",
) -> list[dict]:
    """
    Retrieve audit history rows.

    Parameters
    ----------
    search_query  : partial match on task_title or action
    date_from     : inclusive start datetime (UTC)
    date_to       : inclusive end datetime (UTC)
    action_filter : specific action label or "All"
    """
    try:
        with get_session() as session:
            q = session.query(History)

            if search_query.strip():
                pattern = f"%{search_query.strip()}%"
                q = q.filter(
                    or_(
                        History.task_title.ilike(pattern),
                        History.action.ilike(pattern),
                    )
                )
            if date_from:
                q = q.filter(History.timestamp >= date_from)
            if date_to:
                q = q.filter(History.timestamp <= date_to)
            if action_filter and action_filter != "All":
                q = q.filter(History.action == action_filter)

            return [h.to_dict() for h in q.order_by(History.timestamp.desc()).all()]
    except SQLAlchemyError as exc:
        log.error("get_history failed: %s", exc)
        return []


def get_analytics_data() -> dict:
    """
    Aggregate counts and lists needed by the Analytics page.

    Returns a dict with keys:
      total, completed, pending, in_progress, deleted, overdue,
      completion_rate, tasks_by_category, tasks_by_priority,
      daily_created, monthly_progress, all_tasks
    """
    try:
        with get_session() as session:
            all_tasks = [t.to_dict() for t in session.query(Task).all()]

        import pandas as pd

        if not all_tasks:
            return _empty_analytics()

        df = pd.DataFrame(all_tasks)
        now = datetime.now(timezone.utc)

        # Ensure datetime columns are tz-aware for comparison
        for col in ("created_at", "updated_at", "completed_at", "due_date"):
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")

        total = len(df)
        completed = int((df["status"] == "Completed").sum())
        pending = int((df["status"] == "Pending").sum())
        in_progress = int((df["status"] == "In Progress").sum())
        deleted = int((df["status"] == "Deleted").sum())
        completion_rate = round(completed / (total - deleted) * 100, 1) if (total - deleted) > 0 else 0.0

        # Overdue: due_date < now and not completed / deleted
        active = df[~df["status"].isin(["Completed", "Deleted"])]
        overdue = int(active["due_date"].notna().values.sum() and
                      (active.loc[active["due_date"].notna(), "due_date"] < now).sum())

        by_category = (
            df[df["status"] != "Deleted"]
            .groupby("category")
            .size()
            .reset_index(name="count")
        )
        by_priority = (
            df[df["status"] != "Deleted"]
            .groupby("priority")
            .size()
            .reset_index(name="count")
        )

        df["date"] = df["created_at"].dt.date
        daily = df.groupby("date").size().reset_index(name="count")

        df["month"] = df["created_at"].dt.to_period("M").astype(str)
        monthly = (
            df[df["status"].isin(["Pending", "In Progress", "Completed"])]
            .groupby(["month", "status"])
            .size()
            .reset_index(name="count")
        )

        return {
            "total": total,
            "completed": completed,
            "pending": pending,
            "in_progress": in_progress,
            "deleted": deleted,
            "overdue": overdue,
            "completion_rate": completion_rate,
            "tasks_by_category": by_category,
            "tasks_by_priority": by_priority,
            "daily_created": daily,
            "monthly_progress": monthly,
            "all_tasks": df,
        }
    except Exception as exc:  # noqa: BLE001
        log.error("get_analytics_data failed: %s", exc)
        return _empty_analytics()


def _empty_analytics() -> dict:
    import pandas as pd

    empty_df = pd.DataFrame()
    return {
        "total": 0, "completed": 0, "pending": 0,
        "in_progress": 0, "deleted": 0, "overdue": 0,
        "completion_rate": 0.0,
        "tasks_by_category": empty_df,
        "tasks_by_priority": empty_df,
        "daily_created": empty_df,
        "monthly_progress": empty_df,
        "all_tasks": empty_df,
    }
