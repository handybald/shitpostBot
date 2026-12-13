"""Database module for ShitPostBot"""

import threading
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, Session

from src.database.models import Base
from src.database.migrations import run_migrations

DATABASE_URL = "sqlite:///./database/bot.db"

_engine = None
_SessionLocal = None
_engine_lock = threading.Lock()


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    """Create the parent directory for file-backed SQLite URLs if missing (BOT-031)."""
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        return

    db = url.database
    if not db or db == ":memory:" or db.startswith("file:"):
        return

    Path(db).expanduser().parent.mkdir(parents=True, exist_ok=True)


def init_db(database_url: str = DATABASE_URL, run_pending_migrations: bool = True):
    """Initialize database with all tables and bring the schema up to date.

    Creates any missing parent directory for file-backed SQLite URLs, creates
    any missing tables, then runs the non-destructive Alembic migration chain
    (adds new columns to existing tables). Never drops or rewrites existing data.
    """
    _ensure_sqlite_parent_dir(database_url)
    engine = create_engine(database_url, connect_args={"check_same_thread": False})

    # Enable WAL mode for SQLite (better concurrency)
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    Base.metadata.create_all(bind=engine)

    if run_pending_migrations:
        run_migrations(engine)

    return engine


def get_engine():
    """Return the process-wide cached engine, initializing it once on first call."""
    global _engine, _SessionLocal
    engine = _engine
    if engine is not None:
        return engine
    with _engine_lock:
        if _engine is None:
            engine = init_db()
            session_factory = sessionmaker(
                autocommit=False, autoflush=False, bind=engine
            )
            _SessionLocal = session_factory
            _engine = engine
        return _engine


def get_session(engine=None) -> Session:
    """Get a database session.

    When called with no argument, reuses one process-wide engine and
    sessionmaker initialized lazily by ``get_engine()`` so schema creation
    and migrations run only once per process. When an explicit ``engine`` is
    passed, returns a new session bound to that engine without touching the
    cache.
    """
    if engine is not None:
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        return SessionLocal()

    get_engine()
    return _SessionLocal()


def dispose_engine() -> None:
    """Dispose the cached engine and reset module-level cache state."""
    global _engine, _SessionLocal
    with _engine_lock:
        engine = _engine
        _engine = None
        _SessionLocal = None
        if engine is not None:
            engine.dispose()


# Export
__all__ = ["init_db", "get_engine", "get_session", "dispose_engine", "Base"]
