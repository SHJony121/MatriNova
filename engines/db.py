"""Database layer shared by login, sync and admin: SQLite locally, PostgreSQL when hosted.

Selection order: ``MATRINOVA_PLATFORM_DB`` (SQLite path, used by tests), then ``DATABASE_URL`` /
``SUPABASE_DATABASE_URL`` (PostgreSQL over SSL), then ``backend/data/matrinova_platform.db``.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

try:
    import psycopg
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    _PG_ERROR: tuple[type[BaseException], ...] = (psycopg.Error,)
except ImportError:  # pragma: no cover - optional when running SQLite-only
    psycopg = None  # type: ignore[assignment]
    dict_row = None  # type: ignore[assignment]
    ConnectionPool = None  # type: ignore[assignment,misc]
    _PG_ERROR = ()

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "backend" / "data" / "matrinova_platform.db"
DB_ERRORS: tuple[type[BaseException], ...] = (sqlite3.Error, *_PG_ERROR)

_lock = threading.Lock()
_DOTENV_LOADED = False
_SQLITE_READY: set[str] = set()
_POOL: Any = None


def _load_dotenv_once() -> None:
    """Load simple KEY=VALUE pairs from repo root `.env` without overriding real env vars."""
    global _DOTENV_LOADED
    if _DOTENV_LOADED:
        return
    _DOTENV_LOADED = True
    env_file = ROOT / ".env"
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            os.environ.setdefault(key, val)


def normalize_pg_url(raw: str) -> str:
    """Normalize `postgres://` to `postgresql://` and require SSL for remote hosts."""
    url = raw.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    params = dict(parse_qsl(parts.query, keep_blank_values=True))
    if host not in ("localhost", "127.0.0.1", "::1") and "sslmode" not in params:
        params["sslmode"] = "require"
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(params), parts.fragment))


def _sql_to_pg(sql: str) -> str:
    """Translate SQLite `?` positional placeholders to psycopg `%s` outside string literals."""
    out: list[str] = []
    in_quote = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_quote and i + 1 < len(sql) and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_quote = not in_quote
        elif ch == "?" and not in_quote:
            out.append("%s")
        elif ch == "%" and not in_quote:
            out.append("%%")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def database_url() -> str | None:
    """Return normalized PostgreSQL URL (e.g. Supabase), or None to use SQLite."""
    _load_dotenv_once()
    if os.getenv("MATRINOVA_PLATFORM_DB"):
        return None
    raw = (os.getenv("DATABASE_URL") or os.getenv("SUPABASE_DATABASE_URL") or "").strip()
    if raw.startswith(("postgres://", "postgresql://")):
        return normalize_pg_url(raw)
    return None


def db_path() -> Path:
    _load_dotenv_once()
    return Path(os.getenv("MATRINOVA_PLATFORM_DB") or DEFAULT_DB)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


# Every table is created here, so a fresh database needs no manual step.
# supabase/migrations holds the same definitions for review.
TABLES = {
    "records": """
      entity TEXT NOT NULL, id TEXT NOT NULL, patient_id TEXT, updated_at TEXT NOT NULL,
      payload TEXT NOT NULL, received_at TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
      updated_by TEXT, deleted_at TEXT, PRIMARY KEY (entity, id)""",
    "vouchers": """
      code TEXT PRIMARY KEY, id TEXT UNIQUE NOT NULL, patient_id TEXT, test TEXT NOT NULL,
      discount_pct DOUBLE PRECISION NOT NULL DEFAULT 10, status TEXT NOT NULL DEFAULT 'upcoming',
      issued_at TEXT NOT NULL, expires_at TEXT NOT NULL, redeemed_at TEXT, redeemed_by TEXT,
      history TEXT NOT NULL DEFAULT '[]', updated_at TEXT NOT NULL""",
    "users": """
      id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT NOT NULL, role TEXT NOT NULL,
      phone TEXT, patient_id TEXT, program TEXT, facility TEXT, password_hash TEXT NOT NULL,
      active INTEGER NOT NULL DEFAULT 1, must_change INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL, created_by TEXT, last_login_at TEXT""",
    "password_reset_otps": """
      patient_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, requested_by TEXT NOT NULL,
      phone_masked TEXT NOT NULL, code_hash TEXT NOT NULL, code_preview TEXT,
      attempts INTEGER NOT NULL DEFAULT 0, expires_at TEXT NOT NULL, created_at TEXT NOT NULL""",
    "sessions": """
      token_hash TEXT PRIMARY KEY, id TEXT UNIQUE NOT NULL, user_id TEXT NOT NULL,
      created_at TEXT NOT NULL, last_seen_at TEXT NOT NULL, expires_at TEXT NOT NULL,
      ended_at TEXT, end_reason TEXT, device TEXT""",
    "assignments": "patient_id TEXT PRIMARY KEY, worker_id TEXT NOT NULL, since TEXT NOT NULL",
    "audit_log": """
      id TEXT PRIMARY KEY, at TEXT NOT NULL, user_id TEXT, username TEXT, role TEXT,
      action TEXT NOT NULL, outcome TEXT NOT NULL, target TEXT, detail TEXT""",
    "login_attempts": """
      key TEXT PRIMARY KEY, failures INTEGER NOT NULL, last_at TEXT NOT NULL, locked_until TEXT""",
    "app_settings": "key TEXT PRIMARY KEY, value TEXT NOT NULL",
}
INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_records_entity_patient ON records (entity, patient_id)",
    "CREATE INDEX IF NOT EXISTS idx_vouchers_patient_status ON vouchers (patient_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions (user_id, ended_at)",
    "CREATE INDEX IF NOT EXISTS idx_assignments_worker ON assignments (worker_id)",
    "CREATE INDEX IF NOT EXISTS idx_audit_at ON audit_log (at)",
)
# Columns added to tables that older deployments already have.
NEW_RECORD_COLUMNS = {
    "version": "INTEGER NOT NULL DEFAULT 1",
    "updated_by": "TEXT",
    "deleted_at": "TEXT",
}
NEW_USER_COLUMNS = {
    "phone": "TEXT",
}


class _DB:
    """Thin adapter giving SQLite and PostgreSQL (psycopg) one uniform query interface."""

    def __init__(self, raw_con: Any, dialect: Literal["sqlite", "postgresql"]) -> None:
        self._con = raw_con
        self.dialect = dialect

    def execute(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> Any:
        if self.dialect == "postgresql":
            return self._con.execute(_sql_to_pg(sql), params)
        return self._con.execute(sql, params)

    @contextmanager
    def savepoint(self, name: str) -> Iterator[None]:
        self._con.execute(f"SAVEPOINT {name}")
        try:
            yield
        except BaseException:
            self._con.execute(f"ROLLBACK TO SAVEPOINT {name}")
            self._con.execute(f"RELEASE SAVEPOINT {name}")
            raise
        else:
            self._con.execute(f"RELEASE SAVEPOINT {name}")


def _create_schema(con: _DB) -> None:
    if con.dialect == "postgresql":
        # Two containers may start together during a deploy; let one create the schema.
        con.execute("SELECT pg_advisory_xact_lock(724001)")
    for name, columns in TABLES.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS {name} ({columns})")
    if con.dialect == "postgresql":
        for column, kind in NEW_RECORD_COLUMNS.items():
            con.execute(f"ALTER TABLE records ADD COLUMN IF NOT EXISTS {column} {kind}")
        for column, kind in NEW_USER_COLUMNS.items():
            con.execute(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {column} {kind}")
        for name in TABLES:
            # Without this, Supabase's public REST API could expose password hashes and patients.
            con.execute(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
    else:
        have = {r["name"] for r in con.execute("PRAGMA table_info(records)")}
        for column, kind in NEW_RECORD_COLUMNS.items():
            if column not in have:
                con.execute(f"ALTER TABLE records ADD COLUMN {column} {kind}")
        have_users = {r["name"] for r in con.execute("PRAGMA table_info(users)")}
        for column, kind in NEW_USER_COLUMNS.items():
            if column not in have_users:
                con.execute(f"ALTER TABLE users ADD COLUMN {column} {kind}")
    for statement in INDEXES:
        con.execute(statement)


def _pool(pg_url: str) -> Any:
    """One small shared pool instead of a new TLS connection for every request."""
    global _POOL
    with _lock:
        if _POOL is None:
            if ConnectionPool is None:
                raise RuntimeError("DATABASE_URL is PostgreSQL but `psycopg[binary,pool]` is not installed.")
            pool = ConnectionPool(
                pg_url,
                min_size=1,
                max_size=int(os.getenv("MATRINOVA_DB_POOL", "8")),
                timeout=10,
                max_idle=300,
                check=ConnectionPool.check_connection,
                # Supabase's transaction pooler (port 6543) cannot keep prepared statements.
                kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 10},
                open=False,
            )
            try:
                pool.open(wait=True, timeout=15)
                with pool.connection() as raw_con:
                    _create_schema(_DB(raw_con, "postgresql"))
            except BaseException:
                pool.close()
                raise
            _POOL = pool
    return _POOL


def close_pool() -> None:
    global _POOL
    with _lock:
        if _POOL is not None:
            _POOL.close()
            _POOL = None


@contextmanager
def connect() -> Iterator[_DB]:
    """One transaction: commits on success, rolls back on any error."""
    pg_url = database_url()
    if pg_url is not None:
        with _pool(pg_url).connection() as raw_con:
            yield _DB(raw_con, "postgresql")
        return

    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        fresh = str(path) not in _SQLITE_READY or not path.exists()
        con = sqlite3.connect(path, timeout=15)
        con.row_factory = sqlite3.Row
        try:
            db = _DB(con, "sqlite")
            if fresh:
                _create_schema(db)
                con.commit()
                _SQLITE_READY.add(str(path))
            yield db
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()
