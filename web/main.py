"""FastAPI-app: auth, de drie kolommen, htmx-endpoints voor de
statusovergangen. Leest alleen uit Postgres — nooit een GSC-call.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from psycopg import Connection
from starlette.middleware.sessions import SessionMiddleware

from db import queries as q
from web import config
from web.auth import NotAuthenticated, auth_callback, build_oauth, login, logout, require_user
from web.deps import get_db
from web.display import display_for_url, row_id

BASE_DIR = Path(__file__).parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"


def create_app(
    *,
    database_url: str | None = None,
    google_client_id: str | None = None,
    google_client_secret: str | None = None,
    session_secret: str | None = None,
    allowed_emails: set[str] | None = None,
) -> FastAPI:
    """App-factory. Alle configuratie kan expliciet meegegeven worden
    (nodig voor tests); ontbrekende waarden vallen terug op de
    environment variables uit web/config.py."""
    database_url = database_url or config.database_url()
    google_client_id = google_client_id or config.google_client_id()
    google_client_secret = google_client_secret or config.google_client_secret()
    session_secret = session_secret or config.session_secret()
    allowed_emails = allowed_emails if allowed_emails is not None else config.allowed_emails()

    app = FastAPI(title="Blog Fabriek — reviewtool")
    app.state.database_url = database_url
    app.state.allowed_emails = allowed_emails
    app.state.oauth = build_oauth(google_client_id, google_client_secret)

    app.add_middleware(SessionMiddleware, secret_key=session_secret, same_site="lax")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    templates.env.globals["row_id"] = row_id
    templates.env.globals["display_for_url"] = display_for_url
    templates.env.filters["tojson"] = json.dumps

    app.add_api_route("/login", login, methods=["GET"], name="login")
    app.add_api_route("/auth/callback", auth_callback, methods=["GET"], name="auth_callback")
    app.add_api_route("/logout", logout, methods=["GET"], name="logout")

    @app.exception_handler(NotAuthenticated)
    async def _not_authenticated(request: Request, exc: NotAuthenticated) -> RedirectResponse:
        return RedirectResponse(url=f"/login?next={quote(exc.next_path)}")

    def _te_controleren_page(conn: Connection, page: int):
        per_page = q.PER_PAGE_TE_CONTROLEREN
        total = q.count_te_controleren(conn)
        total_pages = max(math.ceil(total / per_page), 1)
        page = min(max(page, 1), total_pages)
        items = q.fetch_te_controleren(conn, page=page, per_page=per_page)
        return items, page, total_pages, total

    @app.get("/", response_class=HTMLResponse)
    def index(
        request: Request,
        user: dict = Depends(require_user),
        conn: Connection = Depends(get_db),
    ):
        items, page, total_pages, total = _te_controleren_page(conn, page=1)
        actie_nodig = q.fetch_by_status(conn, q.STATUS_AFGEKEURD)
        goedgekeurd = q.fetch_by_status(conn, q.STATUS_GOEDGEKEURD)
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "user": user,
                "items": items,
                "page": page,
                "total_pages": total_pages,
                "total_count": total,
                "actie_nodig": actie_nodig,
                "goedgekeurd": goedgekeurd,
                "counts": {
                    "open": total,
                    "afgekeurd": len(actie_nodig),
                    "goedgekeurd": len(goedgekeurd),
                },
            },
        )

    @app.get("/partials/te-controleren", response_class=HTMLResponse)
    def partial_te_controleren(
        request: Request,
        page: int = 1,
        user: dict = Depends(require_user),
        conn: Connection = Depends(get_db),
    ):
        items, page, total_pages, total = _te_controleren_page(conn, page=page)
        return templates.TemplateResponse(
            request,
            "partials/te_controleren_partial.html",
            {"items": items, "page": page, "total_pages": total_pages, "total_count": total},
        )

    @app.get("/reviews/kaart", response_class=HTMLResponse)
    def kaart(
        request: Request,
        url: str,
        user: dict = Depends(require_user),
        conn: Connection = Depends(get_db),
    ):
        item = q.fetch_one_te_controleren(conn, url)
        if item is None:
            raise HTTPException(status_code=404, detail="Blog niet gevonden")
        return templates.TemplateResponse(request, "partials/card_open.html", {"item": item})

    @app.get("/reviews/afkeuren-form", response_class=HTMLResponse)
    def afkeuren_form(
        request: Request,
        url: str,
        user: dict = Depends(require_user),
        conn: Connection = Depends(get_db),
    ):
        item = q.fetch_one_te_controleren(conn, url)
        if item is None:
            raise HTTPException(status_code=404, detail="Blog niet gevonden")
        return templates.TemplateResponse(
            request,
            "partials/afkeuren_form.html",
            {"item": item, "error": None, "opmerking": ""},
        )

    @app.post("/reviews/goedkeuren", response_class=HTMLResponse)
    def goedkeuren(
        request: Request,
        url: str = Form(...),
        user: dict = Depends(require_user),
        conn: Connection = Depends(get_db),
    ):
        q.goedkeuren(conn, url, user["email"])
        item = q.fetch_one(conn, url)
        return templates.TemplateResponse(
            request,
            "partials/goedkeuren_response.html",
            {"item": item, "counts": q.counts(conn)},
        )

    @app.post("/reviews/afkeuren", response_class=HTMLResponse)
    def afkeuren(
        request: Request,
        url: str = Form(...),
        opmerking: str = Form(""),
        user: dict = Depends(require_user),
        conn: Connection = Depends(get_db),
    ):
        # Afkeuren zonder opmerking kan niet: inline foutmelding, niets opslaan.
        if not opmerking.strip():
            item = q.fetch_one_te_controleren(conn, url)
            if item is None:
                raise HTTPException(status_code=404, detail="Blog niet gevonden")
            return templates.TemplateResponse(
                request,
                "partials/afkeuren_form.html",
                {"item": item, "error": "Vul een reden in voordat je afkeurt.", "opmerking": opmerking},
            )

        q.afkeuren(conn, url, user["email"], opmerking)
        item = q.fetch_one(conn, url)
        return templates.TemplateResponse(
            request,
            "partials/afkeuren_response.html",
            {"item": item, "counts": q.counts(conn)},
        )

    def _heropenen_response(request: Request, conn: Connection, te_controleren_page: int) -> HTMLResponse:
        items, page, total_pages, total = _te_controleren_page(conn, page=te_controleren_page)
        return templates.TemplateResponse(
            request,
            "partials/heropenen_response.html",
            {
                "items": items,
                "page": page,
                "total_pages": total_pages,
                "total_count": total,
                "counts": q.counts(conn),
            },
        )

    @app.post("/reviews/opgelost", response_class=HTMLResponse)
    def opgelost(
        request: Request,
        url: str = Form(...),
        te_controleren_page: int = Form(1),
        user: dict = Depends(require_user),
        conn: Connection = Depends(get_db),
    ):
        # afgekeurd -> open, nooit direct naar goedgekeurd: Pieter mag zijn
        # eigen fix niet zelf goedkeuren, de collega moet er opnieuw naar kijken.
        q.heropenen(conn, url)
        return _heropenen_response(request, conn, te_controleren_page)

    @app.post("/reviews/terugdraaien", response_class=HTMLResponse)
    def terugdraaien(
        request: Request,
        url: str = Form(...),
        te_controleren_page: int = Form(1),
        user: dict = Depends(require_user),
        conn: Connection = Depends(get_db),
    ):
        # goedgekeurd -> open
        q.heropenen(conn, url)
        return _heropenen_response(request, conn, te_controleren_page)

    return app


# uvicorn start hiermee op via de --factory flag (zie README), zodat
# configuratie pas bij het opstarten wordt gelezen — niet bij elke import
# (belangrijk voor tests, die create_app() met eigen waarden aanroepen).
