"""Query endpoint: run a search against one index and return ranked chunks."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request

from app.deps import get_db
from app.routers.indexes import fetch_index
from app.schemas import SearchRequest, SearchResponse

router = APIRouter(prefix="/api/search", tags=["search"])


def ready_index(db: sqlite3.Connection, index_id: int) -> dict:
    index = fetch_index(db, index_id)
    if index["status"] != "ready":
        raise HTTPException(status_code=409, detail=f"Index is not ready (status: {index['status']}).")
    return index


@router.post("", response_model=SearchResponse)
def search(body: SearchRequest, request: Request, db: sqlite3.Connection = Depends(get_db)):
    index = ready_index(db, body.index_id)
    results, latency_ms = request.app.state.retriever.search(
        db, index, body.query, method=body.method, top_k=body.top_k, alpha=body.alpha
    )
    return {
        "index_id": index["id"],
        "query": body.query,
        "method": body.method,
        "top_k": body.top_k,
        "alpha": body.alpha if body.method == "hybrid" else None,
        "latency_ms": round(latency_ms, 2),
        "results": results,
    }
