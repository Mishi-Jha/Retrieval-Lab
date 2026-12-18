"""Test sets: labelled queries used for evaluation."""

import json
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from app.deps import get_db
from app.schemas import TestQueryIn, TestQueryOut, TestSetCreate, TestSetDetail, TestSetOut

router = APIRouter(prefix="/api/test-sets", tags=["test sets"])

QUERY_JSON_FIELDS = ("expected_phrases", "relevant_doc_ids")


def fetch_test_set(db: sqlite3.Connection, test_set_id: int) -> dict:
    row = db.execute(
        "SELECT t.*, (SELECT COUNT(*) FROM test_queries q WHERE q.test_set_id = t.id) AS num_queries "
        "FROM test_sets t WHERE t.id = ?",
        (test_set_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Test set not found.")
    return dict(row)


def fetch_queries(db: sqlite3.Connection, test_set_id: int) -> list[dict]:
    rows = db.execute(
        "SELECT id, query, expected_phrases, relevant_doc_ids FROM test_queries WHERE test_set_id = ? ORDER BY id",
        (test_set_id,),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        for field in QUERY_JSON_FIELDS:
            item[field] = json.loads(item[field])
        result.append(item)
    return result


def insert_queries(db: sqlite3.Connection, test_set_id: int, queries: list[TestQueryIn]) -> None:
    db.executemany(
        "INSERT INTO test_queries (test_set_id, query, expected_phrases, relevant_doc_ids) VALUES (?, ?, ?, ?)",
        [(test_set_id, q.query, json.dumps(q.expected_phrases), json.dumps(q.relevant_doc_ids)) for q in queries],
    )


@router.post("", response_model=TestSetDetail, status_code=201)
def create_test_set(body: TestSetCreate, db: sqlite3.Connection = Depends(get_db)):
    cursor = db.execute("INSERT INTO test_sets (name) VALUES (?)", (body.name,))
    insert_queries(db, cursor.lastrowid, body.queries)
    return {**fetch_test_set(db, cursor.lastrowid), "queries": fetch_queries(db, cursor.lastrowid)}


@router.get("", response_model=list[TestSetOut])
def list_test_sets(db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute(
        "SELECT t.*, (SELECT COUNT(*) FROM test_queries q WHERE q.test_set_id = t.id) AS num_queries "
        "FROM test_sets t ORDER BY t.id DESC"
    ).fetchall()
    return [dict(r) for r in rows]


@router.get("/{test_set_id}", response_model=TestSetDetail)
def get_test_set(test_set_id: int, db: sqlite3.Connection = Depends(get_db)):
    return {**fetch_test_set(db, test_set_id), "queries": fetch_queries(db, test_set_id)}


@router.post("/{test_set_id}/queries", response_model=TestQueryOut, status_code=201)
def add_query(test_set_id: int, body: TestQueryIn, db: sqlite3.Connection = Depends(get_db)):
    fetch_test_set(db, test_set_id)
    insert_queries(db, test_set_id, [body])
    return fetch_queries(db, test_set_id)[-1]


@router.delete("/{test_set_id}/queries/{query_id}", status_code=204)
def delete_query(test_set_id: int, query_id: int, db: sqlite3.Connection = Depends(get_db)):
    cursor = db.execute("DELETE FROM test_queries WHERE id = ? AND test_set_id = ?", (query_id, test_set_id))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Query not found.")


@router.delete("/{test_set_id}", status_code=204)
def delete_test_set(test_set_id: int, db: sqlite3.Connection = Depends(get_db)):
    cursor = db.execute("DELETE FROM test_sets WHERE id = ?", (test_set_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Test set not found.")
