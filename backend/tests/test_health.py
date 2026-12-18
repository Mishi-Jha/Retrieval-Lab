from app.database import connect


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_schema_created(client, settings):
    with connect(settings.db_path) as conn:
        tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"documents", "indexes", "chunks", "test_sets", "test_queries", "experiments"} <= tables
