"""SQLAlchemy engine/session plumbing.

The same portable SQL runs on SQLite (local demo) and PostgreSQL (Docker/Neon).
No database-specific SQL is used in domain code.
"""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import MetaData, create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from policy_ai.core.config import Settings, get_settings

ENGINE: Engine | None = None
SessionLocal: sessionmaker[Session] | None = None
_ACTIVE_DB_URL: str | None = None


def init_db(settings: Settings | None = None) -> None:
    """Create the engine/schema for `settings`.

    Repeated calls with a different database URL rebuild the engine, so a fresh
    app instance (tests, CLI, or a new data directory) does not silently reuse a
    previous connection pool and read the wrong database.
    """
    global ENGINE, SessionLocal, _ACTIVE_DB_URL
    settings = settings or get_settings()
    if ENGINE is not None and _ACTIVE_DB_URL == settings.database_url:
        return
    settings.ensure_dirs()
    if settings.database_url.startswith("sqlite"):
        path = settings.database_url.split("///", 1)[-1]
        if path and path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
    ENGINE = create_engine(
        settings.database_url,
        future=True,
        connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
        pool_pre_ping=True,
    )
    _ACTIVE_DB_URL = settings.database_url
    if settings.database_url.startswith("sqlite"):

        @event.listens_for(ENGINE, "connect")
        def _sqlite_pragmas(dbapi_connection, _record):  # noqa: ANN001
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    SessionLocal = sessionmaker(bind=ENGINE, autoflush=False, expire_on_commit=False, future=True)


def get_engine() -> Engine:
    if ENGINE is None:
        init_db()
    assert ENGINE is not None, "init_db() must configure the engine"
    return ENGINE


def get_session_factory():
    if SessionLocal is None:
        init_db()
    return SessionLocal


def get_session() -> Iterator[Session]:
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()


def create_all() -> None:
    from policy_ai.db.models import Base

    engine = get_engine()
    Base.metadata.create_all(engine)
    _add_missing_columns(engine, Base.metadata)


def _add_missing_columns(engine: Engine, metadata: MetaData) -> None:
    """Upgrade an existing database in place.

    Only adds nullable columns and the indexes on them, which is safe on SQLite and PostgreSQL. Any other
    schema change needs a real migration.
    """
    engine.dispose()  # pooled connections may hold a picture of the tables from before they changed
    inspector = inspect(engine)
    for table in metadata.sorted_tables:
        present = {column["name"] for column in inspector.get_columns(table.name)}
        added = {column.name for column in table.columns} - present
        for column in table.columns:
            if column.name in present:
                continue
            if not column.nullable:
                raise RuntimeError(f"{table.name}.{column.name} needs a migration")
            kind = column.type.compile(engine.dialect)
            with engine.begin() as connection:
                connection.execute(text(f"ALTER TABLE {table.name} ADD COLUMN {column.name} {kind}"))
        for index in table.indexes:
            if added & {column.name for column in index.columns}:
                index.create(engine, checkfirst=True)


def drop_all() -> None:
    from policy_ai.db.models import Base

    get_engine()
    Base.metadata.drop_all(get_engine())
