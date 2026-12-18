def test_build_index_and_inspect_chunks(client, documents, index_factory, embedder):
    index = index_factory()
    assert index["num_chunks"] > 0
    assert index["build_seconds"] is not None
    assert sorted(index["document_ids"]) == sorted(documents.values())

    chunks = client.get(f"/api/indexes/{index['id']}/chunks?limit=500").json()
    assert len(chunks) == index["num_chunks"]
    doc = client.get(f"/api/documents/{chunks[0]['document_id']}").json()
    assert doc["text"][chunks[0]["start_char"]:chunks[0]["end_char"]] == chunks[0]["text"]

    # Every chunk was embedded once, as passages (not queries).
    assert embedder.calls == [("all-MiniLM-L6-v2", index["num_chunks"], False)]


def test_index_subset_of_documents(client, documents, index_factory):
    index = index_factory(document_ids=[documents["pets.txt"]])
    chunks = client.get(f"/api/indexes/{index['id']}/chunks").json()
    assert {c["document_id"] for c in chunks} == {documents["pets.txt"]}


def test_chunk_filter_by_document(client, documents, index_factory):
    index = index_factory()
    chunks = client.get(f"/api/indexes/{index['id']}/chunks?document_id={documents['bm25.md']}").json()
    assert chunks and all(c["filename"] == "bm25.md" for c in chunks)


def test_index_validation_errors(client, documents):
    assert client.post("/api/indexes", json={"name": "x", "embedding_model": "nope"}).status_code == 400
    assert client.post("/api/indexes", json={"name": "x", "document_ids": [999]}).status_code == 400
    assert client.post("/api/indexes", json={"name": "x", "chunk_size": 100, "chunk_overlap": 100}).status_code == 422
    assert client.post("/api/indexes", json={"name": "x", "chunking_strategy": "magic"}).status_code == 422


def test_index_requires_documents(client):
    assert client.post("/api/indexes", json={"name": "empty"}).status_code == 400


def test_failed_build_is_recorded(client, documents, embedder):
    def broken_encode(*args, **kwargs):
        raise RuntimeError("model exploded")

    embedder.encode = broken_encode
    response = client.post("/api/indexes", json={"name": "broken"})
    index = client.get(f"/api/indexes/{response.json()['id']}").json()
    assert index["status"] == "failed"
    assert "model exploded" in index["error"]


def test_delete_index(client, index_factory):
    index = index_factory()
    assert client.delete(f"/api/indexes/{index['id']}").status_code == 204
    assert client.get(f"/api/indexes/{index['id']}").status_code == 404


def test_deleting_document_updates_indexes(client, documents, index_factory):
    index = index_factory()
    client.delete(f"/api/documents/{documents['pets.txt']}")
    updated = client.get(f"/api/indexes/{index['id']}").json()
    assert documents["pets.txt"] not in updated["document_ids"]
    chunks = client.get(f"/api/indexes/{index['id']}/chunks?limit=500").json()
    assert len(chunks) == updated["num_chunks"] < index["num_chunks"]


def test_options(client):
    options = client.get("/api/options").json()
    assert "all-MiniLM-L6-v2" in options["embedding_models"]
    assert options["chunking_strategies"] == ["fixed", "recursive", "sentence"]
