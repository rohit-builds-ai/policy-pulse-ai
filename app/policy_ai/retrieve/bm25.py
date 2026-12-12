"""In-process BM25 retriever over the chunk table.

Uses the standard Okapi BM25 idf (Lucene/Anserini form) with an explicit
non-negative floor. The third-party `rank-bm25` package applies the ATIRE idf
log(N - n + 0.5) - log(n + 0.5) and, with its epsilon floor derived from a
negative average idf, can yield exactly zero for terms that appear in more than
half the corpus -- which silently disabled lexical retrieval in the app. This
implementation keeps the behaviour predictable and observable.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from policy_ai.core.text import STOPWORDS, stem

_TOKEN = re.compile(r"[a-z0-9][a-z0-9'\-]*")


def _tokenize(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN.findall(text.lower()) if len(t) > 1 and t not in STOPWORDS]


def idf(corpus_size: int, doc_freq: int) -> float:
    """Standard BM25 idf, floored at zero so an ubiquitous term stays neutral."""
    return max(0.0, math.log(1 + (corpus_size - doc_freq + 0.5) / (doc_freq + 0.5)))


@dataclass(frozen=True)
class ScoredChunk:
    chunk_id: str
    document_id: str
    score: float


class BM25Retriever:
    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._chunk_ids: list[str] = []
        self._doc_ids: list[str] = []
        self._documents: list[list[str]] = []
        self._doc_freqs: list[Counter[str]] = []
        self._idf: dict[str, float] = {}
        self._avgdl = 0.0

    def rebuild(self, chunks: list[dict]) -> None:
        """chunks: dicts with id, document_id and content."""
        self._chunk_ids = [str(c["id"]) for c in chunks]
        self._doc_ids = [str(c["document_id"]) for c in chunks]
        self._documents = [_tokenize(str(c["content"])) for c in chunks]
        self._doc_freqs = [Counter(tokens) for tokens in self._documents]
        corpus_size = len(self._documents)
        doc_freq: dict[str, int] = {}
        for freqs in self._doc_freqs:
            for token in freqs:
                doc_freq[token] = doc_freq.get(token, 0) + 1
        self._idf = {token: idf(corpus_size, n) for token, n in doc_freq.items()}
        lengths = [len(tokens) for tokens in self._documents]
        self._avgdl = sum(lengths) / len(lengths) if lengths else 0.0

    def __len__(self) -> int:
        return len(self._chunk_ids)

    def get_scores(self, query: str) -> list[float]:
        if not self._chunk_ids or self._avgdl == 0:
            return [0.0] * len(self._chunk_ids)
        query_terms = [t for t in _tokenize(query) if t in self._idf]
        if not query_terms:
            return [0.0] * len(self._chunk_ids)
        scores = [0.0] * len(self._documents)
        for term in query_terms:
            term_idf = self._idf[term]
            for doc_index, tokens in enumerate(self._documents):
                freq = self._doc_freqs[doc_index].get(term, 0)
                if freq == 0:
                    continue
                length = len(tokens)
                denominator = freq + self.k1 * (1 - self.b + self.b * length / self._avgdl)
                scores[doc_index] += term_idf * (freq * (self.k1 + 1)) / denominator
        return scores

    def search(self, query: str, top_k: int) -> list[ScoredChunk]:
        if not self._chunk_ids:
            return []
        scores = self.get_scores(query)
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [
            ScoredChunk(chunk_id=self._chunk_ids[i], document_id=self._doc_ids[i], score=float(scores[i]))
            for i in order
            if scores[i] > 0
        ]
