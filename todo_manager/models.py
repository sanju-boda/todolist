"""
models.py
─────────────────────────────────────────────────────────────────────────────
SQLAlchemy ORM models for the Todo Manager application.

Tables
------
* tasks   – primary task data
* history – audit trail for every state change
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship

from config import CATEGORIES, PRIORITIES, STATUSES
from logger import get_logger

log = get_logger(__name__)


# ── Base ─────────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


# ── Helper ───────────────────────────────────────────────────────────────────

def _new_uuid() -> str:
    """Return a fresh UUID-4 string."""
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    """Return the current UTC datetime (timezone-aware)."""
    return datetime.now(timezone.utc)


# ── Tasks ─────────────────────────────────────────────────────────────────────

class Task(Base):
    """Represents a single to-do task."""

    __tablename__ = "tasks"

    # Primary key
    id = Column(String(36), primary_key=True, default=_new_uuid, index=True)

    # Core fields
    title = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)

    # Controlled vocabulary fields
    priority = Column(
        Enum(*PRIORITIES, name="priority_enum"),
        nullable=False,
        default="Medium",
        index=True,
    )
    category = Column(
        Enum(*CATEGORIES, name="category_enum"),
        nullable=False,
        default="Other",
        index=True,
    )
    status = Column(
        Enum(*STATUSES, name="status_enum"),
        nullable=False,
        default="Pending",
        index=True,
    )

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
    completed_at = Column(DateTime(timezone=True), nullable=True)
    due_date = Column(DateTime(timezone=True), nullable=True)

    # Relationship
    history = relationship(
        "History",
        back_populates="task",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    # ── Dunder helpers ──────────────────────────────────────────────────────

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Task id={self.id!r} title={self.title!r} status={self.status!r}>"

    def to_dict(self) -> dict:
        """Serialise to a plain dict (suitable for DataFrame construction)."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority,
            "category": self.category,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
            "due_date": self.due_date,
        }


# ── History ───────────────────────────────────────────────────────────────────

class History(Base):
    """
    Audit trail – every create / update / delete / restore / complete action
    is recorded here automatically by the CRUD layer.
    """

    __tablename__ = "history"

    # Primary key (auto-increment integer is sufficient for audit rows)
    history_id = Column(Integer, primary_key=True, autoincrement=True)

    # Foreign key to tasks (kept even after task deletion for audit purposes)
    task_id = Column(
        String(36),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Human-readable task title snapshot (preserved if task is hard-deleted)
    task_title = Column(String(255), nullable=True)

    # Action label  e.g. "Task Created", "Task Deleted" …
    action = Column(String(100), nullable=False)

    # Status transition
    old_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=True)

    # Timestamp of the action
    timestamp = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    # Relationship back to task (nullable, because task may be deleted)
    task = relationship("Task", back_populates="history")

    # ── Dunder helpers ──────────────────────────────────────────────────────

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<History id={self.history_id} task_id={self.task_id!r} "
            f"action={self.action!r}>"
        )

    def to_dict(self) -> dict:
        """Serialise to a plain dict (suitable for DataFrame construction)."""
        return {
            "history_id": self.history_id,
            "task_id": self.task_id,
            "task_title": self.task_title,
            "action": self.action,
            "old_status": self.old_status,
            "new_status": self.new_status,
            "timestamp": self.timestamp,
        }
