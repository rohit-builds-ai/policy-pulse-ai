"""Application composition: builds the service graph used by the API and CLI."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from policy_ai.core.config import Settings, get_settings
from policy_ai.core.logging import configure_logging, get_logger
from policy_ai.db.session import create_all, get_session_factory, init_db
from policy_ai.ingest.service import IngestionService
from policy_ai.query.service import QueryService
from policy_ai.retrieve.bm25 import BM25Retriever
from policy_ai.retrieve.embeddings import get_embedder
from policy_ai.retrieve.qdrant_store import create_store
from policy_ai.retrieve.service import RetrievalService
from policy_ai.retrieve.vector_cache import VectorCache
from policy_ai.retrieve.vector_store import VectorStore
from policy_ai.workspace.accounts import AccountService
from policy_ai.workspace.assistant import SetupAssistant
from policy_ai.workspace.google import GoogleSignIn
from policy_ai.workspace.knowledge import KnowledgeService
from policy_ai.workspace.suggestions import SuggestionService

logger = get_logger("policy_ai.app")


@dataclass
class App:
    settings: Settings
    session_factory: sessionmaker[Session]
    retrieval: RetrievalService
    ingestion: IngestionService
    queries: QueryService
    vector_store: VectorStore
    bm25: BM25Retriever
    accounts: AccountService
    knowledge: KnowledgeService
    assistant: SetupAssistant
    suggestions: SuggestionService
    google: GoogleSignIn

    def reload_index(self) -> None:
        from sqlalchemy import select

        from policy_ai.db.models import Chunk, Document

        with self.session_factory() as session:
            chunks = list(session.scalars(select(Chunk).order_by(Chunk.document_id, Chunk.chunk_index)).all())
            documents = {
                doc.id: doc
                for doc in session.scalars(select(Document).where(Document.deleted_at.is_(None))).all()
            }
        self.retrieval.chunks = chunks
        self.retrieval.documents = documents
        self.retrieval.rebuild(chunks, documents)

    def index_stats(self) -> dict:
        return self.ingestion.index_stats()


def build_app(settings: Settings | None = None) -> App:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    init_db(settings)
    create_all()

    session_factory = get_session_factory()
    embedder = get_embedder(settings)
    vector_store = create_store(settings, embedder.dim)
    bm25 = BM25Retriever()
    cache = None
    if embedder.name != "offline-tfidf-v1":
        cache = VectorCache(session_factory, f"{settings.embedding_model}:{embedder.dim}")
    retrieval = RetrievalService(settings=settings, bm25=bm25, vector_store=vector_store, cache=cache)
    ingestion = IngestionService(
        settings=settings,
        session_factory=session_factory,
        retrieval=retrieval,
        vector_store=vector_store,
    )
    queries = QueryService(settings=settings, session_factory=session_factory, retrieval=retrieval)

    # Warm the retrieval index from whatever is already persisted.
    ingestion._reload_index()  # noqa: SLF001 - composition wiring
    queries.purge_expired()
    logger.info("app_ready", extra={"demo_mode": settings.demo_mode, "vector_backend": vector_store.name})
    accounts = AccountService(session_factory)
    knowledge = KnowledgeService(session_factory, ingestion)
    suggestions = SuggestionService(settings, session_factory, queries)
    ingestion.on_change = suggestions.schedule
    suggestions.schedule()  # documents may have changed while the app was off, or under an older version
    return App(
        settings=settings,
        session_factory=session_factory,
        retrieval=retrieval,
        ingestion=ingestion,
        queries=queries,
        vector_store=vector_store,
        bm25=bm25,
        accounts=accounts,
        knowledge=knowledge,
        assistant=SetupAssistant(settings, session_factory, accounts, ingestion, queries, knowledge, suggestions),
        suggestions=suggestions,
        google=GoogleSignIn(settings),
    )


app: App | None = None
_APP_SETTINGS: Settings | None = None


def configure_app(settings: Settings) -> App:
    """Build and register an app for `settings`, replacing any previous one.

    Used by tests and the CLI to select a database/data directory. The previous
    app is dropped so the new settings fully govern the ASGI app.
    """
    global app, _APP_SETTINGS
    if _APP_SETTINGS is not None and _APP_SETTINGS is settings and app is not None:
        return app
    app = build_app(settings)
    _APP_SETTINGS = settings
    return app


def get_app() -> App:
    global app
    if app is None:
        app = build_app()
    return app
