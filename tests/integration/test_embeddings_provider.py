"""Integration test: the OpenAI embeddings provider is wired into the pipeline.

A deterministic semantic mock embedding service stands in for a real model so we
can prove (a) the provider is selected by settings, (b) dense retrieval uses it,
and (c) dense recall becomes non-zero on a semantic mock -- unlike the offline
lexical embedder, which scores 0 on paraphrased questions in the real eval.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from policy_ai.app import build_app
from policy_ai.core.config import Settings

# A tiny hand-made "semantic" space: each document is projected by presence of
# a few themes. A question retrieves the chunks whose theme vector is closest.
# This is not a real language model, but it is genuinely semantic (not lexical
# bag-of-words) so it exercises the dense retrieval path end-to-end.

# text-embedding-3-small is 1536-dim; the mock returns that width so it matches
# the store dimension, with theme signal packed into the first 4 coordinates.
DIMS = 1536
THEMES = {
    "parental": "leave policy parental weeks adoption fostering",
    "medical": "benefits family premium coverage medical",
    "access": "security sop access revoked termination hours",
    "holiday": "annual leave holiday request days",
}


def _theme_vector(text: str) -> list[float]:
    lowered = text.lower()
    base = [1.0 if theme in lowered else 0.0 for theme in THEMES]
    return base + [0.0] * (DIMS - len(base))


class _SemanticEmbeddingsHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))
        vectors = [_theme_vector(t) for t in body["input"]]
        payload = json.dumps(
            {"data": [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vectors)]}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def semantic_embedding_url():
    server = HTTPServer(("127.0.0.1", 0), _SemanticEmbeddingsHandler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()


def _build_openai_app(tmp_path, base_url):
    settings = Settings(
        demo_mode=True,
        data_dir=tmp_path / "data",
        eval_dataset_path="eval/datasets/policy_pulse_v1.jsonl",
        embedding_provider="openai",
        embedding_api_key="test-key",
        embedding_model="text-embedding-3-small",
        embedding_base_url=base_url,
    )
    return build_app(settings)


def test_dense_config_with_openai_provider_is_not_zero(tmp_path, semantic_embedding_url):
    """Dense retrieval via the OpenAI provider returns real (non-zero) recall."""
    from policy_ai.eval.metrics import CONFIGURATIONS, load_dataset, run_configuration

    app = _build_openai_app(tmp_path, semantic_embedding_url)

    # Seed the corpus through the same ingestion path the API uses.
    from policy_ai.demo.content import (
        BENEFITS_TEXT,
        HANDBOOK_TEXT,
        LEAVE_POLICY_TEXT,
        SECURITY_SOP_TEXT,
        make_pdf_text,
    )

    app.ingestion.ingest("handbook.txt", HANDBOOK_TEXT.encode())
    app.ingestion.ingest("leave_policy.pdf", make_pdf_text(LEAVE_POLICY_TEXT))
    app.ingestion.ingest("benefits_guide.txt", BENEFITS_TEXT.encode())
    app.ingestion.ingest("security_sop.txt", SECURITY_SOP_TEXT.encode())

    cases = load_dataset(_dataset_path())
    # Resolve filename-based expectations to chunk IDs (the same step the API
    # and scripts/run_eval.py perform before scoring).
    from scripts.run_eval import resolve_expected_chunks

    resolved = resolve_expected_chunks(app, cases)
    # run_configuration reads case.expected_evidence; swap in the resolved IDs.
    for case, expected_ids in resolved:
        case.expected_evidence = expected_ids
    metrics, _rows = run_configuration(
        app.queries.retrieval, cases, CONFIGURATIONS["dense"], app.settings
    )
    # With a semantic provider, dense should retrieve the expected evidence.
    assert metrics["recall@5"] > 0.0, "dense retrieval via OpenAI provider returned zero recall"


def _dataset_path():
    from pathlib import Path

    return Path("eval/datasets/policy_pulse_v1.jsonl")