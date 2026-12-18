from tests.helpers import make_pdf


def upload(client, name: str, content: bytes):
    return client.post("/api/documents", files={"file": (name, content)})


def test_upload_list_get_delete(client):
    response = upload(client, "notes.md", b"# Heading\n\nBody text about **RAG**.")
    assert response.status_code == 201, response.text
    doc = response.json()
    assert doc["file_type"] == "markdown"
    assert doc["char_count"] > 0

    listed = client.get("/api/documents").json()
    assert [d["id"] for d in listed] == [doc["id"]]

    detail = client.get(f"/api/documents/{doc['id']}").json()
    assert detail["text"] == "Heading\n\nBody text about RAG."

    assert client.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert client.get(f"/api/documents/{doc['id']}").status_code == 404


def test_upload_pdf(client):
    response = upload(client, "paper.pdf", make_pdf(["Dense retrieval uses embeddings."]))
    assert response.status_code == 201, response.text
    assert response.json()["file_type"] == "pdf"


def test_upload_rejects_unsupported_type(client):
    assert upload(client, "image.png", b"\x89PNG").status_code == 415


def test_upload_rejects_empty_file(client):
    assert upload(client, "empty.txt", b"").status_code == 400


def test_upload_rejects_corrupt_pdf(client):
    assert upload(client, "broken.pdf", b"garbage").status_code == 422


def test_upload_rejects_oversized_file(client, settings):
    settings.max_upload_mb = 0
    assert upload(client, "big.txt", b"some text").status_code == 413


def test_upload_path_traversal_filename_is_sanitized(client, settings):
    assert upload(client, "../../evil.txt", b"text").status_code == 201
    assert not (settings.data_dir.parent / "evil.txt").exists()
    assert any(p.name.endswith("evil.txt") for p in settings.upload_dir.iterdir())
