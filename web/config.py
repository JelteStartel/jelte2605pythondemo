"""Configuratie voor de webapp, uitsluitend via environment variables."""
from __future__ import annotations

import os

from db.connection import ConfigError, database_url  # re-export voor gemak

__all__ = [
    "ConfigError",
    "database_url",
    "google_client_id",
    "google_client_secret",
    "session_secret",
    "allowed_emails",
]


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ConfigError(f"Environment variable {name} is niet gezet")
    return value


def google_client_id() -> str:
    return _require("GOOGLE_CLIENT_ID")


def google_client_secret() -> str:
    return _require("GOOGLE_CLIENT_SECRET")


def session_secret() -> str:
    return _require("SESSION_SECRET")


def allowed_emails() -> set[str]:
    """Kommagescheiden lijst toegestane mailadressen, bv.
    'pieter@startel.nl,collega@startel.nl'."""
    raw = _require("ALLOWED_EMAILS")
    return {email.strip().lower() for email in raw.split(",") if email.strip()}
