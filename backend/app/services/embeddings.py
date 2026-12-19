"""Sentence Transformers embedding service with a per-model cache."""

import gc
import os
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import numpy as np

# Some models are trained with an instruction prefix for queries.
QUERY_PREFIXES = {
    "BAAI/bge-small-en-v1.5": "Represent this sentence for searching relevant passages: ",
    "BAAI/bge-base-en-v1.5": "Represent this sentence for searching relevant passages: ",
}


class EmbeddingError(RuntimeError):
    pass


class SentenceTransformerEmbedder:
    """Loads models lazily and keeps them in memory; encodes normalized vectors.

    All model work runs on one dedicated thread, so concurrent requests never use a model
    at the same time and background index builds don't race with queries.

    Torch is capped at a few CPU threads (RL_TORCH_THREADS, default 4): with many threads,
    waking them after an idle period costs hundreds of milliseconds per query, which would
    dominate the measured retrieval latency. Batch indexing speed is barely affected.

    On small hosts, RL_MAX_LOADED_MODELS limits how many models stay in memory at once; the
    least recently used model is unloaded first. Unset or 0 means no limit.
    """

    def __init__(
        self,
        batch_size: int = 32,
        torch_threads: int | None = None,
        max_loaded_models: int | None = None,
    ):
        self.batch_size = batch_size
        self.torch_threads = torch_threads or int(os.getenv("RL_TORCH_THREADS", "4"))
        if max_loaded_models is None:
            max_loaded_models = int(os.getenv("RL_MAX_LOADED_MODELS", "0"))
        self.max_loaded_models = max_loaded_models
        self._models: OrderedDict = OrderedDict()
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="embedder")

    def _model(self, name: str):
        """Must only be called on the worker thread."""
        if name in self._models:
            self._models.move_to_end(name)
        else:
            self._evict_for_new_model()
            import torch
            from sentence_transformers import SentenceTransformer  # heavy import, done lazily

            torch.set_num_threads(self.torch_threads)

            try:
                model = SentenceTransformer(name)
            except Exception as exc:  # network errors, unknown model names, ...
                raise EmbeddingError(f"Could not load embedding model '{name}': {exc}") from exc
            model.encode(["warm up"], show_progress_bar=False)  # first call is slow (torch warm-up)
            self._models[name] = model
        return self._models[name]

    def _evict_for_new_model(self) -> None:
        if self.max_loaded_models <= 0:
            return
        evicted = False
        while len(self._models) >= self.max_loaded_models:
            self._models.popitem(last=False)
            evicted = True
        if evicted:
            gc.collect()  # release the old model's tensors before the new one is loaded

    def load(self, model_name: str) -> None:
        """Load a model ahead of time so its load time is not counted as query latency."""
        self._worker.submit(self._model, model_name).result()

    def encode(self, model_name: str, texts: list[str], is_query: bool = False) -> np.ndarray:
        if is_query:
            texts = [QUERY_PREFIXES.get(model_name, "") + t for t in texts]
        return self._worker.submit(self._encode, model_name, texts).result()

    def _encode(self, model_name: str, texts: list[str]) -> np.ndarray:
        vectors = self._model(model_name).encode(
            texts, batch_size=self.batch_size, normalize_embeddings=True, show_progress_bar=False
        )
        return np.asarray(vectors, dtype=np.float32)
