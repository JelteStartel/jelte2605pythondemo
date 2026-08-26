"""SQLite opslag voor geregistreerde blogposts en hun click-tellingen."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

DEFAULT_DB_PATH = Path(__file__).parent / "clicks.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    slug TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    clicks INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    last_clicked_at TEXT
);
"""


@dataclass(frozen=True)
class Post:
    slug: str
    title: str
    url: str
    clicks: int
    created_at: str
    last_clicked_at: str | None

    @classmethod
    def from_row(cls, row: tuple) -> "Post":
        return cls(*row)


_COLUMNS = "slug, title, url, clicks, created_at, last_clicked_at"


class ClickStore:
    """Houdt blogposts en hun click-aantallen bij in een SQLite-bestand."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(_SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def add_post(self, slug: str, title: str, url: str) -> Post:
        """Registreer een nieuwe blogpost, of werk titel/url bij als de slug al bestaat."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                f"INSERT INTO posts ({_COLUMNS}) VALUES (?, ?, ?, 0, ?, NULL) "
                "ON CONFLICT(slug) DO UPDATE SET title = excluded.title, url = excluded.url",
                (slug, title, url, now),
            )
        return self.get_post(slug)  # type: ignore[return-value]

    def remove_post(self, slug: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM posts WHERE slug = ?", (slug,))
        return cursor.rowcount > 0

    def record_click(self, slug: str) -> Post | None:
        """Tel een click op voor `slug` en geef de bijgewerkte post terug (of None)."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "UPDATE posts SET clicks = clicks + 1, last_clicked_at = ? WHERE slug = ?",
                (now, slug),
            )
        return self.get_post(slug)

    def get_post(self, slug: str) -> Post | None:
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM posts WHERE slug = ?", (slug,)
            ).fetchone()
        return Post.from_row(row) if row else None

    def list_posts(self) -> list[Post]:
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM posts ORDER BY clicks DESC, slug ASC"
            ).fetchall()
        return [Post.from_row(row) for row in rows]
