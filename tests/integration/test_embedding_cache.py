"""Remote embeddings are stored, so a restart sends nothing again (ADR-030).

A free embedding quota must survive a host that sleeps and restarts many times
a day, and search must keep working on keywords when the quota runs out.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from policy_ai.app import build_app
from policy_ai.core.config import Settings
from policy_ai.demo.content import BENEFITS_TEXT, HANDBOOK_TEXT

DIMS = 8


class _Model:
    """A local stand-in for an OpenAI-compatible /embeddings endpoint."""

    def __init__(self) -> None:
        self.texts_seen = 0
        self.failing = False
        self.last_body: dict = {}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                outer.last_body = body
                if outer.failing:
                    self.send_response(429)
                    self.end_headers()
                    return
                outer.texts_seen += len(body["input"])
                vectors = [[float(len(t) % 7 + 1), float("leave" in t.lower()), *[0.5] * (DIMS - 2)] for t in body["input"]]
                payload = json.dumps({"data": [{"index": i, "embedding": v} for i, v in enumerate(vectors)]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"


@pytest.fixture
def model():
    m = _Model()
    yield m
    m.server.shutdown()


def _app(tmp_path, model, **extra):
    return build_app(
        Settings(
            data_dir=tmp_path / "data",
            qdrant_url="http://127.0.0.1:1",
            embedding_provider="openai",
            embedding_api_key="test-key",
            embedding_model="gemini-embedding-2",
            embedding_base_url=model.url,
            embedding_dimensions=DIMS,
            llm_max_retries=0,
            **({"embedding_retry_s": 0} | extra),
        )
    )


def test_a_restart_sends_no_policy_text_again(tmp_path, model):
    first = _app(tmp_path, model)
    first.ingestion.ingest("handbook.txt", HANDBOOK_TEXT.encode())
    first.suggestions.wait()
    assert model.texts_seen > 0
    assert model.last_body["dimensions"] == DIMS

    sent = model.texts_seen
    again = _app(tmp_path, model)
    again.suggestions.wait()
    assert model.texts_seen == sent  # passages and the suggestion checks all came from the database
    assert again.retrieval.search("How do I request annual leave?").passages


def test_a_question_asked_twice_is_embedded_once(tmp_path, model):
    app = _app(tmp_path, model)
    app.ingestion.ingest("handbook.txt", HANDBOOK_TEXT.encode())
    app.suggestions.wait()
    app.retrieval.search("Can I work from home on Fridays?")
    sent = model.texts_seen
    app.retrieval.search("Can I work from home on Fridays?")
    assert model.texts_seen == sent


def test_search_keeps_working_on_keywords_when_the_quota_runs_out(tmp_path, model):
    app = _app(tmp_path, model)
    app.suggestions.wait()
    model.failing = True
    result = app.ingestion.ingest("benefits_guide.txt", BENEFITS_TEXT.encode())
    assert result.document.status == "indexed"  # an upload never fails because of the model
    found = app.retrieval.search("When does family medical coverage start?")
    assert found.passages and found.degraded_reason == "vector_search_unavailable"

    model.failing = False
    app.ingestion._reload_index()  # noqa: SLF001 - the next rebuild fills in what was missed
    assert model.texts_seen > 0
    assert app.retrieval.search("When does family medical coverage start?").degraded_reason is None


def test_passages_refused_by_a_per_minute_limit_are_embedded_later(tmp_path, model):
    import time

    app = _app(tmp_path, model, embedding_retry_s=0.2, embedding_retry_limit=20)
    app.suggestions.wait()
    model.failing = True
    app.ingestion.ingest("benefits_guide.txt", BENEFITS_TEXT.encode())
    time.sleep(0.5)  # a refused retry schedules the next one
    model.failing = False
    deadline = time.time() + 10
    while time.time() < deadline:
        if app.retrieval.search("When does family medical coverage start?").degraded_reason is None:
            break
        time.sleep(0.2)
    assert app.retrieval.search("When does family medical coverage start?").degraded_reason is None
