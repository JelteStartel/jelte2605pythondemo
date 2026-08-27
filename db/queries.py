"""Queryfuncties voor gsc_daily en reviews.

Belangrijk ontwerpprincipe: de koppeling tussen beide tabellen is altijd de
genormaliseerde url, nooit een rijnummer of index (zie fetcher/normalize.py
voor de normalisatie).

De GSC-kliksdrempel (>= 6 clicks over de laatste 12 maanden, onder
/kennisbank/) bepaalt alleen welke blogs in de kolom "te controleren"
verschijnen. Een blog die al beoordeeld is (afgekeurd of goedgekeurd)
behoudt zijn status en blijft zichtbaar in zijn eigen kolom, ook als hij
onder de drempel zakt — dat filter is dus alleen van toepassing op de
"open"-kolom, nooit op de andere twee.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Sequence

from psycopg import Connection
from psycopg.rows import dict_row

MIN_CLICKS_12M = 6
# Pad-anker: alleen url's waarvan het pad onder /kennisbank/ valt, ongeacht
# schema of host. De query strings zijn er in de fetcher al afgehaald.
KENNISBANK_PATTERN = r"^https?://[^/]+/kennisbank/"

STATUS_OPEN = "open"
STATUS_GOEDGEKEURD = "goedgekeurd"
STATUS_AFGEKEURD = "afgekeurd"

PER_PAGE_TE_CONTROLEREN = 10


@dataclass(frozen=True)
class GscRow:
    url: str
    datum: str  # ISO-datum (YYYY-MM-DD)
    clicks: int
    impressies: int
    ctr: float | None
    positie: float | None


@dataclass(frozen=True)
class ReviewItem:
    url: str
    clicks_12m: int
    status: str
    reviewer: str | None = None
    beoordeeld_op: datetime | None = None
    opmerking: str | None = None


# --- gsc_daily -----------------------------------------------------------

_UPSERT_GSC_DAILY = """
    INSERT INTO gsc_daily (url, datum, clicks, impressies, ctr, positie)
    VALUES (%(url)s, %(datum)s, %(clicks)s, %(impressies)s, %(ctr)s, %(positie)s)
    ON CONFLICT (url, datum) DO UPDATE SET
        clicks = EXCLUDED.clicks,
        impressies = EXCLUDED.impressies,
        ctr = EXCLUDED.ctr,
        positie = EXCLUDED.positie
"""


def upsert_gsc_daily(conn: Connection, rows: Iterable[GscRow], batch_size: int = 1000) -> int:
    """Upsert gsc_daily-rijen. GSC stelt data met terugwerkende kracht bij,
    dus dit overschrijft bestaande (url, datum)-combinaties in plaats van
    ze over te slaan. Geeft het aantal verwerkte rijen terug.
    """
    count = 0
    batch: list[dict] = []
    with conn.cursor() as cur:
        for row in rows:
            batch.append(
                {
                    "url": row.url,
                    "datum": row.datum,
                    "clicks": row.clicks,
                    "impressies": row.impressies,
                    "ctr": row.ctr,
                    "positie": row.positie,
                }
            )
            if len(batch) >= batch_size:
                cur.executemany(_UPSERT_GSC_DAILY, batch)
                count += len(batch)
                batch.clear()
        if batch:
            cur.executemany(_UPSERT_GSC_DAILY, batch)
            count += len(batch)
    return count


# --- reviews: leeskant -----------------------------------------------------

_TE_CONTROLEREN_BASE = f"""
    WITH click_sums AS (
        SELECT url, SUM(clicks)::bigint AS clicks_12m
        FROM gsc_daily
        WHERE datum >= CURRENT_DATE - INTERVAL '12 months'
          AND url ~ %(pattern)s
        GROUP BY url
        HAVING SUM(clicks) >= %(min_clicks)s
    )
    SELECT cs.url, cs.clicks_12m
    FROM click_sums cs
    LEFT JOIN reviews r ON r.url = cs.url
    WHERE r.url IS NULL OR r.status = 'open'
"""


def count_te_controleren(conn: Connection) -> int:
    sql = f"SELECT COUNT(*) FROM ({_TE_CONTROLEREN_BASE}) AS t"
    with conn.cursor() as cur:
        cur.execute(sql, {"pattern": KENNISBANK_PATTERN, "min_clicks": MIN_CLICKS_12M})
        return cur.fetchone()[0]


def fetch_te_controleren(conn: Connection, page: int = 1, per_page: int = PER_PAGE_TE_CONTROLEREN) -> list[ReviewItem]:
    """De werkvoorraad: open blogs boven de kliksdrempel, gesorteerd op
    clicks aflopend. Dit is de enige kolom die pagineert.
    """
    page = max(page, 1)
    offset = (page - 1) * per_page
    sql = f"{_TE_CONTROLEREN_BASE} ORDER BY cs.clicks_12m DESC, cs.url ASC LIMIT %(limit)s OFFSET %(offset)s"
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            sql,
            {
                "pattern": KENNISBANK_PATTERN,
                "min_clicks": MIN_CLICKS_12M,
                "limit": per_page,
                "offset": offset,
            },
        )
        rows = cur.fetchall()
    return [
        ReviewItem(url=row["url"], clicks_12m=row["clicks_12m"], status=STATUS_OPEN)
        for row in rows
    ]


_BEOORDEELD_BASE = """
    WITH click_sums AS (
        SELECT url, SUM(clicks)::bigint AS clicks_12m
        FROM gsc_daily
        WHERE datum >= CURRENT_DATE - INTERVAL '12 months'
        GROUP BY url
    )
    SELECT r.url, r.reviewer, r.beoordeeld_op, r.opmerking,
           COALESCE(cs.clicks_12m, 0) AS clicks_12m
    FROM reviews r
    LEFT JOIN click_sums cs ON cs.url = r.url
    WHERE r.status = %(status)s
    ORDER BY r.beoordeeld_op DESC NULLS LAST, r.url ASC
"""


def fetch_by_status(conn: Connection, status: str) -> list[ReviewItem]:
    """Alle beoordeelde blogs met deze status (afgekeurd of goedgekeurd).
    Deze kolommen pagineren niet — de rechterkolom krijgt in de UI wel een
    eigen max-height met scroll.
    """
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_BEOORDEELD_BASE, {"status": status})
        rows = cur.fetchall()
    return [
        ReviewItem(
            url=row["url"],
            clicks_12m=row["clicks_12m"],
            status=status,
            reviewer=row["reviewer"],
            beoordeeld_op=row["beoordeeld_op"],
            opmerking=row["opmerking"],
        )
        for row in rows
    ]


def fetch_one(conn: Connection, url: str) -> ReviewItem | None:
    """Eén reviewitem, ongeacht status, met zijn actuele 12-maand
    klikcijfer. Gebruikt na een statusovergang om de kaart voor de
    doelkolom te renderen zonder de hele kolom opnieuw te bevragen."""
    sql = """
        SELECT r.url, r.status, r.reviewer, r.beoordeeld_op, r.opmerking,
               COALESCE((
                   SELECT SUM(clicks) FROM gsc_daily
                   WHERE url = r.url AND datum >= CURRENT_DATE - INTERVAL '12 months'
               ), 0)::bigint AS clicks_12m
        FROM reviews r
        WHERE r.url = %(url)s
    """
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, {"url": url})
        row = cur.fetchone()
    if row is None:
        return None
    return ReviewItem(
        url=row["url"],
        clicks_12m=row["clicks_12m"],
        status=row["status"],
        reviewer=row["reviewer"],
        beoordeeld_op=row["beoordeeld_op"],
        opmerking=row["opmerking"],
    )


def fetch_one_te_controleren(conn: Connection, url: str) -> ReviewItem | None:
    """Eén open item met zijn actuele klikcijfer, voor het "annuleren"-pad
    van het afkeur-formulier (terug naar de originele kaart)."""
    sql = """
        SELECT COALESCE(SUM(clicks), 0)::bigint AS clicks_12m
        FROM gsc_daily
        WHERE url = %(url)s AND datum >= CURRENT_DATE - INTERVAL '12 months'
    """
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, {"url": url})
        row = cur.fetchone()
    if row is None:
        return None
    return ReviewItem(url=url, clicks_12m=row["clicks_12m"], status=STATUS_OPEN)


# --- reviews: schrijfkant ---------------------------------------------------

_UPSERT_REVIEW = """
    INSERT INTO reviews (url, status, reviewer, beoordeeld_op, opmerking)
    VALUES (%(url)s, %(status)s, %(reviewer)s, %(beoordeeld_op)s, %(opmerking)s)
    ON CONFLICT (url) DO UPDATE SET
        status = EXCLUDED.status,
        reviewer = EXCLUDED.reviewer,
        beoordeeld_op = EXCLUDED.beoordeeld_op,
        opmerking = EXCLUDED.opmerking
"""


def goedkeuren(conn: Connection, url: str, reviewer: str) -> None:
    """open -> goedgekeurd."""
    with conn.cursor() as cur:
        cur.execute(
            _UPSERT_REVIEW,
            {
                "url": url,
                "status": STATUS_GOEDGEKEURD,
                "reviewer": reviewer,
                "beoordeeld_op": datetime.now().astimezone(),
                "opmerking": None,
            },
        )


def afkeuren(conn: Connection, url: str, reviewer: str, opmerking: str) -> None:
    """open -> afgekeurd. Een opmerking is verplicht (afdwingen gebeurt ook
    al in de weblaag, maar we controleren het hier nogmaals als laatste
    vangnet — deze functie mag nooit zonder opmerking opslaan)."""
    opmerking = opmerking.strip()
    if not opmerking:
        raise ValueError("Afkeuren zonder opmerking kan niet")
    with conn.cursor() as cur:
        cur.execute(
            _UPSERT_REVIEW,
            {
                "url": url,
                "status": STATUS_AFGEKEURD,
                "reviewer": reviewer,
                "beoordeeld_op": datetime.now().astimezone(),
                "opmerking": opmerking,
            },
        )


def heropenen(conn: Connection, url: str) -> None:
    """afgekeurd -> open ("Opgelost") of goedgekeurd -> open
    ("terugdraaien"). Beide knoppen zetten de blog terug naar open, nooit
    direct naar goedgekeurd — anders keurt Pieter zijn eigen fix goed en is
    de controlelus zinloos.

    reviewer/beoordeeld_op/opmerking horen bij de laatste beoordeling; die
    vervalt zodra de blog weer open staat, dus die velden worden gewist.
    """
    with conn.cursor() as cur:
        cur.execute(
            _UPSERT_REVIEW,
            {
                "url": url,
                "status": STATUS_OPEN,
                "reviewer": None,
                "beoordeeld_op": None,
                "opmerking": None,
            },
        )


def counts(conn: Connection) -> dict[str, int]:
    """Tellers voor de drie kolomkoppen."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT status, COUNT(*) FROM reviews WHERE status IN (%s, %s) GROUP BY status",
            (STATUS_AFGEKEURD, STATUS_GOEDGEKEURD),
        )
        beoordeeld = dict(cur.fetchall())
    return {
        STATUS_OPEN: count_te_controleren(conn),
        STATUS_AFGEKEURD: beoordeeld.get(STATUS_AFGEKEURD, 0),
        STATUS_GOEDGEKEURD: beoordeeld.get(STATUS_GOEDGEKEURD, 0),
    }
