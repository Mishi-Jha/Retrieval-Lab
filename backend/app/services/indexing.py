"""Builds an index: chunk documents, persist chunks, embed them and store vectors."""

import json
import logging
import time

from app.config import Settings
from app.database import connect
from app.services.chunking import chunk_text
from app.services.vector_store import VectorStore

logger = logging.getLogger("retrieval_lab.indexing")


def build_index(settings: Settings, embedder, store: VectorStore, index_id: int) -> None:
    """Run the full indexing pipeline. Records success or failure on the index row."""
    started = time.perf_counter()
    conn = connect(settings.db_path)
    try:
        index = conn.execute("SELECT * FROM indexes WHERE id = ?", (index_id,)).fetchone()
        document_ids = json.loads(index["document_ids"])
        placeholders = ",".join("?" * len(document_ids))
        documents = conn.execute(
            f"SELECT id, filename, text FROM documents WHERE id IN ({placeholders}) ORDER BY id",
            document_ids,
        ).fetchall()

        rows, metadatas = [], []
        for doc in documents:
            chunks = chunk_text(doc["text"], index["chunking_strategy"], index["chunk_size"], index["chunk_overlap"])
            for position, chunk in enumerate(chunks):
                chunk_id = f"{index_id}-{len(rows)}"
                rows.append((chunk_id, index_id, doc["id"], position, chunk.text, chunk.start, chunk.end))
                metadatas.append({"document_id": doc["id"], "filename": doc["filename"], "position": position})

        if not rows:
            raise ValueError("The selected documents produced no chunks.")

        vectors = embedder.encode(index["embedding_model"], [r[4] for r in rows])
        store.create_collection(index["collection_name"])
        store.add(index["collection_name"], [r[0] for r in rows], vectors, metadatas)

        conn.execute("DELETE FROM chunks WHERE index_id = ?", (index_id,))
        conn.executemany(
            "INSERT INTO chunks (id, index_id, document_id, position, text, start_char, end_char) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        conn.execute(
            "UPDATE indexes SET status = 'ready', num_chunks = ?, build_seconds = ?, error = NULL WHERE id = ?",
            (len(rows), round(time.perf_counter() - started, 3), index_id),
        )
        conn.commit()
    except Exception as exc:
        logger.exception("Index %s failed to build", index_id)
        conn.rollback()
        conn.execute("UPDATE indexes SET status = 'failed', error = ? WHERE id = ?", (str(exc), index_id))
        conn.commit()
    finally:
        conn.close()
