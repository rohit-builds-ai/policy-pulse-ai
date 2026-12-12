import pytest

from policy_ai.retrieve.qdrant_store import LocalVectorStore


def _store() -> LocalVectorStore:
    store = LocalVectorStore(2)
    store.upsert(
        [
            {"id": "a", "vector": [2.0, 0.0], "payload": {"document_id": "d1"}},
            {"id": "b", "vector": [1.0, 1.0], "payload": {"document_id": "d2"}},
            {"id": "c", "vector": [0.0, 5.0], "payload": {"document_id": "d2"}},
        ]
    )
    return store


def test_ranks_by_cosine_not_magnitude():
    hits = _store().search([1.0, 0.0], 2)
    assert [h[0] for h in hits] == ["a", "b"]
    assert hits[0][1] == pytest.approx(1.0)
    assert hits[1][1] == pytest.approx(0.7071, abs=1e-4)


def test_filter_applies_before_the_limit():
    assert [h[0] for h in _store().search([1.0, 0.0], 1, {"d2"})] == ["b"]


def test_search_reflects_changes_after_the_index_was_built():
    store = _store()
    store.search([1.0, 0.0], 1)
    store.delete_document("d1")
    assert [h[0] for h in store.search([1.0, 0.0], 5)] == ["b", "c"]
    store.clear()
    assert store.search([1.0, 0.0], 5) == []


def test_zero_query_and_wrong_size():
    store = _store()
    assert all(score == 0 for _, score in store.search([0.0, 0.0], 3))
    with pytest.raises(ValueError):
        store.upsert([{"id": "x", "vector": [1.0], "payload": {}}])
