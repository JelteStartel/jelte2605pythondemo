"""Weergavehulpjes voor kaarten in de drie kolommen.

We bewaren geen bloginhoud of -titel (buiten scope: geen WordPress-
integratie, zie het projectdocument). De titel die we tonen is daarom
afgeleid van het laatste padsegment van de url. Zodra er ooit een WP REST-
koppeling bijkomt, is dit de plek om die te vervangen door de echte titel.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from urllib.parse import urlsplit


def humanize_slug(slug: str) -> str:
    words = slug.replace("-", " ").replace("_", " ").split()
    return " ".join(word.capitalize() for word in words) or slug


@dataclass(frozen=True)
class DisplayUrl:
    title: str
    path: str


def display_for_url(url: str) -> DisplayUrl:
    parts = urlsplit(url)
    path = parts.path or "/"
    slug = path.rstrip("/").rsplit("/", 1)[-1]
    title = humanize_slug(slug) if slug else path
    return DisplayUrl(title=title, path=path)


def row_id(url: str) -> str:
    """Stabiel, url-veilig DOM-id voor htmx swap-targets."""
    return "row-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
