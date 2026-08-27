"""Inloggen via Google OIDC (Authlib). Beide gebruikers hebben al een
Google-account voor Search Console. reviewer wordt altijd uit het ingelogde
account gehaald — nooit een handmatige naamkeuze, anders klopt de audit
trail niet.

Toegang is beperkt tot een lijst toegestane mailadressen
(ALLOWED_EMAILS).
"""
from __future__ import annotations

from urllib.parse import quote

from authlib.integrations.starlette_client import OAuth
from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse

GOOGLE_DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"


def build_oauth(client_id: str, client_secret: str) -> OAuth:
    oauth = OAuth()
    oauth.register(
        name="google",
        client_id=client_id,
        client_secret=client_secret,
        server_metadata_url=GOOGLE_DISCOVERY_URL,
        client_kwargs={"scope": "openid email profile"},
    )
    return oauth


def is_allowed(email: str, allowed_emails: set[str]) -> bool:
    return email.strip().lower() in allowed_emails


class NotAuthenticated(Exception):
    """Wordt door require_user() opgegooid als er geen sessie is; de
    exception handler in web/main.py zet dit om in een redirect naar
    /login, inclusief ?next= zodat de gebruiker na inloggen terugkomt waar
    die was."""

    def __init__(self, next_path: str):
        self.next_path = next_path


def require_user(request: Request) -> dict:
    user = request.session.get("user")
    if not user:
        raise NotAuthenticated(next_path=str(request.url))
    return user


async def login(request: Request):
    oauth: OAuth = request.app.state.oauth
    redirect_uri = str(request.url_for("auth_callback"))
    next_path = request.query_params.get("next", "/")
    request.session["post_login_redirect"] = next_path
    return await oauth.google.authorize_redirect(request, redirect_uri)


async def auth_callback(request: Request):
    oauth: OAuth = request.app.state.oauth
    token = await oauth.google.authorize_access_token(request)
    userinfo = token.get("userinfo")
    if userinfo is None:
        userinfo = await oauth.google.userinfo(token=token)

    email = (userinfo.get("email") or "").lower()
    if not is_allowed(email, request.app.state.allowed_emails):
        return HTMLResponse(
            "<h1>Geen toegang</h1>"
            "<p>Dit Google-account is niet geautoriseerd voor de Blog Fabriek reviewtool.</p>",
            status_code=403,
        )

    request.session["user"] = {"email": email, "name": userinfo.get("name") or email}
    next_path = request.session.pop("post_login_redirect", "/")
    return RedirectResponse(url=next_path, status_code=302)


async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=302)
