"""Verbinding met Postgres.

Zowel fetcher/ als web/ lezen/schrijven via dezelfde DATABASE_URL. web/ doet
nooit een GSC-call en fetcher/ praat nooit met de webapp — de database is de
enige koppeling tussen beide processen.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg import Connection


class ConfigError(RuntimeError):
    """Ontbrekende of foutieve configuratie (environment variable)."""


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise ConfigError("Environment variable DATABASE_URL is niet gezet")
    return url


def connect(dsn: str | None = None) -> Connection:
    """Open een nieuwe, korte-termijn connectie.

    Voor de fetcher (één run per nacht) en voor scripts is één connectie per
    proces prima; de webapp opent er per request één via get_connection().
    """
    return psycopg.connect(dsn or database_url())


@contextmanager
def get_connection(dsn: str | None = None) -> Iterator[Connection]:
    """Context manager: commit bij succes, rollback bij een exception."""
    conn = connect(dsn)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
