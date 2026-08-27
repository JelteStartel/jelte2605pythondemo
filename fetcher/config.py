"""Configuratie voor de fetcher, uitsluitend via environment variables.

De GSC service-account-key komt base64-encoded binnen (nooit in de repo) en
wordt hier gedecodeerd.
"""
from __future__ import annotations

import base64
import json
import os

from db.connection import ConfigError, database_url  # re-export voor gemak

__all__ = ["ConfigError", "database_url", "gsc_site_url", "gsc_service_account_info"]


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ConfigError(f"Environment variable {name} is niet gezet")
    return value


def gsc_site_url() -> str:
    """De site zoals geregistreerd in Search Console, bv.
    'https://www.startel.nl/' (inclusief trailing slash, zoals GSC dat wil)."""
    return _require("GSC_SITE_URL")


def gsc_service_account_info() -> dict:
    """Decodeert de base64-encoded service-account JSON-key uit
    GSC_SERVICE_ACCOUNT_JSON_BASE64 naar een dict."""
    raw = _require("GSC_SERVICE_ACCOUNT_JSON_BASE64")
    try:
        decoded = base64.b64decode(raw)
        return json.loads(decoded)
    except Exception as exc:
        raise ConfigError(
            "GSC_SERVICE_ACCOUNT_JSON_BASE64 is geen geldige base64-encoded JSON"
        ) from exc
