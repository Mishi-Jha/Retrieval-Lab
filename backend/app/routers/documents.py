"""Document upload and management endpoints."""

import sqlite3
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from app.config import Settings
from app.database import row_to_dict
from app.deps import get_db, get_settings
from app.schemas import DocumentDetail, DocumentOut
from app.services.extraction import ExtractionError, detect_file_type, extract_text

router = APIRouter(prefix="/api/documents", tags=["documents"])

LIST_COLUMNS = "id, filename, file_type, size_bytes, char_count, created_at"


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    filename = file.filename or "untitled"
    try:
        file_type = detect_file_type(filename)
    except ExtractionError as exc:
        raise HTTPException(status_code=415, detail=str(exc))

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit.")

    try:
        text = extract_text(data, file_type)
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    cursor = db.execute(
        "INSERT INTO documents (filename, file_type, size_bytes, char_count, text) VALUES (?, ?, ?, ?, ?)",
        (filename, file_type, len(data), len(text), text),
    )
    # Keep the original bytes for reference; never trust the client filename as a path.
    safe_name = Path(filename).name.replace(" ", "_")
    (settings.upload_dir / f"{cursor.lastrowid}_{safe_name}").write_bytes(data)
    row = db.execute(f"SELECT {LIST_COLUMNS} FROM documents WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return row_to_dict(row)


@router.get("", response_model=list[DocumentOut])
def list_documents(db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute(f"SELECT {LIST_COLUMNS} FROM documents ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return dict(row)


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: int, db: sqlite3.Connection = Depends(get_db)):
    cursor = db.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Document not found.")
