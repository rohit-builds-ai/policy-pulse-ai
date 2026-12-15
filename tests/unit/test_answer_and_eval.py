"""Regression tests for citation attribution, reranking, evaluation and logging."""
from __future__ import annotations

import json
import logging

from policy_ai.app import build_app
from policy_ai.core.config import Settings
from policy_ai.core.logging import JsonFormatter
from policy_ai.demo.seed import seed_docs
from policy_ai.eval.metrics import EvalCase, aggregate, is_correct
from policy_ai.generate.answer import AnswerDraft, compose_answer
from policy_ai.retrieve.vector_store import Passage


def _passage(chunk_id: str, content: str) -> Passage:
    return Passage(chunk_id, f"doc-{chunk_id}", content, 1, None, f"{chunk_id}.txt", 0.03)


OFF_TOPIC = _passage("a", "Employees must wear visible badges in every office building.")
ON_TOPIC = _passage("b", "Company devices must be patched within 14 days of a release.")


def test_citation_points_at_the_passage_the_sentence_came_from():
    # The answer is in the SECOND passage; it was once attributed to the first.
    outcome = compose_answer("How often must company devices be patched?", [OFF_TOPIC, ON_TOPIC], Settings())
    assert [c["chunk_id"] for c in outcome.citations] == ["b"]
    assert outcome.citations[0]["position"] == 1
    assert outcome.answer.endswith("[1]")


class _Scripted:
    name = "scripted"

    def __init__(self, answer, citations):
        self.draft = AnswerDraft(answer=answer, citations=citations, grounded=True)

    def generate(self, question, passages):
        return self.draft


def test_generated_prose_keeps_repeated_markers_and_drops_uncited_tail():
    provider = _Scripted("Patch devices [2]. Wear badges [1][2]. Also, invented claim.", [2, 1])
    outcome = compose_answer("q", [OFF_TOPIC, ON_TOPIC], Settings(), provider)
    assert outcome.answer == "Patch devices [2]. Wear badges [1][2]."
    assert {c["position"]: c["chunk_id"] for c in outcome.citations} == {2: "b", 1: "a"}


def test_rerank_enabled_answers_instead_of_crashing(tmp_path):
    app = build_app(Settings(data_dir=tmp_path, rerank_enabled=True))
    seed_docs(app)
    result = app.queries.ask("How many weeks of parental leave do I get?")
    assert "16 weeks" in result["answer"]
    assert result["retrieval"]["rerank"] == "lexical"


def _case(**kw):
    return EvalCase(**{"id": "x", "question": "q", "answerable": True, "expected_evidence": ["c1"],
                       "key_facts": ["16 weeks"], **kw})


def test_correctness_requires_key_fact_and_expected_citation():
    assert is_correct(_case(), "You get 16  Weeks. [1]", False, ["c1"])
    assert not is_correct(_case(), "You get 12 weeks. [1]", False, ["c1"])
    assert not is_correct(_case(), "You get 16 weeks. [1]", False, ["other"])
    assert not is_correct(_case(), "", True, [])
    assert is_correct(_case(answerable=False), "", True, [])
    assert not is_correct(_case(answerable=False), "Made up", False, ["c1"])


def test_answer_accuracy_counts_failures():
    # Regression: averaging only the successes always reported 1.0.
    base = {"answerable": True, "recall@5": 1.0, "mrr": 1.0, "ndcg@10": 1.0,
            "citation_precision": None, "abstained": False}
    metrics = aggregate([{**base, "correct": True}, {**base, "correct": False}])
    assert metrics["answer_accuracy"] == 0.5
    assert metrics["abstention_recall"] is None  # no unanswerable cases: not a fake 0


def test_json_logs_include_extra_fields_and_redact_secrets():
    record = logging.makeLogRecord({"msg": "done", "document_id": "d1", "chunks": 3, "api_key": "abc"})
    payload = json.loads(JsonFormatter().format(record))
    assert payload["document_id"] == "d1" and payload["chunks"] == 3
    assert payload["api_key"] == "[redacted]"


def test_quotes_do_not_stop_at_an_abbreviation():
    from policy_ai.core.text import sentences
    from policy_ai.generate.answer import _SENTENCE_SPLIT

    text = "Brightway Retail Pvt. Ltd. gives 10 paid holidays a year. Dr. Rao signs it."
    assert _SENTENCE_SPLIT.split(text) == ["Brightway Retail Pvt. Ltd. gives 10 paid holidays a year.", "Dr. Rao signs it."]
    assert sentences(text) == ["Brightway Retail Pvt. Ltd. gives 10 paid holidays a year.", "Dr. Rao signs it."]


def test_everyday_words_reach_policy_words():
    from policy_ai.core.text import everyday_synonyms

    assert "hours" in everyday_synonyms("What are the office timings?")
    assert "floor" in everyday_synonyms("what is the company's address")
    assert "lost" in everyday_synonyms("my laptop got stolen")

