"""API contract tests: health, auth, upload, query, deletion, error shapes.

Runs the ASGI app in-process via httpx; no network or external services.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from policy_ai.api.main import create_app
from policy_ai.core.config import Settings
from policy_ai.demo.content import HANDBOOK_TEXT, LEAVE_POLICY_TEXT, make_pdf_text

AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        demo_mode=True,
        data_dir=tmp_path / "data",
        access_token="test-token",
    )
    app = create_app(settings)
    with TestClient(app=app) as http:
        yield http, app


def _upload(http, filename, content, content_type="text/plain", token="test-token"):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    # Do NOT set a request-level Content-Type: httpx must generate the multipart
    # boundary itself.
    return http.post(
        "/api/documents",
        files={"file": (filename, content, content_type)},
        headers=headers,
    )


def test_health_and_version(client):
    http, _ = client
    assert http.get("/health/live").json() == {"status": "live"}
    ready = http.get("/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert "checks" in body or "status" in body
    version = http.get("/version")
    assert version.status_code == 200
    assert version.json()["version"]


def test_openapi_is_exposed(client):
    http, _ = client
    spec = http.get("/openapi.json")
    assert spec.status_code == 200
    assert "paths" in spec.json()


def test_upload_requires_auth(client):
    http, _ = client
    response = http.post("/api/documents", files={"file": ("a.txt", b"hello", "text/plain")})
    assert response.status_code == 401


def test_query_requires_auth(client):
    http, _ = client
    response = http.post("/api/queries", json={"question": "leave?"})
    assert response.status_code == 401


def test_upload_list_delete_flow(client):
    http, _ = client
    upload = _upload(http, "handbook.txt", HANDBOOK_TEXT.encode())
    assert upload.status_code == 201, upload.text
    body = upload.json()
    document = body["document"]
    assert document["id"]
    assert document["status"] == "indexed"

    listed = http.get("/api/documents", headers=AUTH).json()
    assert listed["total"] >= 1
    assert any(d["id"] == document["id"] for d in listed["items"])

    answer = http.post(
        "/api/queries",
        json={"question": "How many weeks of parental leave do I get?"},
        headers=AUTH,
    )
    assert answer.status_code == 200
    payload = answer.json()
    assert "abstained" in payload and "citations" in payload

    deleted = http.delete(f"/api/documents/{document['id']}", headers=AUTH)
    assert deleted.status_code in (200, 204)
    assert http.get("/api/documents", headers=AUTH).json()["total"] < 2


def test_pdf_upload_and_query(client):
    http, _ = client
    upload = _upload(http, "leave.pdf", make_pdf_text(LEAVE_POLICY_TEXT), "application/pdf")
    assert upload.status_code == 201, upload.text
    assert upload.json()["document"]["chunk_count"] > 0


def test_invalid_upload_type_rejected(client):
    http, _ = client
    response = _upload(http, "malware.exe", b"MZ\x90\x00binary", "application/octet-stream")
    assert response.status_code in (415, 422)
    assert "error" in response.json()


def test_empty_file_rejected(client):
    http, _ = client
    response = _upload(http, "empty.txt", b"", "text/plain")
    assert response.status_code in (400, 422)


def test_corrupt_pdf_rejected(client):
    http, _ = client
    response = _upload(http, "notes.pdf", b"not a pdf at all", "application/pdf")
    assert response.status_code in (415, 422)


def test_short_query_rejected(client):
    http, _ = client
    response = http.post("/api/queries", json={"question": "  "}, headers=AUTH)
    assert response.status_code == 422


def test_unsupported_query_type_rejected(client):
    http, _ = client
    response = http.post("/api/queries", json={"question": 12345}, headers=AUTH)
    assert response.status_code == 422


def test_query_without_context_abstains(client):
    http, _ = client
    response = http.post("/api/queries", json={"question": "What is the weather?"}, headers=AUTH)
    assert response.status_code == 200
    assert response.json()["abstained"] is True


def test_ingestion_status_endpoint(client):
    http, _ = client
    upload = _upload(http, "handbook.txt", HANDBOOK_TEXT.encode())
    document_id = upload.json()["document"]["id"]
    detail = http.get(f"/api/documents/{document_id}", headers=AUTH)
    assert detail.status_code == 200
    payload = detail.json()
    # Accept either a bare document or a wrapped one.
    doc = payload.get("document", payload)
    assert doc["id"] == document_id

def test_eval_endpoint_with_openai_provider_and_mock(tmp_path, monkeypatch):
    """The eval endpoint must work with a non-offline embedding provider.

    Builds an app whose embeddings come from an OpenAI-compatible endpoint
    backed by a small semantic mock, then runs the eval via HTTP. Asserts the
    dense configuration is no longer structurally broken (returns results,
    not an error) and that the provider is reported correctly.
    """
    import json as _json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from policy_ai.core.config import Settings

    DIMS = 1536
    THEMES = {
        "parental": "leave policy parental weeks adoption fostering",
        "medical": "benefits family premium coverage medical",
        "access": "security sop access revoked termination hours",
        "holiday": "annual leave holiday request days",
    }

    def _tv(text):
        low = text.lower()
        base = [1.0 if theme in low else 0.0 for theme in THEMES]
        return base + [0.0] * (DIMS - len(base))

    class _H(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            n = int(self.headers.get("Content-Length", 0))
            body = _json.loads(self.rfile.read(n))
            vecs = [_tv(t) for t in body["input"]]
            payload = _json.dumps(
                {"data": [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vecs)]}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), _H)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()

    settings = Settings(
        demo_mode=True,
        data_dir=tmp_path / "data",
        access_token="test-token",
        embedding_provider="openai",
        embedding_api_key="test-key",
        embedding_model="text-embedding-3-small",
        embedding_base_url=f"http://127.0.0.1:{port}",
        eval_dataset_path="eval/datasets/policy_pulse_v1.jsonl",
    )
    app = create_app(settings)
    with TestClient(app=app) as http:
        # Seed the synthetic corpus (mirrors the demo seed).
        from policy_ai.demo.content import (
            BENEFITS_TEXT,
            HANDBOOK_TEXT,
            LEAVE_POLICY_TEXT,
            SECURITY_SOP_TEXT,
            make_pdf_text,
        )

        for name, data, ctype in [
            ("handbook.txt", HANDBOOK_TEXT.encode(), "text/plain"),
            ("leave_policy.pdf", make_pdf_text(LEAVE_POLICY_TEXT), "application/pdf"),
            ("benefits_guide.txt", BENEFITS_TEXT.encode(), "text/plain"),
            ("security_sop.txt", SECURITY_SOP_TEXT.encode(), "text/plain"),
        ]:
            r = http.post(
                "/api/documents",
                files={"file": (name, data, ctype)},
                headers=AUTH,
            )
            assert r.status_code in (201, 200), r.text

        # Run the eval over all four configurations. The endpoint returns the
        # completed per-config metrics inline for small datasets.
        resp = http.post(
            "/api/eval/runs",
            json={"configurations": ["bm25", "dense", "hybrid", "hybrid_rerank"]},
            headers=AUTH,
        )
        assert resp.status_code == 202, resp.text
        body = resp.json()
        by_config = {row["configuration"]: row for row in body["configurations"]}
        assert "dense" in by_config
        # The dense channel is real now: with the semantic mock it must retrieve
        # expected evidence. (The old int-vs-string id bug made this 0.0.)
        assert by_config["dense"]["recall@5"] > 0.0, (
            f"dense recall unexpectedly 0 with OpenAI provider: {by_config['dense']['recall@5']}"
        )
        # BM25 should remain strong; hybrid should not regress below it drastically.
        assert by_config["bm25"]["recall@5"] >= 0.8
        assert by_config["hybrid_rerank"]["mrr"] >= by_config["bm25"]["mrr"] or by_config["hybrid_rerank"]["recall@5"] >= 0.8
        server.shutdown()


def test_multi_key_auth_returns_identity(tmp_path):
    """Each API key maps to an identity, exposed via X-User-Id; bad tokens 401."""
    from policy_ai.core.config import Settings as S

    settings = S(
        demo_mode=True,
        data_dir=tmp_path / "data",
        api_keys='{"tok-alice":"alice","tok-bob":"bob"}',
        rate_limit_per_minute=0,
    )
    with TestClient(app=create_app(settings)) as http:
        alice = http.get("/api/stats", headers={"Authorization": "Bearer tok-alice"})
        bob = http.get("/api/stats", headers={"Authorization": "Bearer tok-bob"})
        bad = http.get("/api/stats", headers={"Authorization": "Bearer nope"})
    assert alice.status_code == 200 and alice.headers.get("X-User-Id") == "alice"
    assert bob.status_code == 200 and bob.headers.get("X-User-Id") == "bob"
    assert bad.status_code == 401


def test_rate_limit_returns_429_with_retry_after(tmp_path):
    """Exceeding the per-identity limit returns 429 with Retry-After."""
    from policy_ai.core.config import Settings as S

    settings = S(
        demo_mode=True,
        data_dir=tmp_path / "data",
        api_keys='{"tok":"alice"}',
        rate_limit_per_minute=3,
    )
    with TestClient(app=create_app(settings)) as http:
        codes = [
            http.get("/api/stats", headers={"Authorization": "Bearer tok"}).status_code
            for _ in range(5)
        ]
    assert codes[:3] == [200, 200, 200]
    assert codes[3] == 429 and codes[4] == 429
    # Retry-After present on the 429
    with TestClient(app=create_app(settings)) as http:
        for _ in range(3):
            http.get("/api/stats", headers={"Authorization": "Bearer tok"})
        limited = http.get("/api/stats", headers={"Authorization": "Bearer tok"})
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers


def test_rate_limit_disabled_when_zero(tmp_path):
    """rate_limit_per_minute=0 means no limiting (default)."""
    from policy_ai.core.config import Settings as S

    settings = S(
        demo_mode=True,
        data_dir=tmp_path / "data",
        access_token="tok",
        rate_limit_per_minute=0,
    )
    with TestClient(app=create_app(settings)) as http:
        codes = [
            http.get("/api/stats", headers={"Authorization": "Bearer tok"}).status_code
            for _ in range(10)
        ]
    assert all(c == 200 for c in codes)


def test_whoami_returns_identity(tmp_path):
    """GET /api/whoami reports the authenticated identity."""
    from policy_ai.core.config import Settings as S

    settings = S(
        demo_mode=True,
        data_dir=tmp_path / "data",
        api_keys='{"tok":"alice"}',
        rate_limit_per_minute=0,
    )
    with TestClient(app=create_app(settings)) as http:
        r = http.get("/api/whoami", headers={"Authorization": "Bearer tok"})
    assert r.status_code == 200
    body = r.json()
    assert body["identity"] == "alice"
    assert body["multi_key_auth"] is True


# ---------------------------------------------------------------- source access
def test_query_citations_carry_location_and_open_source(client):
    http, _ = client
    assert _upload(http, "handbook.txt", HANDBOOK_TEXT.encode()).status_code == 201
    answer = http.post(
        "/api/queries", json={"question": "How many days of annual leave can be carried forward?"}, headers=AUTH
    ).json()
    assert answer["abstained"] is False
    citation = answer["citations"][0]
    assert {"page", "section"} <= citation.keys()

    passage = http.get(f"/api/chunks/{citation['chunk_id']}", headers=AUTH)
    assert passage.status_code == 200
    body = passage.json()
    assert body["chunk"]["id"] == citation["chunk_id"]
    assert body["document"]["id"] == citation["document_id"]
    assert citation["excerpt"][:40] in body["chunk"]["content"]

    replay = http.get(f"/api/queries/{answer['query_id']}", headers=AUTH).json()
    assert replay["citations"][0]["chunk_id"] == citation["chunk_id"]


def test_unknown_chunk_is_404(client):
    http, _ = client
    assert http.get("/api/chunks/nope", headers=AUTH).status_code == 404


def test_original_file_is_downloadable_and_removed_on_delete(client):
    http, app = client
    data = HANDBOOK_TEXT.encode()
    doc = _upload(http, "handbook.txt", data).json()["document"]
    download = http.get(f"/api/documents/{doc['id']}/file", headers=AUTH)
    assert download.status_code == 200
    assert download.content == data

    assert http.delete(f"/api/documents/{doc['id']}", headers=AUTH).status_code == 204
    assert http.get(f"/api/documents/{doc['id']}/file", headers=AUTH).status_code == 404
    from policy_ai.app import get_app

    assert not get_app().ingestion.original_path(doc["id"]).exists()


def test_stats_reports_latency_percentiles_only_when_measured(client):
    http, _ = client
    before = http.get("/api/stats", headers=AUTH).json()
    assert before["latency_p50_ms"] is None
    _upload(http, "handbook.txt", HANDBOOK_TEXT.encode())
    http.post("/api/queries", json={"question": "sick leave notice"}, headers=AUTH)
    after = http.get("/api/stats", headers=AUTH).json()
    assert isinstance(after["latency_p50_ms"], int)


def test_retention_purges_old_queries(tmp_path):
    from datetime import UTC, datetime, timedelta

    from policy_ai.db.models import QueryRecord

    settings = Settings(demo_mode=True, data_dir=tmp_path / "data", access_token="test-token", retention_days=7)
    with TestClient(app=create_app(settings)) as http:
        _upload(http, "handbook.txt", HANDBOOK_TEXT.encode())
        old = http.post("/api/queries", json={"question": "sick leave notice"}, headers=AUTH).json()
        new = http.post("/api/queries", json={"question": "annual leave"}, headers=AUTH).json()
        from policy_ai.app import get_app

        app_state = get_app()
        with app_state.session_factory() as session:
            record = session.get(QueryRecord, old["query_id"])
            record.created_at = datetime.now(UTC) - timedelta(days=30)
            session.commit()
        assert app_state.queries.purge_expired() == 1
        assert http.get(f"/api/queries/{old['query_id']}", headers=AUTH).status_code == 404
        assert http.get(f"/api/queries/{new['query_id']}", headers=AUTH).status_code == 200


def test_demo_auto_seed_populates_empty_store(tmp_path, monkeypatch):
    """The server entry point (no override) seeds the synthetic corpus once."""
    from policy_ai import app as app_module
    from policy_ai.api import main as api_main
    from policy_ai.demo.seed import seed_if_empty

    settings = Settings(demo_mode=True, data_dir=tmp_path / "data", access_token="test-token")
    application = app_module.configure_app(settings)
    assert seed_if_empty(application) is True
    assert application.index_stats()["documents"] == 6
    assert seed_if_empty(application) is False  # idempotent: never reseeds
    assert api_main  # module imported without side effects
