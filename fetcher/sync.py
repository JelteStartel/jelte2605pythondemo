"""Orchestratie: welke periode ophalen, GSC-rijen omzetten naar gsc_daily-
rijen (met genormaliseerde url), en wegschrijven.

Twee scenario's:
- Dagelijkse run: haalt altijd de laatste 7 dagen opnieuw op en upsert die
  (niet alleen gisteren) — GSC stelt data met terugwerkende kracht bij en
  loopt 2-3 dagen achter.
- Eerste run / backfill: 16 maanden terug, verder bewaart Google niet.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable, Iterator

from dateutil.relativedelta import relativedelta

from db.queries import GscRow
from fetcher.gsc_client import SearchConsoleClient
from fetcher.normalize import normalize_url

DAILY_RECHECK_DAYS = 7
BACKFILL_MONTHS = 16
# GSC-data van de allerlaatste dagen is nog onvolledig; "vandaag" ophalen
# heeft geen zin, dus het venster eindigt op gisteren.
GSC_LAG_DAYS = 1


def daily_window(today: date) -> tuple[date, date]:
    end = today - timedelta(days=GSC_LAG_DAYS)
    start = end - timedelta(days=DAILY_RECHECK_DAYS - 1)
    return start, end


def backfill_window(today: date) -> tuple[date, date]:
    end = today - timedelta(days=GSC_LAG_DAYS)
    start = end - relativedelta(months=BACKFILL_MONTHS)
    return start, end


def transform_row(raw_row: dict) -> GscRow:
    """Zet een ruwe GSC-rij (keys=[datum, pagina]) om naar een GscRow met
    genormaliseerde url."""
    gsc_date, page = raw_row["keys"]
    return GscRow(
        url=normalize_url(page),
        datum=gsc_date,
        clicks=int(raw_row.get("clicks", 0)),
        impressies=int(raw_row.get("impressions", 0)),
        ctr=raw_row.get("ctr"),
        positie=raw_row.get("position"),
    )


def fetch_rows(client: SearchConsoleClient, start: date, end: date) -> Iterator[GscRow]:
    for raw_row in client.query_range(start, end):
        yield transform_row(raw_row)
