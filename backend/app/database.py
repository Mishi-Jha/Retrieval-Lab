"""SQLite metadata store: documents, chunks, indexes, test sets and experiments.

Plain sqlite3 is used on purpose; the schema is small and queries are simple.
"""

import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    filename    TEXT NOT NULL,
    file_type   TEXT NOT NULL,
    size_bytes  INTEGER NOT NULL,
    char_count  INTEGER NOT NULL,
    text        TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- An index = one retrieval configuration (chunking + embedding model) over a set of documents.
CREATE TABLE IF NOT EXISTS indexes (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT NOT NULL,
    chunking_strategy TEXT NOT NULL,
    chunk_size        INTEGER NOT NULL,
    chunk_overlap     INTEGER NOT NULL,
    embedding_model   TEXT NOT NULL,
    collection_name   TEXT NOT NULL UNIQUE,
    document_ids      TEXT NOT NULL,          -- JSON list of document ids
    num_chunks        INTEGER NOT NULL DEFAULT 0,
    build_seconds     REAL,
    status            TEXT NOT NULL DEFAULT 'pending',  -- pending | ready | failed
    error             TEXT,
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS chunks (
    id          TEXT PRIMARY KEY,              -- "<index_id>-<n>", also used as the Chroma id
    index_id    INTEGER NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,              -- order of the chunk within its document
    text        TEXT NOT NULL,
    start_char  INTEGER NOT NULL,
    end_char    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_index ON chunks(index_id);

-- Labelled queries used to evaluate retrieval quality.
CREATE TABLE IF NOT EXISTS test_sets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS test_queries (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    test_set_id      INTEGER NOT NULL REFERENCES test_sets(id) ON DELETE CASCADE,
    query            TEXT NOT NULL,
    expected_phrases TEXT NOT NULL DEFAULT '[]',   -- JSON list of answer phrases
    relevant_doc_ids TEXT NOT NULL DEFAULT '[]'    -- JSON list of document ids
);

CREATE TABLE IF NOT EXISTS experiments (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    index_id      INTEGER NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
    test_set_id   INTEGER NOT NULL REFERENCES test_sets(id) ON DELETE CASCADE,
    search_method TEXT NOT NULL,
    top_k         INTEGER NOT NULL,
    alpha         REAL,
    metrics       TEXT NOT NULL,                   -- JSON aggregate metrics
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS experiment_results (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    experiment_id  INTEGER NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
    test_query_id  INTEGER NOT NULL,
    query          TEXT NOT NULL,
    retrieved      TEXT NOT NULL,                  -- JSON list of {chunk_id, score, relevant}
    precision      REAL NOT NULL,
    recall         REAL NOT NULL,
    reciprocal_rank REAL NOT NULL,
    num_relevant   INTEGER NOT NULL,
    latency_ms     REAL NOT NULL
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)


def row_to_dict(row: sqlite3.Row | None, json_fields: tuple[str, ...] = ()) -> dict | None:
    if row is None:
        return None
    data = dict(row)
    for key in json_fields:
        if key in data and isinstance(data[key], str):
            data[key] = json.loads(data[key])
    return data
