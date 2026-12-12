"""Canonical synthetic demo corpus and idempotent seeding.

This is the single definition used by the seed script, the API's demo
auto-seed, the evaluation CLI and the tests, so they can never disagree about
which files exist (an earlier build seeded 'benefits.txt' while the eval
dataset expected 'benefits_guide.txt'). Every document is fictional.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from policy_ai.core.logging import get_logger
from policy_ai.demo.content import (
    BENEFITS_TEXT,
    HANDBOOK_TEXT,
    INJECTION_DOC_TEXT,
    LEAVE_POLICY_TEXT,
    SECURITY_SOP_TEXT,
    make_pdf_text,
)

if TYPE_CHECKING:  # pragma: no cover
    from policy_ai.app import App

logger = get_logger("policy_ai.demo.seed")

# Byte-for-byte identical to the original seed (adjacent literals concatenate
# before ``*``, so the status line repeats with the filler). Changing these bytes
# changes chunking and therefore the frozen evaluation corpus.
SUPERSEDED_TEXT = (
    b"Status: SUPERSEDED on 1 January 2026 by the Annual Leave Policy v4.2. Do not use.\n\n"
    b"old holiday text "
) * 200


def demo_corpus() -> list[tuple[str, bytes]]:
    """The six synthetic/fictional demo documents as (filename, bytes)."""
    return [
        ("handbook.txt", HANDBOOK_TEXT.encode()),
        ("leave_policy.pdf", make_pdf_text(LEAVE_POLICY_TEXT)),
        ("benefits_guide.txt", BENEFITS_TEXT.encode()),
        ("security_sop.txt", SECURITY_SOP_TEXT.encode()),
        ("deprecated_holiday_policy.txt", SUPERSEDED_TEXT),
        ("injection_doc.txt", INJECTION_DOC_TEXT.encode()),
    ]


STARTER_FILES = {
    "handbook.txt": "Employee handbook.txt",
    "leave_policy.pdf": "Leave policy.pdf",
    "benefits_guide.txt": "Benefits guide.txt",
    "security_sop.txt": "Information security.txt",
}
STARTER_QUESTIONS = [
    "How many weeks of parental leave do I get?",
    "Can I carry over unused vacation days?",
    "How much is the remote work stipend?",
    "When do I need a doctor's note?",
]


def add_starter_documents(app: App) -> None:
    """The four readable samples offered at setup, without the two test fixtures."""
    for name, data in demo_corpus():
        if name in STARTER_FILES:
            app.ingestion.ingest(STARTER_FILES[name], data, source="sample")


def seed_docs(app: App) -> dict[str, Any]:
    """Idempotently ingest the demo corpus into ``app``; return index stats."""
    for name, data in demo_corpus():
        app.ingestion.ingest(name, data)
    return app.index_stats()


def seed_if_empty(app: App) -> bool:
    """Seed the demo corpus only when the index holds no documents.

    Returns True when seeding ran. A deliberately emptied workspace stays empty
    across restarts only if the operator disables AUTO_SEED_DEMO.
    """
    if app.index_stats().get("documents", 0) > 0:
        return False
    stats = seed_docs(app)
    logger.info("demo_corpus_seeded", extra={"documents": stats.get("documents"), "chunks": stats.get("chunks")})
    return True
