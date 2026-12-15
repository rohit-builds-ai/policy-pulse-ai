"""Evaluation metrics at two levels.

* Retrieval: Recall@5, MRR, nDCG@10 over the ranked candidates.
* Answer: every case also runs the production evidence selection and answer
  composition, so abstention and correctness describe what a user would see.
"""
from __future__ import annotations

import math
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from policy_ai.core.config import Settings
from policy_ai.core.logging import get_logger
from policy_ai.core.text import everyday_synonyms
from policy_ai.generate.answer import build_answer_provider, compose_answer
from policy_ai.retrieve.vector_store import reciprocal_rank_fusion, rerank_lexical

logger = get_logger("policy_ai.eval.metrics")


@dataclass
class EvalCase:
    id: str
    question: str
    answerable: bool
    expected_evidence: list[str] = field(default_factory=list)
    key_facts: list[str] = field(default_factory=list)
    category: str = "general"
    notes: str = ""


def load_dataset(path: Path) -> list[EvalCase]:
    cases: list[EvalCase] = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            import json

            raw = json.loads(line)
            cases.append(
                EvalCase(
                    id=raw["id"],
                    question=raw["question"],
                    answerable=bool(raw.get("answerable", True)),
                    expected_evidence=list(raw.get("expected_evidence") or []),
                    key_facts=list(raw.get("key_facts") or []),
                    category=raw.get("category", "general"),
                    notes=raw.get("notes", ""),
                )
            )
    return cases


def recall_at_k(retrieved: Sequence[str], expected: Sequence[str], k: int) -> float:
    if not expected:
        return 1.0
    return len(set(retrieved[:k]).intersection(expected)) / len(expected)


def reciprocal_rank(retrieved: Sequence[str], expected: Sequence[str]) -> float:
    expected_set = set(expected)
    for rank, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in expected_set:
            return 1.0 / rank
    return 0.0


def _dcg(retrieved: Sequence[str], expected: Sequence[str], k: int) -> float:
    """Discounted cumulative gain over the first `k` hits.

    Uses the standard 2**rel - 1 style gain for binary relevance and
    log2(rank + 1) discount, so rank 1 contributes 1/log2(2) = 1 (not 0).
    """
    expected_set = set(expected)
    return sum(
        1.0 / math.log2(rank + 1)
        for rank, chunk_id in enumerate(retrieved[:k], start=1)
        if chunk_id in expected_set
    )


def ndcg_at_k(retrieved: Sequence[str], expected: Sequence[str], k: int) -> float:
    if not expected:
        return 1.0
    ideal = _dcg(list(expected), expected, k)
    if ideal == 0:
        return 0.0
    return _dcg(retrieved, expected, k) / ideal


def mean(values: Iterable[float]) -> float:
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
    return ordered[index]


@dataclass(frozen=True)
class EvalConfig:
    name: str
    use_bm25: bool
    use_dense: bool
    rerank: bool = False


CONFIGURATIONS: dict[str, EvalConfig] = {
    "bm25": EvalConfig("bm25", True, False),
    "dense": EvalConfig("dense", False, True),
    "hybrid": EvalConfig("hybrid", True, True),
    "hybrid_rerank": EvalConfig("hybrid_rerank", True, True, rerank=True),
}


def _retrieved_ids(
    retrieval,
    question: str,
    config: EvalConfig,
    settings: Settings,
    k: int = 10,
) -> list[str]:
    wording = " ".join([question, *everyday_synonyms(question)])
    bm25 = retrieval.bm25.search(wording, max(k, settings.candidate_k)) if config.use_bm25 else []
    dense = (
        retrieval._dense_search(question, max(k, settings.candidate_k), set(retrieval.documents))  # noqa: SLF001
        if config.use_dense
        else []
    )

    if config.use_bm25 and config.use_dense:
        fused = reciprocal_rank_fusion(
            [item.chunk_id for item in bm25],
            [chunk_id for chunk_id, _score in dense],
            rrf_k=settings.rrf_k,
        )
        ids = [chunk_id for chunk_id, _score in fused]
    elif config.use_bm25:
        ids = [item.chunk_id for item in bm25]
    else:
        ids = [chunk_id for chunk_id, _score in dense]

    if config.rerank and ids:
        by_id = {chunk.id: chunk for chunk in retrieval.chunks}
        passages = [
            retrieval._passage_for_chunk(by_id[chunk_id], retrieval.documents.get(by_id[chunk_id].document_id))
            for chunk_id in ids
            if chunk_id in by_id
        ]
        passages = rerank_lexical(question, passages)
        ids = [passage.chunk_id for passage in passages]
    return ids[:k]


def run_configuration(
    retrieval,
    cases: Sequence[EvalCase],
    config: EvalConfig,
    settings: Settings,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    latencies: list[float] = []

    # Score by document. Labels name documents, and counting every passage of one
    # as relevant would punish splitting documents into sensible sections.
    owner = {chunk.id: chunk.document_id for chunk in retrieval.chunks}

    def documents(ids: Sequence[str]) -> list[str]:
        return list(dict.fromkeys(owner.get(i, i) for i in ids))

    provider = build_answer_provider(settings)
    for case in cases:
        ranked = documents(_retrieved_ids(retrieval, case.question, config, settings, k=10))

        started = time.perf_counter()
        evidence = retrieval.search(
            case.question, use_bm25=config.use_bm25, use_dense=config.use_dense, rerank=config.rerank
        )
        # No fallback: a score must describe the configured model, not the quoting one.
        outcome = compose_answer(case.question, evidence.passages, settings, provider, fallback=False)
        latencies.append((time.perf_counter() - started) * 1000)

        expected = documents(case.expected_evidence)
        cited = documents([citation["chunk_id"] for citation in outcome.citations])
        rows.append(
            {
                "case_id": case.id,
                "category": case.category,
                "answerable": case.answerable,
                "retrieved": ranked,
                "expected": expected,
                "recall@5": round(recall_at_k(ranked, expected, 5), 4) if expected else None,
                "mrr": round(reciprocal_rank(ranked, expected), 4) if expected else None,
                "ndcg@10": round(ndcg_at_k(ranked, expected, 10), 4) if expected else None,
                "abstained": outcome.abstained,
                "answer": outcome.answer,
                "cited": cited,
                "citation_precision": (
                    round(len(set(cited) & set(expected)) / len(set(cited)), 4) if cited and expected else None
                ),
                "correct": is_correct(replace(case, expected_evidence=expected), outcome.answer, outcome.abstained, cited),
                "latency_ms": round(latencies[-1], 2),
            }
        )

    metrics = {"configuration": config.name, **aggregate(rows)}
    metrics.update(
        {
            "p50_latency_ms": round(percentile(latencies, 0.5), 2),
            "p95_latency_ms": round(percentile(latencies, 0.95), 2),
            "mean_latency_ms": round(mean(latencies), 2),
        }
    )
    if settings.llm_provider in {"mock", "demo"} and settings.embedding_provider == "offline":
        metrics["cost_per_query_usd"] = 0.0
        metrics["cost_note"] = "Offline mode: no paid model calls; this is not a proxy for paid-provider cost."
    else:
        metrics["cost_per_query_usd"] = None
        metrics["cost_note"] = "Not evaluated yet: paid-provider usage is not metered."
    return metrics, rows


def is_correct(case: EvalCase, answer: str, abstained: bool, cited: Sequence[str]) -> bool:
    """End-to-end correctness for one case.

    Unanswerable: the system must abstain. Answerable: it must answer, cite at
    least one expected passage, and state every labelled key fact.
    """
    if not case.answerable:
        return abstained
    if abstained or not set(cited) & set(case.expected_evidence):
        return False
    text = " ".join(answer.lower().split())
    return all(" ".join(fact.lower().split()) in text for fact in case.key_facts)


def aggregate(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    answerable = [row for row in rows if row["answerable"]]
    unanswerable = [row for row in rows if not row["answerable"]]
    labelled = [row for row in answerable if row["recall@5"] is not None]
    precisions = [row["citation_precision"] for row in rows if row["citation_precision"] is not None]
    abstained = [row for row in rows if row["abstained"]]
    true_abstentions = sum(1 for row in abstained if not row["answerable"])

    def ratio(numerator: float, denominator: int) -> float | None:
        return round(numerator / denominator, 4) if denominator else None

    return {
        "dataset_cases": len(rows),
        "recall@5": round(mean(row["recall@5"] for row in labelled), 4),
        "mrr": round(mean(row["mrr"] for row in labelled), 4),
        "ndcg@10": round(mean(row["ndcg@10"] for row in labelled), 4),
        "answer_accuracy": ratio(sum(row["correct"] for row in answerable), len(answerable)),
        "citation_precision": ratio(sum(precisions), len(precisions)),
        "abstention_precision": ratio(true_abstentions, len(abstained)),
        "abstention_recall": ratio(true_abstentions, len(unanswerable)),
        "abstained_cases": len(abstained),
        "answerable_cases": len(answerable),
        "unanswerable_cases": len(unanswerable),
    }


def summarise_by_category(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    categories: dict[str, list[dict]] = {}
    for row in rows:
        categories.setdefault(row["category"], []).append(row)
    return [
        {
            "category": category,
            "cases": len(items),
            "recall@5": (
                round(mean(row["recall@5"] for row in items if row["recall@5"] is not None), 4)
                if any(row["recall@5"] is not None for row in items)
                else None
            ),
            "correct": sum(1 for row in items if row["correct"]),
        }
        for category, items in sorted(categories.items())
    ]
