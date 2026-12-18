"""Experiments: evaluate a retrieval configuration on a test set and compare results."""

import json
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request

from app.deps import get_db
from app.routers.search import ready_index
from app.routers.test_sets import fetch_queries, fetch_test_set
from app.schemas import ExperimentBatchCreate, ExperimentCreate, ExperimentDetail, ExperimentOut
from app.services.evaluation import run_experiment, save_experiment

router = APIRouter(prefix="/api/experiments", tags=["experiments"])

EXPERIMENT_SELECT = """
SELECT e.*, i.name AS index_name, i.chunking_strategy, i.chunk_size, i.chunk_overlap,
       i.embedding_model, i.num_chunks, t.name AS test_set_name
FROM experiments e
JOIN indexes i ON i.id = e.index_id
JOIN test_sets t ON t.id = e.test_set_id
"""


def fetch_experiment(db: sqlite3.Connection, experiment_id: int) -> dict:
    row = db.execute(EXPERIMENT_SELECT + " WHERE e.id = ?", (experiment_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    data = dict(row)
    data["metrics"] = json.loads(data["metrics"])
    return data


def default_name(index: dict, method: str, top_k: int, alpha: float) -> str:
    name = f"{index['name']} · {method} · k={top_k}"
    return name + f" · α={alpha}" if method == "hybrid" else name


def evaluate_and_store(
    db: sqlite3.Connection, retriever, index_id: int, test_set_id: int, method: str, top_k: int, alpha: float, name: str | None
) -> int:
    index = ready_index(db, index_id)
    test_set = fetch_test_set(db, test_set_id)
    queries = fetch_queries(db, test_set_id)
    if not queries:
        raise HTTPException(status_code=400, detail=f"Test set '{test_set['name']}' has no queries.")
    metrics, per_query = run_experiment(db, retriever, index, queries, method, top_k, alpha)
    return save_experiment(
        db,
        name or default_name(index, method, top_k, alpha),
        index_id,
        test_set_id,
        method,
        top_k,
        alpha if method == "hybrid" else None,
        metrics,
        per_query,
    )


@router.post("", response_model=ExperimentDetail, status_code=201)
def create_experiment(body: ExperimentCreate, request: Request, db: sqlite3.Connection = Depends(get_db)):
    experiment_id = evaluate_and_store(
        db, request.app.state.retriever, body.index_id, body.test_set_id, body.method, body.top_k, body.alpha, body.name
    )
    return get_experiment(experiment_id, db)


@router.post("/batch", response_model=list[ExperimentOut], status_code=201)
def create_batch(body: ExperimentBatchCreate, request: Request, db: sqlite3.Connection = Depends(get_db)):
    ids = [
        evaluate_and_store(db, request.app.state.retriever, index_id, body.test_set_id, method, body.top_k, body.alpha, None)
        for index_id in dict.fromkeys(body.index_ids)
        for method in dict.fromkeys(body.methods)
    ]
    return [fetch_experiment(db, experiment_id) for experiment_id in ids]


@router.get("", response_model=list[ExperimentOut])
def list_experiments(test_set_id: int | None = None, db: sqlite3.Connection = Depends(get_db)):
    query, params = EXPERIMENT_SELECT, []
    if test_set_id is not None:
        query += " WHERE e.test_set_id = ?"
        params.append(test_set_id)
    rows = db.execute(query + " ORDER BY e.id DESC", params).fetchall()
    return [{**dict(r), "metrics": json.loads(r["metrics"])} for r in rows]


@router.get("/{experiment_id}", response_model=ExperimentDetail)
def get_experiment(experiment_id: int, db: sqlite3.Connection = Depends(get_db)):
    experiment = fetch_experiment(db, experiment_id)
    rows = db.execute(
        "SELECT * FROM experiment_results WHERE experiment_id = ? ORDER BY id", (experiment_id,)
    ).fetchall()
    experiment["results"] = [{**dict(r), "retrieved": json.loads(r["retrieved"])} for r in rows]
    return experiment


@router.delete("/{experiment_id}", status_code=204)
def delete_experiment(experiment_id: int, db: sqlite3.Connection = Depends(get_db)):
    cursor = db.execute("DELETE FROM experiments WHERE id = ?", (experiment_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Experiment not found.")
