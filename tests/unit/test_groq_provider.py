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

import httpx
import pytest

from policy_ai.core.config import Settings
from policy_ai.generate.answer import (
    AnswerAbstained,
    GroqAnswerProvider,
    build_answer_provider,
    compose_answer,
    normalize_markers,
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


def test_uncited_model_text_is_never_shown(settings, passages):
    # The model's own words need a citation; without one the policy is quoted instead.
    with _MockGroq("Employees get generous leave.") as mock:
        provider = _provider_with(settings, mock.base_url)
        outcome = compose_answer("What is the leave?", passages, settings, provider)
    assert "generous" not in outcome.answer
    assert not outcome.abstained
    assert all(c["excerpt"] in {p.content.strip() for p in passages} for c in outcome.citations)
    with _MockGroq("Employees get generous leave.") as mock:
        provider = _provider_with(settings, mock.base_url)
        strict = compose_answer("What is the leave?", passages, settings, provider, fallback=False)
    assert strict.abstained and strict.reason == "llm_uncited"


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


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Anita Rao is the HR Manager\u202f【1】.", "Anita Rao is the HR Manager [1]."),
        ("Paid by the 7th【1†L2-L4】.", "Paid by the 7th[1]."),
        ("Both apply [1, 2].", "Both apply [1][2]."),
        ("See [1-3].", "See [1][2][3]."),
        ("Plain [2].", "Plain [2]."),
    ],
)
def test_every_marker_style_becomes_square_brackets(raw, expected):
    assert normalize_markers(raw) == expected


def test_full_width_markers_are_not_mistaken_for_an_uncited_answer(settings, passages):
    # gpt-oss writes 【1】; reading that as "no citations" refused answerable questions.
    with _MockGroq("Eligible employees receive 16 weeks of parental leave\u202f【1】.") as mock:
        outcome = compose_answer("How many weeks?", passages, settings, _provider_with(settings, mock.base_url))
    assert not outcome.abstained
    assert outcome.answer.endswith("[1].")
    assert outcome.citations[0]["filename"] == "leave_policy.pdf"


def test_an_uncited_answer_is_replaced_by_a_quote(settings, passages):
    with _MockGroq("Employees receive 16 weeks of parental leave.") as mock:
        outcome = compose_answer("How many weeks of parental leave?", passages, settings, _provider_with(settings, mock.base_url))
    assert not outcome.abstained
    assert "16 weeks" in outcome.answer and outcome.citations


def test_an_uncited_answer_without_evidence_still_declines(settings, passages):
    with _MockGroq("Sabbaticals last three months.") as mock:
        outcome = compose_answer("How long is a sabbatical?", passages, settings, _provider_with(settings, mock.base_url))
    assert outcome.abstained


@pytest.mark.parametrize(
    "reply",
    [
        "I don’t have enough information in the approved documents to answer that.",
        "The provided passages do not mention a sabbatical policy.",
        "Sabbatical leave is not mentioned in the passages.",
    ],
)
def test_every_way_of_saying_no_answer_declines(settings, passages, reply):
    with _MockGroq(reply) as mock:
        outcome = compose_answer("How long is a sabbatical?", passages, settings, _provider_with(settings, mock.base_url))
    assert outcome.abstained and outcome.reason == "insufficient_evidence"


@pytest.mark.parametrize(
    ("reply", "kept"),
    [
        ("Eligible employees receive 16 weeks of parental leave [1] after birth or adoption. Ask your manager.", "after birth or adoption."),
        ("Eligible employees receive 16 weeks of parental leave [1]. Ask your manager.", "parental leave [1]."),
        ("Eligible employees receive 16 weeks of parental leave [1]", "parental leave [1]"),
    ],
)
def test_the_sentence_with_the_last_marker_is_kept_whole(settings, passages, reply, kept):
    with _MockGroq(reply) as mock:
        outcome = compose_answer("How many weeks?", passages, settings, _provider_with(settings, mock.base_url))
    assert outcome.answer.endswith(kept)
    assert "manager" not in outcome.answer


# ------------------------------------------------------------ fallback models
@pytest.fixture
def chain(monkeypatch, settings):
    """Main model out of free requests; calls are recorded by model."""
    from policy_ai.generate import answer as module

    module._COOLDOWN.clear()
    calls: list[str] = []
    reply = {"choices": [{"message": {"content": "Eligible employees receive 16 weeks of parental leave [1]."}}]}

    def fake(url, payload, **kwargs):
        calls.append(payload["model"])
        if payload["model"] == "main":
            request = httpx.Request("POST", url)
            raise httpx.HTTPStatusError("429", request=request, response=httpx.Response(429, headers={"retry-after": "864"}, request=request))
        assert "reasoning_effort" not in payload or not url.startswith(GroqAnswerProvider.GEMINI_BASE_URL)
        return reply

    monkeypatch.setattr(module, "post_json", fake)
    settings.llm_model = "main"
    settings.llm_reasoning_effort = "low"
    yield calls
    module._COOLDOWN.clear()


def test_a_model_out_of_requests_hands_over_to_the_next(settings, passages, chain):
    settings.llm_fallback_models = "backup"
    outcome = compose_answer("How many weeks?", passages, settings, GroqAnswerProvider(settings), fallback=False)
    assert not outcome.abstained and "16 weeks" in outcome.answer
    assert chain == ["main", "backup"]


def test_an_exhausted_model_is_skipped_until_it_resets(settings, passages, chain):
    settings.llm_fallback_models = "backup"
    for _ in range(2):
        compose_answer("How many weeks?", passages, settings, GroqAnswerProvider(settings), fallback=False)
    assert chain == ["main", "backup", "backup"]


def test_gemini_backup_reuses_the_gemini_embedding_key(settings, passages, chain):
    settings.llm_fallback_models = "gemini:gemini-3.5-flash-lite"
    settings.embedding_base_url = GroqAnswerProvider.GEMINI_BASE_URL
    settings.embedding_api_key = "gemini-key"
    provider = GroqAnswerProvider(settings)
    assert provider.routes[1].api_key == "gemini-key" and not provider.routes[1].reasoning
    outcome = compose_answer("How many weeks?", passages, settings, provider, fallback=False)
    assert not outcome.abstained and chain == ["main", "gemini-3.5-flash-lite"]


def test_gemini_backup_without_a_key_is_left_out(settings):
    settings.llm_fallback_models = "gemini:gemini-3.5-flash-lite"
    settings.embedding_base_url = ""
    settings.gemini_api_key = ""
    assert len(GroqAnswerProvider(settings).routes) == 1


def test_when_every_model_is_out_the_policy_is_quoted(settings, passages, chain):
    outcome = compose_answer("How many weeks of parental leave?", passages, settings, GroqAnswerProvider(settings))
    assert not outcome.abstained and "16 weeks" in outcome.answer


def test_hugging_face_backup_uses_its_token(settings):
    settings.llm_fallback_models = "hf:openai/gpt-oss-120b"
    settings.hf_access_token = "hf-token"
    route = GroqAnswerProvider(settings).routes[1]
    assert (route.model, route.base_url, route.api_key) == ("openai/gpt-oss-120b", GroqAnswerProvider.HF_BASE_URL, "hf-token")
    settings.hf_access_token = ""
    assert len(GroqAnswerProvider(settings).routes) == 1


def test_a_model_out_of_credit_is_skipped_for_an_hour(monkeypatch, settings, passages):
    from policy_ai.generate import answer as module

    module._COOLDOWN.clear()
    calls: list[str] = []

    def fake(url, payload, **kwargs):
        calls.append(payload["model"])
        request = httpx.Request("POST", url)
        raise httpx.HTTPStatusError("402", request=request, response=httpx.Response(402, request=request))

    monkeypatch.setattr(module, "post_json", fake)
    settings.llm_model = "main"
    settings.llm_fallback_models = "hf:paid"
    settings.hf_access_token = "hf-token"
    for _ in range(2):
        compose_answer("How many weeks?", passages, settings, GroqAnswerProvider(settings), fallback=False)
    assert calls == ["main", "paid"]
    module._COOLDOWN.clear()


def test_each_backup_service_uses_its_own_endpoint_and_key(settings):
    settings.llm_fallback_models = (
        "cloudflare:@cf/openai/gpt-oss-120b,nvidia:nvidia/nemotron-3-ultra-550b-a55b,"
        "openrouter:google/gemma-4-31b-it:free,openai/gpt-oss-20b"
    )
    settings.cloudflare_account_id = "acct"
    settings.cloudflare_api_token = "cf-token"
    settings.nvidia_api_key = "nv-key"
    settings.openrouter_api_key = "or-key"
    routes = GroqAnswerProvider(settings).routes
    assert [(r.model, r.base_url, r.api_key) for r in routes[1:]] == [
        ("@cf/openai/gpt-oss-120b", "https://api.cloudflare.com/client/v4/accounts/acct/ai/v1", "cf-token"),
        ("nvidia/nemotron-3-ultra-550b-a55b", GroqAnswerProvider.NVIDIA_BASE_URL, "nv-key"),
        ("google/gemma-4-31b-it:free", GroqAnswerProvider.OPENROUTER_BASE_URL, "or-key"),
        ("openai/gpt-oss-20b", routes[0].base_url, settings.llm_api_key),
    ]


def test_services_without_keys_are_left_out(settings):
    settings.llm_fallback_models = "cloudflare:@cf/openai/gpt-oss-120b,nvidia:x,openrouter:y:free"
    settings.cloudflare_account_id = ""
    settings.cloudflare_api_token = "cf-token"  # useless without the account id
    settings.nvidia_api_key = ""
    settings.openrouter_api_key = ""
    assert len(GroqAnswerProvider(settings).routes) == 1


@pytest.mark.parametrize(
    "reply",
    [
        "<think>The passage says 16 weeks.</think>Eligible employees receive 16 weeks of parental leave [1].",
        "The passage says 16 weeks.</think>\nEligible employees receive 16 weeks of parental leave [1].",
    ],
)
def test_visible_reasoning_is_not_part_of_the_answer(settings, passages, reply):
    with _MockGroq(reply) as mock:
        outcome = compose_answer("How many weeks?", passages, settings, _provider_with(settings, mock.base_url))
    assert outcome.answer.startswith("Eligible employees") and "think" not in outcome.answer


def test_an_empty_reply_hands_over_to_the_next_model(monkeypatch, settings, passages):
    # A reasoning model that spends its whole budget thinking replies with no content.
    from policy_ai.generate import answer as module

    module._COOLDOWN.clear()
    calls: list[str] = []

    def fake(url, payload, **kwargs):
        calls.append(payload["model"])
        text = "" if payload["model"] == "main" else "Eligible employees receive 16 weeks of parental leave [1]."
        return {"choices": [{"message": {"content": text, "reasoning_content": "thinking..."}}]}

    monkeypatch.setattr(module, "post_json", fake)
    settings.llm_model = "main"
    settings.llm_fallback_models = "backup"
    outcome = compose_answer("How many weeks?", passages, settings, GroqAnswerProvider(settings), fallback=False)
    assert calls == ["main", "backup"] and "16 weeks" in outcome.answer
