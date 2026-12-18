"""Load the demo: upload sample documents, build contrasting indexes and run every experiment.

Usage (with the API server running):
    python scripts/seed_demo.py [--api http://127.0.0.1:8000]
"""

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"

# Configurations chosen to show different failure modes side by side.
INDEXES = [
    {"name": "Tiny fixed chunks", "chunking_strategy": "fixed", "chunk_size": 80, "chunk_overlap": 0,
     "embedding_model": "all-MiniLM-L6-v2"},
    {"name": "Recursive 400", "chunking_strategy": "recursive", "chunk_size": 400, "chunk_overlap": 50,
     "embedding_model": "all-MiniLM-L6-v2"},
    {"name": "Sentence 300", "chunking_strategy": "sentence", "chunk_size": 300, "chunk_overlap": 60,
     "embedding_model": "all-MiniLM-L6-v2"},
    {"name": "Recursive 400 (bge)", "chunking_strategy": "recursive", "chunk_size": 400, "chunk_overlap": 50,
     "embedding_model": "BAAI/bge-small-en-v1.5"},
]


def main() -> int:
    # Windows consoles may not be UTF-8; never crash on characters like "α".
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://127.0.0.1:8000", help="Backend base URL")
    args = parser.parse_args()
    client = httpx.Client(base_url=f"{args.api.rstrip('/')}/api", timeout=600)

    try:
        client.get("/health").raise_for_status()
    except httpx.HTTPError:
        print(f"Cannot reach the API at {args.api}. Start it first: uvicorn app.main:app", file=sys.stderr)
        return 1

    print("Uploading documents...")
    existing = {d["filename"]: d["id"] for d in client.get("/documents").json()}
    doc_ids = []
    for path in sorted(SAMPLE_DIR.glob("*")):
        if path.suffix not in {".md", ".txt", ".pdf"}:
            continue
        if path.name in existing:
            doc_ids.append(existing[path.name])
            print(f"  {path.name} (already uploaded)")
            continue
        response = client.post("/documents", files={"file": (path.name, path.read_bytes())})
        response.raise_for_status()
        doc_ids.append(response.json()["id"])
        print(f"  {path.name}: {response.json()['char_count']} characters")

    print("Building indexes (the first run downloads the embedding models)...")
    index_ids = []
    for config in INDEXES:
        response = client.post("/indexes", json={**config, "document_ids": doc_ids})
        response.raise_for_status()
        index_ids.append(response.json()["id"])
    while True:
        indexes = [client.get(f"/indexes/{i}").json() for i in index_ids]
        if all(i["status"] != "building" for i in indexes):
            break
        time.sleep(2)
    for index in indexes:
        detail = f"{index['num_chunks']} chunks" if index["status"] == "ready" else index["error"]
        print(f"  {index['name']}: {index['status']} ({detail})")
    ready = [i["id"] for i in indexes if i["status"] == "ready"]
    if not ready:
        print("No index could be built.", file=sys.stderr)
        return 1

    print("Creating test set and running experiments...")
    test_set = client.post("/test-sets", json=json.loads((SAMPLE_DIR / "test_set.json").read_text("utf-8")))
    test_set.raise_for_status()
    response = client.post(
        "/experiments/batch",
        json={"index_ids": ready, "methods": ["vector", "bm25", "hybrid"], "test_set_id": test_set.json()["id"], "top_k": 3},
    )
    response.raise_for_status()

    print(f"\n{'experiment':<42} {'P@3':>6} {'R@3':>6} {'MRR':>6} {'ms':>7} {'split':>5}")
    for e in sorted(response.json(), key=lambda e: -e["metrics"]["mrr"]):
        m = e["metrics"]
        print(f"{e['name']:<42} {m['precision']:>6.3f} {m['recall']:>6.3f} {m['mrr']:>6.3f} "
              f"{m['latency_mean_ms']:>7.1f} {m['unanswerable_queries']:>5}")
    print("\nDone. Open the Dashboard tab in the UI to compare the results.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
