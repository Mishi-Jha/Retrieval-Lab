"""Index (retrieval configuration) endpoints."""

import json
import sqlite3
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from app.config import Settings
from app.database import row_to_dict
from app.deps import get_db, get_settings
from app.schemas import ChunkOut, IndexCreate, IndexOut
from app.services.indexing import build_index

router = APIRouter(prefix="/api/indexes", tags=["indexes"])


def fetch_index(db: sqlite3.Connection, index_id: int) -> dict:
    row = db.execute("SELECT * FROM indexes WHERE id = ?", (index_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Index not found.")
    return row_to_dict(row, json_fields=("document_ids",))


@router.post("", response_model=IndexOut, status_code=202)
def create_index(
    body: IndexCreate,
    request: Request,
    background: BackgroundTasks,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    if body.embedding_model not in settings.embedding_models:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown embedding model. Available: {', '.join(settings.embedding_models)}",
        )

    existing = {row["id"] for row in db.execute("SELECT id FROM documents")}
    document_ids = body.document_ids if body.document_ids is not None else sorted(existing)
    if not document_ids:
        raise HTTPException(status_code=400, detail="Upload at least one document before creating an index.")
    missing = set(document_ids) - existing
    if missing:
        raise HTTPException(status_code=400, detail=f"Unknown document ids: {sorted(missing)}")

    cursor = db.execute(
        "INSERT INTO indexes (name, chunking_strategy, chunk_size, chunk_overlap, embedding_model, "
        "collection_name, document_ids, status) VALUES (?, ?, ?, ?, ?, ?, ?, 'building')",
        (
            body.name,
            body.chunking_strategy,
            body.chunk_size,
            body.chunk_overlap,
            body.embedding_model,
            f"idx_{uuid.uuid4().hex[:16]}",
            json.dumps(sorted(set(document_ids))),
        ),
    )
    db.commit()  # the background task uses its own connection
    index_id = cursor.lastrowid
    background.add_task(build_index, settings, request.app.state.embedder, request.app.state.vector_store, index_id)
    return fetch_index(db, index_id)


@router.get("", response_model=list[IndexOut])
def list_indexes(db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("SELECT * FROM indexes ORDER BY id DESC").fetchall()
    return [row_to_dict(r, json_fields=("document_ids",)) for r in rows]


@router.get("/{index_id}", response_model=IndexOut)
def get_index(index_id: int, db: sqlite3.Connection = Depends(get_db)):
    return fetch_index(db, index_id)


@router.get("/{index_id}/chunks", response_model=list[ChunkOut])
def list_chunks(
    index_id: int,
    document_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
    db: sqlite3.Connection = Depends(get_db),
):
    fetch_index(db, index_id)
    query = (
        "SELECT c.id, c.document_id, d.filename, c.position, c.text, c.start_char, c.end_char "
        "FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.index_id = ?"
    )
    params: list = [index_id]
    if document_id is not None:
        query += " AND c.document_id = ?"
        params.append(document_id)
    query += " ORDER BY c.document_id, c.position LIMIT ? OFFSET ?"
    params += [min(max(limit, 1), 500), max(offset, 0)]
    return [dict(r) for r in db.execute(query, params)]


@router.delete("/{index_id}", status_code=204)
def delete_index(index_id: int, request: Request, db: sqlite3.Connection = Depends(get_db)):
    index = fetch_index(db, index_id)
    request.app.state.vector_store.delete_collection(index["collection_name"])
    request.app.state.retriever.forget(index_id)
    db.execute("DELETE FROM indexes WHERE id = ?", (index_id,))
