import pytest


def search(client, index_id, query, **params):
    response = client.post("/api/search", json={"index_id": index_id, "query": query, **params})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("method", ["vector", "bm25", "hybrid"])
def test_search_methods_find_relevant_chunk(client, index_factory, method):
    index = index_factory()
    body = search(client, index["id"], "BM25 keyword ranking function", method=method, top_k=3)
    assert body["method"] == method
    assert body["latency_ms"] >= 0
    top = body["results"][0]
    assert top["filename"] == "bm25.md"
    assert top["rank"] == 1
    assert "BM25" in top["text"]

    doc = client.get(f"/api/documents/{top['document_id']}").json()
    assert doc["text"][top["start_char"]:top["end_char"]] == top["text"]


def test_results_are_sorted_and_limited(client, index_factory):
    index = index_factory()
    results = search(client, index["id"], "retriever passages", method="vector", top_k=2)["results"]
    assert len(results) == 2
    assert results[0]["score"] >= results[1]["score"]


def test_bm25_returns_only_keyword_matches(client, index_factory):
    index = index_factory()
    results = search(client, index["id"], "dogs", method="bm25", top_k=10)["results"]
    assert [r["filename"] for r in results] == ["pets.txt"]
    assert results[0]["vector_score"] is None


def test_hybrid_reports_both_component_scores(client, index_factory):
    index = index_factory()
    body = search(client, index["id"], "keyword ranking", method="hybrid", top_k=3, alpha=0.3)
    assert body["alpha"] == 0.3
    for result in body["results"]:
        assert result["vector_score"] is not None
        assert result["bm25_score"] is not None
        assert 0.0 <= result["score"] <= 1.0


def test_hybrid_alpha_extremes_match_single_retrievers(client, index_factory):
    index = index_factory()
    query = "language model retriever"
    vector_ids = [r["chunk_id"] for r in search(client, index["id"], query, method="vector", top_k=3)["results"]]
    hybrid_ids = [r["chunk_id"] for r in search(client, index["id"], query, method="hybrid", top_k=3, alpha=1.0)["results"]]
    assert hybrid_ids == vector_ids

    bm25_ids = [r["chunk_id"] for r in search(client, index["id"], query, method="bm25", top_k=1)["results"]]
    hybrid_kw = search(client, index["id"], query, method="hybrid", top_k=1, alpha=0.0)["results"]
    assert [r["chunk_id"] for r in hybrid_kw] == bm25_ids


def test_query_embedded_as_query(client, index_factory, embedder):
    index = index_factory(embedding_model="BAAI/bge-small-en-v1.5")
    search(client, index["id"], "anything", method="vector")
    assert embedder.calls[-1] == ("BAAI/bge-small-en-v1.5", 1, True)


def test_search_errors(client, index_factory):
    index = index_factory()
    assert client.post("/api/search", json={"index_id": 999, "query": "x"}).status_code == 404
    assert client.post("/api/search", json={"index_id": index["id"], "query": ""}).status_code == 422
    assert client.post("/api/search", json={"index_id": index["id"], "query": "x", "method": "magic"}).status_code == 422
    assert client.post("/api/search", json={"index_id": index["id"], "query": "x", "alpha": 2}).status_code == 422


def test_search_on_failed_index_conflicts(client, documents, embedder):
    original = embedder.encode
    embedder.encode = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
    index_id = client.post("/api/indexes", json={"name": "broken"}).json()["id"]
    embedder.encode = original
    assert client.post("/api/search", json={"index_id": index_id, "query": "x"}).status_code == 409


def test_bm25_cache_refreshes_after_document_delete(client, documents, index_factory):
    index = index_factory()
    assert search(client, index["id"], "dogs", method="bm25")["results"]
    client.delete(f"/api/documents/{documents['pets.txt']}")
    assert search(client, index["id"], "dogs", method="bm25")["results"] == []
