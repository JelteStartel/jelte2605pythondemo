"""Integratie met de Google Search Console API.

Haalt het aantal clicks en impressies uit Google Zoekresultaten op voor een
specifieke blogpost-URL, via de Search Console "Search Analytics" API.

Benodigd om dit te gebruiken:
1. Een Google Cloud-project met de "Google Search Console API" ingeschakeld.
2. Een service account met een gedownload JSON-sleutelbestand.
3. Dat service account (het `...@...iam.gserviceaccount.com`-adres)
   toegevoegd als gebruiker (minstens "Restricted"/lezen) op je Search
   Console-property, via Instellingen > Gebruikers en machtigingen.
4. De omgevingsvariabelen `GSC_CREDENTIALS_FILE` (pad naar de JSON-sleutel)
   en `GSC_SITE_URL` (exact zoals de property in Search Console heet, bv.
   `https://mijnblog.nl/` of `sc-domain:mijnblog.nl`).

Zonder deze configuratie blijft de rest van de app gewoon werken; de
Google-koppeling staat dan simpelweg uit. Zie README.md voor de volledige
stappen.
"""

from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

# Alleen lezen: deze app hoeft niets in Search Console te wijzigen.
SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]

# Google Search Console-cijfers komen met een vertraging van ongeveer 2-3
# dagen binnen; de laatste dagen tellen we daarom niet mee.
DATA_DELAY_DAYS = 3
DEFAULT_LOOKBACK_DAYS = 28


@dataclass(frozen=True)
class SearchConsoleStats:
    clicks: int
    impressions: int
    ctr: float
    position: float


class SearchConsoleClient:
    """Dunne wrapper om de Search Console "searchanalytics.query"-API."""

    def __init__(self, service: Any, site_url: str) -> None:
        self.service = service
        self.site_url = site_url

    @classmethod
    def from_service_account_file(
        cls, credentials_path: Path | str, site_url: str
    ) -> "SearchConsoleClient":
        # Lazy imports: google-api-python-client/google-auth zijn optionele
        # afhankelijkheden, alleen nodig zodra Search Console echt gebruikt wordt.
        from google.oauth2 import service_account
        from googleapiclient.discovery import build

        credentials = service_account.Credentials.from_service_account_file(
            str(credentials_path), scopes=SCOPES
        )
        service = build("searchconsole", "v1", credentials=credentials, cache_discovery=False)
        return cls(service, site_url)

    def get_stats_for_url(
        self,
        page_url: str,
        days: int = DEFAULT_LOOKBACK_DAYS,
        today: dt.date | None = None,
    ) -> SearchConsoleStats:
        """Totale clicks/impressies voor `page_url` over de laatste `days` dagen."""
        end = (today or dt.date.today()) - dt.timedelta(days=DATA_DELAY_DAYS)
        start = end - dt.timedelta(days=days)

        body = {
            "startDate": start.isoformat(),
            "endDate": end.isoformat(),
            "dimensions": ["page"],
            "dimensionFilterGroups": [
                {
                    "filters": [
                        {"dimension": "page", "operator": "equals", "expression": page_url}
                    ]
                }
            ],
            "rowLimit": 1,
        }

        response = (
            self.service.searchanalytics().query(siteUrl=self.site_url, body=body).execute()
        )
        rows = response.get("rows", [])
        if not rows:
            return SearchConsoleStats(clicks=0, impressions=0, ctr=0.0, position=0.0)

        row = rows[0]
        return SearchConsoleStats(
            clicks=int(row.get("clicks", 0)),
            impressions=int(row.get("impressions", 0)),
            ctr=float(row.get("ctr", 0.0)),
            position=float(row.get("position", 0.0)),
        )


def build_client_from_env(env: Mapping[str, str] | None = None) -> SearchConsoleClient | None:
    """Bouw een SearchConsoleClient op basis van GSC_CREDENTIALS_FILE en GSC_SITE_URL.

    Geeft None terug als een van beide omgevingsvariabelen ontbreekt, zodat de
    rest van de app gewoon blijft werken zonder Google-koppeling.
    """
    env = env if env is not None else os.environ
    credentials_file = env.get("GSC_CREDENTIALS_FILE")
    site_url = env.get("GSC_SITE_URL")
    if not credentials_file or not site_url:
        return None
    return SearchConsoleClient.from_service_account_file(credentials_file, site_url)
