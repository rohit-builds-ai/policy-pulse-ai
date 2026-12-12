"""Integration tests for the Postgres backend and vector-store fallback.

Proves the relational layer works on a real Postgres (via embedded pgserver
when available) and that a missing Qdrant degrades gracefully to the local
vector store without error. These are skipped automatically if the optional
Postgres/server tooling is unavailable.
"""
from __future__ import annotations

import os

import pytest

from policy_ai.app import build_app
from policy_ai.core.config import Settings
from policy_ai.demo.content import (
    BENEFITS_TEXT,
    HANDBOOK_TEXT,
    LEAVE_POLICY_TEXT,
    SECURITY_SOP_TEXT,
    make_pdf_text,
)


def _pg_url() -> str | None:
    """Return a live Postgres URL, or None if pgserver/postgres is unavailable."""
    # Allow explicit injection for CI against a real service.
    if os.environ.get("TEST_POSTGRES_URL"):
        return os.environ["TEST_POSTGRES_URL"]
    try:
        import tempfile

        import pgserver  # noqa: F401

        server = pgserver.get_server(tempfile.mkdtemp(prefix="pp_pg_"))
        return server.get_uri().replace("postgresql://", "postgresql+psycopg://")
    except Exception:  # pragma: no cover - environment dependent
        return None


def _seed(app) -> None:
    app.ingestion.ingest("handbook.txt", HANDBOOK_TEXT.encode())
    app.ingestion.ingest("leave_policy.pdf", make_pdf_text(LEAVE_POLICY_TEXT))
    app.ingestion.ingest("benefits_guide.txt", BENEFITS_TEXT.encode())
    app.ingestion.ingest("security_sop.txt", SECURITY_SOP_TEXT.encode())


@pytest.mark.skipif(_pg_url() is None, reason="no Postgres server available (pgserver not installed)")
def test_app_runs_on_postgres(tmp_path):
    url = _pg_url()
    assert url
    settings = Settings(
        demo_mode=True,
        database_url=url,
        data_dir=tmp_path,
        eval_dataset_path="eval/datasets/policy_pulse_v1.jsonl",
    )
    app = build_app(settings)
    _seed(app)
    stats = app.index_stats()
    assert stats["documents"] == 4
    assert stats["chunks"] > stats["documents"]  # split into sections

    res = app.queries.ask("How many weeks of parental leave do I get?")
    assert not res["abstained"]
    assert "16 weeks" in res["answer"]
    assert any(c["filename"] == "leave_policy.pdf" for c in res["citations"])


@pytest.mark.skipif(_pg_url() is None, reason="no Postgres server available")
def test_postgres_is_not_sqlite(tmp_path):
    """The database URL dialect must actually be Postgres, not the SQLite default."""
    url = _pg_url()
    settings = Settings(demo_mode=True, database_url=url)
    assert not settings.database_url.startswith("sqlite")


def test_missing_qdrant_falls_back_to_local(tmp_path):
    """With Qdrant unreachable and fallback enabled, retrieval still works."""
    from policy_ai.demo.content import sample_documents

    settings = Settings(
        demo_mode=True,
        data_dir=tmp_path / "data",
        qdrant_url="http://127.0.0.1:1",  # nothing here
        local_vector_fallback=True,
    )
    app = build_app(settings)
    # Seed the full synthetic corpus so retrieval ranks the revocation passage
    # highly (a 4-doc subset does not, which would make this test flaky).
    for name, content, _ctype in sample_documents():
        app.ingestion.ingest(name, content)
    # Health/backend must report local fallback, not crash.
    assert app.retrieval.embedding_backend() == "offline-tfidf-v1"
    res = app.queries.ask("When must departing employees access be revoked?")
    assert not res["abstained"]
    assert "4 hours" in res["answer"]