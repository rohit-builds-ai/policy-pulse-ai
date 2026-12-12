"""The built-in quality test. It runs on its own fictional documents, never the customer's."""
from __future__ import annotations

import json
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from policy_ai.api.deps import Service, fail, require_admin
from policy_ai.core.config import Settings
from policy_ai.core.logging import get_logger
from policy_ai.db.models import Base, EvalCaseResult, EvalRun, new_id
from policy_ai.demo.seed import demo_corpus
from policy_ai.eval.metrics import (
    CONFIGURATIONS,
    load_dataset,
    run_configuration,
    summarise_by_category,
)
from policy_ai.ingest.service import IngestionService
from policy_ai.retrieve.bm25 import BM25Retriever
from policy_ai.retrieve.embeddings import get_embedder
from policy_ai.retrieve.qdrant_store import LocalVectorStore
from policy_ai.retrieve.service import RetrievalService

logger = get_logger("policy_ai.api.evaluation")
admin = APIRouter(prefix="/api/eval", dependencies=[Depends(require_admin)])


class EvalRunIn(BaseModel):
    configurations: list[str] | None = None


@contextmanager
def isolated_retrieval(settings: Settings) -> Iterator[RetrievalService]:
    """A throwaway in-memory copy of the test documents, with the live search settings."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    try:
        with tempfile.TemporaryDirectory(prefix="policy-pulse-eval-") as folder:
            Base.metadata.create_all(engine)
            own = settings.model_copy(update={"data_dir": Path(folder)})
            store = LocalVectorStore(get_embedder(settings).dim)
            retrieval = RetrievalService(settings=own, bm25=BM25Retriever(), vector_store=store)
            ingestion = IngestionService(own, sessionmaker(engine, expire_on_commit=False), retrieval, store)
            for name, data in demo_corpus():
                ingestion.ingest(name, data)
            yield retrieval
    finally:
        engine.dispose()


def _dataset(settings: Settings) -> Path:
    path = Path(settings.eval_dataset_path)
    # Relative to the working directory, else to the repository root.
    for candidate in (path, Path(__file__).resolve().parents[3] / path):
        if candidate.exists():
            return candidate
    raise fail(404, "dataset_missing", "The test questions were not found on the server.")


def _run_view(run: EvalRun) -> dict[str, Any]:
    return {
        "id": run.id,
        "dataset_version": run.dataset_version,
        "configuration": run.configuration,
        "status": run.status,
        "case_count": run.case_count,
        "metrics": run.metrics,
        "error": run.error,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }


@admin.post("/runs", status_code=202)
def start_run(app: Service, payload: EvalRunIn | None = None):
    names = (payload.configurations if payload else None) or list(CONFIGURATIONS)
    unknown = [name for name in names if name not in CONFIGURATIONS]
    if unknown:
        raise fail(422, "unknown_configuration", f"Unknown configuration: {unknown[0]}")
    dataset = _dataset(app.settings)
    cases = load_dataset(dataset)
    run = EvalRun(
        id=new_id(), dataset_version=dataset.stem, configuration=",".join(names), status="running", case_count=len(cases)
    )
    with app.session_factory() as db:
        db.add(run)
        db.commit()

    summary: list[dict[str, Any]] = []
    results: list[EvalCaseResult] = []
    questions = {case.id: case.question for case in cases}
    try:
        with isolated_retrieval(app.settings) as retrieval:
            # The labels name documents; search works on passages.
            passages: dict[str, list[str]] = {}
            for chunk in retrieval.chunks:
                passages.setdefault(retrieval.documents[chunk.document_id].filename, []).append(chunk.id)
            for case in cases:
                case.expected_evidence = [i for ref in case.expected_evidence for i in passages.get(ref, [ref])]
            for name in names:
                metrics, rows = run_configuration(retrieval, cases, CONFIGURATIONS[name], app.settings)
                summary.append({**metrics, "configuration": name, "by_category": summarise_by_category(rows)})
                for row in rows:
                    notes = {key: row[key] for key in ("answer", "answerable", "recall@5")}
                    results.append(
                        EvalCaseResult(
                            run_id=run.id,
                            case_id=row["case_id"],
                            question=questions[row["case_id"]],
                            expected_evidence=row["expected"],
                            retrieved_ids=row["retrieved"],
                            abstained=row["abstained"],
                            correct=row["correct"],
                            latency_ms=int(row["latency_ms"]),
                            notes=json.dumps({"configuration": name, **notes}),
                        )
                    )
    except Exception as exc:  # noqa: BLE001
        logger.warning("eval_run_failed", extra={"error": type(exc).__name__})
        run.status, run.error = "failed", "The test did not finish."
    else:
        run.status = "completed"
        run.metrics = {"summary": {row["configuration"]: row for row in summary}, "by_configuration": summary}
    run.completed_at = datetime.now(UTC)
    with app.session_factory() as db:
        db.merge(run)
        db.add_all(results if run.status == "completed" else [])
        db.commit()
    if run.status == "failed":
        raise fail(500, "eval_failed", "The test did not finish.")
    return {"id": run.id, "status": run.status, "configurations": summary}


@admin.get("/runs")
def list_runs(app: Service, limit: int = Query(default=20, ge=1, le=100)):
    with app.session_factory() as db:
        runs = db.scalars(select(EvalRun).order_by(EvalRun.created_at.desc()).limit(limit)).all()
    return {"items": [_run_view(run) for run in runs]}


@admin.get("/runs/{run_id}")
def get_run(run_id: str, app: Service):
    with app.session_factory() as db:
        run = db.get(EvalRun, run_id)
    if run is None:
        raise fail(404, "not_found", "Run not found.")
    return _run_view(run)


@admin.get("/runs/{run_id}/cases")
def get_run_cases(run_id: str, app: Service):
    with app.session_factory() as db:
        if db.get(EvalRun, run_id) is None:
            raise fail(404, "not_found", "Run not found.")
        rows = db.scalars(
            select(EvalCaseResult).where(EvalCaseResult.run_id == run_id).order_by(EvalCaseResult.case_id)
        ).all()
    return {
        "items": [
            {
                "case_id": row.case_id,
                "question": row.question,
                "expected_evidence": row.expected_evidence,
                "retrieved_ids": row.retrieved_ids,
                "abstained": row.abstained,
                "correct": row.correct,
                "latency_ms": row.latency_ms,
                **(json.loads(row.notes) if row.notes else {}),
            }
            for row in rows
        ]
    }
