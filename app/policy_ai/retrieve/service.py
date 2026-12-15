"""Hybrid retrieval: BM25 + dense, RRF fusion, optional reranking, evidence selection."""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field

from policy_ai.core.config import Settings
from policy_ai.core.logging import get_logger
from policy_ai.core.text import everyday_synonyms
from policy_ai.db.models import Chunk, Document
from policy_ai.retrieve.bm25 import BM25Retriever
from policy_ai.retrieve.vector_cache import VectorCache
from policy_ai.retrieve.vector_store import (
    Passage,
    RetrievalResult,
    VectorStore,
    reciprocal_rank_fusion,
    rerank_lexical,
)

logger = get_logger("policy_ai.retrieve")

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return {t for t in _NON_ALNUM.split(text.lower()) if len(t) > 1}


@dataclass
class RetrievalService:
    settings: Settings
    bm25: BM25Retriever
    vector_store: VectorStore
    chunks: list[Chunk] = field(default_factory=list)
    documents: dict[str, Document] = field(default_factory=dict)
    # Remote embeddings kept in the database; None for the offline embedder.
    cache: VectorCache | None = None
    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False)
    _top_up: threading.Timer | None = field(default=None, repr=False)
    _top_up_attempts: int = field(default=0, repr=False)

    def rebuild(self, chunks: list[Chunk], documents: dict[str, Document]) -> None:
        with self._lock:
            self._rebuild(chunks, documents)

    def _rebuild(self, chunks: list[Chunk], documents: dict[str, Document]) -> None:
        self.chunks = list(chunks)
        self.documents = documents
        self._top_up_attempts = 0
        self.bm25.rebuild(
            [
                {
                    "id": chunk.id,
                    "document_id": chunk.document_id,
                    "content": chunk.content,
                }
                for chunk in self.chunks
            ]
        )
        self._sync_vectors()

    def _sync_vectors(self) -> None:
        vectors = self._embed_chunks()
        if any(vector is None for vector in vectors):
            self._schedule_top_up()
        points = []
        for chunk, vector in zip(self.chunks, vectors, strict=True):
            if vector is None:  # the model could not embed it yet; keyword search still finds it
                continue
            document = self.documents.get(chunk.document_id)
            points.append(
                {
                    # Use the chunk's string id as the vector key so dense
                    # results are directly comparable to BM25/eval chunk ids.
                    # (Previously an int was used, so dense returned ids that
                    # never matched the string chunk ids the eval scores against.)
                    "id": chunk.id,
                    "vector": vector,
                    "payload": {
                        "chunk_id": chunk.id,
                        "document_id": chunk.document_id,
                        "filename": document.filename if document else "",
                        "page": chunk.page,
                        "section": chunk.section,
                        "chunk_index": chunk.chunk_index,
                    },
                }
            )
        self.vector_store.upsert(points)

    def _schedule_top_up(self) -> None:
        """Embed what the model refused later: free plans limit texts per minute,
        so a large upload is embedded over several minutes, not all at once."""
        delay = self.settings.embedding_retry_s
        if delay <= 0 or self._top_up_attempts >= self.settings.embedding_retry_limit:
            return
        if self._top_up is not None and self._top_up.is_alive():
            return
        self._top_up_attempts += 1
        self._top_up = threading.Timer(delay, self._run_top_up)
        self._top_up.daemon = True
        self._top_up.start()

    def _run_top_up(self) -> None:
        try:
            with self._lock:
                self._top_up = None  # this run is ending: let it schedule the next one
                self._sync_vectors()
        except Exception as exc:  # noqa: BLE001 - background work must not crash the API
            logger.warning("embedding_top_up_failed", extra={"error": type(exc).__name__})

    def _embed_chunks(self) -> list[list[float] | None]:
        """Embed all chunks, reusing vectors for text seen before.

        The offline embedder fits document frequencies over the whole batch, so
        it must always see every chunk. Remote models embed each text
        independently, so their vectors are kept in the database and only new
        text is sent. If the model fails part-way (a free quota ran out), the
        rest stay unembedded until the next rebuild: keyword search still covers
        them.
        """
        embedder = self._embedder()
        contents = [chunk.content for chunk in self.chunks]
        if embedder.name == "offline-tfidf-v1":
            return embedder.embed(contents)
        unique = list(dict.fromkeys(contents))
        known = self.cache.get_many(unique) if self.cache else {}
        missing = [text for text in unique if text not in known]
        for start in range(0, len(missing), 64):
            batch = missing[start : start + 64]
            try:
                fresh = dict(zip(batch, embedder.embed(batch), strict=True))
            except Exception as exc:  # noqa: BLE001 - search degrades to keywords for these
                logger.warning(
                    "embedding_failed", extra={"error": type(exc).__name__, "unembedded": len(missing) - start}
                )
                break
            known.update(fresh)
            if self.cache:
                self.cache.put_many(fresh)
        return [known.get(text) for text in contents]

    def search(
        self,
        question: str,
        top_k: int | None = None,
        candidate_k: int | None = None,
        *,
        use_bm25: bool = True,
        use_dense: bool = True,
        rerank: bool | None = None,
    ) -> RetrievalResult:
        """Retrieve evidence. The channel flags exist so evaluation ablations run
        the exact production path instead of a parallel implementation."""
        rerank = self.settings.rerank_enabled if rerank is None else rerank
        top_k = top_k or self.settings.top_k
        candidate_k = candidate_k or self.settings.candidate_k
        active_document_ids = {
            doc_id for doc_id, doc in self.documents.items() if doc.status == "indexed" and not doc.superseded
        }

        # Semantic models already know that PTO means annual leave; word matching does not.
        wording = " ".join([question, *everyday_synonyms(question)])
        bm25_hits = self.bm25.search(wording, candidate_k) if use_bm25 else []
        dense_hits: list[tuple[str, float]] = []
        dense_error: str | None = None
        if use_dense and active_document_ids:
            try:
                dense_hits = self._dense_search(question, candidate_k, active_document_ids)
            except Exception as exc:  # noqa: BLE001 - keyword search still works; say so
                dense_error = "vector_search_unavailable"
                logger.warning("dense_search_failed", extra={"error": type(exc).__name__})

        bm25_ranked = [hit.chunk_id for hit in bm25_hits]
        dense_ranked = [chunk_id for chunk_id, _score in dense_hits]
        fused = reciprocal_rank_fusion(
            bm25_ranked,
            dense_ranked,
            rrf_k=self.settings.rrf_k,
            weight_a=1.0,
            weight_b=1.0 if dense_hits else 0.0,
        )

        by_id = {chunk.id: chunk for chunk in self.chunks}
        passages: list[Passage] = []
        for chunk_id, rrf_score in fused[: max(top_k * 3, candidate_k)]:
            chunk = by_id.get(chunk_id)
            if chunk is None or chunk.document_id not in active_document_ids:
                continue
            document = self.documents.get(chunk.document_id)
            if document is None:
                continue
            passages.append(
                Passage(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    content=chunk.content,
                    page=chunk.page,
                    section=chunk.section,
                    filename=document.filename,
                    title=document.title or document.filename,
                    score=round(rrf_score, 8),
                )
            )

        passages.sort(key=lambda p: p.score, reverse=True)
        rerank_mode = None
        if rerank:
            # Stable sort: ties keep fusion order.
            passages = rerank_lexical(question, passages)
            rerank_mode = "lexical"

        # Evidence selection: per-document cap, context budget, minimum score floor.
        selected: list[Passage] = []
        per_doc: dict[str, int] = {}
        context_used = 0
        for passage in passages:
            if len(selected) >= top_k:
                break
            if passage.score < self.settings.min_rrf_score:
                continue
            if per_doc.get(passage.document_id, 0) >= self.settings.max_per_doc:
                continue
            if context_used + len(passage.content) > self.settings.max_context_chars and selected:
                continue
            selected.append(passage)
            per_doc[passage.document_id] = per_doc.get(passage.document_id, 0) + 1
            context_used += len(passage.content)
        # The cap keeps one document from crowding out the others. When no other
        # document is in the running (a company with a single handbook), it would
        # only starve the answer, so fill the free places in rank order.
        if len(selected) < top_k and len(per_doc) == 1:
            chosen = {passage.chunk_id for passage in selected}
            for passage in passages:
                if len(selected) >= top_k:
                    break
                if passage.chunk_id in chosen or passage.score < self.settings.min_rrf_score:
                    continue
                if context_used + len(passage.content) > self.settings.max_context_chars:
                    continue
                selected.append(passage)
                context_used += len(passage.content)
            selected.sort(key=lambda p: p.score, reverse=True)

        return RetrievalResult(
            passages=selected,
            fusion="rrf",
            candidates_bm25=len(bm25_ranked),
            candidates_dense=len(dense_ranked),
            degraded=dense_error is not None,
            degraded_reason=dense_error,
            rerank=rerank_mode,
            scores={passage.chunk_id: passage.score for passage in selected},
        )

    def _dense_search(
        self, question: str, limit: int, active_document_ids: set[str]
    ) -> list[tuple[str, float]]:
        embedder = self._embedder()
        cached = self.cache.get_many([question]).get(question) if self.cache else None
        vector = cached or embedder.embed([question])[0]
        if self.cache and not cached:
            self.cache.put_many({question: vector})
        results = self.vector_store.search(vector, limit, active_document_ids)
        return results

    def _passage_for_chunk(self, chunk, document) -> Passage:
        """Build a passage from stored chunks (used by evaluation and source views)."""
        return Passage(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            content=chunk.content,
            page=chunk.page,
            section=chunk.section,
            filename=document.filename if document else "",
            score=0.0,
        )

    def _embedder(self):
        if not hasattr(self, "_embedder_instance"):
            from policy_ai.retrieve.embeddings import get_embedder

            self._embedder_instance = get_embedder(self.settings)
        return self._embedder_instance

    def embedding_backend(self) -> str:
        # Instantiate (or return) the real embedder so the reported backend is
        # never a stale default; this also makes /health accurate pre-first-query.
        return self._embedder().name
