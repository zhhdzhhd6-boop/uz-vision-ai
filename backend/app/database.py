"""Database session management."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


def _ensure_sqlite_dir(url: str) -> None:
    if url.startswith("sqlite:///"):
        raw = url.removeprefix("sqlite:///")
        Path(raw).parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir(settings.database_url)

connect_args = (
    {"check_same_thread": False, "timeout": 30} if settings.database_url.startswith("sqlite") else {}
)
engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _sqlite_tuning(dbapi_connection, _connection_record) -> None:
        """Reduce 'database is locked' errors under concurrent background jobs."""
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=15000")
            cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401  (register mappers)

    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_additions()


def _migrate_sqlite_additions() -> None:
    """Add columns introduced after the first SQLite schema.

    This is a small development-only migration. Production deployments should use
    Alembic; the operations here are additive and safe to re-run.
    """
    if not settings.database_url.startswith("sqlite"):
        return
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    additions: dict[str, dict[str, str]] = {
        "api_credentials": {
            "key_name": "VARCHAR(32) DEFAULT 'api_key'",
            "masked_value": "VARCHAR(120) DEFAULT ''",
            "models_json": "TEXT DEFAULT ''",
            "note": "TEXT DEFAULT ''",
            "updated_at": "DATETIME",
        },
        "user_providers": {
            "display_name": "VARCHAR(160) DEFAULT ''",
            "modality": "VARCHAR(32) DEFAULT 'text'",
            "encrypted_key": "TEXT DEFAULT ''",
            "models_json": "TEXT DEFAULT ''",
            "enabled": "BOOLEAN DEFAULT 1",
            "note": "TEXT DEFAULT ''",
        },
    }
    with engine.begin() as connection:
        for table, columns in additions.items():
            if table not in existing_tables:
                continue
            present = {column["name"] for column in inspector.get_columns(table)}
            for name, ddl in columns.items():
                if name in present:
                    continue
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
