"""FastAPI dependencies shared by the routers."""

from collections.abc import Iterator
import sqlite3

from fastapi import Request

from app.config import Settings
from app.database import connect


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    conn = connect(request.app.state.settings.db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
