"""The policy library: reading for everyone, managing for HR admins."""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select

from policy_ai.api.deps import Service, Someone, can_see, document_view, fail, require_admin
from policy_ai.core.logging import get_logger
from policy_ai.db.models import Chunk, Document
from policy_ai.ingest.validation import ValidationError

logger = get_logger("policy_ai.api.documents")
signed_in = APIRouter(prefix="/api")
admin = APIRouter(prefix="/api", dependencies=[Depends(require_admin)])

# User-facing status filters cover every internal pipeline state.
STATUS_GROUPS = {
    "failed": ("failed_extraction", "failed_processing"),
    "processing": ("received", "extracting", "chunking", "embedding"),
}


class DocumentIn(BaseModel):
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")
    review_on: date | None = None


def _passage(chunk: Chunk | None) -> dict[str, Any] | None:
    if chunk is None:
        return None
    return {
        "id": chunk.id,
        "chunk_index": chunk.chunk_index,
        "page": chunk.page,
        "section": chunk.section,
        "content": chunk.content,
    }


# ---------------------------------------------------------------- signed in
@signed_in.get("/documents")
def list_documents(
    app: Service,
    principal: Someone,
    q: str | None = None,
    status: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    query = select(Document).where(Document.deleted_at.is_(None))
    if not principal.is_admin:
        query = query.where(Document.status == "indexed", Document.superseded.is_(False))
    elif status:
        query = query.where(Document.status.in_(STATUS_GROUPS.get(status, (status,))))
    if q:
        query = query.where(
            or_(Document.filename.icontains(q, autoescape=True), Document.title.icontains(q, autoescape=True))
        )
    with app.session_factory() as db:
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = db.scalars(query.order_by(Document.created_at.desc()).limit(limit).offset(offset)).all()
    return {"items": [document_view(d, principal) for d in rows], "total": total, "limit": limit, "offset": offset}


@signed_in.get("/documents/{document_id}")
def get_document(document_id: str, app: Service, principal: Someone):
    """The document and its text, passage by passage, as the assistant reads it."""
    with app.session_factory() as db:
        document = db.get(Document, document_id)
        if document is None or not can_see(document, principal):
            raise fail(404, "not_found", "Document not found.")
        chunks = db.scalars(select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.chunk_index)).all()
    return {"document": document_view(document, principal), "passages": [_passage(c) for c in chunks]}


@signed_in.get("/documents/{document_id}/file")
def download_document(document_id: str, app: Service, principal: Someone):
    with app.session_factory() as db:
        document = db.get(Document, document_id)
    if document is None or not can_see(document, principal):
        raise fail(404, "not_found", "Document not found.")
    path = app.ingestion.original_path(document.id)
    if not path.exists():
        raise fail(404, "file_missing", "The original file is not available.")
    return FileResponse(path, filename=document.filename)


@signed_in.get("/chunks/{chunk_id}")
def get_chunk(chunk_id: str, app: Service, principal: Someone):
    """A cited passage with its neighbours, for the source panel."""
    with app.session_factory() as db:
        chunk = db.get(Chunk, chunk_id)
        document = db.get(Document, chunk.document_id) if chunk else None
        if chunk is None or document is None or not can_see(document, principal):
            raise fail(404, "not_found", "Passage not found.")
        near = {
            row.chunk_index: row
            for row in db.scalars(
                select(Chunk).where(
                    Chunk.document_id == chunk.document_id,
                    Chunk.chunk_index.in_([chunk.chunk_index - 1, chunk.chunk_index + 1]),
                )
            )
        }
    return {
        "chunk": _passage(chunk),
        "document": document_view(document, principal),
        "previous": _passage(near.get(chunk.chunk_index - 1)),
        "next": _passage(near.get(chunk.chunk_index + 1)),
    }


# -------------------------------------------------------------------- admin
@admin.post("/documents", status_code=201)
async def create_document(
    app: Service, principal: Someone, file: UploadFile = File(...), replaces: str | None = Form(default=None)
):
    # Read at most one byte past the limit: enough for validation to reject an
    # oversized file without buffering an unbounded body in memory.
    data = await file.read(app.settings.max_upload_mb * 1024 * 1024 + 1)
    try:
        # Extraction and indexing are CPU-bound; keep the event loop responsive.
        result = await run_in_threadpool(app.ingestion.ingest, file.filename or "upload.bin", data, replaces=replaces)
    except ValidationError as exc:
        raise fail(exc.status_code, exc.code, exc.message) from None
    except Exception as exc:  # noqa: BLE001
        logger.warning("upload_ingestion_failed", extra={"error": type(exc).__name__})
        raise fail(422, "ingestion_failed", "The document could not be read.") from None
    return {"document": document_view(result.document, principal), "duplicate": result.reused}


@admin.patch("/documents/{document_id}")
def edit_document(document_id: str, payload: DocumentIn, app: Service, principal: Someone):
    with app.session_factory() as db:
        document = db.get(Document, document_id)
        if document is None:
            raise fail(404, "not_found", "Document not found.")
        document.title = payload.title.strip()
        document.review_on = payload.review_on.isoformat() if payload.review_on else None
        db.commit()
    cached = app.retrieval.documents.get(document_id)
    if cached is not None:
        cached.title = document.title  # citations show the new name straight away
    return document_view(document, principal)


@admin.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: str, app: Service):
    if not app.ingestion.delete_document(document_id):
        raise fail(404, "not_found", "Document not found.")


@admin.delete("/samples")
def remove_samples(app: Service):
    """Clear the fictional documents. Suggested questions about them go too, unless HR wrote them."""
    with app.session_factory() as db:
        ids = list(db.scalars(select(Document.id).where(Document.source == "sample")))
    for document_id in ids:
        app.ingestion.delete_document(document_id)
    return {"removed": len(ids)}
