"""Unit tests for BM25: non-negative scores, correct ranking, no silent zeros."""

from policy_ai.retrieve.bm25 import BM25Retriever, idf


def _doc(cid, doc_id, text):
    return {"id": cid, "document_id": doc_id, "content": text}


def test_idf_is_non_negative():
    assert idf(1, 1) > 0
    assert idf(100, 50) > 0
    assert idf(100, 100) > 0


def test_returns_zero_not_negative_for_rare_terms():
    r = BM25Retriever()
    r.rebuild([_doc("a", "d1", "annual leave accrual policy")])
    scores = r.get_scores("annual leave")
    assert all(s >= 0 for s in scores)
    assert any(s > 0 for s in scores)


def test_ranks_most_relevant_first():
    r = BM25Retriever()
    r.rebuild(
        [
            _doc("a", "d1", "parental leave is sixteen weeks"),
            _doc("b", "d2", "office kitchen is open"),
            _doc("c", "d3", "parental leave for adoption is sixteen weeks"),
        ]
    )
    hits = r.search("parental leave", 3)
    assert hits[0].chunk_id in {"a", "c"}
    assert all(h.score > 0 for h in hits)


def test_no_hits_returns_empty():
    r = BM25Retriever()
    r.rebuild([_doc("a", "d1", "annual leave")])
    assert r.search("completely unrelated term", 5) == []


def test_rebuild_is_idempotent():
    r = BM25Retriever()
    docs = [_doc("a", "d1", "annual leave accrual")]
    r.rebuild(docs)
    first = r.search("annual leave", 5)
    r.rebuild(docs)
    second = r.search("annual leave", 5)
    assert [h.chunk_id for h in first] == [h.chunk_id for h in second]


def test_empty_corpus():
    r = BM25Retriever()
    r.rebuild([])
    assert len(r) == 0
    assert r.search("anything", 5) == []


def test_term_in_every_document_still_scores():
    # Regression: the old ATIRE idf floored these to exactly zero.
    r = BM25Retriever()
    r.rebuild(
        [
            _doc("a", "d1", "leave policy leave policy leave"),
            _doc("b", "d2", "leave policy leave policy leave"),
        ]
    )
    assert all(s >= 0 for s in r.get_scores("leave"))
    assert len(r.search("leave policy", 5)) == 2