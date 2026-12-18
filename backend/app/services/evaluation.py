"""Retrieval evaluation: relevance judgement, metrics and experiment runs.

Relevance is defined independently of chunking, so different chunking configurations
can be compared on the same labelled queries:

  * expected_phrases - a chunk is relevant if it contains any of these phrases
                       (case, punctuation and whitespace are ignored);
  * relevant_doc_ids - a chunk is relevant only if it comes from one of these documents.

When both are given, both must hold. When only documents are given, any chunk of those
documents is relevant.
"""

import json
import re
import sqlite3
import statistics

from app.services.retrieval import Retriever

SNIPPET_CHARS = 300


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", text.lower()).split())


def is_relevant(chunk_text: str, document_id: int, phrases: list[str], doc_ids: list[int]) -> bool:
    if doc_ids and document_id not in doc_ids:
        return False
    if phrases:
        normalized = normalize(chunk_text)
        return any(normalize(p) in normalized for p in phrases if normalize(p))
    return bool(doc_ids)


# -- metrics -------------------------------------------------------------------------------------
def precision_at_k(flags: list[bool], k: int) -> float:
    return sum(flags[:k]) / k if k > 0 else 0.0


def recall_at_k(flags: list[bool], k: int, total_relevant: int) -> float:
    return min(sum(flags[:k]) / total_relevant, 1.0) if total_relevant > 0 else 0.0


def reciprocal_rank(flags: list[bool]) -> float:
    for rank, relevant in enumerate(flags, start=1):
        if relevant:
            return 1.0 / rank
    return 0.0


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(pct / 100 * (len(ordered) - 1))))
    return ordered[index]


def aggregate(per_query: list[dict]) -> dict:
    if not per_query:
        return {}
    latencies = [q["latency_ms"] for q in per_query]
    return {
        "precision": round(statistics.fmean(q["precision"] for q in per_query), 4),
        "recall": round(statistics.fmean(q["recall"] for q in per_query), 4),
        "mrr": round(statistics.fmean(q["reciprocal_rank"] for q in per_query), 4),
        "hit_rate": round(statistics.fmean(1.0 if q["reciprocal_rank"] > 0 else 0.0 for q in per_query), 4),
        "latency_mean_ms": round(statistics.fmean(latencies), 2),
        "latency_p50_ms": round(percentile(latencies, 50), 2),
        "latency_p95_ms": round(percentile(latencies, 95), 2),
        "num_queries": len(per_query),
        # Queries whose answer phrase does not appear in any single chunk of this index,
        # typically because chunking split it across a boundary.
        "unanswerable_queries": sum(1 for q in per_query if q["num_relevant"] == 0),
    }


# -- experiment runner -------------------------------------------------------------------------
def run_experiment(
    db: sqlite3.Connection,
    retriever: Retriever,
    index: dict,
    queries: list[dict],
    method: str,
    top_k: int,
    alpha: float,
) -> tuple[dict, list[dict]]:
    """Evaluate every query against the index. Returns (aggregate_metrics, per_query_results)."""
    all_chunks = db.execute(
        "SELECT document_id, text FROM chunks WHERE index_id = ?", (index["id"],)
    ).fetchall()

    per_query = []
    for q in queries:
        phrases, doc_ids = q["expected_phrases"], q["relevant_doc_ids"]
        total_relevant = sum(1 for c in all_chunks if is_relevant(c["text"], c["document_id"], phrases, doc_ids))

        results, latency_ms = retriever.search(db, index, q["query"], method=method, top_k=top_k, alpha=alpha)
        flags = [is_relevant(r["text"], r["document_id"], phrases, doc_ids) for r in results]
        per_query.append(
            {
                "test_query_id": q["id"],
                "query": q["query"],
                "retrieved": [
                    {
                        "rank": r["rank"],
                        "chunk_id": r["chunk_id"],
                        "score": r["score"],
                        "relevant": flag,
                        "filename": r["filename"],
                        "text": r["text"][:SNIPPET_CHARS],
                    }
                    for r, flag in zip(results, flags)
                ],
                "precision": precision_at_k(flags, top_k),
                "recall": recall_at_k(flags, top_k, total_relevant),
                "reciprocal_rank": reciprocal_rank(flags),
                "num_relevant": total_relevant,
                "latency_ms": round(latency_ms, 2),
            }
        )
    return aggregate(per_query), per_query


def save_experiment(
    db: sqlite3.Connection,
    name: str,
    index_id: int,
    test_set_id: int,
    method: str,
    top_k: int,
    alpha: float | None,
    metrics: dict,
    per_query: list[dict],
) -> int:
    cursor = db.execute(
        "INSERT INTO experiments (name, index_id, test_set_id, search_method, top_k, alpha, metrics) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (name, index_id, test_set_id, method, top_k, alpha, json.dumps(metrics)),
    )
    experiment_id = cursor.lastrowid
    db.executemany(
        "INSERT INTO experiment_results (experiment_id, test_query_id, query, retrieved, precision, recall, "
        "reciprocal_rank, num_relevant, latency_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                experiment_id,
                q["test_query_id"],
                q["query"],
                json.dumps(q["retrieved"]),
                q["precision"],
                q["recall"],
                q["reciprocal_rank"],
                q["num_relevant"],
                q["latency_ms"],
            )
            for q in per_query
        ],
    )
    return experiment_id
