"""Unit tests for retrieval metrics: recall, MRR, nDCG, abstention counting."""

import pytest

from policy_ai.eval.metrics import (
    ndcg_at_k,
    percentile,
    recall_at_k,
    reciprocal_rank,
)


def test_recall_at_k_all_present():
    assert recall_at_k(["a", "b", "c"], ["b", "c"], 10) == 1.0


def test_recall_at_k_partial():
    assert recall_at_k(["a", "x"], ["a", "b", "c"], 10) == pytest.approx(1 / 3)


def test_recall_at_k_respects_k():
    assert recall_at_k(["x", "a"], ["a"], k=1) == 0.0
    assert recall_at_k(["x", "a"], ["a"], k=2) == 1.0


def test_recall_at_k_no_expected():
    assert recall_at_k(["a"], [], 10) == 1.0


def test_mrr_first_rank_is_one():
    assert reciprocal_rank(["a", "b"], ["a"]) == 1.0


def test_mrr_second_rank():
    assert reciprocal_rank(["x", "a"], ["a"]) == 0.5


def test_mrr_not_found():
    assert reciprocal_rank(["x", "y"], ["a"]) == 0.0


def test_ndcg_perfect_ranking():
    assert ndcg_at_k(["a", "b"], ["a", "b"], 10) == 1.0


def test_ndcg_binary_relevance_is_order_independent():
    # With binary relevance and the same set retrieved, order does not change DCG.
    assert ndcg_at_k(["b", "a"], ["a", "b"], 10) == 1.0


def test_ndcg_no_relevance():
    assert ndcg_at_k(["x", "y"], ["a"], 10) == 0.0


def test_ndcg_no_expected():
    assert ndcg_at_k(["a"], [], 10) == 1.0


def test_ndcg_does_not_divide_by_zero():
    # Regression: rank 1 previously produced 1/log2(1) -> ZeroDivisionError.
    assert ndcg_at_k(["a"], ["a"], 10) == 1.0


def test_ndcg_k_larger_than_list():
    assert ndcg_at_k(["a"], ["a"], 100) == 1.0


def test_percentile_basic():
    assert percentile([1, 2, 3, 4, 5], 0.5) == 3
    assert percentile([1, 2, 3, 4, 5], 0.0) == 1
    assert percentile([1, 2, 3, 4, 5], 1.0) == 5


def test_percentile_empty():
    assert percentile([], 0.5) == 0.0