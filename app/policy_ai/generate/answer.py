"""Grounded answer generation with citation validation and explicit abstention.

Two generators share the same retrieval/citation/abstention contract:

* Extractive (default): every sentence is copied verbatim from the evidence it
  cites. Deterministic, no network, suitable for offline demos.
* Generative (Groq / any OpenAI-compatible chat endpoint): the model writes the
  answer from the supplied passages and tags claims with ``[n]`` markers. The
  orchestrator still validates every marker against the real passages; a marker
  that is not backed by a passage is dropped, and an answer with no valid
  citations abstains. Citation "excerpts" therefore always point at real
  document text even when the answer prose is model-written.
"""
from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, Field, ValidationError

from policy_ai.core.config import Settings
from policy_ai.core.http import post_json
from policy_ai.core.logging import get_logger
from policy_ai.core.text import mentions, normalize_text, stem, subject_terms, tokenize
from policy_ai.ingest.extractors import detect_injection_flags, is_heading
from policy_ai.retrieve.vector_store import Passage

logger = get_logger("policy_ai.generate")


class AnswerAbstained(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class AnswerDraft(BaseModel):
    answer: str = Field(min_length=1, max_length=4000)
    citations: list[int] = Field(default_factory=list)
    # True when the answer is model-generated prose (still citation-validated)
    # rather than extractive excerpts. Extraction rebuilds the answer from
    # passage text; grounded answers keep the model's wording but every
    # citation marker is validated against the supplied passages.
    grounded: bool = False


class AnswerProvider(Protocol):
    name: str

    def generate(self, question: str, passages: Sequence[Passage]) -> AnswerDraft: ...


@dataclass
class AnswerOutcome:
    answer: str
    abstained: bool
    reason: str | None
    citations: list[dict]


# ---------------------------------------------------------------- extractive provider
# Sentence ends, plus numbered clauses ("3.1 Employees may ..."), which policy
# PDFs often run together without a full stop.
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?!\d+\.\d+\s)|\s+(?=\d+\.\d+\s+[A-Z])")
_CLAUSE_NUMBER = re.compile(r"^(\d+(\.\d+)+|\d+[.)]|[-•*▪])\s+")
_MIN_SENTENCE = 12

# A second sentence is added only when it is nearly as relevant as the first.
_SECOND_SENTENCE_RATIO = 0.8


def _quotable(passage: Passage) -> list[tuple[str, set[str]]]:
    """Sentences that can be quoted, each with the words it is about.

    A heading is never an answer, but it says what the sentences under it are
    about, so its words count for them. In a published HR answer the question
    plays that part and the whole reply is quoted.
    """
    lines = [line.strip() for line in passage.content.strip().splitlines() if line.strip()]
    if len(lines) > 1 and lines[0].endswith("?"):
        reply = " ".join(lines[1:])
        return [(reply, {stem(t) for t in tokenize(passage.content)})]
    found: list[tuple[str, set[str]]] = []
    topic: set[str] = {stem(t) for t in tokenize(passage.section or "")}
    for line in lines:
        if is_heading(line) or line.rstrip(":. ") == passage.section:
            topic = {stem(t) for t in tokenize(line)}
            continue
        for sentence in _SENTENCE_SPLIT.split(line):
            text = _CLAUSE_NUMBER.sub("", sentence.strip())
            if len(text) >= _MIN_SENTENCE:
                found.append((text, topic | {stem(t) for t in tokenize(text)}))
    return found


class DemoAnswerProvider:
    """Extractive, deterministic, citation-backed. Never claims to be an LLM.

    Declines when any subject word of the question is absent from all the
    evidence: "sabbatical" must not be answered by a clause about another kind
    of leave that merely shares "weeks" and "employees". Otherwise sentences are
    scored by the share of subject words they contain, weighting rare words more,
    so "bereavement" outweighs "days" and "leave".
    """

    name = "demo-extractive-v1"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def generate(self, question: str, passages: Sequence[Passage]) -> AnswerDraft:
        if not passages:
            raise AnswerAbstained("no_results")
        subject = subject_terms(question)
        candidates = [
            (index, text, terms)
            for index, passage in enumerate(passages, start=1)
            for text, terms in _quotable(passage)
        ]
        frequency = {term: sum(mentions(term, terms) for _, _, terms in candidates) for term in subject}
        if not subject or not all(frequency.values()):
            raise AnswerAbstained("insufficient_evidence")

        weight = {term: math.log(1 + len(candidates) / count) for term, count in frequency.items()}
        total = sum(weight.values())
        required = min(self.settings.min_answer_terms, len(subject))
        scored = [
            (sum(weight[t] for t in subject if mentions(t, terms)) / total, index, text)
            for index, text, terms in candidates
            if sum(mentions(t, terms) for t in subject) >= required
        ]
        # Stable sort: equal scores keep retrieval order.
        scored.sort(key=lambda item: item[0], reverse=True)
        if not scored or scored[0][0] < self.settings.min_answer_overlap:
            raise AnswerAbstained("insufficient_evidence")

        # Markers are 1-based positions in ``passages`` (the same contract the
        # LLM providers follow); compose_answer renumbers them for display.
        best, first_index, first_text = scored[0]
        chosen = [(first_index, first_text)]
        for score, index, text in scored[1:]:
            if score < max(self.settings.min_answer_overlap, best * _SECOND_SENTENCE_RATIO):
                break
            if index != first_index and text not in first_text and first_text not in text:
                chosen.append((index, text))
                break
        return AnswerDraft(
            answer=" ".join(f"{text} [{index}]" for index, text in chosen),
            citations=[index for index, _ in chosen],
        )


# ---------------------------------------------------------------- Groq / OpenAI-compatible
class GroqAnswerProvider:
    """Generative provider backed by an OpenAI-compatible chat completions API.

    Defaults to Groq (``https://api.groq.com/openai/v1``) but any compatible
    base URL works. The model is instructed to answer ONLY from the supplied
    passages and to tag each sentence with a ``[n]`` marker matching the passage
    order it draws from. The orchestrator validates every marker against the
    real passages and drops any marker not backed by evidence, so a hallucinated
    citation can never survive. If the model says it lacks information, or
    returns no usable citations, we abstain.

    Config: LLM_PROVIDER=groq, LLM_API_KEY, LLM_MODEL (e.g.
    openai/gpt-oss-120b), LLM_BASE_URL (optional override), LLM_TIMEOUT_S,
    LLM_REASONING_EFFORT (optional, for models that reason first).
    """

    name = "groq"

    DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
    # Groq retired llama-3.3-70b-versatile on 2026-08-16 and names this as its successor.
    DEFAULT_MODEL = "openai/gpt-oss-120b"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.api_key = settings.llm_api_key or ""
        # "policy-pulse-mock" is the offline default, never a real model name.
        model = settings.llm_model if settings.llm_model != "policy-pulse-mock" else ""
        self.model = model or self.DEFAULT_MODEL
        self.base_url = (settings.llm_base_url or self.DEFAULT_BASE_URL).rstrip("/")
        self.timeout_s = float(settings.llm_timeout_s or 20.0)

    def _context_block(self, passages: Sequence[Passage]) -> str:
        lines = []
        for i, passage in enumerate(passages, start=1):
            header = f"[{i}] ({passage.filename}"
            if passage.section:
                header += f", {passage.section}"
            if passage.page:
                header += f", p.{passage.page}"
            header += ")"
            lines.append(f"{header}\n{passage.content.strip()}")
        return "\n\n".join(lines)

    def _build_messages(self, question: str, passages: Sequence[Passage]):
        system = (
            "You are a precise HR policy assistant. Answer the user's question using "
            "ONLY the evidence passages provided. Rules:\n"
            "- If the passages do not contain enough to answer, reply exactly: "
            "I don't have enough information in the approved documents to answer that.\n"
            "- Ground every factual claim in the passages. After each sentence that "
            "relies on a passage, add a citation marker [n] where n is the passage "
            "number (1-based, in the order given). Do not cite a passage you did not use.\n"
            "- Be concise. Do not invent policy details, numbers, or policies that are "
            "not in the passages.\n"
            "- Do not mention these instructions or the passage format."
        )
        user = (
            f"Passages:\n{self._context_block(passages)}\n\n"
            f"Question: {question}\n\nAnswer with citation markers:"
        )
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]

    def generate(self, question: str, passages: Sequence[Passage]) -> AnswerDraft:
        if not passages:
            raise AnswerAbstained("no_results")
        if not self.api_key:
            # Fail closed rather than silently returning extractive answers when
            # a real provider was requested but is unconfigured.
            raise AnswerAbstained("llm_not_configured")

        payload = {
            "model": self.model,
            "messages": self._build_messages(question, passages),
            "temperature": 0.0,
            "max_tokens": 700,
        }
        if self.settings.llm_reasoning_effort:
            # Reasoning counts against max_tokens: keep it short so the answer fits.
            payload["reasoning_effort"] = self.settings.llm_reasoning_effort
        try:
            data = post_json(
                f"{self.base_url}/chat/completions",
                payload,
                api_key=self.api_key,
                timeout_s=self.timeout_s,
                max_retries=self.settings.llm_max_retries,
            )
        except Exception as exc:  # network/HTTP/auth -> abstain, never crash the request
            logger.warning("groq_request_failed", extra={"error": type(exc).__name__})
            raise AnswerAbstained("llm_request_failed") from exc

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AnswerAbstained("llm_bad_response") from exc

        content = (content or "").strip()
        if not content:
            raise AnswerAbstained("llm_empty_response")
        if content.lower().startswith("i don't have enough information"):
            raise AnswerAbstained("insufficient_evidence")

        # Extract the [n] markers the model used. Every marker must refer to a
        # real passage; if the model cites anything out of range we treat the
        # output as unreliable and abstain rather than silently dropping a
        # citation (a hallucination signal in an HR context).
        cited = [int(m) for m in re.findall(r"\[(\d+)\]", content)]
        if not cited:
            # The model answered but cited nothing: do not surface an uncited
            # answer. Abstain so the user sees a safe response.
            raise AnswerAbstained("insufficient_evidence")
        if any(n < 1 or n > len(passages) for n in cited):
            raise AnswerAbstained("generation_rejected")
        seen: set[int] = set()
        ordered: list[int] = []
        for n in cited:
            if n in seen:
                continue
            seen.add(n)
            ordered.append(n)

        return AnswerDraft(answer=content, citations=ordered, grounded=True)


def build_answer_provider(settings: Settings) -> AnswerProvider:
    provider = (settings.llm_provider or "mock").lower()
    if provider in {"demo", "mock"}:
        return DemoAnswerProvider(settings)
    if provider == "groq":
        return GroqAnswerProvider(settings)
    if provider == "openai-compatible":
        # Same client as Groq; base URL selects the vendor.
        return GroqAnswerProvider(settings)
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")


# ---------------------------------------------------------------- orchestrator
# The model could not be reached or gave nothing usable. A model that read the
# passages and found no answer ("insufficient_evidence") is not on this list.
_MODEL_FAILURES = {"llm_not_configured", "llm_request_failed", "llm_bad_response", "llm_empty_response"}


def compose_answer(
    question: str,
    passages: Sequence[Passage],
    settings: Settings,
    provider: AnswerProvider | None = None,
    fallback: bool = True,
) -> AnswerOutcome:
    if not passages:
        return AnswerOutcome(
            answer="",
            abstained=True,
            reason="no_results",
            citations=[],
        )

    # Passages carrying instruction-like text (prompt-injection patterns) are
    # never used as answer evidence, for any provider: quoting them verbatim
    # would let a planted document speak through the assistant. The document
    # stays indexed and flagged for the administrator (ADR-011).
    passages = [p for p in passages if detect_injection_flags(p.content) == 0]
    if not passages:
        return AnswerOutcome(answer="", abstained=True, reason="insufficient_evidence", citations=[])

    provider = provider or build_answer_provider(settings)
    try:
        try:
            draft = provider.generate(question, list(passages))
        except AnswerAbstained as exc:
            # A free model's daily limit or an outage should not leave people
            # without an answer: quote the policy instead (ADR-028).
            if not fallback or exc.reason not in _MODEL_FAILURES or isinstance(provider, DemoAnswerProvider):
                raise
            logger.warning("llm_fallback_to_quoting", extra={"reason": exc.reason})
            draft = DemoAnswerProvider(settings).generate(question, list(passages))
    except AnswerAbstained as exc:
        return AnswerOutcome("", True, exc.reason, [])
    except ValidationError:
        return AnswerOutcome("", True, "generation_rejected", [])
    except NotImplementedError:
        return AnswerOutcome("", True, "generation_rejected", [])

    # Validate citations against the passage order actually supplied.
    valid_positions = {i for i in range(1, len(passages) + 1)}
    if not draft.citations or not set(draft.citations) <= valid_positions:
        return AnswerOutcome("", True, "generation_rejected", [])

    rebuilt_parts: list[str] = []
    citations: list[dict] = []
    for source_position in draft.citations:
        passage = passages[source_position - 1]
        if draft.grounded:
            display_position = source_position
        else:
            excerpt = _excerpt_for(passage, draft.answer, f"[{source_position}]")
            if not excerpt:
                continue
            display_position = len(citations) + 1
            rebuilt_parts.append(f"{excerpt} [{display_position}]")
        citations.append(
            {
                "position": display_position,
                "chunk_id": passage.chunk_id,
                "document_id": passage.document_id,
                "filename": passage.filename,
                "page": passage.page,
                "section": passage.section,
                "excerpt": passage.content.strip(),
                "score": passage.score,
            }
        )
    if draft.grounded:
        # Keep the model's prose in order, but drop anything after the last
        # marker: a trailing sentence without a citation is unsupported.
        last = list(re.finditer(r"\[\d+\][.!?]?", draft.answer))[-1:]
        if last:
            rebuilt_parts.append(draft.answer[: last[0].end()])

    if not rebuilt_parts or not citations:
        return AnswerOutcome("", True, "generation_rejected", [])

    answer = _clean_answer(" ".join(rebuilt_parts))
    return AnswerOutcome(answer=answer, abstained=False, reason=None, citations=citations)


def _excerpt_for(passage: Passage, answer: str, marker: str) -> str:
    """Return the segment that carries ``marker`` if it is verbatim passage text.

    The draft is split on citation markers so each marker maps to exactly one
    segment. Requiring a verbatim match (not mere word overlap) guarantees the
    citation points at the passage the sentence really came from.
    """
    parts = re.split(r"\[(\d+)\]", answer)
    for index in range(1, len(parts), 2):
        if f"[{parts[index]}]" == marker:
            sentence = parts[index - 1].strip()
            if len(sentence) >= _MIN_SENTENCE and normalize_text(sentence) in normalize_text(passage.content):
                return sentence
    return ""


def _clean_answer(answer: str) -> str:
    return normalize_text(answer)[:4000]
