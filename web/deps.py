"""FastAPI-dependencies."""
from __future__ import annotations

from typing import Iterator

from fastapi import Request
from psycopg import Connection

from db.connection import connect


def get_db(request: Request) -> Iterator[Connection]:
    """Eén connectie per request. Commit bij succes, rollback bij een
    exception — zo kan geen enkele actie half opgeslagen raken."""
    conn = connect(request.app.state.database_url)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
