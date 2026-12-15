"""SQLAlchemy models. PostgreSQL and SQLite compatible (portable subset)."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


def utcnow() -> datetime:
    return datetime.now(UTC)


class Jsonb(TypeDecorator):
    """JSON column that maps to JSONB on PostgreSQL and JSON elsewhere."""

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value: Any, dialect) -> Any:
        return value

    def process_result_value(self, value: Any, dialect) -> Any:
        return value


class Base(DeclarativeBase):
    pass


def new_id() -> str:
    return uuid.uuid4().hex


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="received")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_stats: Mapped[dict | None] = mapped_column(Jsonb, nullable=True)
    superseded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    injection_flags: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extractor_version: Mapped[str] = mapped_column(String(32), nullable=False, default="extractor-1")
    chunk_size: Mapped[int] = mapped_column(Integer, nullable=False, default=1200)
    chunk_overlap: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    # uploaded | sample | answer (written by HR in the app)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="uploaded")
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    review_on: Mapped[str | None] = mapped_column(String(10), nullable=True)  # ISO date
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    chunks: Mapped[list[Chunk]] = relationship(
        back_populates="document", cascade="all, delete-orphan", lazy="selectin"
    )

    __table_args__ = (Index("ix_documents_status", "status"),)


class Chunk(Base):
    __tablename__ = "chunks"
    # Both constraints must live in ONE tuple: a second __table_args__ assignment
    # silently replaced the first and dropped the uniqueness guarantee.
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_chunk_doc_index"),
        Index("ix_chunks_document", "document_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section: Mapped[str | None] = mapped_column(String(256), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    token_estimate: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    embedding_model: Mapped[str] = mapped_column(String(64), nullable=False, default="offline-tfidf-v1")

    document: Mapped[Document] = relationship(back_populates="chunks")


class QueryRecord(Base):
    __tablename__ = "queries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    abstained: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    retrieval: Mapped[dict | None] = mapped_column(Jsonb, nullable=True)
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="demo")
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    # Who asked. Used only for that person's own history; never shown to HR.
    user_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # Harassment, self-harm and similar: kept out of every report.
    sensitive: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # HR answered or dismissed this unanswered question.
    gap_closed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    citations: Mapped[list[Citation]] = relationship(
        back_populates="query", cascade="all, delete-orphan", order_by="Citation.position"
    )


class Citation(Base):
    __tablename__ = "citations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    query_id: Mapped[str] = mapped_column(
        ForeignKey("queries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    document_id: Mapped[str | None] = mapped_column(String(32), nullable=True)

    query: Mapped[QueryRecord] = relationship(back_populates="citations")

    __table_args__ = (UniqueConstraint("query_id", "position", name="uq_citation_position"),)


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    query_id: Mapped[str] = mapped_column(
        ForeignKey("queries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rating: Mapped[str] = mapped_column(String(16), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Workspace(Base):
    """The one company using this installation."""

    __tablename__ = "workspace"

    id: Mapped[str] = mapped_column(String(16), primary_key=True, default="default")
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    hr_contact: Mapped[str | None] = mapped_column(String(254), nullable=True)
    suggestions: Mapped[list | None] = mapped_column(Jsonb, nullable=True)
    # True once HR writes their own; otherwise they are picked from the documents.
    suggestions_pinned: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    onboarding: Mapped[dict | None] = mapped_column(Jsonb, nullable=True)  # the setup assistant's progress
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="employee")  # admin | employee
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    google_sub: Mapped[str | None] = mapped_column(String(255), nullable=True)  # Google's permanent account id
    # Hash of the one-time link used to set a password (invitation or reset).
    link_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    link_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    # An index rather than a column constraint, so existing databases get it too.
    __table_args__ = (Index("ux_users_google_sub", "google_sub", unique=True),)

    @property
    def joined(self) -> bool:
        return self.password_hash is not None or self.google_sub is not None


class UserSession(Base):
    __tablename__ = "user_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class HrRequest(Base):
    """A question an employee chose to send to HR, with their name."""

    __tablename__ = "hr_requests"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    replied_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False, default="policy_pulse_v1")
    configuration: Mapped[str] = mapped_column(String(64), nullable=False, default="hybrid")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="running")
    metrics: Mapped[dict | None] = mapped_column(Jsonb, nullable=True)
    case_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    results: Mapped[list[EvalCaseResult]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class EvalCaseResult(Base):
    __tablename__ = "eval_case_results"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("eval_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[str] = mapped_column(String(64), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    expected_evidence: Mapped[list | None] = mapped_column(Jsonb, nullable=True)
    retrieved_ids: Mapped[list | None] = mapped_column(Jsonb, nullable=True)
    abstained: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    run: Mapped[EvalRun] = relationship(back_populates="results")

    __table_args__ = (Index("ix_eval_case_run", "run_id", "case_id"),)


class EmbeddingCache(Base):
    """Vectors from a remote embedding model, so restarts never pay for the same text twice.

    Keyed by a hash of the model, its width and the exact text: a new model or
    width simply misses, and unused rows cost only space.
    """

    __tablename__ = "embedding_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(String(200), nullable=False)
    vector: Mapped[list] = mapped_column(Jsonb, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
