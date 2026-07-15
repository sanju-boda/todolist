"""
logger.py
─────────────────────────────────────────────────────────────────────────────
Centralised logging configuration for Todo Manager.
All modules import `get_logger(__name__)` to obtain a properly configured
logger instance with consistent formatting and configurable log level.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ── Constants ────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_DIR: Path = Path(__file__).parent / "logs"
LOG_FILE: Path = LOG_DIR / "todo_manager.log"
LOG_FORMAT: str = (
    "%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s"
)
DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"
MAX_BYTES: int = 5 * 1024 * 1024   # 5 MB per file
BACKUP_COUNT: int = 3


def _ensure_log_dir() -> None:
    """Create the log directory if it does not exist."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def _build_formatter() -> logging.Formatter:
    """Return a shared formatter instance."""
    return logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)


def _configure_root_logger() -> None:
    """
    Configure the root logger once.

    * StreamHandler  → stdout (console)
    * RotatingFileHandler → logs/todo_manager.log
    """
    if logging.getLogger().handlers:
        # Already configured – skip to avoid duplicate handlers on Streamlit re-runs
        return

    _ensure_log_dir()
    formatter = _build_formatter()

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(LOG_LEVEL)

    # Rotating file handler
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(LOG_LEVEL)

    root = logging.getLogger()
    root.setLevel(LOG_LEVEL)
    root.addHandler(console_handler)
    root.addHandler(file_handler)


# Configure on first import
_configure_root_logger()


def get_logger(name: str) -> logging.Logger:
    """
    Return a named logger.

    Usage
    -----
    from logger import get_logger
    log = get_logger(__name__)
    log.info("Application started")
    """
    return logging.getLogger(name)
