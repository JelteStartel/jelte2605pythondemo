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

# Kolommen die later zijn toegevoegd (Google Search Console-integratie). Op een
# bestaande database die deze kolommen nog niet heeft, worden ze via ALTER
# TABLE toegevoegd zodat oudere clicks.db-bestanden blijven werken.
_MIGRATIONS: dict[str, str] = {
    "gsc_clicks": "ALTER TABLE posts ADD COLUMN gsc_clicks INTEGER NOT NULL DEFAULT 0",
    "gsc_impressions": "ALTER TABLE posts ADD COLUMN gsc_impressions INTEGER NOT NULL DEFAULT 0",
    "gsc_synced_at": "ALTER TABLE posts ADD COLUMN gsc_synced_at TEXT",
}


@dataclass(frozen=True)
class Post:
    slug: str
    title: str
    url: str
    clicks: int
    created_at: str
    last_clicked_at: str | None
    gsc_clicks: int
    gsc_impressions: int
    gsc_synced_at: str | None

    @classmethod
    def from_row(cls, row: tuple) -> "Post":
        return cls(*row)


_COLUMNS = (
    "slug, title, url, clicks, created_at, last_clicked_at, "
    "gsc_clicks, gsc_impressions, gsc_synced_at"
)


class ClickStore:
    """Houdt blogposts en hun click-aantallen bij in een SQLite-bestand."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(_SCHEMA)
            existing_columns = {row[1] for row in conn.execute("PRAGMA table_info(posts)")}
            for column, ddl in _MIGRATIONS.items():
                if column not in existing_columns:
                    conn.execute(ddl)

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
                "INSERT INTO posts "
                "(slug, title, url, clicks, created_at, last_clicked_at, "
                "gsc_clicks, gsc_impressions, gsc_synced_at) "
                "VALUES (?, ?, ?, 0, ?, NULL, 0, 0, NULL) "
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

    def update_gsc_stats(
        self, slug: str, clicks: int, impressions: int, synced_at: str | None = None
    ) -> Post | None:
        """Sla het laatst opgehaalde Google Search Console-resultaat op voor `slug`."""
        synced_at = synced_at or datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "UPDATE posts SET gsc_clicks = ?, gsc_impressions = ?, gsc_synced_at = ? "
                "WHERE slug = ?",
                (clicks, impressions, synced_at, slug),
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
