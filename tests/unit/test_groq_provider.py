"""Tests for the Groq (OpenAI-compatible) generative answer provider.

Covers provider construction/prompt building, a mocked successful API call that
yields a grounded answer with valid citations, rejection/abstention on
hallucinated or missing markers, missing-key fail-closed behavior, and the
build_answer_provider wiring. No network is required: the HTTP client is
exercised against a tiny local mock server.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from policy_ai.core.config import Settings
from policy_ai.generate.answer import (
    AnswerAbstained,
    GroqAnswerProvider,
    build_answer_provider,
    compose_answer,
)
from policy_ai.retrieve.vector_store import Passage


def _passage(chunk_id: str, filename: str, content: str, section: str | None = None) -> Passage:
    return Passage(
        chunk_id=chunk_id,
        document_id="doc-1",
        content=content,
        page=1,
        section=section,
        filename=filename,
        score=0.9,
    )


@pytest.fixture
def passages():
    return [
        _passage("c1", "leave_policy.pdf", "Eligible employees receive 16 weeks of parental leave.", "Leave"),
        _passage("c2", "benefits_guide.txt", "Family medical coverage starts on the first of the month.", "Benefits"),
    ]


@pytest.fixture
def settings(tmp_path):
    return Settings(
        demo_mode=True,
        data_dir=tmp_path / "data",
        llm_provider="groq",
        llm_api_key="test-key",
        llm_model="openai/gpt-oss-120b",
        llm_base_url="",  # default Groq endpoint; overridden by the mock server
        llm_timeout_s=5.0,
    )


class _MockGroq:
    """Context manager: stand up a local OpenAI-compatible /chat/completions server."""

    def __init__(self, response_content: str, status: int = 200):
        self.response_content = response_content
        self.status = status
        self.received: dict = {}
        server = HTTPServer(("127.0.0.1", 0), self._make_handler())
        self.port = server.server_address[1]
        self._server = server
        self._thread = threading.Thread(target=server.serve_forever, daemon=True)

    def _make_handler(self):
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                n = int(self.headers.get("Content-Length", 0))
                outer.received = json.loads(self.rfile.read(n))
                body = json.dumps(
                    {
                        "choices": [
                            {"message": {"content": outer.response_content}},
                        ]
                    }
                ).encode()
                self.send_response(outer.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        return Handler

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._server.shutdown()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1"


def _provider_with(settings: Settings, base_url: str) -> GroqAnswerProvider:
    settings.llm_base_url = base_url
    return GroqAnswerProvider(settings)


def test_build_messages_contains_context_and_question(settings, passages):
    provider = _provider_with(settings, "http://x/v1")
    msgs = provider._build_messages("How many weeks?", passages)
    assert msgs[0]["role"] == "system"
    user = msgs[1]["content"]
    assert "[1] (leave_policy.pdf" in user
    assert "16 weeks of parental leave" in user
    assert "How many weeks?" in user
    assert "citation marker" in msgs[0]["content"].lower()


def test_grounded_answer_keeps_prose_and_real_excerpt(settings, passages):
    llm_out = (
        "Eligible employees receive 16 weeks of parental leave [1]. "
        "Family coverage starts on the first of the month [2]."
    )
    with _MockGroq(llm_out) as mock:
        provider = _provider_with(settings, mock.base_url)
        outcome = compose_answer("How many weeks and coverage?", passages, settings, provider)
    assert not outcome.abstained
    assert "16 weeks" in outcome.answer
    # The answer keeps the model prose with valid markers.
    assert "[1]" in outcome.answer and "[2]" in outcome.answer
    # Citation excerpts are the real passage text, not invented text.
    by_pos = {c["position"]: c for c in outcome.citations}
    assert "16 weeks of parental leave" in by_pos[1]["excerpt"]
    assert "first of the month" in by_pos[2]["excerpt"]
    assert {c["filename"] for c in outcome.citations} == {"leave_policy.pdf", "benefits_guide.txt"}


def test_hallucinated_marker_is_rejected(settings, passages):
    # Model cites a passage number that doesn't exist (only 2 passages).
    llm_out = "Employees get 16 weeks [1] and a bonus [9]."
    with _MockGroq(llm_out) as mock:
        provider = _provider_with(settings, mock.base_url)
        outcome = compose_answer("What are the benefits?", passages, settings, provider)
    # [9] is invalid -> the whole draft is rejected as generation_rejected (abstain).
    assert outcome.abstained
    assert outcome.reason == "generation_rejected"


def test_answer_without_citations_abstains(settings, passages):
    with _MockGroq("Employees get generous leave.") as mock:
        provider = _provider_with(settings, mock.base_url)
        outcome = compose_answer("What is the leave?", passages, settings, provider)
    assert outcome.abstained
    assert outcome.reason == "insufficient_evidence"


def test_lack_of_information_abstains(settings, passages):
    with _MockGroq("I don't have enough information in the approved documents to answer that.") as mock:
        provider = _provider_with(settings, mock.base_url)
        outcome = compose_answer("What is the CEO salary?", passages, settings, provider)
    assert outcome.abstained
    assert outcome.reason == "insufficient_evidence"


def test_missing_api_key_fails_closed(tmp_path, passages):
    settings = Settings(
        demo_mode=True,
        data_dir=tmp_path / "data",
        llm_provider="groq",
        llm_api_key="",
        llm_base_url="http://x/v1",
    )
    provider = GroqAnswerProvider(settings)
    with pytest.raises(AnswerAbstained) as exc:
        provider.generate("q?", passages)
    assert exc.value.reason == "llm_not_configured"


def test_http_error_abstains_without_fallback(settings, passages):
    with _MockGroq("boom", status=500) as mock:
        provider = _provider_with(settings, mock.base_url)
        outcome = compose_answer("q?", passages, settings, provider, fallback=False)
    assert outcome.abstained
    assert outcome.reason == "llm_request_failed"


def test_model_out_of_free_requests_falls_back_to_quoting(settings, passages):
    settings.llm_max_retries = 0
    with _MockGroq("rate limited", status=429) as mock:
        provider = _provider_with(settings, mock.base_url)
        outcome = compose_answer("How many weeks of parental leave?", passages, settings, provider)
    assert not outcome.abstained
    assert outcome.answer.startswith("Eligible employees receive 16 weeks of parental leave")
    assert outcome.citations[0]["chunk_id"] == "c1"


def test_model_that_finds_no_answer_is_not_overruled(settings, passages):
    with _MockGroq("I don't have enough information in the approved documents to answer that.") as mock:
        provider = _provider_with(settings, mock.base_url)
        outcome = compose_answer("How many weeks of parental leave?", passages, settings, provider)
    assert outcome.abstained
    assert outcome.reason == "insufficient_evidence"


def test_build_answer_provider_wiring(settings):
    assert isinstance(build_answer_provider(settings), GroqAnswerProvider)
    demo_settings = Settings(demo_mode=True, data_dir=settings.data_dir, llm_provider="demo")
    assert build_answer_provider(demo_settings).name == "demo-extractive-v1"
    with pytest.raises(ValueError):
        build_answer_provider(Settings(demo_mode=True, data_dir=settings.data_dir, llm_provider="nope"))


def test_reasoning_effort_is_sent_only_when_set(settings, passages):
    llm_out = "Eligible employees receive 16 weeks of parental leave [1]."
    with _MockGroq(llm_out) as mock:
        provider = _provider_with(settings, mock.base_url)
        compose_answer("How many weeks of parental leave?", passages, settings, provider)
        assert "reasoning_effort" not in mock.received
        settings.llm_reasoning_effort = "low"
        compose_answer("How many weeks of parental leave?", passages, settings, provider)
        assert mock.received["reasoning_effort"] == "low"
        assert mock.received["model"] == "openai/gpt-oss-120b"


def test_groq_without_a_model_uses_the_current_default(tmp_path):
    settings = Settings(data_dir=tmp_path / "d", llm_provider="groq", llm_api_key="k")
    assert GroqAnswerProvider(settings).model == "openai/gpt-oss-120b"
