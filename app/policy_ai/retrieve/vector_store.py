"""Retrieval abstractions: dense search, hybrid fusion, reranking and a store interface."""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

from policy_ai.core.text import tokenize


@dataclass(frozen=True)
class Passage:
    chunk_id: str
    document_id: str
    content: str
    page: int | None
    section: str | None
    filename: str
    score: float = 0.0
    title: str = ""


@dataclass
class RetrievalResult:
    passages: list[Passage]
    fusion: str
    candidates_bm25: int
    candidates_dense: int
    degraded: bool = False
    degraded_reason: str | None = None
    rerank: str | None = None
    scores: dict[str, float] = field(default_factory=dict)


class VectorStore(Protocol):
    name: str

    def upsert(self, points: list[dict]) -> None: ...

    def search(self, vector: Sequence[float], limit: int, filter_doc_ids: set[str] | None = None) -> list[tuple[str, float]]: ...

    def delete_document(self, document_id: str) -> None: ...

    def clear(self) -> None: ...

    def count(self) -> int: ...


def reciprocal_rank_fusion(
    ranked_a: Sequence[str], ranked_b: Sequence[str], rrf_k: int = 60, weight_a: float = 1.0, weight_b: float = 1.0
) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for rank, chunk_id in enumerate(ranked_a, start=1):
        scores[chunk_id] = scores.get(chunk_id, 0.0) + weight_a / (rrf_k + rank)
    for rank, chunk_id in enumerate(ranked_b, start=1):
        scores[chunk_id] = scores.get(chunk_id, 0.0) + weight_b / (rrf_k + rank)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)


_QUESTION_STOP = set(tokenize("what is the policy for"))

def lexical_overlap_score(query: str, passage: str) -> float:
    """Cheap overlap rerank used when no cross-encoder is configured."""
    q = {t for t in tokenize(query) if len(t) > 2}
    if not q:
        return 0.0
    p = {t for t in tokenize(passage) if len(t) > 2}
    return len(q & p) / len(q)


def rerank_lexical(query: str, passages: Sequence[Passage]) -> list[Passage]:
    return sorted(passages, key=lambda p: lexical_overlap_score(query, p.content), reverse=True)


_TOKEN_RE = re.compile(r"[a-z0-9]+")


def normalize_for_match(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())
