from __future__ import annotations

import os

import pytest

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://blogfabriek:blogfabriek@localhost/blogfabriek_test"
)


@pytest.fixture(scope="session")
def _migrated_db():
    """Runt de migraties eenmalig tegen de testdatabase.

    Vereist een lokaal bereikbare Postgres op TEST_DATABASE_URL. Tests die
    dit nodig hebben slaan zichzelf over als er geen verbinding te maken
    is, zodat de rest van de suite (die geen database nodig heeft) altijd
    blijft draaien.
    """
    psycopg = pytest.importorskip("psycopg")
    try:
        conn = psycopg.connect(TEST_DATABASE_URL)
    except Exception as exc:  # pragma: no cover - alleen relevant zonder lokale db
        pytest.skip(f"Geen verbinding met testdatabase: {exc}")
    from db.migrate import run_migrations

    run_migrations(conn)
    conn.close()
    return TEST_DATABASE_URL


@pytest.fixture()
def db_conn(_migrated_db):
    import psycopg

    conn = psycopg.connect(_migrated_db)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE gsc_daily, reviews")
    conn.commit()
    yield conn
    conn.rollback()
    conn.close()
