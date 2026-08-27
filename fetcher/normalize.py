"""URL-normalisatie, uitgevoerd vóórdat er iets naar gsc_daily geschreven
wordt. Zonder dit krijgen we dubbele rijen voor dezelfde blog (bv. met/zonder
trailing slash, of met een trackingquerystring).

Gekozen vorm (consequent toegepast):
- host lowercase
- querystring en fragment eraf
- geen trailing slash, behalve op de root ("/")
"""
from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit


def normalize_url(raw_url: str) -> str:
    parts = urlsplit(raw_url.strip())
    scheme = (parts.scheme or "https").lower()
    host = parts.netloc.lower()
    path = parts.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return urlunsplit((scheme, host, path, "", ""))
