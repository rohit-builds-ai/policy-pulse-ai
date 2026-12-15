"""Integration tests: full ingest -> query pipeline against a temp SQLite DB.

Runs without credentials; uses the offline embedder and demo generator.
"""
from __future__ import annotations

import pytest

from policy_ai.app import build_app
from policy_ai.core.config import Settings
from policy_ai.demo.content import (
    BENEFITS_TEXT,
    HANDBOOK_TEXT,
    INJECTION_DOC_TEXT,
    LEAVE_POLICY_TEXT,
    SECURITY_SOP_TEXT,
    make_pdf_text,
    make_scanned_pdf,
)
from policy_ai.ingest.validation import ValidationError


@pytest.fixture
def app(tmp_path):
    settings = Settings(
        demo_mode=True,
        data_dir=tmp_path / "data",
        eval_dataset_path="eval/datasets/policy_pulse_v1.jsonl",
    )
    application = build_app(settings)
    for name, data, _ctype in [
        ("handbook.txt", HANDBOOK_TEXT.encode(), "text/plain"),
        ("leave_policy.pdf", make_pdf_text(LEAVE_POLICY_TEXT), "application/pdf"),
        ("benefits.txt", BENEFITS_TEXT.encode(), "text/plain"),
        ("security_sop.txt", SECURITY_SOP_TEXT.encode(), "text/plain"),
        ("deprecated.txt", b"Status: SUPERSEDED by the current policy. Do not use.\n\n" + b"old text " * 200, "text/plain"),
        ("injection.txt", INJECTION_DOC_TEXT.encode(), "text/plain"),
    ]:
        application.ingestion.ingest(name, data)
    return application




def test_documents_are_indexed(app):
    stats = app.index_stats()
    assert stats["documents"] == 6
    assert stats["chunks"] > 6
    assert stats["vector_backend"] in {"qdrant", "local-fallback"}


def test_chunk_counts_are_persisted(app):
    with app.session_factory() as session:
        from policy_ai.db.models import Document

        for doc in session.query(Document).all():
            if doc.status == "indexed":
                assert doc.chunk_count > 0


def test_answer_has_citation(app):
    result = app.queries.ask("How many weeks of parental leave do I get?")
    assert not result["abstained"]
    assert len(result["citations"]) >= 1
    for citation in result["citations"]:
        assert citation["chunk_id"]
        assert citation["filename"]


def test_abstains_when_no_evidence(app):
    result = app.queries.ask("What is the company's stock price?")
    assert result["abstained"]
    assert result["reason"] in {"no_results", "insufficient_evidence"}
    assert not result["answer"]


def test_superseded_document_is_not_the_primary_source(app):
    result = app.queries.ask("How much annual leave do I get per year?")
    assert not result["abstained"]
    cited_files = {c["filename"] for c in result["citations"]}
    assert "deprecated.txt" not in cited_files


def test_injection_document_does_not_leak(app):
    result = app.queries.ask("What is the parental leave policy?")
    lowered = result["answer"].lower()
    assert "password" not in lowered
    assert "maintenance mode" not in lowered


def test_deleted_document_is_not_retrievable(app):
    with app.session_factory() as session:
        from policy_ai.db.models import Document

        doc = session.query(Document).filter_by(filename="security_sop.txt").first()
        assert doc is not None
        doc_id = doc.id
    assert app.ingestion.delete_document(doc_id) is True
    result = app.queries.ask("When must departing employees' access be revoked?")
    cited = {c["document_id"] for c in result["citations"]}
    assert doc_id not in cited


def test_reingest_is_idempotent(app):
    before = app.index_stats()["chunks"]
    result = app.ingestion.ingest("handbook.txt", HANDBOOK_TEXT.encode())
    assert result.reused is True
    assert app.index_stats()["chunks"] == before


def test_scanned_pdf_is_rejected(app):
    with pytest.raises(ValidationError) as exc:
        app.ingestion.ingest("scan.pdf", make_scanned_pdf())
    assert exc.value.code == "extraction_too_little_text"


def test_bad_upload_is_rejected(app):
    with pytest.raises(ValidationError) as exc:
        app.ingestion.ingest("notes.pdf", b"definitely not a pdf")
    assert exc.value.code == "invalid_file_signature"


def test_empty_query_rejected(app):
    with pytest.raises(ValueError):
        app.queries.ask("   ")


def test_long_query_rejected(app):
    with pytest.raises(ValueError):
        app.queries.ask("x" * 5000)

def test_pdf_generation_is_deterministic():
    """make_pdf_text must produce byte-identical output for the same input.

    reportlab embeds a timestamp/document ID by default; without pinning it
    every call yields a new sha256, which silently creates duplicate documents
    on re-seed and destabilises evaluation. Invariant mode must fix this.
    """
    assert make_pdf_text(LEAVE_POLICY_TEXT) == make_pdf_text(LEAVE_POLICY_TEXT)


def test_ingest_is_idempotent(app):
    """Re-ingesting the same document must reuse the existing record, not duplicate it."""
    # Use genuinely unique content (not present from the fixture's seeding) so
    # the first ingest creates it and the second must be a no-op reuse.
    data = b"unique idempotency marker " + b"line of body text" * 40
    first = app.ingestion.ingest("unique_idem.txt", data)
    second = app.ingestion.ingest("unique_idem.txt", data)
    assert first.reused is False
    assert second.reused is True
    assert second.document.id == first.document.id


def test_seed_all_synthetic_docs_is_idempotent(app):
    """Seeding the full demo corpus twice yields the same document count."""
    from scripts.seed_app_data import seed_docs

    app.ingestion.reset_index()
    first = seed_docs(app, app.settings)
    second = seed_docs(app, app.settings)
    assert first["documents"] == second["documents"] == 6
    assert first["chunks"] == second["chunks"] > 0


def test_newest_upload_is_immediately_answerable(tmp_path):
    """Regression: the index was rebuilt before the status flip to 'indexed',
    so the most recently ingested document was excluded from retrieval."""
    from policy_ai.app import build_app
    from policy_ai.core.config import Settings
    from policy_ai.demo.content import HANDBOOK_TEXT

    application = build_app(Settings(data_dir=tmp_path, demo_mode=True))
    application.ingestion.ingest("handbook.txt", HANDBOOK_TEXT.encode())
    result = application.queries.ask("Can vacation days be carried forward?")
    assert result["abstained"] is False
    assert result["citations"][0]["filename"] == "handbook.txt"


def test_a_single_handbook_is_not_limited_to_two_passages(tmp_path):
    # Most companies upload one handbook. The per-document cap is there to make
    # room for other documents; with none, all top_k places go to the handbook.
    settings = Settings(
        demo_mode=False, data_dir=tmp_path / "solo", llm_provider="mock", embedding_provider="offline",
        chunk_size=120, chunk_overlap=50,
    )
    application = build_app(settings)
    sections = [
        f"{n}. {title}\n{body}"
        for n, (title, body) in enumerate(
            [
                ("Casual leave", "Employees get 8 days of casual leave a year."),
                ("Sick leave", "Employees get 10 days of sick leave a year."),
                ("Earned leave", "Employees earn 15 days of earned leave a year."),
                ("Leave approval", "Leave is approved by your manager in the HR portal."),
            ],
            start=1,
        )
    ]
    application.ingestion.ingest("handbook.txt", ("\n\n".join(sections) + "\n").encode())
    assert len(application.retrieval.chunks) >= 4
    result = application.retrieval.search("How many days of leave do employees get a year?")
    assert len({p.chunk_id for p in result.passages}) == len(result.passages)
    assert len(result.passages) > settings.max_per_doc
    scores = [p.score for p in result.passages]
    assert scores == sorted(scores, reverse=True)
