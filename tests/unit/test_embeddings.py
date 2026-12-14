"""Tests for the embeddings providers: offline determinism, OpenAI selection, HTTP path."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from policy_ai.core.config import Settings
from policy_ai.retrieve.embeddings import (
    OfflineEmbedder,
    OpenAIEmbedder,
    cosine,
    get_embedder,
)


def test_offline_embedder_is_deterministic():
    e1 = OfflineEmbedder()
    e2 = OfflineEmbedder()
    v1 = e1.embed(["the quick brown fox", "lazy dog sleeps"])
    v2 = e2.embed(["the quick brown fox", "lazy dog sleeps"])
    assert v1 == v2
    assert len(v1) == 2
    # L2-normalised
    import math

    for vec in v1:
        assert math.isclose(math.sqrt(sum(x * x for x in vec)), 1.0, rel_tol=1e-6)


def test_offline_cosine_ordering_similar_first():
    e = OfflineEmbedder()
    vecs = e.embed(["parental leave policy", "parental leave eligibility", "weather in paris"])
    # The two leave-policy texts should be closer than either is to the weather text.
    assert cosine(vecs[0], vecs[1]) > cosine(vecs[0], vecs[2])


def test_get_embedder_default_is_offline():
    e = get_embedder(Settings())
    assert isinstance(e, OfflineEmbedder)


def test_get_embedder_openai_with_key():
    e = get_embedder(
        Settings(
            embedding_provider="openai",
            embedding_api_key="sk-test",
            embedding_model="text-embedding-3-small",
        )
    )
    assert isinstance(e, OpenAIEmbedder)
    assert e.dim == 1536  # known width for text-embedding-3-small


def test_router_model_names_keep_their_known_width():
    e = get_embedder(
        Settings(
            embedding_provider="openai",
            embedding_api_key="sk-test",
            embedding_model="openai/text-embedding-3-small",
            embedding_base_url="https://openrouter.ai/api/v1",
        )
    )
    assert e.dim == 1536
    assert e.base_url == "https://openrouter.ai/api/v1"


def test_get_embedder_openai_without_key_raises():
    with pytest.raises(ValueError):
        get_embedder(Settings(embedding_provider="openai", embedding_api_key=""))


class _FakeEmbeddingsHandler(BaseHTTPRequestHandler):
    """Minimal /v1/embeddings stub returning fixed-width vectors."""

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))
        inputs = body["input"]
        vectors = [[float(len(t)), 1.0, 0.0] for t in inputs]
        # Deliberately scramble the array order but keep each item's true `index`,
        # so the client must sort by index to restore input order.
        scrambled = [
            {"object": "embedding", "index": i, "embedding": v} for i, v in reversed(list(enumerate(vectors)))
        ]
        payload = json.dumps({"data": scrambled}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # silence test output
        pass


@pytest.fixture
def mock_embeddings_server():
    server = HTTPServer(("127.0.0.1", 0), _FakeEmbeddingsHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()


def test_openai_embedder_http_path_and_ordering(mock_embeddings_server):
    emb = OpenAIEmbedder(
        api_key="fake",
        model="unknown-model",  # triggers runtime dim from response
        base_url=mock_embeddings_server,
        timeout_s=5,
    )
    vectors = emb.embed(["alpha beta", "gamma delta epsilon", "zeta"])
    assert len(vectors) == 3
    assert all(len(v) == 3 for v in vectors)
    # Input order preserved despite scrambled API response
    assert vectors[0] == pytest.approx([10.0, 1.0, 0.0])  # len("alpha beta")=10
    assert vectors[2] == pytest.approx([4.0, 1.0, 0.0])  # len("zeta")=4