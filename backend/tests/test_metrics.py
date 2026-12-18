import pytest

from app.services.evaluation import (
    aggregate,
    is_relevant,
    normalize,
    percentile,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


def test_normalize():
    assert normalize("  Hello,   WORLD!\nNew-line ") == "hello world new line"


def test_is_relevant_phrase_matching_ignores_case_and_punctuation():
    assert is_relevant("BM25 is a keyword-ranking function.", 1, ["keyword ranking"], [])
    assert not is_relevant("Dense retrieval", 1, ["keyword ranking"], [])


def test_is_relevant_document_constraint():
    assert is_relevant("anything", 2, [], [2])
    assert not is_relevant("anything", 3, [], [2])
    assert not is_relevant("keyword ranking", 3, ["keyword ranking"], [2])
    assert is_relevant("keyword ranking", 2, ["keyword ranking"], [2])


def test_is_relevant_without_labels_is_false():
    assert not is_relevant("text", 1, [], [])


def test_precision_at_k():
    assert precision_at_k([True, False, True], 3) == pytest.approx(2 / 3)
    # Fewer results than k still divides by k.
    assert precision_at_k([True], 5) == pytest.approx(0.2)


def test_recall_at_k():
    assert recall_at_k([True, False, True], 3, total_relevant=4) == 0.5
    assert recall_at_k([True, True], 2, total_relevant=0) == 0.0
    assert recall_at_k([True, True, True], 3, total_relevant=2) == 1.0  # capped


def test_reciprocal_rank():
    assert reciprocal_rank([False, False, True]) == pytest.approx(1 / 3)
    assert reciprocal_rank([True]) == 1.0
    assert reciprocal_rank([False, False]) == 0.0


def test_percentile():
    assert percentile([10, 20, 30, 40, 50], 50) == 30
    assert percentile([10, 20, 30, 40, 50], 95) == 50
    assert percentile([], 50) == 0.0


def test_aggregate():
    per_query = [
        {"precision": 0.4, "recall": 1.0, "reciprocal_rank": 1.0, "num_relevant": 2, "latency_ms": 10},
        {"precision": 0.0, "recall": 0.0, "reciprocal_rank": 0.0, "num_relevant": 0, "latency_ms": 30},
    ]
    metrics = aggregate(per_query)
    assert metrics["precision"] == 0.2
    assert metrics["recall"] == 0.5
    assert metrics["mrr"] == 0.5
    assert metrics["hit_rate"] == 0.5
    assert metrics["latency_mean_ms"] == 20
    assert metrics["num_queries"] == 2
    assert metrics["unanswerable_queries"] == 1
