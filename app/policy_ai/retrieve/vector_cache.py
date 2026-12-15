"""Remember remote embeddings in the database (ADR-030).

The search index lives in memory and is rebuilt whenever the API starts. On a
free host that sleeps, that is many times a day; without this cache every start
would send every policy to the embedding model again and use up its free quota.
"""
from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from policy_ai.core.logging import get_logger
from policy_ai.db.models import EmbeddingCache

logger = get_logger("policy_ai.retrieve.cache")

# How many questions to keep in memory; each is also in the database.
_MEMORY_LIMIT = 2000


class VectorCache:
    def __init__(self, session_factory: Callable[[], Session], model: str) -> None:
        self.session_factory = session_factory
        self.model = model
        self._memory: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _key(self, text: str) -> str:
        return hashlib.sha256(f"{self.model}\n{text}".encode()).hexdigest()

    def get_many(self, texts: Sequence[str]) -> dict[str, list[float]]:
        found = {text: self._memory[text] for text in texts if text in self._memory}
        wanted = {self._key(text): text for text in texts if text not in found}
        if wanted:
            try:
                with self.session_factory() as session:
                    keys = list(wanted)
                    for start in range(0, len(keys), 500):
                        rows = session.execute(
                            select(EmbeddingCache.key, EmbeddingCache.vector).where(
                                EmbeddingCache.key.in_(keys[start : start + 500])
                            )
                        )
                        for key, vector in rows:
                            found[wanted[key]] = vector
            except Exception as exc:  # noqa: BLE001 - a cache miss only costs a model call
                logger.warning("embedding_cache_read_failed", extra={"error": type(exc).__name__})
        self._remember(found)
        return found

    def put_many(self, vectors: dict[str, list[float]]) -> None:
        if not vectors:
            return
        self._remember(vectors)
        try:
            with self.session_factory() as session:
                present = set(
                    session.scalars(
                        select(EmbeddingCache.key).where(EmbeddingCache.key.in_([self._key(t) for t in vectors]))
                    )
                )
                for text, vector in vectors.items():
                    key = self._key(text)
                    if key not in present:
                        session.add(EmbeddingCache(key=key, model=self.model, vector=list(vector)))
                session.commit()
        except Exception as exc:  # noqa: BLE001 - another worker may have stored the same text
            logger.warning("embedding_cache_write_failed", extra={"error": type(exc).__name__})

    def _remember(self, vectors: dict[str, list[float]]) -> None:
        with self._lock:
            if len(self._memory) + len(vectors) > _MEMORY_LIMIT:
                self._memory.clear()
            self._memory.update(vectors)
