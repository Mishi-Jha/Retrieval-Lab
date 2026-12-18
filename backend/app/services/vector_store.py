"""Thin wrapper around a persistent ChromaDB client."""

from pathlib import Path

import chromadb
import numpy as np
from chromadb.config import Settings as ChromaSettings

ADD_BATCH_SIZE = 1000


class VectorStore:
    def __init__(self, path: Path):
        self.client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
        )

    def create_collection(self, name: str):
        self.delete_collection(name)
        return self.client.create_collection(name=name, metadata={"hnsw:space": "cosine"})

    def delete_collection(self, name: str) -> None:
        try:
            self.client.delete_collection(name)
        except Exception:  # Chroma raises different error types for "not found" across versions
            pass

    def add(self, name: str, ids: list[str], embeddings: np.ndarray, metadatas: list[dict]) -> None:
        collection = self.client.get_collection(name)
        for start in range(0, len(ids), ADD_BATCH_SIZE):
            end = start + ADD_BATCH_SIZE
            collection.add(
                ids=ids[start:end],
                embeddings=embeddings[start:end].tolist(),
                metadatas=metadatas[start:end],
            )

    def query(self, name: str, embedding: np.ndarray, k: int) -> list[tuple[str, float]]:
        """Return (chunk_id, cosine_similarity) pairs, best first."""
        collection = self.client.get_collection(name)
        count = collection.count()
        if count == 0:
            return []
        result = collection.query(query_embeddings=[embedding.tolist()], n_results=min(k, count))
        return [(cid, 1.0 - dist) for cid, dist in zip(result["ids"][0], result["distances"][0])]

    def get_embeddings(self, name: str, ids: list[str]) -> dict[str, np.ndarray]:
        result = self.client.get_collection(name).get(ids=ids, include=["embeddings"])
        return {cid: np.asarray(emb, dtype=np.float32) for cid, emb in zip(result["ids"], result["embeddings"])}

    def delete_document(self, name: str, document_id: int) -> None:
        try:
            self.client.get_collection(name).delete(where={"document_id": document_id})
        except Exception:
            pass
