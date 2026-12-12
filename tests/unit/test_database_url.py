"""Tests for DATABASE_URL handling, especially Neon/Postgres driver normalization.

The project ships psycopg (v3). Neon/RDS default connection strings use the
bare ``postgresql://`` scheme (psycopg2 driver). The settings layer rewrites
that to ``postgresql+psycopg://`` so the app connects with the installed
driver, while leaving SQLite and already-qualified URLs untouched.
"""
from __future__ import annotations

from policy_ai.core.config import Settings


def test_bare_postgresql_url_normalized_to_psycopg():
    s = Settings(
        database_url=(
            "postgresql://neondb_owner:secret@ep-example-123456-pooler"
            "-c-5.ap-southeast-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
        )
    )
    assert s.database_url.startswith("postgresql+psycopg://")
    # Query params preserved.
    assert "sslmode=require" in s.database_url
    assert "channel_binding=require" in s.database_url
    # Database name is /neondb (query string follows).
    assert "/neondb?" in s.database_url


def test_already_qualified_psycopg_url_untouched():
    url = "postgresql+psycopg://u:p@host:5432/db"
    assert Settings(database_url=url).database_url == url


def test_sqlite_url_untouched():
    url = "sqlite:///./data/policy_pulse.db"
    assert Settings(database_url=url).database_url == url


def test_default_derives_sqlite_under_data_dir(tmp_path):
    s = Settings(data_dir=tmp_path)
    assert s.database_url.startswith("sqlite:///")
    # The SQLite path uses forward slashes; compare via the resolved path.
    from pathlib import Path

    assert Path(s.database_url.replace("sqlite:///", "")).resolve() == (
        tmp_path / "policy_pulse.db"
    ).resolve()


def test_normalized_url_produces_psycopg_engine():
    """The normalized URL yields a connectable psycopg3 engine (no connect needed)."""
    from sqlalchemy import create_engine

    url = Settings(database_url="postgresql://u:p@localhost:5432/db").database_url
    engine = create_engine(url, pool_pre_ping=True)
    assert engine.url.drivername == "postgresql+psycopg"
    engine.dispose()


def test_blank_database_url_means_local_sqlite(tmp_path):
    assert Settings(database_url="  ", data_dir=tmp_path).database_url.startswith("sqlite:///")


def test_cors_origins():
    assert Settings(demo_mode=True).allowed_origins == []
    assert Settings(demo_mode=False).allowed_origins == []
    assert Settings(demo_mode=False, cors_origins="https://a.test/, https://b.test").allowed_origins == [
        "https://a.test",
        "https://b.test",
    ]
