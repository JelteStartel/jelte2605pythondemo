from __future__ import annotations

from datetime import date, timedelta

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from web.auth import require_user
from web.main import create_app

FAKE_USER = {"email": "pieter@startel.nl", "name": "Pieter"}


def _seed(conn, url: str, total_clicks: int):
    """Schrijft total_clicks verdeeld over een paar dagen binnen de laatste
    12 maanden onder /kennisbank/, zodat de blog boven de drempel komt."""
    today = date.today()
    remaining = total_clicks
    day_offset = 30
    with conn.cursor() as cur:
        while remaining > 0:
            chunk = min(remaining, 3)
            cur.execute(
                """
                INSERT INTO gsc_daily (url, datum, clicks, impressies, ctr, positie)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (url, today - timedelta(days=day_offset), chunk, chunk * 10, 0.1, 5.0),
            )
            remaining -= chunk
            day_offset += 1
    conn.commit()


def _build_app(database_url: str):
    app = create_app(
        database_url=database_url,
        google_client_id="test-client-id",
        google_client_secret="test-client-secret",
        session_secret="test-session-secret",
        allowed_emails={"pieter@startel.nl"},
    )
    return app


@pytest.fixture()
def client(db_conn, _migrated_db):
    app = _build_app(_migrated_db)
    app.dependency_overrides[require_user] = lambda: FAKE_USER
    return TestClient(app)


@pytest.fixture()
def anon_client(db_conn, _migrated_db):
    app = _build_app(_migrated_db)
    return TestClient(app)


def test_index_redirects_naar_login_zonder_sessie(anon_client):
    response = anon_client.get("/", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert response.headers["location"].startswith("/login")


def test_index_toont_de_drie_kolommen(client, db_conn):
    _seed(db_conn, "https://startel.nl/kennisbank/mijn-blog", 10)

    response = client.get("/")

    assert response.status_code == 200
    body = response.text
    assert "Te controleren" in body
    assert "Actie nodig" in body
    assert "Goedgekeurd" in body
    assert "Mijn Blog" in body  # titel afgeleid van het url-slug


def test_goedkeuren_verplaatst_blog_naar_goedgekeurd(client, db_conn):
    url = "https://startel.nl/kennisbank/goede-blog"
    _seed(db_conn, url, 20)

    response = client.post("/reviews/goedkeuren", data={"url": url})
    assert response.status_code == 200
    assert "pieter@startel.nl" in response.text

    with db_conn.cursor() as cur:
        cur.execute("SELECT status, reviewer FROM reviews WHERE url = %s", (url,))
        status, reviewer = cur.fetchone()
    assert status == "goedgekeurd"
    assert reviewer == "pieter@startel.nl"

    index_body = client.get("/").text
    assert "Goede Blog" in index_body


def test_afkeuren_zonder_opmerking_slaat_niets_op(client, db_conn):
    url = "https://startel.nl/kennisbank/fout-blog"
    _seed(db_conn, url, 20)

    response = client.post("/reviews/afkeuren", data={"url": url, "opmerking": "   "})

    assert response.status_code == 200
    assert "Vul een reden in" in response.text

    with db_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM reviews WHERE url = %s", (url,))
        (count,) = cur.fetchone()
    assert count == 0


def test_afkeuren_met_opmerking_toont_opmerking_volledig_in_de_kaart(client, db_conn):
    url = "https://startel.nl/kennisbank/fout-blog"
    _seed(db_conn, url, 20)

    response = client.post(
        "/reviews/afkeuren", data={"url": url, "opmerking": "Spelfout in de titel"}
    )

    assert response.status_code == 200
    assert "Spelfout in de titel" in response.text

    with db_conn.cursor() as cur:
        cur.execute("SELECT status, opmerking FROM reviews WHERE url = %s", (url,))
        status, opmerking = cur.fetchone()
    assert status == "afgekeurd"
    assert opmerking == "Spelfout in de titel"


def test_opgelost_zet_afgekeurde_blog_terug_naar_open(client, db_conn):
    url = "https://startel.nl/kennisbank/wordt-gefixt"
    _seed(db_conn, url, 20)
    client.post("/reviews/afkeuren", data={"url": url, "opmerking": "Feitelijke fout"})

    response = client.post("/reviews/opgelost", data={"url": url, "te_controleren_page": 1})
    assert response.status_code == 200

    with db_conn.cursor() as cur:
        cur.execute("SELECT status, reviewer, opmerking FROM reviews WHERE url = %s", (url,))
        status, reviewer, opmerking = cur.fetchone()
    assert status == "open"
    assert reviewer is None
    assert opmerking is None


def test_terugdraaien_zet_goedgekeurde_blog_terug_naar_open(client, db_conn):
    url = "https://startel.nl/kennisbank/toch-fout"
    _seed(db_conn, url, 20)
    client.post("/reviews/goedkeuren", data={"url": url})

    response = client.post("/reviews/terugdraaien", data={"url": url, "te_controleren_page": 1})
    assert response.status_code == 200

    with db_conn.cursor() as cur:
        cur.execute("SELECT status FROM reviews WHERE url = %s", (url,))
        (status,) = cur.fetchone()
    assert status == "open"


def test_paginering_geeft_verschillende_paginas_terug(client, db_conn):
    for i in range(15):
        _seed(db_conn, f"https://startel.nl/kennisbank/blog-{i:02d}", 6 + i)

    page1 = client.get("/partials/te-controleren", params={"page": 1})
    page2 = client.get("/partials/te-controleren", params={"page": 2})

    assert page1.status_code == 200
    assert page2.status_code == 200
    assert 'value="1"' in page1.text
    assert 'value="2"' in page2.text
    assert page1.text != page2.text


def test_afkeuren_form_annuleren_toont_originele_kaart(client, db_conn):
    url = "https://startel.nl/kennisbank/twijfelblog"
    _seed(db_conn, url, 20)

    form = client.get("/reviews/afkeuren-form", params={"url": url})
    assert form.status_code == 200
    assert "Reden van afkeuren" in form.text

    kaart = client.get("/reviews/kaart", params={"url": url})
    assert kaart.status_code == 200
    assert "Reden van afkeuren" not in kaart.text
