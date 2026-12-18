import pytest


@pytest.fixture
def test_set(client, documents):
    body = {
        "name": "basics",
        "queries": [
            {"query": "What is BM25?", "expected_phrases": ["keyword ranking function"]},
            {"query": "What do dogs like?", "expected_phrases": ["long walks"]},
            {"query": "How are documents split?", "relevant_doc_ids": [documents["rag.txt"]],
             "expected_phrases": ["Chunking splits documents"]},
        ],
    }
    response = client.post("/api/test-sets", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_test_set_crud(client, test_set):
    assert test_set["num_queries"] == 3
    assert [s["id"] for s in client.get("/api/test-sets").json()] == [test_set["id"]]

    added = client.post(f"/api/test-sets/{test_set['id']}/queries", json={"query": "cats?", "expected_phrases": ["Cats"]})
    assert added.status_code == 201
    assert client.get(f"/api/test-sets/{test_set['id']}").json()["num_queries"] == 4

    assert client.delete(f"/api/test-sets/{test_set['id']}/queries/{added.json()['id']}").status_code == 204
    assert client.delete(f"/api/test-sets/{test_set['id']}").status_code == 204
    assert client.get(f"/api/test-sets/{test_set['id']}").status_code == 404


def test_query_requires_a_relevance_label(client):
    response = client.post("/api/test-sets", json={"name": "bad", "queries": [{"query": "q", "expected_phrases": [" "]}]})
    assert response.status_code == 422


def test_run_experiment(client, index_factory, test_set):
    index = index_factory()
    response = client.post(
        "/api/experiments", json={"index_id": index["id"], "test_set_id": test_set["id"], "method": "bm25", "top_k": 3}
    )
    assert response.status_code == 201, response.text
    experiment = response.json()

    metrics = experiment["metrics"]
    assert metrics["num_queries"] == 3
    assert metrics["mrr"] == 1.0  # every answer chunk ranks first for these keyword queries
    assert metrics["recall"] == 1.0
    assert metrics["precision"] == pytest.approx(1 / 3, abs=1e-3)
    assert metrics["latency_p95_ms"] >= metrics["latency_p50_ms"] >= 0
    assert experiment["chunking_strategy"] == "sentence"
    assert experiment["name"] == "test index · bm25 · k=3"

    first = experiment["results"][0]
    assert first["retrieved"][0]["relevant"] is True
    assert first["num_relevant"] == 1


def test_split_answer_is_reported_as_unanswerable(client, documents, index_factory):
    # Tiny fixed-size chunks cut the phrase "keyword ranking function" apart.
    index = index_factory(chunking_strategy="fixed", chunk_size=20, chunk_overlap=0)
    test_set = client.post(
        "/api/test-sets", json={"name": "split", "queries": [{"query": "BM25", "expected_phrases": ["keyword ranking function"]}]}
    ).json()
    experiment = client.post(
        "/api/experiments", json={"index_id": index["id"], "test_set_id": test_set["id"], "method": "vector"}
    ).json()
    assert experiment["metrics"]["unanswerable_queries"] == 1
    assert experiment["metrics"]["recall"] == 0.0


def test_batch_and_list_for_dashboard(client, index_factory, test_set):
    small = index_factory(name="small", chunk_size=60)
    large = index_factory(name="large", chunking_strategy="recursive", chunk_size=400)
    response = client.post(
        "/api/experiments/batch",
        json={"index_ids": [small["id"], large["id"]], "methods": ["vector", "bm25", "hybrid"], "test_set_id": test_set["id"]},
    )
    assert response.status_code == 201, response.text
    assert len(response.json()) == 6

    listed = client.get(f"/api/experiments?test_set_id={test_set['id']}").json()
    assert len(listed) == 6
    assert {e["index_name"] for e in listed} == {"small", "large"}
    hybrid = [e for e in listed if e["search_method"] == "hybrid"]
    assert all(e["alpha"] == 0.5 for e in hybrid)
    assert all(e["alpha"] is None for e in listed if e["search_method"] != "hybrid")


def test_experiment_errors(client, index_factory, test_set):
    index = index_factory()
    empty = client.post("/api/test-sets", json={"name": "empty"}).json()
    assert client.post("/api/experiments", json={"index_id": index["id"], "test_set_id": empty["id"]}).status_code == 400
    assert client.post("/api/experiments", json={"index_id": 999, "test_set_id": test_set["id"]}).status_code == 404
    assert client.post("/api/experiments", json={"index_id": index["id"], "test_set_id": 999}).status_code == 404
    assert client.get("/api/experiments/999").status_code == 404


def test_delete_experiment(client, index_factory, test_set):
    index = index_factory()
    experiment = client.post("/api/experiments", json={"index_id": index["id"], "test_set_id": test_set["id"]}).json()
    assert client.delete(f"/api/experiments/{experiment['id']}").status_code == 204
    assert client.get(f"/api/experiments/{experiment['id']}").status_code == 404
