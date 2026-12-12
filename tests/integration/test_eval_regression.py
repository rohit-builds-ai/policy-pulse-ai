"""RAG regression gate: the committed evaluation sets must not get worse.

Floors sit just below the measured results (EVALUATION.md). Declining every
unanswerable question is a product promise, so that floor is exact.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from policy_ai.app import build_app
from policy_ai.core.config import Settings
from policy_ai.demo.seed import seed_docs
from policy_ai.eval.metrics import CONFIGURATIONS, load_dataset, run_configuration

DATASETS = Path(__file__).resolve().parents[2] / "eval" / "datasets"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    application = build_app(Settings(data_dir=tmp_path_factory.mktemp("eval")))
    seed_docs(application)
    return application


@pytest.mark.parametrize(("dataset", "accuracy", "recall"), [("policy_pulse_v1", 0.9, 0.65), ("near_miss_v1", 0.9, 0.75)])
def test_hybrid_quality_floor(app, dataset, accuracy, recall):
    chunks: dict[str, list[str]] = {}
    for chunk in app.retrieval.chunks:
        chunks.setdefault(app.retrieval.documents[chunk.document_id].filename, []).append(chunk.id)
    cases = load_dataset(DATASETS / f"{dataset}.jsonl")
    for case in cases:
        case.expected_evidence = [cid for name in case.expected_evidence for cid in chunks[name]]

    metrics, _rows = run_configuration(app.retrieval, cases, CONFIGURATIONS["hybrid"], app.settings)

    assert metrics["abstention_recall"] == 1.0
    assert metrics["answer_accuracy"] >= accuracy
    assert metrics["recall@5"] >= recall
