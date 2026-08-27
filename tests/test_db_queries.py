from __future__ import annotations

from datetime import date, timedelta

from db import queries as q


def _insert_gsc(conn, url: str, datum: date, clicks: int):
    conn.execute(
        """
        INSERT INTO gsc_daily (url, datum, clicks, impressies, ctr, positie)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (url, datum, clicks, clicks * 10, 0.1, 5.0),
    )


def _spread_clicks(conn, url: str, total_clicks: int, days_ago_start: int = 30):
    """Schrijft `total_clicks` verdeeld over een paar dagen binnen de laatste
    12 maanden, zodat SUM(clicks) == total_clicks."""
    today = date.today()
    remaining = total_clicks
    day_offset = days_ago_start
    while remaining > 0:
        chunk = min(remaining, 3)
        _insert_gsc(conn, url, today - timedelta(days=day_offset), chunk)
        remaining -= chunk
        day_offset += 1


def test_te_controleren_respecteert_kliksdrempel_en_pad(db_conn):
    _spread_clicks(db_conn, "https://startel.nl/kennisbank/onder-drempel", 5)
    _spread_clicks(db_conn, "https://startel.nl/kennisbank/op-drempel", 6)
    _spread_clicks(db_conn, "https://startel.nl/training/geen-kennisbank", 100)
    db_conn.commit()

    items = q.fetch_te_controleren(db_conn)
    urls = [item.url for item in items]

    assert "https://startel.nl/kennisbank/op-drempel" in urls
    assert "https://startel.nl/kennisbank/onder-drempel" not in urls
    assert "https://startel.nl/training/geen-kennisbank" not in urls


def test_te_controleren_sorteert_op_clicks_aflopend(db_conn):
    _spread_clicks(db_conn, "https://startel.nl/kennisbank/laag", 6)
    _spread_clicks(db_conn, "https://startel.nl/kennisbank/hoog", 50)
    db_conn.commit()

    items = q.fetch_te_controleren(db_conn)

    assert [item.url for item in items] == [
        "https://startel.nl/kennisbank/hoog",
        "https://startel.nl/kennisbank/laag",
    ]


def test_te_controleren_pagineert_tien_per_pagina(db_conn):
    for i in range(15):
        _spread_clicks(db_conn, f"https://startel.nl/kennisbank/blog-{i:02d}", 6 + i)
    db_conn.commit()

    assert q.count_te_controleren(db_conn) == 15
    page1 = q.fetch_te_controleren(db_conn, page=1, per_page=10)
    page2 = q.fetch_te_controleren(db_conn, page=2, per_page=10)
    assert len(page1) == 10
    assert len(page2) == 5
    assert set(item.url for item in page1).isdisjoint(item.url for item in page2)


def test_goedgekeurd_blog_verdwijnt_uit_te_controleren_en_verschijnt_in_goedgekeurd(db_conn):
    url = "https://startel.nl/kennisbank/goede-blog"
    _spread_clicks(db_conn, url, 20)
    db_conn.commit()

    q.goedkeuren(db_conn, url, "pieter@startel.nl")
    db_conn.commit()

    open_urls = [item.url for item in q.fetch_te_controleren(db_conn)]
    goedgekeurd = q.fetch_by_status(db_conn, q.STATUS_GOEDGEKEURD)

    assert url not in open_urls
    assert len(goedgekeurd) == 1
    assert goedgekeurd[0].url == url
    assert goedgekeurd[0].reviewer == "pieter@startel.nl"
    assert goedgekeurd[0].beoordeeld_op is not None


def test_afgekeurde_blog_blijft_zichtbaar_onder_de_drempel(db_conn):
    """De GSC-drempel is een prioriteringsfilter, geen levensduur: een
    afgekeurde blog die onder de drempel zakt blijft in zijn kolom."""
    url = "https://startel.nl/kennisbank/zakt-onder-drempel"
    _spread_clicks(db_conn, url, 2)  # onder de drempel van 6
    db_conn.commit()

    q.afkeuren(db_conn, url, "collega@startel.nl", "Spelfout in alinea 2")
    db_conn.commit()

    afgekeurd = q.fetch_by_status(db_conn, q.STATUS_AFGEKEURD)
    assert [item.url for item in afgekeurd] == [url]
    assert afgekeurd[0].opmerking == "Spelfout in alinea 2"


def test_afkeuren_zonder_opmerking_faalt(db_conn):
    url = "https://startel.nl/kennisbank/geen-opmerking"
    _spread_clicks(db_conn, url, 10)
    db_conn.commit()

    try:
        q.afkeuren(db_conn, url, "collega@startel.nl", "   ")
        assert False, "afkeuren zonder opmerking had moeten falen"
    except ValueError:
        pass


def test_opgelost_zet_terug_naar_open_niet_naar_goedgekeurd(db_conn):
    url = "https://startel.nl/kennisbank/wordt-gefixt"
    _spread_clicks(db_conn, url, 20)
    db_conn.commit()
    q.afkeuren(db_conn, url, "collega@startel.nl", "Feitelijke fout")
    db_conn.commit()

    q.heropenen(db_conn, url)
    db_conn.commit()

    open_urls = [item.url for item in q.fetch_te_controleren(db_conn)]
    afgekeurd = q.fetch_by_status(db_conn, q.STATUS_AFGEKEURD)
    goedgekeurd = q.fetch_by_status(db_conn, q.STATUS_GOEDGEKEURD)

    assert url in open_urls
    assert afgekeurd == []
    assert goedgekeurd == []


def test_terugdraaien_zet_goedgekeurd_terug_naar_open(db_conn):
    url = "https://startel.nl/kennisbank/toch-fout"
    _spread_clicks(db_conn, url, 20)
    db_conn.commit()
    q.goedkeuren(db_conn, url, "pieter@startel.nl")
    db_conn.commit()

    q.heropenen(db_conn, url)
    db_conn.commit()

    open_urls = [item.url for item in q.fetch_te_controleren(db_conn)]
    goedgekeurd = q.fetch_by_status(db_conn, q.STATUS_GOEDGEKEURD)
    assert url in open_urls
    assert goedgekeurd == []


def test_upsert_gsc_daily_overschrijft_bij_terugwerkende_bijstelling(db_conn):
    row_v1 = q.GscRow(url="https://startel.nl/kennisbank/x", datum="2026-01-01", clicks=5, impressies=50, ctr=0.1, positie=3.0)
    row_v2 = q.GscRow(url="https://startel.nl/kennisbank/x", datum="2026-01-01", clicks=9, impressies=90, ctr=0.1, positie=2.5)

    q.upsert_gsc_daily(db_conn, [row_v1])
    db_conn.commit()
    q.upsert_gsc_daily(db_conn, [row_v2])
    db_conn.commit()

    with db_conn.cursor() as cur:
        cur.execute("SELECT clicks FROM gsc_daily WHERE url = %s AND datum = %s", (row_v1.url, row_v1.datum))
        (clicks,) = cur.fetchone()
    assert clicks == 9


def test_counts_per_kolom(db_conn):
    _spread_clicks(db_conn, "https://startel.nl/kennisbank/open1", 10)
    _spread_clicks(db_conn, "https://startel.nl/kennisbank/goed1", 10)
    _spread_clicks(db_conn, "https://startel.nl/kennisbank/fout1", 10)
    db_conn.commit()
    q.goedkeuren(db_conn, "https://startel.nl/kennisbank/goed1", "pieter@startel.nl")
    q.afkeuren(db_conn, "https://startel.nl/kennisbank/fout1", "collega@startel.nl", "Fout")
    db_conn.commit()

    result = q.counts(db_conn)
    assert result == {
        q.STATUS_OPEN: 1,
        q.STATUS_GOEDGEKEURD: 1,
        q.STATUS_AFGEKEURD: 1,
    }
