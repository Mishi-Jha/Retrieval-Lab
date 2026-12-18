"""Integration test with a real Sentence Transformers model (skipped if it cannot be loaded)."""

import numpy as np
import pytest

from app.services.embeddings import EmbeddingError, SentenceTransformerEmbedder


@pytest.fixture(scope="module")
def real_embedder():
    embedder = SentenceTransformerEmbedder()
    try:
        embedder.encode("all-MiniLM-L6-v2", ["warm up"])
    except EmbeddingError as exc:
        pytest.skip(f"embedding model unavailable: {exc}")
    return embedder


def test_real_model_ranks_semantically(real_embedder):
    passages = ["The cat sat on the mat.", "Stock markets fell sharply today.", "A kitten is resting on a rug."]
    vectors = real_embedder.encode("all-MiniLM-L6-v2", passages)
    assert vectors.shape == (3, 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4)

    query = real_embedder.encode("all-MiniLM-L6-v2", ["small cat on a carpet"], is_query=True)[0]
    scores = vectors @ query
    assert scores[1] == scores.min()


def test_unknown_model_raises():
    with pytest.raises(EmbeddingError):
        SentenceTransformerEmbedder().encode("definitely/not-a-real-model-xyz", ["x"])
