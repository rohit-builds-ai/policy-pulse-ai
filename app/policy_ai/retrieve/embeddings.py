"""Deterministic offline embeddings: hashed TF-IDF, L2-normalised.

This exists so the product is demonstrable without credentials. It is a lexical
retrieval signal, not a semantic embedding model; every response labels it as such.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from collections.abc import Sequence

from policy_ai.core.http import post_json
from policy_ai.core.text import STOPWORDS

DIM = 2048
N_BYTES = DIM * 8  # 16 KB keyed hash state is overkill; 64-bit ints are plenty


def _hash_token(token: str) -> int:
    return int.from_bytes(hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest(), "big")


def _features(text: str) -> list[str]:
    cleaned = re.sub(r"[^a-z0-9\s']", " ", text.lower())
    tokens = [t for t in cleaned.split() if t and t not in STOPWORDS and len(t) > 1]
    features = list(tokens)
    features.extend(f"{a}_{b}" for a, b in zip(tokens, tokens[1:], strict=False))
    return features


class OfflineEmbedder:
    """Deterministic bag-of-n-grams embeddings; stable across runs and processes."""

    name = "offline-tfidf-v1"
    dim = DIM

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        # Fit document frequencies over the batch so cosine scores are comparable.
        df: Counter[str] = Counter()
        per_doc: list[list[str]] = []
        for text in texts:
            feats = _features(text)
            per_doc.append(feats)
            df.update(set(feats))
        n = max(1, len(texts))
        idf = {term: math.log((1 + n) / (1 + df[term])) + 1.0 for term in df}

        vectors: list[list[float]] = []
        for feats in per_doc:
            weights: Counter[str] = Counter(feats)
            vector = [0.0] * DIM
            for term, count in weights.items():
                digest = _hash_token(term)
                index = digest % DIM
                # sign-stable hashing keeps the vector sparse without collisions being visible
                vector[index] += count * idf.get(term, 1.0) * (1 if (digest >> 63) == 0 else -1)
            norm = math.sqrt(sum(v * v for v in vector)) or 1.0
            vectors.append([v / norm for v in vector])
        return vectors


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    return dot


class OpenAIEmbedder:
    """OpenAI-compatible text embeddings (HTTP, no hard dependency on the SDK).

    Select this via ``EMBEDDING_PROVIDER=openai`` (or any OpenAI-compatible
    base URL). If no API key/endpoint is configured it raises so callers can
    detect misconfiguration rather than silently mixing backends.

    ``dim`` is set from the model's known width when known, else falls back to
    ``settings.embedding_dim``; the vector store is sized from the embedder.
    """

    name = "openai-embeddings"

    KNOWN_DIMS = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-adapter-001": 512,
        "text-embedding-ada-002": 1536,
    }

    def __init__(self, api_key: str, model: str, base_url: str = "", timeout_s: float = 30.0,
                 max_retries: int = 2, default_dim: int = 0, dimensions: int = 0) -> None:
        if not api_key:
            raise ValueError("EMBEDDING_API_KEY is required for EMBEDDING_PROVIDER=openai")
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/") or "https://api.openai.com/v1"
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        # Routers such as OpenRouter name models "openai/text-embedding-3-small".
        self.dim = self.KNOWN_DIMS.get(model.rsplit("/", 1)[-1], default_dim)
        self.dimensions = dimensions
        if dimensions:
            self.dim = dimensions

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        data = post_json(
            f"{self.base_url}/embeddings",
            {"model": self.model, "input": list(texts)}
            | ({"dimensions": self.dimensions} if self.dimensions else {}),
            api_key=self.api_key,
            timeout_s=self.timeout_s,
            max_retries=self.max_retries,
        )
        # The API returns items in request order, but sort defensively by index.
        order = sorted(range(len(data["data"])), key=lambda i: data["data"][i].get("index", i))
        vectors = [data["data"][i]["embedding"] for i in order]
        if not self.dim:
            self.dim = len(vectors[0])
        return vectors


def get_embedder(settings) -> OfflineEmbedder | OpenAIEmbedder:
    """Return the configured embedder, or the offline one when not configured."""
    provider = (getattr(settings, "embedding_provider", "offline") or "offline").lower()
    if provider in {"openai", "openai-compatible", "http"}:
        return OpenAIEmbedder(
            api_key=getattr(settings, "embedding_api_key", "") or "",
            model=getattr(settings, "embedding_model", "text-embedding-3-small"),
            base_url=getattr(settings, "embedding_base_url", "") or "",
            timeout_s=float(getattr(settings, "llm_timeout_s", 30.0) or 30.0),
            max_retries=int(getattr(settings, "llm_max_retries", 2)),
            default_dim=int(getattr(settings, "embedding_dim", 0) or 0),
            dimensions=int(getattr(settings, "embedding_dimensions", 0) or 0),
        )
    from policy_ai.retrieve.embeddings import OfflineEmbedder

    return OfflineEmbedder()
