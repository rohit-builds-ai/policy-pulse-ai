"""Asking, history, feedback, and the hand-off to HR."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from policy_ai.api.deps import Person, Service, Someone, fail, require_admin
from policy_ai.app import App
from policy_ai.core.config import get_settings
from policy_ai.core.logging import get_logger
from policy_ai.db.models import Feedback, HrRequest, User
from policy_ai.ingest.validation import ValidationError
from policy_ai.workspace.accounts import Principal

logger = get_logger("policy_ai.api.questions")
signed_in = APIRouter(prefix="/api")
admin = APIRouter(prefix="/api", dependencies=[Depends(require_admin)])

_MAX_QUESTION = get_settings().max_query_chars


class QueryIn(BaseModel):
    question: str = Field(min_length=1, max_length=_MAX_QUESTION)
    top_k: int | None = Field(default=None, ge=1, le=10)


class FeedbackIn(BaseModel):
    query_id: str
    rating: str = Field(pattern="^(thumbs_up|thumbs_down)$")
    comment: str | None = Field(default=None, max_length=2000)


class RequestIn(BaseModel):
    question: str = Field(min_length=3, max_length=_MAX_QUESTION, pattern=r"\S")
    note: str | None = Field(default=None, max_length=4000)


class AnswerIn(BaseModel):
    question: str = Field(min_length=3, max_length=300, pattern=r"\S")
    answer: str = Field(min_length=3, max_length=4000, pattern=r"\S")


class ReplyIn(BaseModel):
    reply: str = Field(min_length=1, max_length=4000, pattern=r"\S")
    # The wording everyone may see, edited by HR. Nothing is published without it.
    publish: AnswerIn | None = None


class GapIn(BaseModel):
    question: str = Field(min_length=1, max_length=_MAX_QUESTION)


def _own(app: App, principal: Principal, query_id: str) -> None:
    """Questions are private to whoever asked them. Admins get no exception."""
    exists, owner = app.queries.owner(query_id)
    if not exists or owner != principal.user_id:
        raise fail(404, "not_found", "Question not found.")


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _request_view(request: HrRequest, sender: User | None = None) -> dict[str, Any]:
    view: dict[str, Any] = {
        "id": request.id,
        "question": request.question,
        "note": request.note,
        "reply": request.reply,
        "replied_by": request.replied_by,
        "created_at": _iso(request.created_at),
        "replied_at": _iso(request.replied_at),
        "unread": request.replied_at is not None and request.seen_at is None,
    }
    if sender is not None:
        view["from"] = {"name": sender.name, "email": sender.email}
    return view


def _publish(app: App, answer: AnswerIn) -> str:
    try:
        return app.knowledge.publish(answer.question, answer.answer).id
    except ValidationError as exc:
        raise fail(exc.status_code, exc.code, exc.message) from None


# ---------------------------------------------------------------- questions
@signed_in.post("/queries")
def ask(payload: QueryIn, app: Service, principal: Someone):
    try:
        return app.queries.ask(payload.question, top_k=payload.top_k, user_id=principal.user_id)
    except ValueError as exc:
        raise fail(422, str(exc), str(exc)) from None
    except Exception as exc:  # noqa: BLE001
        logger.warning("query_failed", extra={"error": type(exc).__name__})
        raise fail(503, "query_failed", "The question could not be answered right now.") from None


@signed_in.get("/queries")
def history(app: Service, person: Person, limit: int = Query(default=50, ge=1, le=200)):
    return {"items": app.queries.history(person.user_id or "", limit)}


@signed_in.get("/queries/{query_id}")
def get_query(query_id: str, app: Service, principal: Someone):
    _own(app, principal, query_id)
    return app.queries.get(query_id)


@signed_in.delete("/queries/{query_id}", status_code=204)
def delete_query(query_id: str, app: Service, principal: Someone):
    _own(app, principal, query_id)
    app.queries.delete(query_id)


@signed_in.post("/feedback", status_code=201)
def create_feedback(payload: FeedbackIn, app: Service, principal: Someone):
    _own(app, principal, payload.query_id)
    with app.session_factory() as db:
        # One verdict per answer: changing your mind or adding a comment updates it.
        feedback = db.scalars(select(Feedback).where(Feedback.query_id == payload.query_id)).first()
        if feedback is None:
            feedback = Feedback(query_id=payload.query_id)
        feedback.rating = payload.rating
        feedback.comment = payload.comment
        db.add(feedback)
        db.commit()
    return {"id": feedback.id, "query_id": feedback.query_id, "rating": feedback.rating, "comment": feedback.comment}


# ------------------------------------------------------------- requests to HR
@signed_in.post("/requests", status_code=201)
def send_request(payload: RequestIn, app: Service, person: Person):
    return _request_view(app.knowledge.send_request(person.user_id or "", payload.question, payload.note))


@signed_in.get("/requests")
def my_requests(app: Service, person: Person):
    return {"items": [_request_view(request) for request, _ in app.knowledge.requests(person.user_id)]}


@signed_in.post("/requests/seen")
def mark_seen(app: Service, person: Person):
    app.knowledge.mark_seen(person.user_id or "")
    return {"ok": True}


# -------------------------------------------------------------------- admin
@admin.get("/inbox")
def inbox(app: Service):
    return {"items": [_request_view(request, sender) for request, sender in app.knowledge.requests()]}


@admin.post("/inbox/{request_id}/reply")
def reply(request_id: str, payload: ReplyIn, app: Service, principal: Someone):
    request = app.knowledge.reply(request_id, payload.reply, principal.name)
    if request is None:
        raise fail(404, "not_found", "Request not found.")
    published = _publish(app, payload.publish) if payload.publish else None
    return {**_request_view(request), "published_document": published}


@admin.post("/answers", status_code=201)
def write_answer(payload: AnswerIn, app: Service):
    return {"document_id": _publish(app, payload)}


@admin.post("/gaps/dismiss")
def dismiss_gap(payload: GapIn, app: Service):
    app.knowledge.close_gap(payload.question)
    return {"ok": True}


@admin.get("/insights")
def insights(app: Service, days: int = Query(default=30, ge=7, le=90)):
    return app.knowledge.insights(days)
