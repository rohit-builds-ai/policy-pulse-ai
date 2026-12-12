"""QdrantStore against qdrant-client's in-process engine (``location=":memory:"``).

The in-process engine uses the same request models and validation as a Qdrant
server, so these tests exercise the real adapter code path (filters, point ids,
delete selectors) without Docker. Regression coverage for bugs where the adapter
built invalid filters, used a non-existent ``delete`` kwarg, and returned
hyphenated UUIDs that never matched the hex chunk ids.
"""
from __future__ import annotations

import uuid

import pytest
from qdrant_client import QdrantClient

from policy_ai.core.config import Settings
from policy_ai.retrieve.qdrant_store import QdrantStore, _point_id


def _store(tmp_path, dim: int = 4) -> QdrantStore:
    settings = Settings(data_dir=tmp_path, qdrant_collection="test_chunks")
    return QdrantStore(settings, dim, client=QdrantClient(location=":memory:"))


def _point(chunk_id: str, doc: str, vector: list[float]) -> dict:
    return {"id": chunk_id, "vector": vector, "payload": {"document_id": doc}}


def test_search_returns_original_hex_chunk_ids(tmp_path):
    store = _store(tmp_path)
    a, b = uuid.uuid4().hex, uuid.uuid4().hex
    store.upsert([_point(a, "doc-1", [1, 0, 0, 0]), _point(b, "doc-2", [0, 1, 0, 0])])

    hits = store.search([1, 0, 0, 0], limit=2)

    assert hits[0][0] == a  # hex id, not Qdrant's hyphenated echo
    assert {h[0] for h in hits} == {a, b}


def test_search_filters_by_document_ids(tmp_path):
    store = _store(tmp_path)
    a, b = uuid.uuid4().hex, uuid.uuid4().hex
    store.upsert([_point(a, "doc-1", [1, 0, 0, 0]), _point(b, "doc-2", [1, 0, 0, 0])])

    hits = store.search([1, 0, 0, 0], limit=5, filter_doc_ids={"doc-2"})

    assert [h[0] for h in hits] == [b]


def test_delete_document_removes_only_its_points(tmp_path):
    store = _store(tmp_path)
    a, b = uuid.uuid4().hex, uuid.uuid4().hex
    store.upsert([_point(a, "doc-1", [1, 0, 0, 0]), _point(b, "doc-2", [0, 1, 0, 0])])

    store.delete_document("doc-1")

    assert store.count() == 1
    assert [h[0] for h in store.search([1, 0, 0, 0], limit=5)] == [b]


def test_upsert_is_idempotent_per_chunk(tmp_path):
    store = _store(tmp_path)
    a = uuid.uuid4().hex
    store.upsert([_point(a, "doc-1", [1, 0, 0, 0])])
    store.upsert([_point(a, "doc-1", [0, 1, 0, 0])])
    assert store.count() == 1


def test_clear_empties_collection(tmp_path):
    store = _store(tmp_path)
    store.upsert([_point(uuid.uuid4().hex, "doc-1", [1, 0, 0, 0])])
    store.clear()
    assert store.count() == 0


def test_dimension_change_recreates_collection(tmp_path):
    client = QdrantClient(location=":memory:")
    settings = Settings(data_dir=tmp_path, qdrant_collection="test_chunks")
    first = QdrantStore(settings, 4, client=client)
    first.upsert([_point(uuid.uuid4().hex, "doc-1", [1, 0, 0, 0])])

    second = QdrantStore(settings, 8, client=client)  # e.g. embedder swapped

    assert second.count() == 0
    second.upsert([_point(uuid.uuid4().hex, "doc-1", [1.0] * 8)])
    assert second.count() == 1


@pytest.mark.parametrize("raw", ["not-a-uuid", "chunk-1"])
def test_point_id_maps_non_uuid_ids_deterministically(raw):
    assert _point_id(raw) == _point_id(raw)
    uuid.UUID(_point_id(raw))  # valid UUID


def test_full_pipeline_uses_qdrant_dense_channel(tmp_path, monkeypatch):
    """End to end: the dense channel served by Qdrant contributes candidates."""
    from policy_ai import app as app_module
    from policy_ai.demo.content import HANDBOOK_TEXT

    client = QdrantClient(location=":memory:")
    real_init = QdrantStore.__init__

    def init_with_memory_client(self, settings, dim, client_arg=None):
        real_init(self, settings, dim, client=client)

    monkeypatch.setattr(QdrantStore, "__init__", init_with_memory_client)
    application = app_module.build_app(Settings(data_dir=tmp_path, demo_mode=True))
    assert application.vector_store.name == "qdrant"

    application.ingestion.ingest("handbook.txt", HANDBOOK_TEXT.encode())
    result = application.retrieval.search("How many days of annual leave can be carried forward?")

    assert result.candidates_dense > 0
    assert not result.degraded
    known = {c.id for c in application.retrieval.chunks}
    assert all(p.chunk_id in known for p in result.passages)
