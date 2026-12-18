import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.helpers import FakeEmbedder

DOCS = {
    "rag.txt": (
        "Retrieval augmented generation combines a retriever with a language model. "
        "The retriever finds passages that are relevant to the user question.\n\n"
        "Chunking splits documents into smaller passages before they are embedded."
    ),
    "bm25.md": (
        "# BM25\n\nBM25 is a keyword ranking function based on term frequency and "
        "inverse document frequency. It works well for exact keyword matches such as product codes."
    ),
    "pets.txt": "Cats are independent animals. Dogs enjoy long walks in the park.",
}


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(data_dir=tmp_path / "data")


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def client(settings, embedder) -> TestClient:
    app = create_app(settings, embedder=embedder)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def documents(client) -> dict[str, int]:
    """Upload the sample corpus; returns filename -> document id."""
    ids = {}
    for name, text in DOCS.items():
        response = client.post("/api/documents", files={"file": (name, text.encode())})
        assert response.status_code == 201, response.text
        ids[name] = response.json()["id"]
    return ids


@pytest.fixture
def index_factory(client, documents):
    def make(**overrides) -> dict:
        body = {"name": "test index", "chunking_strategy": "sentence", "chunk_size": 120, "chunk_overlap": 0}
        body.update(overrides)
        response = client.post("/api/indexes", json=body)
        assert response.status_code == 202, response.text
        index = client.get(f"/api/indexes/{response.json()['id']}").json()
        assert index["status"] == "ready", index
        return index

    return make
