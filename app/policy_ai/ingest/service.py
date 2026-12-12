"""Ingestion orchestrator: validate, extract, chunk, embed, index, document state."""
from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import select

from policy_ai.core.config import Settings
from policy_ai.core.logging import get_logger
from policy_ai.core.text import token_estimate  # noqa: F401  (re-exported for callers)
from policy_ai.db.models import Chunk, Document
from policy_ai.ingest.chunker import chunk_blocks
from policy_ai.ingest.extractors import extract
from policy_ai.ingest.validation import validate_upload
from policy_ai.retrieve.service import RetrievalService

logger = get_logger("policy_ai.ingest.service")


def title_from(filename: str) -> str:
    """Turn "HR-014_leave_policy.pdf" into "HR-014 leave policy"."""
    name = " ".join(Path(filename).stem.replace("_", " ").split())
    if name.count("-") > 1 and " " not in name:
        name = name.replace("-", " ")
    return (name[:1].upper() + name[1:])[:200] or filename[:200]


class IngestionResult:
    def __init__(self, document: Document, reused: bool = False) -> None:
        self.document = document
        self.reused = reused


class IngestionService:
    def __init__(
        self,
        settings: Settings,
        session_factory,
        retrieval: RetrievalService,
        vector_store,
    ) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.retrieval = retrieval
        self.vector_store = vector_store
        # One writer at a time: each change rebuilds the shared in-memory index.
        self._write_lock = threading.RLock()
        # Called after any change to the documents, e.g. to pick new suggested questions.
        self.on_change: Callable[[], None] | None = None

    def _changed(self) -> None:
        if self.on_change is not None:
            self.on_change()

    # ------------------------------------------------------------------ ingest
    def ingest(
        self, filename: str, data: bytes, *, source: str = "uploaded", replaces: str | None = None
    ) -> IngestionResult:
        """Add a document. ``replaces`` is the id of the version it takes over from,
        which is removed only once the new one is searchable."""
        with self._write_lock:
            old = self._get(replaces) if replaces else None
            result = self._ingest(filename, data, self.settings, source, (old and old.title) or title_from(filename))
            if old is not None and old.id != result.document.id:
                self._delete_document(old.id)
        if not result.reused:
            self._changed()
        return result

    def add_answer(self, question: str, text: str) -> Document:
        """Index an answer HR wrote in the app; answering the same question again replaces it.

        Short text is fine here: it was typed, not scanned.
        """
        brief = self.settings.model_copy(update={"min_extract_chars": 1})
        with self._write_lock:
            with self.session_factory() as session:
                earlier = session.scalars(
                    select(Document.id).where(Document.source == "answer", Document.title == question[:200])
                ).all()
            document = self._ingest("hr-answer.txt", text.encode("utf-8"), brief, "answer", question[:200]).document
            for document_id in earlier:
                if document_id != document.id:
                    self._delete_document(document_id)
        self._changed()
        return document

    def _ingest(self, filename: str, data: bytes, settings: Settings, source: str, title: str) -> IngestionResult:
        upload = validate_upload(filename, data, settings)
        digest = upload.sha256

        with self.session_factory() as session:
            same_bytes = list(
                session.scalars(select(Document).where(Document.sha256 == digest, Document.deleted_at.is_(None)))
            )
            for existing in same_bytes:
                if existing.status == "indexed":
                    return IngestionResult(existing, reused=True)
            # Retrying a file that failed before replaces the failed row.
            for existing in same_bytes:
                self._remove_original(existing.id)
                session.delete(existing)

            document = Document(
                filename=upload.filename,
                content_type=upload.content_type,
                size_bytes=len(upload.data),
                sha256=digest,
                status="received",
                source=source,
                title=title,
                chunk_size=self.settings.chunk_size,
                chunk_overlap=self.settings.chunk_overlap,
            )
            session.add(document)
            session.commit()
            document_id = document.id

        self._store_original(document_id, upload.data)
        try:
            self._index_document(document_id, upload.data, settings)
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI as a failed document
            self._mark_failed(document_id, exc)
            raise
        return IngestionResult(self._get(document_id))

    def _index_document(self, document_id: str, data: bytes, settings: Settings) -> None:
        with self.session_factory() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise RuntimeError("document disappeared during ingestion")
            document.status = "extracting"
            session.commit()

        extraction = extract(data, self._filename(document_id), settings)
        flags = self._count_injection_flags(extraction)

        with self.session_factory() as session:
            document = session.get(Document, document_id)
            document.status = "chunking"
            document.extraction_stats = extraction.stats
            document.page_count = extraction.page_count
            document.injection_flags = flags
            document.superseded = self._is_superseded(extraction)
            session.commit()

        chunks = self._make_chunks(extraction)

        with self.session_factory() as session:
            existing_chunks = list(
                session.scalars(select(Chunk).where(Chunk.document_id == document_id)).all()
            )
            for chunk in existing_chunks:
                session.delete(chunk)
            # Flush deletes before inserts: the unit of work otherwise orders
            # INSERTs first and trips the (document_id, chunk_index) constraint.
            session.flush()
            for chunk in chunks:
                session.add(
                    Chunk(
                        document_id=document_id,
                        chunk_index=chunk.chunk_index,
                        page=chunk.page,
                        section=chunk.section,
                        content=chunk.content,
                        char_start=chunk.char_start,
                        char_end=chunk.char_end,
                        token_estimate=chunk.token_estimate,
                        content_hash=chunk.content_hash,
                        embedding_model=self.settings.embedding_model,
                    )
                )
            document.status = "embedding"
            document.chunk_count = len(chunks)
            session.commit()

        with self.session_factory() as session:
            document = session.get(Document, document_id)
            document.status = "indexed"
            document.chunk_count = len(chunks)
            document.error_code = None
            document.error_message = None
            session.commit()
            session.expire_all()
        # Rebuild AFTER the status flip: retrieval only searches documents whose
        # status is "indexed", so rebuilding earlier left the newest upload
        # invisible until some later ingest or a restart refreshed the index.
        self._reload_index()

        logger.info(
            "ingestion_complete",
            extra={
                "document_id": document_id,
                "chunks": len(chunks),
                "pages": extraction.page_count,
            },
        )

    # ------------------------------------------------------------ originals
    def original_path(self, document_id: str):
        """Originals live outside any web root, named by generated id only."""
        return self.settings.uploads_dir / f"{document_id}.bin"

    def _store_original(self, document_id: str, data: bytes) -> None:
        self.settings.ensure_dirs()
        self.original_path(document_id).write_bytes(data)

    def _remove_original(self, document_id: str) -> None:
        try:
            self.original_path(document_id).unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("original_delete_failed", extra={"document_id": document_id, "error": type(exc).__name__})

    def _filename(self, document_id: str) -> str:
        with self.session_factory() as session:
            document = session.get(Document, document_id)
            return document.filename if document else "document.pdf"

    @staticmethod
    def _count_injection_flags(extraction) -> int:
        from policy_ai.ingest.extractors import detect_injection_flags

        return detect_injection_flags("\n".join(block.text for block in extraction.blocks))

    @staticmethod
    def _is_superseded(extraction) -> bool:
        from policy_ai.ingest.extractors import detect_superseded

        return detect_superseded("\n".join(block.text for block in extraction.blocks))

    def _make_chunks(self, extraction) -> list:
        return chunk_blocks(extraction.blocks, self.settings.chunk_size, self.settings.chunk_overlap)

    def _reload_index(self) -> None:
        with self.session_factory() as session:
            chunks = list(session.scalars(select(Chunk).order_by(Chunk.document_id, Chunk.chunk_index)).all())
            documents = {
                doc.id: doc
                for doc in session.scalars(select(Document).where(Document.deleted_at.is_(None))).all()
            }
        self.retrieval.chunks = chunks
        self.retrieval.documents = documents
        self.retrieval.rebuild(chunks, documents)

    def _mark_failed(self, document_id: str, exc: Exception) -> None:
        code = getattr(exc, "code", "failed_processing")
        message = getattr(exc, "message", str(exc))[:500]
        with self.session_factory() as session:
            document = session.get(Document, document_id)
            if document is not None:
                document.status = "failed_extraction" if code == "extraction_too_little_text" else "failed_processing"
                document.error_code = code
                document.error_message = message
                session.commit()
        logger.warning("ingestion_failed", extra={"document_id": document_id, "code": code})

    def _get(self, document_id: str) -> Document:
        with self.session_factory() as session:
            return session.get(Document, document_id)

    # ---------------------------------------------------------------- delete
    def delete_document(self, document_id: str) -> bool:
        with self._write_lock:
            deleted = self._delete_document(document_id)
        if deleted:
            self._changed()
        return deleted

    def _delete_document(self, document_id: str) -> bool:
        with self.session_factory() as session:
            document = session.get(Document, document_id)
            if document is None:
                return False
            session.delete(document)
            session.commit()

        try:
            self.vector_store.delete_document(document_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("vector_delete_failed", extra={"document_id": document_id, "error": type(exc).__name__})

        self._remove_original(document_id)
        self._reload_index()
        logger.info("document_deleted", extra={"document_id": document_id})
        return True

    def reset_index(self) -> None:
        """Clear all documents and vectors; used by the explicit demo reset."""
        with self._write_lock:
            self._reset_index()
        self._changed()

    def _reset_index(self) -> None:
        with self.session_factory() as session:
            ids = [row[0] for row in session.query(Document.id).all()]
            session.query(Chunk).delete()
            session.query(Document).delete()
            session.commit()
        for document_id in ids:
            self._remove_original(document_id)
        try:
            self.vector_store.clear()
        except Exception as exc:  # noqa: BLE001 - stale vectors are filtered by active doc ids
            logger.warning("vector_clear_failed", extra={"error": type(exc).__name__})
        self.retrieval.chunks = []
        self.retrieval.documents = {}
        self.retrieval.bm25.rebuild([])

    def index_stats(self) -> dict[str, Any]:
        with self.session_factory() as session:
            documents = session.query(Document).filter(Document.deleted_at.is_(None)).count()
            chunks = session.query(Chunk).count()
        return {"documents": documents, "chunks": chunks, "vector_backend": getattr(self.vector_store, "name", "unknown")}
