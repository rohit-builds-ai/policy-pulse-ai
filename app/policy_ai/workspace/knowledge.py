"""The loop that improves answers: what people ask, what was missing, what HR replied."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update

from policy_ai.core.text import subject_terms
from policy_ai.db.models import Citation, Document, Feedback, HrRequest, QueryRecord, User

# Deliberately broad: a false match only adds a pointer to a person.
_SENSITIVE = re.compile(
    r"harass|assault|\brape|molest|bully|bullied|discriminat|racis|sexis|retaliat|whistle|suicid|self.?harm"
    r"|kill myself|hurt myself|domestic (abuse|violence)|\babus(e|ed|ive)\b|threaten|unsafe at work|addict",
    re.I,
)


def is_sensitive(text: str) -> bool:
    return bool(_SENSITIVE.search(text))


def _gap_key(question: str) -> str:
    return " ".join(sorted(subject_terms(question))) or question.strip().lower()


class KnowledgeService:
    def __init__(self, session_factory, ingestion) -> None:
        self.session_factory = session_factory
        self.ingestion = ingestion

    # ------------------------------------------------------ published answers
    def publish(self, question: str, answer: str) -> Document:
        """Make an HR-written answer searchable, and close the gap it fills."""
        question = " ".join(question.split()).rstrip("?. ") + "?"
        body = "\n".join(line.strip() for line in answer.splitlines() if line.strip())
        document = self.ingestion.add_answer(question, f"{question}\n{body}\n")
        self.close_gap(question)
        return document

    def close_gap(self, question: str) -> None:
        key = _gap_key(question)
        with self.session_factory() as db:
            rows = db.execute(select(QueryRecord.id, QueryRecord.question).where(QueryRecord.abstained)).all()
            ids = [row.id for row in rows if _gap_key(row.question) == key]
            db.execute(update(QueryRecord).where(QueryRecord.id.in_(ids)).values(gap_closed=True))
            db.commit()

    # --------------------------------------------------------------- requests
    def send_request(self, user_id: str, question: str, note: str | None) -> HrRequest:
        request = HrRequest(user_id=user_id, question=question.strip(), note=(note or "").strip() or None)
        with self.session_factory() as db:
            db.add(request)
            db.commit()
        return request

    def requests(self, user_id: str | None = None) -> list[tuple[HrRequest, User]]:
        """Waiting ones first, longest wait at the top, then the latest replies."""
        query = select(HrRequest, User).join(User, User.id == HrRequest.user_id)
        if user_id:
            query = query.where(HrRequest.user_id == user_id)
        with self.session_factory() as db:
            rows = [(row[0], row[1]) for row in db.execute(query.order_by(HrRequest.created_at)).all()]
        waiting = [r for r in rows if r[0].replied_at is None]
        answered = sorted((r for r in rows if r[0].replied_at), key=lambda r: str(r[0].replied_at), reverse=True)
        return waiting + answered

    def reply(self, request_id: str, reply: str, replied_by: str) -> HrRequest | None:
        with self.session_factory() as db:
            request = db.get(HrRequest, request_id)
            if request is None:
                return None
            request.reply, request.replied_by = reply.strip(), replied_by
            request.replied_at, request.seen_at = datetime.now(UTC), None
            db.commit()
        return request

    def mark_seen(self, user_id: str) -> None:
        with self.session_factory() as db:
            db.execute(
                update(HrRequest)
                .where(HrRequest.user_id == user_id, HrRequest.replied_at.is_not(None), HrRequest.seen_at.is_(None))
                .values(seen_at=datetime.now(UTC))
            )
            db.commit()

    def counts(self, user_id: str | None) -> dict[str, int]:
        total = select(func.count()).select_from(HrRequest)
        with self.session_factory() as db:
            waiting = db.scalar(total.where(HrRequest.replied_at.is_(None)))
            unread = db.scalar(
                total.where(HrRequest.user_id == user_id, HrRequest.replied_at.is_not(None), HrRequest.seen_at.is_(None))
            )
        return {"waiting": waiting or 0, "unread": unread or 0}

    # --------------------------------------------------------------- insights
    def insights(self, days: int) -> dict[str, Any]:
        """Totals and gaps for HR. Never includes who asked, or sensitive questions."""
        since = datetime.now(UTC) - timedelta(days=days)
        with self.session_factory() as db:
            recent = select(QueryRecord).where(QueryRecord.created_at >= since).order_by(QueryRecord.created_at)
            rows = {q.id: q for q in db.scalars(recent) if not q.sensitive}
            ratings = [f for f in db.scalars(select(Feedback).where(Feedback.created_at >= since)) if f.query_id in rows]
            cited = {(c[0], c[1]) for c in db.execute(select(Citation.query_id, Citation.document_id)) if c[0] in rows}
            documents = {d.id: d for d in db.scalars(select(Document).where(Document.deleted_at.is_(None)))}
            waiting = db.scalar(select(func.count()).select_from(HrRequest).where(HrRequest.replied_at.is_(None)))

        by_day: dict[str, dict[str, int]] = defaultdict(lambda: {"answered": 0, "declined": 0})
        gaps: dict[str, list[QueryRecord]] = defaultdict(list)
        for q in rows.values():
            by_day[q.created_at.date().isoformat()]["declined" if q.abstained else "answered"] += 1
            # A provider outage is not a hole in the policies.
            if q.abstained and not q.gap_closed and not (q.reason or "").startswith("llm_"):
                gaps[_gap_key(q.question)].append(q)
        today = datetime.now(UTC).date()
        dates = [(today - timedelta(days=d)).isoformat() for d in range(days - 1, -1, -1)]
        usage = Counter(document_id for _, document_id in cited)
        soon = (today + timedelta(days=30)).isoformat()
        unhelpful = [f for f in ratings if f.rating == "thumbs_down"]

        def title(document: Document) -> str:
            return document.title or document.filename

        return {
            "days": days,
            "questions": len(rows),
            "answered": sum(not q.abstained for q in rows.values()),
            "helpful": len(ratings) - len(unhelpful),
            "unhelpful": len(unhelpful),
            "waiting": waiting or 0,
            "series": [{"date": d, **by_day.get(d, {"answered": 0, "declined": 0})} for d in dates],
            "gaps": [
                {"question": items[-1].question, "count": len(items), "last_asked": items[-1].created_at.isoformat()}
                for items in sorted(gaps.values(), key=lambda g: (len(g), str(g[-1].created_at)), reverse=True)[:20]
            ],
            "complaints": [
                {"question": rows[f.query_id].question, "answer": rows[f.query_id].answer, "comment": f.comment}
                for f in reversed(unhelpful[-10:])
            ],
            "top_documents": [
                {"id": i, "title": title(documents[i]), "count": n} for i, n in usage.most_common() if i in documents
            ][:5],
            "review_due": [
                {"id": d.id, "title": title(d), "review_on": d.review_on}
                for d in sorted(documents.values(), key=lambda d: d.review_on or "")
                if d.review_on and d.review_on <= soon
            ],
        }
