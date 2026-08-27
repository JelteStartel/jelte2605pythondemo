"""Entrypoint voor de fetcher. Wordt aangeroepen door de Railway cron
service.

Gebruik:
    python -m fetcher.main               # dagelijkse run (laatste 7 dagen)
    python -m fetcher.main --backfill    # eerste run (16 maanden terug)
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date

from db.connection import get_connection
from db.migrate import run_migrations
from db.queries import upsert_gsc_daily
from fetcher.config import gsc_service_account_info, gsc_site_url
from fetcher.gsc_client import SearchConsoleClient
from fetcher.sync import backfill_window, daily_window, fetch_rows

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("fetcher")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backfill",
        action="store_true",
        help="Haal de volledige 16 maanden historie op in plaats van de laatste 7 dagen",
    )
    return parser.parse_args(argv)


def run(backfill: bool) -> int:
    client = SearchConsoleClient.from_service_account(
        gsc_service_account_info(), gsc_site_url()
    )

    today = date.today()
    start, end = backfill_window(today) if backfill else daily_window(today)
    logger.info("GSC-run gestart: %s t/m %s (backfill=%s)", start, end, backfill)

    with get_connection() as conn:
        run_migrations(conn)
        rows = fetch_rows(client, start, end)
        count = upsert_gsc_daily(conn, rows)

    logger.info("Klaar: %d rijen ge-upsert.", count)
    return count


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    try:
        run(backfill=args.backfill)
    except Exception:
        logger.exception("GSC-run mislukt")
        sys.exit(1)


if __name__ == "__main__":
    main()
