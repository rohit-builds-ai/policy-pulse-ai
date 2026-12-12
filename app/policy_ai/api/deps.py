"""Shared pieces for the routers: errors, the current person and role checks."""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, Response

from policy_ai.app import App, get_app
from policy_ai.db.models import Document
from policy_ai.workspace.accounts import SESSION_DAYS, Principal

SESSION_COOKIE = "pp_session"


def fail(status: int, code: str, message: str) -> HTTPException:
    """One error shape everywhere: {"error": {"code", "message"}}."""
    return HTTPException(status_code=status, detail={"error": {"code": code, "message": message}})


def current(request: Request) -> Principal:
    return request.state.principal


def require_admin(request: Request) -> Principal:
    principal = current(request)
    if not principal.is_admin:
        raise fail(403, "admin_only", "Only HR admins can do this.")
    return principal


def require_person(request: Request) -> Principal:
    """For features that belong to someone: an API token has no inbox or history."""
    principal = current(request)
    if principal.user_id is None:
        raise fail(403, "person_only", "Sign in with your own account to do this.")
    return principal


Service = Annotated[App, Depends(get_app)]
Someone = Annotated[Principal, Depends(current)]
Person = Annotated[Principal, Depends(require_person)]


def set_session(request: Request, response: Response, token: str) -> None:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=proto == "https" or get_app().settings.cookie_secure,
        path="/",
    )


def document_view(document: Document, principal: Principal) -> dict[str, Any]:
    view = {
        "id": document.id,
        "title": document.title or document.filename,
        "filename": document.filename,
        "content_type": document.content_type,
        "size_bytes": document.size_bytes,
        "page_count": document.page_count,
        "source": document.source,
        # A row's content never changes; a new version is a new row.
        "created_at": document.created_at.isoformat(),
    }
    if principal.is_admin:
        view |= {
            "chunk_count": document.chunk_count,
            "status": document.status,
            "superseded": document.superseded,
            "error_code": document.error_code,
            "error_message": document.error_message,
            "injection_flags": document.injection_flags,
            "extraction_stats": document.extraction_stats,
            "extractor_version": document.extractor_version,
            "review_on": document.review_on,
        }
    return view


def can_see(document: Document | None, principal: Principal) -> bool:
    """Employees only see documents that are in use; admins also see failed and old ones."""
    if document is None or document.deleted_at is not None:
        return False
    return principal.is_admin or (document.status == "indexed" and not document.superseded)
