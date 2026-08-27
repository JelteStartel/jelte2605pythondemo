"""Minimale migratierunner: voert db/migrations/*.sql uit die nog niet zijn
toegepast, in bestandsvolgorde, elk in een eigen transactie.

Gebruik:
    python -m db.migrate

Bewust geen Alembic of vergelijkbaar: het schema is klein en verandert
zelden, en een platte lijst genummerde SQL-bestanden is voor dit project
makkelijker te lezen en te reviewen dan gegenereerde migratiescripts.
"""
from __future__ import annotations

import sys
from pathlib import Path

from psycopg import Connection

from db.connection import get_connection

MIGRATIONS_DIR = Path(__file__).parent / "migrations"

_ENSURE_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     TEXT PRIMARY KEY,
    applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def _applied_versions(conn: Connection) -> set[str]:
    with conn.cursor() as cur:
        cur.execute(_ENSURE_TABLE)
        cur.execute("SELECT version FROM schema_migrations")
        return {row[0] for row in cur.fetchall()}


def run_migrations(conn: Connection) -> list[str]:
    """Past nog niet toegepaste migraties toe. Geeft de toegepaste bestandsnamen terug."""
    applied = _applied_versions(conn)
    conn.commit()

    to_apply = sorted(
        p for p in MIGRATIONS_DIR.glob("*.sql") if p.name not in applied
    )
    applied_now = []
    for path in to_apply:
        sql = path.read_text(encoding="utf-8")
        with conn.cursor() as cur:
            cur.execute(sql)
            cur.execute(
                "INSERT INTO schema_migrations (version) VALUES (%s)", (path.name,)
            )
        conn.commit()
        applied_now.append(path.name)
    return applied_now


def main() -> None:
    with get_connection() as conn:
        applied = run_migrations(conn)
    if applied:
        print("Toegepast:", ", ".join(applied))
    else:
        print("Geen nieuwe migraties.")


if __name__ == "__main__":
    sys.exit(main())
