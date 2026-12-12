"""Qdrant-backed vector store with a deterministic local fallback.

Qdrant is the primary store per the architecture. When it is unreachable and
LOCAL_VECTOR_FALLBACK is enabled, the app reports `backend: "local-fallback"` so
results are never mistaken for Qdrant-backed retrieval.
"""
from __future__ import annotations

import socket
import uuid
from collections.abc import Sequence
from typing import Any
from urllib.parse import urlsplit

import numpy as np
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchAny,
    MatchValue,
    PointStruct,
    VectorParams,
)

from policy_ai.core.config import Settings
from policy_ai.core.logging import get_logger

logger = get_logger("policy_ai.retrieve.qdrant")

DEFAULT_QDRANT_URL = "http://localhost:6333"


def _check_reachable(url: str) -> None:
    """Fail fast when nothing listens, instead of several slow client attempts."""
    parts = urlsplit(url)
    host = parts.hostname or "localhost"
    port = parts.port or 6333  # the Qdrant client's own default
    local = host in {"localhost", "127.0.0.1", "::1"}
    # An unused local port can take seconds to be refused on Windows.
    address = "127.0.0.1" if host == "localhost" else host
    socket.create_connection((address, port), timeout=0.3 if local else 5).close()


def _point_id(chunk_id: str) -> str:
    """Qdrant point ids must be unsigned ints or UUIDs.

    Chunk ids are uuid4 hex strings, so they map losslessly onto a canonical
    UUID. Anything else is mapped deterministically with uuid5 so arbitrary
    string ids still work. The original chunk id always travels in the payload
    and is what ``search`` returns (Qdrant echoes ids back in hyphenated form,
    which would never match the hex chunk ids used everywhere else).
    """
    try:
        return str(uuid.UUID(hex=chunk_id))
    except ValueError:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"policy-pulse:{chunk_id}"))


class QdrantStore:
    name = "qdrant"

    def __init__(self, settings: Settings, dim: int, client: Any | None = None) -> None:
        self.dim = dim
        self.collection = settings.qdrant_collection
        if client is None:
            from qdrant_client import QdrantClient

            url = settings.qdrant_url
            if settings.qdrant_cluster_endpoint and url == DEFAULT_QDRANT_URL:
                url = settings.qdrant_cluster_endpoint
            _check_reachable(url)
            client = QdrantClient(url=url, api_key=settings.qdrant_api_key or None, timeout=5)
        self._client = client
        self._ensure_collection(dim)

    def _ensure_collection(self, dim: int) -> None:
        if self._client.collection_exists(self.collection):
            info = self._client.get_collection(self.collection)
            vectors = info.config.params.vectors
            existing_dim = getattr(vectors, "size", None)
            if existing_dim is not None and existing_dim != dim:
                # An embedder change (e.g. offline -> openai) changes the width;
                # stale vectors of another width cannot be queried, so rebuild.
                logger.warning(
                    "qdrant_collection_dim_mismatch_recreating",
                    extra={"collection": self.collection, "expected": dim, "found": existing_dim},
                )
                self._client.delete_collection(self.collection)
            else:
                return
        self._client.create_collection(
            self.collection,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )
        logger.info("qdrant_collection_created", extra={"collection": self.collection})

    def upsert(self, points: list[dict]) -> None:
        if not points:
            return
        structs = [
            PointStruct(
                id=_point_id(p["id"]),
                vector=list(p["vector"]),
                payload={**p["payload"], "chunk_id": p["id"]},
            )
            for p in points
        ]
        self._client.upsert(self.collection, points=structs, wait=True)

    def search(
        self, vector: Sequence[float], limit: int, filter_doc_ids: set[str] | None = None
    ) -> list[tuple[str, float]]:
        query_filter = None
        if filter_doc_ids:
            query_filter = Filter(
                must=[FieldCondition(key="document_id", match=MatchAny(any=sorted(filter_doc_ids)))]
            )
        result = self._client.query_points(
            self.collection,
            query=list(vector),
            limit=limit,
            query_filter=query_filter,
            with_payload=["chunk_id"],
        )
        hits: list[tuple[str, float]] = []
        for point in result.points:
            payload = point.payload or {}
            hits.append((str(payload.get("chunk_id", point.id)), float(point.score)))
        return hits

    def delete_document(self, document_id: str) -> None:
        self._client.delete(
            self.collection,
            points_selector=FilterSelector(
                filter=Filter(
                    must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
                )
            ),
            wait=True,
        )

    def clear(self) -> None:
        """Drop every vector (used by the explicit demo reset)."""
        self._client.delete_collection(self.collection)
        self._ensure_collection(self.dim)

    def count(self) -> int:
        try:
            return int(self._client.count(self.collection, exact=True).count)
        except Exception:  # pragma: no cover - network dependent
            return -1


class LocalVectorStore:
    """Cosine search in memory, used when Qdrant is not reachable. Not persistent."""

    name = "local-fallback"

    def __init__(self, dim: int) -> None:
        self.dim = dim
        self._vectors: dict[str, np.ndarray] = {}  # unit length
        self._payloads: dict[str, dict] = {}
        # (ids, matrix), built on first search after a change. Readers take one
        # reference, so a concurrent write cannot mix two versions.
        self._index: tuple[list[str], np.ndarray] | None = None

    def upsert(self, points: list[dict]) -> None:
        for point in points:
            if len(point["vector"]) != self.dim:
                raise ValueError(f"expected {self.dim} dimensions, got {len(point['vector'])}")
            self._vectors[point["id"]] = _unit(point["vector"])
            self._payloads[point["id"]] = point["payload"]
        self._index = None

    def search(
        self, vector: Sequence[float], limit: int, filter_doc_ids: set[str] | None = None
    ) -> list[tuple[str, float]]:
        index = self._index
        if index is None:
            vectors = dict(self._vectors)
            matrix = np.array(list(vectors.values())).reshape(len(vectors), self.dim)
            index = self._index = (list(vectors), matrix)
        ids, matrix = index
        scores = matrix @ _unit(vector)
        hits: list[tuple[str, float]] = []
        for row in np.argsort(-scores, kind="stable"):
            if len(hits) == limit:
                break
            chunk_id = ids[row]
            if not filter_doc_ids or self._payloads.get(chunk_id, {}).get("document_id") in filter_doc_ids:
                hits.append((chunk_id, float(scores[row])))
        return hits

    def delete_document(self, document_id: str) -> None:
        for chunk_id, payload in list(self._payloads.items()):
            if payload.get("document_id") == document_id:
                self._vectors.pop(chunk_id, None)
                self._payloads.pop(chunk_id, None)
        self._index = None

    def clear(self) -> None:
        self._vectors.clear()
        self._payloads.clear()
        self._index = None

    def count(self) -> int:
        return len(self._vectors)


def _unit(vector: Sequence[float]) -> np.ndarray:
    array = np.asarray(vector, dtype=np.float64)
    norm = float(np.linalg.norm(array))
    return array / norm if norm else array


def create_store(settings: Settings, dim: int) -> QdrantStore | LocalVectorStore:
    try:
        store = QdrantStore(settings, dim)
        logger.info("vector_store_ready", extra={"backend": store.name})
        return store
    except Exception as exc:
        if not settings.local_vector_fallback:
            raise
        logger.warning(
            "vector_store_unavailable_using_fallback",
            extra={"error": type(exc).__name__},
        )
        return LocalVectorStore(dim)
