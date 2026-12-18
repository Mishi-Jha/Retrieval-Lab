"""Sentence Transformers embedding service with a per-model cache."""

import threading

import numpy as np

# Some models are trained with an instruction prefix for queries.
QUERY_PREFIXES = {
    "BAAI/bge-small-en-v1.5": "Represent this sentence for searching relevant passages: ",
    "BAAI/bge-base-en-v1.5": "Represent this sentence for searching relevant passages: ",
}


class EmbeddingError(RuntimeError):
    pass


class SentenceTransformerEmbedder:
    """Loads models lazily and keeps them in memory; encodes normalized vectors."""

    def __init__(self, batch_size: int = 32):
        self.batch_size = batch_size
        self._models: dict = {}
        self._lock = threading.Lock()

    def _model(self, name: str):
        with self._lock:
            if name not in self._models:
                from sentence_transformers import SentenceTransformer  # heavy import, done lazily

                try:
                    self._models[name] = SentenceTransformer(name)
                except Exception as exc:  # network errors, unknown model names, ...
                    raise EmbeddingError(f"Could not load embedding model '{name}': {exc}") from exc
            return self._models[name]

    def encode(self, model_name: str, texts: list[str], is_query: bool = False) -> np.ndarray:
        if is_query:
            texts = [QUERY_PREFIXES.get(model_name, "") + t for t in texts]
        vectors = self._model(model_name).encode(
            texts, batch_size=self.batch_size, normalize_embeddings=True, show_progress_bar=False
        )
        return np.asarray(vectors, dtype=np.float32)
