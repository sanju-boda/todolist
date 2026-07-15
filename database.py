"""
database.py
─────────────────────────────────────────────────────────────────────────────
Database engine and session factory.

Provides
--------
* get_engine()       – singleton SQLAlchemy Engine
* get_session()      – context-manager session (preferred)
* init_db()          – create all tables (idempotent)
* test_connection()  – returns (bool, str) for the Settings page
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from config import db_config
from logger import get_logger

log = get_logger(__name__)

# ── Engine (lazy singleton) ───────────────────────────────────────────────────
_engine = None


def get_engine():
    """Return (and lazily create) the global SQLAlchemy engine."""
    global _engine
    if _engine is None:
        log.info("Creating SQLAlchemy engine for %s", db_config.host)
        _engine = create_engine(
            db_config.url,
            pool_size=db_config.pool_size,
            max_overflow=db_config.max_overflow,
            pool_pre_ping=db_config.pool_pre_ping,
            pool_recycle=db_config.pool_recycle,
            echo=False,   # set True for SQL debug output
        )
    return _engine


# ── Session factory ───────────────────────────────────────────────────────────
def _get_session_factory() -> sessionmaker:
    return sessionmaker(bind=get_engine(), autoflush=True, autocommit=False)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """
    Provide a transactional scope around a series of operations.

    Usage
    -----
    with get_session() as session:
        tasks = session.query(Task).all()
    """
    SessionLocal = _get_session_factory()
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        log.error("Session rolled back due to error: %s", exc)
        raise
    finally:
        session.close()


# ── Table initialisation ──────────────────────────────────────────────────────
def init_db() -> None:
    """
    Create all tables that are defined in the ORM models.
    Safe to call multiple times – existing tables are not modified.
    """
    from models import Base  # local import to avoid circular dependencies

    try:
        Base.metadata.create_all(bind=get_engine())
        log.info("Database tables initialised successfully.")
    except OperationalError as exc:
        log.error("Failed to initialise database: %s", exc)
        raise


# ── Connection health check ───────────────────────────────────────────────────
def test_connection() -> tuple[bool, str]:
    """
    Ping the database.

    Returns
    -------
    (True, "Connected successfully …") on success.
    (False, "<error message>")          on failure.
    """
    try:
        with get_engine().connect() as conn:
            result = conn.execute(text("SELECT VERSION()"))
            version = result.scalar()
        msg = f"✅ Connected successfully to MySQL {version}"
        log.info(msg)
        return True, msg
    except Exception as exc:  # noqa: BLE001
        msg = f"❌ Connection failed: {exc}"
        log.error(msg)
        return False, msg
