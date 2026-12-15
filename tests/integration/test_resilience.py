"""Provider and dependency failure behaviour."""
from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from policy_ai.api.main import create_app
from policy_ai.app import build_app
from policy_ai.core import http as http_module
from policy_ai.core.config import Settings
from policy_ai.demo.content import HANDBOOK_TEXT
from policy_ai.demo.seed import seed_docs

AUTH = {"Authorization": "Bearer t"}


def _transport(monkeypatch, statuses):
    calls = []

    def handler(request):
        status = statuses[min(len(calls), len(statuses) - 1)]
        calls.append(status)
        return httpx.Response(status, json={"ok": True})

    real = httpx.Client
    monkeypatch.setattr(http_module.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(http_module.time, "sleep", lambda _s: None)
    return calls


def _post():
    return http_module.post_json("https://x.test", {}, api_key="k", timeout_s=1, max_retries=2)


def test_transient_errors_are_retried(monkeypatch):
    calls = _transport(monkeypatch, [503, 429, 200])
    assert _post() == {"ok": True}
    assert calls == [503, 429, 200]


def _limited(monkeypatch, retry_after: str, then: int = 200):
    calls, slept = [], []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after": retry_after}, json={})
        return httpx.Response(then, json={"ok": True})

    real = httpx.Client
    monkeypatch.setattr(http_module.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(http_module.time, "sleep", slept.append)
    return calls, slept


def test_a_per_minute_limit_waits_as_long_as_asked(monkeypatch):
    # Groq's free plan answers 429 with Retry-After; a sub-second retry would fail again.
    calls, slept = _limited(monkeypatch, "4")
    assert _post() == {"ok": True}
    assert len(calls) == 2 and 4 <= slept[0] <= 4.5


def test_a_long_wait_is_not_made(monkeypatch):
    calls, slept = _limited(monkeypatch, "60", then=429)
    with pytest.raises(httpx.HTTPStatusError):
        _post()
    assert all(s < 10 for s in slept)


def test_retries_are_bounded(monkeypatch):
    calls = _transport(monkeypatch, [503])
    with pytest.raises(httpx.HTTPStatusError):
        _post()
    assert len(calls) == 3


def test_bad_credentials_are_not_retried(monkeypatch):
    calls = _transport(monkeypatch, [401])
    with pytest.raises(httpx.HTTPStatusError):
        _post()
    assert len(calls) == 1


def test_vector_outage_degrades_to_keyword_search(tmp_path, monkeypatch):
    app = build_app(Settings(data_dir=tmp_path))
    seed_docs(app)
    monkeypatch.setattr(app.vector_store, "search", lambda *a, **k: (_ for _ in ()).throw(ConnectionError()))
    result = app.queries.ask("How many weeks of parental leave do I get?")
    assert "16 weeks" in result["answer"]
    assert result["retrieval"]["degraded"] is True
    assert result["retrieval"]["candidates_dense"] == 0


def _fail_indexing(monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("indexing failed")

    monkeypatch.setattr("policy_ai.ingest.service.chunk_blocks", boom)


def test_repeated_failed_upload_keeps_one_row(tmp_path, monkeypatch):
    app = build_app(Settings(data_dir=tmp_path))
    _fail_indexing(monkeypatch)
    for _ in range(3):
        with pytest.raises(RuntimeError):
            app.ingestion.ingest("handbook.txt", HANDBOOK_TEXT.encode())
    assert app.index_stats()["documents"] == 1


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(data_dir=tmp_path, access_token="t"))) as http:
        yield http


def test_failed_filter_and_error_shape(client, monkeypatch):
    rejected = client.post("/api/documents", files={"file": ("s.txt", b"too short", "text/plain")}, headers=AUTH)
    assert rejected.status_code == 422
    assert "characters of text were found" in rejected.json()["error"]["message"]
    _fail_indexing(monkeypatch)
    client.post("/api/documents", files={"file": ("h.txt", HANDBOOK_TEXT.encode(), "text/plain")}, headers=AUTH)
    listing = client.get("/api/documents?status=failed", headers=AUTH).json()
    assert listing["total"] == 1
    assert client.get("/api/documents?status=indexed", headers=AUTH).json()["total"] == 0
    assert client.post("/api/queries", json={}, headers=AUTH).json()["error"]["code"] == "invalid_request"


def test_reset_restores_the_demo_corpus_and_clears_history(client):
    client.post("/api/queries", json={"question": "annual leave"}, headers=AUTH)
    assert client.post("/api/admin/reset-demo", json={"confirm": "reset-demo"}, headers=AUTH).status_code == 200
    stats = client.get("/api/stats", headers=AUTH).json()
    assert (stats["documents"], stats["queries"]) == (6, 0)


def test_feedback_is_one_verdict_per_answer(client):
    query_id = client.post("/api/queries", json={"question": "annual leave"}, headers=AUTH).json()["query_id"]
    for rating in ("thumbs_up", "thumbs_down"):
        client.post("/api/feedback", json={"query_id": query_id, "rating": rating}, headers=AUTH)
    assert client.get("/api/stats", headers=AUTH).json()["feedback"] == 1
