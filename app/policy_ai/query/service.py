"""End-to-end query orchestration: retrieve, compose answer, persist, return."""
from __future__ import annotations

import math
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from policy_ai.core.config import Settings
from policy_ai.core.logging import get_logger
from policy_ai.db.models import Chunk, Citation, Document, EvalRun, Feedback, QueryRecord
from policy_ai.generate.answer import AnswerOutcome, compose_answer
from policy_ai.retrieve.vector_store import Passage
from policy_ai.workspace.knowledge import is_sensitive

logger = get_logger("policy_ai.query.service")


def _percentile(values: list[int], pct: int) -> int | None:
    """Nearest-rank percentile; None when there is no data (never a made-up 0)."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


class QueryService:
    def __init__(self, settings: Settings, session_factory, retrieval) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.retrieval = retrieval
        self._purged_on = datetime.now(UTC).date()

    def ask(self, question: str, top_k: int | None = None, user_id: str | None = None) -> dict[str, Any]:
        if datetime.now(UTC).date() != self._purged_on:
            self.purge_expired()  # so retention also works on a server that never restarts
        started = time.perf_counter()
        question = (question or "").strip()
        if not question:
            raise ValueError("question_required")
        if len(question) > self.settings.max_query_chars:
            raise ValueError("question_too_long")

        retrieval_result = self.retrieval.search(question, top_k=top_k)
        passages = self._to_passages(retrieval_result)

        if not passages:
            outcome = AnswerOutcome(answer="", abstained=True, reason="no_results", citations=[])
        else:
            outcome = compose_answer(question, passages, self.settings)

        latency_ms = int((time.perf_counter() - started) * 1000)
        record = QueryRecord(
            question=question,
            user_id=user_id,
            sensitive=is_sensitive(question),
            answer=outcome.answer,
            abstained=outcome.abstained,
            reason=outcome.reason,
            mode="demo" if self.settings.demo_mode else "live",
            latency_ms=latency_ms,
            retrieval={
                "fusion": retrieval_result.fusion,
                "candidates_bm25": retrieval_result.candidates_bm25,
                "candidates_dense": retrieval_result.candidates_dense,
                "degraded": retrieval_result.degraded,
                "degraded_reason": retrieval_result.degraded_reason,
                "rerank": retrieval_result.rerank,
                "scores": retrieval_result.scores,
                "embedding_backend": self.retrieval.embedding_backend(),
                "evidence_count": len(passages),
                "searched_documents": sum(1 for d in self.retrieval.documents.values() if d.status == "indexed" and not d.superseded),
                "generator": self.settings.llm_provider,
                # Pointers only (no text): what came closest when abstaining.
                "top_matches": [
                    {"chunk_id": p.chunk_id, "title": p.title, "filename": p.filename, "page": p.page, "section": p.section}
                    for p in passages[:3]
                ]
                if outcome.abstained
                else [],
            },
        )
        with self.session_factory() as session:
            session.add(record)
            session.commit()
            session.refresh(record)
            for citation in outcome.citations:
                session.add(
                    Citation(
                        query_id=record.id,
                        chunk_id=citation["chunk_id"],
                        position=citation["position"],
                        score=citation["score"],
                        excerpt=citation["excerpt"],
                        document_id=citation["document_id"],
                    )
                )
            session.commit()
            session.refresh(record)
            return self._view(session, record)

    def preview(self, question: str, settings: Settings | None = None) -> dict[str, Any]:
        """The answer an employee would get, without adding to anyone's history or HR's overview.

        A model failure is reported rather than covered by quoting, so setup can tell
        the admin the model is not responding.
        """
        passages = self._to_passages(self.retrieval.search(question))
        outcome = compose_answer(question, passages, settings or self.settings, fallback=False)
        cited = outcome.citations[0]["document_id"] if outcome.citations else None
        document = self.retrieval.documents.get(cited)
        return {
            "answered": not outcome.abstained,
            "answer": outcome.answer,
            "reason": outcome.reason,
            "title": (document.title or document.filename) if document else None,
        }

    def _view(self, session: Session, record: QueryRecord) -> dict[str, Any]:
        return {
            "query_id": record.id,
            "question": record.question,
            "answer": record.answer,
            "abstained": record.abstained,
            "reason": record.reason,
            "sensitive": bool(record.sensitive),
            "citations": self._load_citations(session, record.id),
            "retrieval": record.retrieval,
            "mode": record.mode,
            "latency_ms": record.latency_ms,
            "created_at": record.created_at.isoformat(),
        }

    def _to_passages(self, result) -> list[Passage]:
        passages = []
        for _index, item in enumerate(result.passages, start=1):
            if item.score < self.settings.min_rrf_score:
                continue
            passages.append(
                Passage(
                    chunk_id=item.chunk_id,
                    document_id=item.document_id,
                    content=item.content,
                    page=item.page,
                    section=item.section,
                    filename=item.filename,
                    score=item.score,
                    title=item.title,
                )
            )
        return passages

    def _load_citations(self, session: Session, query_id: str) -> list[dict]:
        rows = session.execute(
            select(Citation).where(Citation.query_id == query_id).order_by(Citation.position)
        ).scalars().all()
        result = []
        for row in rows:
            document = session.get(Document, row.document_id) if row.document_id else None
            # Resolve page/section from the chunk so citations carry location
            # metadata (FR-02). A chunk deleted with its document leaves the
            # stored excerpt but no location.
            chunk = session.get(Chunk, row.chunk_id)
            result.append(
                {
                    "position": row.position,
                    "chunk_id": row.chunk_id,
                    "document_id": row.document_id,
                    "filename": document.filename if document else "",
                    "title": (document.title or document.filename) if document else "Deleted document",
                    "source": document.source if document else None,
                    "updated_at": document.created_at.isoformat() if document else None,
                    "page": chunk.page if chunk else None,
                    "section": chunk.section if chunk else None,
                    "excerpt": row.excerpt,
                    "score": row.score,
                }
            )
        return result

    def owner(self, query_id: str) -> tuple[bool, str | None]:
        """Whether the question exists, and who asked it."""
        with self.session_factory() as session:
            record = session.get(QueryRecord, query_id)
            return record is not None, record.user_id if record else None

    def get(self, query_id: str) -> dict | None:
        with self.session_factory() as session:
            record = session.get(QueryRecord, query_id)
            return self._view(session, record) if record else None

    def history(self, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
        with self.session_factory() as session:
            records = session.scalars(
                select(QueryRecord)
                .where(QueryRecord.user_id == user_id)
                .order_by(QueryRecord.created_at.desc())
                .limit(limit)
            ).all()
        return [
            {
                "query_id": r.id,
                "question": r.question,
                "answer": r.answer,
                "abstained": r.abstained,
                "created_at": r.created_at.isoformat(),
            }
            for r in records
        ]

    def delete(self, query_id: str) -> None:
        with self.session_factory() as session:
            session.query(Citation).filter(Citation.query_id == query_id).delete()
            session.query(Feedback).filter(Feedback.query_id == query_id).delete()
            session.query(QueryRecord).filter(QueryRecord.id == query_id).delete()
            session.commit()

    def purge_expired(self) -> int:
        """Delete queries (and their citations/feedback) older than RETENTION_DAYS.

        Returns the number of queries removed. ``retention_days <= 0`` keeps
        everything. Documents are never purged by age, only by explicit delete.
        """
        self._purged_on = datetime.now(UTC).date()
        days = self.settings.retention_days
        if days <= 0:
            return 0
        cutoff = datetime.now(UTC) - timedelta(days=days)
        with self.session_factory() as session:
            expired = [
                row[0] for row in session.query(QueryRecord.id).filter(QueryRecord.created_at < cutoff).all()
            ]
            if expired:
                session.query(Citation).filter(Citation.query_id.in_(expired)).delete(synchronize_session=False)
                session.query(Feedback).filter(Feedback.query_id.in_(expired)).delete(synchronize_session=False)
                session.query(QueryRecord).filter(QueryRecord.id.in_(expired)).delete(synchronize_session=False)
                session.commit()
        if expired:
            logger.info("retention_purge", extra={"queries_removed": len(expired), "retention_days": days})
        return len(expired)

    def clear_history(self) -> None:
        with self.session_factory() as session:
            for model in (Citation, Feedback, QueryRecord):
                session.query(model).delete()
            session.commit()

    def stats(self) -> dict[str, Any]:
        with self.session_factory() as session:
            queries = session.query(QueryRecord).count()
            abstained = session.query(QueryRecord).filter(QueryRecord.abstained.is_(True)).count()
            feedback = session.query(Feedback).count()
            runs = session.query(EvalRun).count()
            recent = [
                row[0]
                for row in session.query(QueryRecord.latency_ms)
                .order_by(QueryRecord.created_at.desc())
                .limit(500)
                .all()
            ]
        return {
            "latency_p50_ms": _percentile(recent, 50),
            "latency_p95_ms": _percentile(recent, 95),
            "queries": queries,
            "abstained": abstained,
            "feedback": feedback,
            "eval_runs": runs,
            "embedding_backend": self.retrieval.embedding_backend(),
        }
