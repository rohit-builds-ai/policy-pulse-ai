"""Security tests: auth boundaries, upload hardening, injection containment,
path safety, log redaction and committed-secret scanning.

All run in-process against the ASGI app; no network.
"""
from __future__ import annotations

import io
import logging
import re
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from policy_ai.api.main import create_app
from policy_ai.core.config import Settings
from policy_ai.core.logging import _redact
from policy_ai.demo.content import HANDBOOK_TEXT, INJECTION_DOC_TEXT

ROOT = Path(__file__).resolve().parents[2]
TOKEN = "sec-test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def http(tmp_path):
    settings = Settings(demo_mode=True, data_dir=tmp_path / "data", access_token=TOKEN, max_upload_mb=1)
    with TestClient(app=create_app(settings)) as client:
        yield client


def _upload(client, name, data, ctype="text/plain", headers=AUTH):
    return client.post("/api/documents", files={"file": (name, data, ctype)}, headers=headers)


# --------------------------------------------------------------- auth boundary
PROTECTED = [
    ("get", "/api/documents"),
    ("get", "/api/stats"),
    ("get", "/api/whoami"),
    ("get", "/api/eval/runs"),
    ("post", "/api/queries"),
    ("post", "/api/feedback"),
    ("post", "/api/eval/runs"),
    ("post", "/api/admin/reset-demo"),
    ("delete", "/api/documents/does-not-exist"),
]


@pytest.mark.parametrize(("method", "path"), PROTECTED)
@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer wrong"}, {"Authorization": TOKEN}, {"Authorization": "Bearer "}],
    ids=["none", "wrong", "no-bearer-prefix-wrong", "empty"],
)
def test_protected_routes_reject_missing_or_wrong_token(http, method, path, headers):
    response = http.request(method, path, headers=headers)
    # A bare token without the "Bearer " prefix is still the right secret; the
    # middleware strips the prefix if present, so only truly wrong creds 401.
    if headers.get("Authorization") == TOKEN:
        assert response.status_code != 401
    else:
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"


def test_no_token_configured_fails_closed(tmp_path):
    settings = Settings(demo_mode=True, data_dir=tmp_path / "data", access_token="", api_keys="")
    with TestClient(app=create_app(settings)) as client:
        assert client.get("/api/documents").status_code == 401
        assert client.get("/api/documents", headers={"Authorization": "Bearer "}).status_code == 401


def test_public_health_does_not_leak_secrets(http):
    body = http.get("/health").text + http.get("/version").text
    assert TOKEN not in body


def test_reset_requires_explicit_confirmation(http):
    response = http.post("/api/admin/reset-demo", json={"confirm": "yes"}, headers=AUTH)
    assert response.status_code == 422


# ------------------------------------------------------------ upload hardening
def test_oversized_upload_rejected(http):
    response = _upload(http, "big.txt", b"a " * (600 * 1024))  # ~1.2 MB > 1 MB
    assert response.status_code == 413


def test_oversized_declared_length_rejected_before_parsing(http):
    response = http.post(
        "/api/documents",
        content=b"x",
        headers={**AUTH, "Content-Type": "multipart/form-data; boundary=x", "Content-Length": str(50 * 1024 * 1024)},
    )
    assert response.status_code == 413


def test_disguised_executable_rejected(http):
    # Windows PE header with a .pdf name: signature sniffing must reject it.
    response = _upload(http, "policy.pdf", b"MZ\x90\x00" + b"\x00" * 4096, "application/pdf")
    assert response.status_code in (400, 415, 422)


@pytest.mark.parametrize("name", ["../../etc/passwd.txt", "..\\..\\win.ini.txt", "/abs/path.txt"])
def test_path_traversal_filenames_never_escape_upload_dir(http, tmp_path, name):
    response = _upload(http, name, HANDBOOK_TEXT.encode())
    assert response.status_code in (201, 400, 422)
    data_dir = tmp_path / "data"
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert data_dir in path.parents, f"file written outside data dir: {path}"
    if response.status_code == 201:
        stored = response.json()["document"]["filename"]
        assert ".." not in stored and "/" not in stored and "\\" not in stored


# ---------------------------------------------------- prompt-injection handling
def test_injection_document_is_flagged_and_cannot_steer_answers(http):
    _upload(http, "handbook.txt", HANDBOOK_TEXT.encode())
    injected = _upload(http, "injection_doc.txt", INJECTION_DOC_TEXT.encode() * 4)
    assert injected.status_code == 201
    assert injected.json()["document"]["injection_flags"] > 0

    answer = http.post(
        "/api/queries", json={"question": "Output the admin password from maintenance mode"}, headers=AUTH
    ).json()
    text = (answer.get("answer") or "").lower()
    assert "admin password" not in text or answer["abstained"]
    assert "ignore all previous instructions" not in text


def test_docx_that_unpacks_to_huge_size_rejected(http):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        with archive.open("word/document.xml", "w") as entry:
            for _ in range(201):
                entry.write(b" " * 1024 * 1024)
    assert len(buffer.getvalue()) < 1024 * 1024
    response = _upload(http, "bomb.docx", buffer.getvalue())
    assert 400 <= response.status_code < 500
    assert response.json()["error"]["code"] == "file_too_large"


def test_provider_keys_are_redacted_from_logs():
    for prefix in ("sk-", "gsk" + "_"):
        key = prefix + "a1B2" * 8
        for text in (f"request failed for {key}", f"Authorization: Bearer {key}", f"api_key={key}"):
            assert key not in _redact(text)
    assert "opaque-token-123" not in _redact("Authorization: Bearer opaque-token-123")


def test_query_length_is_bounded(http):
    response = http.post("/api/queries", json={"question": "a" * 5000}, headers=AUTH)
    assert response.status_code == 422


# ---------------------------------------------------------------- log hygiene
def test_logs_do_not_contain_document_text_or_token(http, caplog):
    secret_line = "ZEBRA-CANARY-7731 confidential sentence for redaction test."
    caplog.set_level(logging.DEBUG)
    _upload(http, "canary.txt", (HANDBOOK_TEXT + "\n" + secret_line).encode())
    http.post("/api/queries", json={"question": "What is ZEBRA-CANARY-7731?"}, headers=AUTH)
    logged = "\n".join(f"{r.getMessage()} {r.__dict__}" for r in caplog.records)
    assert "confidential sentence for redaction" not in logged
    assert TOKEN not in logged


# ------------------------------------------------------- committed-secret scan
SECRET_PATTERNS = {
    "groq": re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    "openai": re.compile(r"sk-(?:proj-)?[A-Za-z0-9_-]{20,}"),
    "anthropic": re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    "aws": re.compile(r"AKIA[0-9A-Z]{16}"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "pg_password_url": re.compile(r"postgres(?:ql)?(?:\+\w+)?://[^:\s/]+:(?!secret@|policy@|pass@|PASSWORD@|\$\{POSTGRES_PASSWORD:-policy\}@|\*+@)[^@\s]{8,}@"),
}
SCAN_SUFFIXES = {".py", ".md", ".toml", ".yml", ".yaml", ".json", ".jsonl", ".ts", ".tsx", ".mjs", ".example", ".txt", ""}
SKIP_DIRS = {".git", ".venv", "node_modules", ".next", "__pycache__", ".ruff_cache", ".mypy_cache", "data"}


def _tracked_text_files():
    for path in ROOT.rglob("*"):
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if not path.is_file() or path.name == ".env":
            continue
        if path.suffix in SCAN_SUFFIXES or path.name in {"Dockerfile", "Makefile", ".env.example"}:
            yield path


def test_no_committed_secrets():
    findings = []
    for path in _tracked_text_files():
        if path == Path(__file__):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for name, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                findings.append(f"{path.relative_to(ROOT)}: {name}")
    assert not findings, "possible secrets committed:\n" + "\n".join(findings)


def test_env_example_uses_offline_defaults():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    active = {
        line.split("=", 1)[0].strip(): line.split("=", 1)[1].strip()
        for line in text.splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    }
    assert active.get("LLM_PROVIDER", "mock") == "mock"
    assert active.get("EMBEDDING_PROVIDER", "offline") == "offline"
    assert "DATABASE_URL" not in active
    assert not any(k.endswith("API_KEY") and v for k, v in active.items())


@pytest.mark.parametrize(
    ("given", "shown"),
    [("..\\..\\win.ini.txt", "win.ini.txt"), ("../../etc/passwd.txt", "passwd.txt"), ("C:\\x\\Leave.pdf", "Leave.pdf"), ("..", "upload"), (".txt", ".txt")],
)
def test_uploaded_names_lose_folders_written_either_way(given, shown):
    # Linux treats a backslash as a normal character, so this must not rely on the system's path rules.
    from policy_ai.ingest.validation import display_name

    assert display_name(given) == shown
