"""Client voor de Google Search Console Search Analytics API.

Authenticatie via een service account (geen OAuth-flow: de app draait
headless). Query: searchanalytics.query op
https://www.googleapis.com/webmasters/v3/, dimensions [date, page],
gepagineerd met startRow tot er geen rijen meer terugkomen.
"""
from __future__ import annotations

from datetime import date
from typing import Iterator, Protocol
from urllib.parse import quote

from google.oauth2 import service_account
from google.auth.transport.requests import AuthorizedSession

SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]
API_BASE = "https://www.googleapis.com/webmasters/v3"
ROW_LIMIT = 25_000
REQUEST_TIMEOUT_S = 60


def load_credentials(service_account_info: dict) -> service_account.Credentials:
    return service_account.Credentials.from_service_account_info(
        service_account_info, scopes=SCOPES
    )


class HttpSession(Protocol):
    """Het deel van requests.Session / AuthorizedSession dat we nodig hebben
    — hierdoor is de client in tests trivaal te mocken zonder echte
    netwerk- of Google-auth-calls."""

    def post(self, url: str, json: dict, timeout: int): ...


class SearchConsoleClient:
    def __init__(self, session: HttpSession, site_url: str):
        self._session = session
        self._site_url = site_url

    @classmethod
    def from_service_account(cls, service_account_info: dict, site_url: str) -> "SearchConsoleClient":
        credentials = load_credentials(service_account_info)
        return cls(AuthorizedSession(credentials), site_url)

    def query_range(self, start_date: date, end_date: date) -> Iterator[dict]:
        """Yieldt alle rijen (met keys [datum, pagina] en clicks/impressions/
        ctr/position) voor de opgegeven periode, gepagineerd."""
        url = f"{API_BASE}/sites/{quote(self._site_url, safe='')}/searchAnalytics/query"
        start_row = 0
        while True:
            body = {
                "startDate": start_date.isoformat(),
                "endDate": end_date.isoformat(),
                "dimensions": ["date", "page"],
                "rowLimit": ROW_LIMIT,
                "startRow": start_row,
            }
            response = self._session.post(url, json=body, timeout=REQUEST_TIMEOUT_S)
            response.raise_for_status()
            data = response.json()
            rows = data.get("rows", [])
            if not rows:
                return
            yield from rows
            if len(rows) < ROW_LIMIT:
                return
            start_row += ROW_LIMIT
