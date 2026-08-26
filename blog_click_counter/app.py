"""Flask-app die clicks op je blogposts meet.

Voeg je eigen blogposts toe via het formulier op de startpagina (titel + URL).
Elke post krijgt een korte tracking-link (``/go/<slug>``). Deel die link in
plaats van de directe URL naar je blogpost: elke klik wordt geteld voordat
de bezoeker wordt doorgestuurd naar de echte URL.

Optioneel kun je ook Google Search Console koppelen (zie README.md), zodat
daarnaast ook het aantal clicks vanuit Google Zoekresultaten wordt getoond.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for

from blog_click_counter.gsc import SearchConsoleClient, build_client_from_env
from blog_click_counter.store import ClickStore, DEFAULT_DB_PATH

# Sentinel om "gsc_client niet meegegeven" (-> uit omgeving opbouwen) te
# onderscheiden van "gsc_client=None" (-> Google-koppeling expliciet uit).
_AUTO = object()


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return slug or "post"


def _unique_slug(store: ClickStore, title: str) -> str:
    base = _slugify(title)
    slug = base
    counter = 2
    while store.get_post(slug) is not None:
        slug = f"{base}-{counter}"
        counter += 1
    return slug


def _default_gsc_client() -> SearchConsoleClient | None:
    try:
        return build_client_from_env()
    except Exception as exc:  # noqa: BLE001 - verkeerde configuratie mag de app niet crashen
        print(f"Kon geen verbinding maken met Google Search Console: {exc}")
        return None


def create_app(db_path: Path | str | None = None, gsc_client: object = _AUTO) -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "dev-click-counter-secret"
    app.config["CLICK_DB_PATH"] = Path(db_path) if db_path else DEFAULT_DB_PATH
    store = ClickStore(app.config["CLICK_DB_PATH"])
    app.extensions["click_store"] = store

    resolved_gsc_client = _default_gsc_client() if gsc_client is _AUTO else gsc_client
    app.extensions["gsc_client"] = resolved_gsc_client

    @app.route("/")
    def stats():
        posts = store.list_posts()
        total_clicks = sum(post.clicks for post in posts)
        total_gsc_clicks = sum(post.gsc_clicks for post in posts)
        return render_template(
            "stats.html",
            posts=posts,
            total_clicks=total_clicks,
            total_gsc_clicks=total_gsc_clicks,
            gsc_enabled=resolved_gsc_client is not None,
        )

    @app.route("/posts", methods=["POST"])
    def add_post():
        title = request.form.get("title", "").strip()
        url = request.form.get("url", "").strip()
        slug = _slugify(request.form.get("slug", "").strip()) if request.form.get("slug", "").strip() else ""

        if not title or not url:
            flash("Titel en URL zijn verplicht.")
            return redirect(url_for("stats"))

        if not url.startswith(("http://", "https://")):
            flash("Vul een volledige URL in, bijvoorbeeld https://mijnblog.nl/mijn-post.")
            return redirect(url_for("stats"))

        if not slug:
            slug = _unique_slug(store, title)
        elif store.get_post(slug) is not None:
            flash(f"De slug '{slug}' bestaat al. Kies een andere.")
            return redirect(url_for("stats"))

        store.add_post(slug, title, url)
        flash(f"Blogpost toegevoegd. Deel voortaan deze link: {url_for('go', slug=slug, _external=True)}")
        return redirect(url_for("stats"))

    @app.route("/posts/<slug>/delete", methods=["POST"])
    def delete_post(slug: str):
        if store.remove_post(slug):
            flash(f"Blogpost '{slug}' verwijderd.")
        else:
            flash(f"Geen blogpost gevonden met slug '{slug}'.")
        return redirect(url_for("stats"))

    @app.route("/api/stats")
    def api_stats():
        posts = store.list_posts()
        return jsonify(
            [
                {
                    "slug": post.slug,
                    "title": post.title,
                    "url": post.url,
                    "clicks": post.clicks,
                    "created_at": post.created_at,
                    "last_clicked_at": post.last_clicked_at,
                    "gsc_clicks": post.gsc_clicks,
                    "gsc_impressions": post.gsc_impressions,
                    "gsc_synced_at": post.gsc_synced_at,
                }
                for post in posts
            ]
        )

    @app.route("/go/<slug>")
    def go(slug: str):
        post = store.record_click(slug)
        if post is None:
            abort(404, description=f"Onbekende blogpost-slug: '{slug}'.")
        return redirect(post.url, code=302)

    def _sync_one(slug: str) -> tuple[bool, str]:
        """Haal Google-cijfers op voor één post. Geeft (gelukt, boodschap) terug."""
        post = store.get_post(slug)
        if post is None:
            return False, f"Geen blogpost gevonden met slug '{slug}'."
        try:
            gsc_stats = resolved_gsc_client.get_stats_for_url(post.url)  # type: ignore[union-attr]
        except Exception as exc:  # noqa: BLE001 - Google-API-fouten mogen de app niet laten crashen
            return False, f"Ophalen van Google-cijfers voor '{post.title}' is mislukt: {exc}"
        store.update_gsc_stats(slug, gsc_stats.clicks, gsc_stats.impressions)
        return True, f"Google-cijfers bijgewerkt voor '{post.title}': {gsc_stats.clicks} clicks."

    @app.route("/posts/<slug>/sync-gsc", methods=["POST"])
    def sync_gsc_post(slug: str):
        if resolved_gsc_client is None:
            flash("Google Search Console is niet gekoppeld. Zie README.md voor de configuratie.")
            return redirect(url_for("stats"))
        _, message = _sync_one(slug)
        flash(message)
        return redirect(url_for("stats"))

    @app.route("/sync-gsc", methods=["POST"])
    def sync_gsc_all():
        if resolved_gsc_client is None:
            flash("Google Search Console is niet gekoppeld. Zie README.md voor de configuratie.")
            return redirect(url_for("stats"))

        succeeded = 0
        failed = 0
        for post in store.list_posts():
            ok, _ = _sync_one(post.slug)
            succeeded += ok
            failed += not ok

        summary = f"{succeeded} blogpost(s) bijgewerkt vanuit Google Search Console."
        if failed:
            summary += f" {failed} mislukt."
        flash(summary)
        return redirect(url_for("stats"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5001)))
