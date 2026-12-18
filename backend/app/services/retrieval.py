"""Vector, BM25 and hybrid retrieval over an index."""

import sqlite3
import threading
import time
from dataclasses import dataclass

import numpy as np

from app.services.bm25 import BM25Index
from app.services.vector_store import VectorStore

SEARCH_METHODS = ("vector", "bm25", "hybrid")
HYBRID_CANDIDATE_FACTOR = 4  # each retriever contributes top_k * factor candidates


@dataclass
class ScoredChunk:
    chunk_id: str
    score: float
    vector_score: float | None = None
    bm25_score: float | None = None


class Retriever:
    """Runs searches for indexes. Keeps an in-memory BM25 index per search index."""

    def __init__(self, embedder, store: VectorStore):
        self.embedder = embedder
        self.store = store
        self._bm25_cache: dict[int, tuple[int, BM25Index, list[str]]] = {}
        self._lock = threading.Lock()

    # -- public API ---------------------------------------------------------------------------
    def search(
        self,
        db: sqlite3.Connection,
        index: dict,
        query: str,
        method: str = "vector",
        top_k: int = 5,
        alpha: float = 0.5,
    ) -> tuple[list[dict], float]:
        """Return (results, latency_ms). Results are ranked chunk dicts with source info."""
        if method not in SEARCH_METHODS:
            raise ValueError(f"Unknown search method '{method}'. Choose one of {SEARCH_METHODS}.")
        # One-time setup (model loading, BM25 index build) is kept out of the measured latency.
        if method != "bm25" and hasattr(self.embedder, "load"):
            self.embedder.load(index["embedding_model"])
        if method != "vector":
            self._bm25_index(db, index)
        started = time.perf_counter()
        if method == "vector":
            scored = self._vector(index, query, top_k)
        elif method == "bm25":
            scored = self._bm25(db, index, query, top_k)
        else:
            scored = self._hybrid(db, index, query, top_k, alpha)
        latency_ms = (time.perf_counter() - started) * 1000
        return self._attach_chunks(db, scored), latency_ms

    # -- retrievers ---------------------------------------------------------------------------
    def _embed_query(self, index: dict, query: str) -> np.ndarray:
        return self.embedder.encode(index["embedding_model"], [query], is_query=True)[0]

    def _vector(self, index: dict, query: str, k: int) -> list[ScoredChunk]:
        hits = self.store.query(index["collection_name"], self._embed_query(index, query), k)
        return [ScoredChunk(cid, score, vector_score=score) for cid, score in hits]

    def _bm25_scores(self, db: sqlite3.Connection, index: dict, query: str) -> tuple[np.ndarray, list[str]]:
        bm25, chunk_ids = self._bm25_index(db, index)
        return bm25.scores(query), chunk_ids

    def _bm25(self, db: sqlite3.Connection, index: dict, query: str, k: int) -> list[ScoredChunk]:
        scores, chunk_ids = self._bm25_scores(db, index, query)
        order = np.argsort(-scores, kind="stable")[:k]
        return [
            ScoredChunk(chunk_ids[i], float(scores[i]), bm25_score=float(scores[i]))
            for i in order
            if scores[i] > 0  # a chunk with no query terms is not a keyword match
        ]

    def _hybrid(self, db: sqlite3.Connection, index: dict, query: str, k: int, alpha: float) -> list[ScoredChunk]:
        if not 0.0 <= alpha <= 1.0:
            raise ValueError("alpha must be between 0 and 1.")
        n_candidates = max(k * HYBRID_CANDIDATE_FACTOR, 20)
        query_vector = self._embed_query(index, query)

        vector_scores = dict(self.store.query(index["collection_name"], query_vector, n_candidates))
        bm25_all, chunk_ids = self._bm25_scores(db, index, query)
        bm25_lookup = dict(zip(chunk_ids, bm25_all.tolist()))
        bm25_top = [chunk_ids[i] for i in np.argsort(-bm25_all, kind="stable")[:n_candidates] if bm25_all[i] > 0]

        # Score every candidate with both retrievers so the fusion is fair.
        missing = [cid for cid in bm25_top if cid not in vector_scores]
        if missing:
            embeddings = self.store.get_embeddings(index["collection_name"], missing)
            for cid, emb in embeddings.items():
                vector_scores[cid] = float(np.dot(emb, query_vector))
        candidates = list(dict.fromkeys([*vector_scores, *bm25_top]))
        vec = _min_max([vector_scores[c] for c in candidates])
        kw = _min_max([bm25_lookup.get(c, 0.0) for c in candidates])

        fused = [
            ScoredChunk(cid, alpha * v + (1 - alpha) * b, vector_score=vector_scores[cid], bm25_score=bm25_lookup.get(cid, 0.0))
            for cid, v, b in zip(candidates, vec, kw)
        ]
        fused.sort(key=lambda s: s.score, reverse=True)
        return fused[:k]

    # -- helpers ------------------------------------------------------------------------------
    def _bm25_index(self, db: sqlite3.Connection, index: dict) -> tuple[BM25Index, list[str]]:
        with self._lock:
            cached = self._bm25_cache.get(index["id"])
            if cached and cached[0] == index["num_chunks"]:
                return cached[1], cached[2]
            rows = db.execute(
                "SELECT id, text FROM chunks WHERE index_id = ? ORDER BY rowid", (index["id"],)
            ).fetchall()
            bm25 = BM25Index([r["text"] for r in rows])
            chunk_ids = [r["id"] for r in rows]
            self._bm25_cache[index["id"]] = (index["num_chunks"], bm25, chunk_ids)
            return bm25, chunk_ids

    def forget(self, index_id: int) -> None:
        with self._lock:
            self._bm25_cache.pop(index_id, None)

    @staticmethod
    def _attach_chunks(db: sqlite3.Connection, scored: list[ScoredChunk]) -> list[dict]:
        if not scored:
            return []
        ids = [s.chunk_id for s in scored]
        placeholders = ",".join("?" * len(ids))
        rows = db.execute(
            "SELECT c.id, c.document_id, d.filename, c.position, c.text, c.start_char, c.end_char "
            f"FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.id IN ({placeholders})",
            ids,
        ).fetchall()
        by_id = {r["id"]: dict(r) for r in rows}
        results = []
        for s in scored:
            chunk = by_id.get(s.chunk_id)
            if chunk is None:  # vector exists but chunk row was removed
                continue
            results.append(
                {
                    "rank": len(results) + 1,
                    "chunk_id": s.chunk_id,
                    "score": round(s.score, 6),
                    "vector_score": None if s.vector_score is None else round(s.vector_score, 6),
                    "bm25_score": None if s.bm25_score is None else round(s.bm25_score, 6),
                    **{k: v for k, v in chunk.items() if k != "id"},
                }
            )
        return results


def _min_max(values: list[float]) -> list[float]:
    if not values:
        return []
    low, high = min(values), max(values)
    if high - low < 1e-12:
        return [1.0 if high > 0 else 0.0 for _ in values]
    return [(v - low) / (high - low) for v in values]
