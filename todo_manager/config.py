"""
config.py
─────────────────────────────────────────────────────────────────────────────
Application-wide configuration loaded from environment variables via
python-dotenv.  All other modules should import from here instead of
calling os.getenv() directly, so configuration is validated in one place.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from logger import get_logger

# Load .env at module import time
_ENV_PATH = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH, override=True)

log = get_logger(__name__)


# ── Dataclasses ───────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class DatabaseConfig:
    host: str = field(default_factory=lambda: os.getenv("MYSQL_HOST", "localhost"))
    port: int = field(default_factory=lambda: int(os.getenv("MYSQL_PORT", "3306")))
    database: str = field(default_factory=lambda: os.getenv("MYSQL_DATABASE", "todo_db"))
    user: str = field(default_factory=lambda: os.getenv("MYSQL_USER", "root"))
    password: str = field(default_factory=lambda: os.getenv("MYSQL_PASSWORD", ""))
    url: str = field(default_factory=lambda: os.getenv(
        "DATABASE_URL",
        f"mysql+pymysql://{os.getenv('MYSQL_USER', 'root')}:"
        f"{os.getenv('MYSQL_PASSWORD', '')}@"
        f"{os.getenv('MYSQL_HOST', 'localhost')}:"
        f"{os.getenv('MYSQL_PORT', '3306')}/"
        f"{os.getenv('MYSQL_DATABASE', 'todo_db')}",
    ))
    pool_size: int = 5
    max_overflow: int = 10
    pool_pre_ping: bool = True
    pool_recycle: int = 3600   # seconds


@dataclass(frozen=True)
class AppConfig:
    name: str = field(default_factory=lambda: os.getenv("APP_NAME", "Todo Manager"))
    env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    export_dir: Path = field(
        default_factory=lambda: Path(os.getenv("EXPORT_DIR", "exports"))
    )
    backup_dir: Path = field(
        default_factory=lambda: Path(os.getenv("BACKUP_DIR", "backups"))
    )
    page_size: int = 20   # rows per paginated table


# ── Enumerations / constants shared across the app ───────────────────────────

PRIORITIES: list[str] = ["Low", "Medium", "High", "Critical"]
CATEGORIES: list[str] = [
    "Work",
    "Personal",
    "Health",
    "Finance",
    "Education",
    "Shopping",
    "Travel",
    "Other",
]
STATUSES: list[str] = ["Pending", "In Progress", "Completed", "Deleted"]

PRIORITY_COLORS: dict[str, str] = {
    "Low": "#6ee7b7",       # green-300
    "Medium": "#fbbf24",    # amber-400
    "High": "#f97316",      # orange-500
    "Critical": "#ef4444",  # red-500
}

STATUS_COLORS: dict[str, str] = {
    "Pending": "#60a5fa",       # blue-400
    "In Progress": "#a78bfa",   # violet-400
    "Completed": "#34d399",     # emerald-400
    "Deleted": "#9ca3af",       # gray-400
}


# ── Singleton instances ───────────────────────────────────────────────────────
db_config = DatabaseConfig()
app_config = AppConfig()

# Ensure export / backup directories exist at startup
app_config.export_dir.mkdir(parents=True, exist_ok=True)
app_config.backup_dir.mkdir(parents=True, exist_ok=True)

log.debug("Configuration loaded: env=%s, db_host=%s", app_config.env, db_config.host)
