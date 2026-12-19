"""Model cache limits of the real embedder, with Sentence Transformers replaced by a fake."""

import numpy as np
import pytest
import sentence_transformers

from app.services.embeddings import SentenceTransformerEmbedder


class FakeModel:
    loads: list[str] = []

    def __init__(self, name):
        FakeModel.loads.append(name)

    def encode(self, texts, **kwargs):
        return np.ones((len(texts), 4), dtype=np.float32)


@pytest.fixture(autouse=True)
def fake_models(monkeypatch):
    FakeModel.loads = []
    monkeypatch.setattr(sentence_transformers, "SentenceTransformer", FakeModel)


def test_unlimited_cache_keeps_every_model():
    embedder = SentenceTransformerEmbedder(max_loaded_models=0)
    for name in ["a", "b", "a", "b"]:
        embedder.load(name)
    assert FakeModel.loads == ["a", "b"]
    assert list(embedder._models) == ["a", "b"]


def test_limit_unloads_least_recently_used_model():
    embedder = SentenceTransformerEmbedder(max_loaded_models=2)
    embedder.load("a")
    embedder.load("b")
    embedder.load("a")  # "a" is now the most recently used
    embedder.load("c")  # evicts "b"
    assert list(embedder._models) == ["a", "c"]
    embedder.load("b")  # reloaded, evicts "a"
    assert FakeModel.loads == ["a", "b", "c", "b"]
    assert list(embedder._models) == ["c", "b"]


def test_single_model_limit_still_encodes():
    embedder = SentenceTransformerEmbedder(max_loaded_models=1)
    assert embedder.encode("a", ["x", "y"]).shape == (2, 4)
    assert embedder.encode("b", ["x"], is_query=True).shape == (1, 4)
    assert list(embedder._models) == ["b"]


def test_limit_read_from_environment(monkeypatch):
    monkeypatch.setenv("RL_MAX_LOADED_MODELS", "1")
    assert SentenceTransformerEmbedder().max_loaded_models == 1
