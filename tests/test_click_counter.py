import pytest

pytest.importorskip("flask")

from blog_click_counter.app import create_app
from blog_click_counter.gsc import SearchConsoleClient, build_client_from_env
from blog_click_counter.manage import main as manage_main
from blog_click_counter.store import ClickStore


class FakeSearchConsoleService:
    """Stub voor de Google API-client, zodat tests geen echte Google-verbinding nodig hebben."""

    def __init__(self, rows_by_url: dict):
        self.rows_by_url = rows_by_url
        self.queries = []

    def searchanalytics(self):
        return self

    def query(self, siteUrl, body):
        self.queries.append((siteUrl, body))
        self._last_url = body["dimensionFilterGroups"][0]["filters"][0]["expression"]
        return self

    def execute(self):
        return {"rows": self.rows_by_url.get(self._last_url, [])}


@pytest.fixture
def app(tmp_path):
    flask_app = create_app(tmp_path / "clicks.db", gsc_client=None)
    flask_app.config["TESTING"] = True
    return flask_app


@pytest.fixture
def client(app):
    return app.test_client()


def test_add_post_via_form_registers_it(client):
    response = client.post(
        "/posts",
        data={"title": "Mijn eerste post", "url": "https://mijnblog.nl/eerste-post"},
        follow_redirects=False,
    )

    assert response.status_code == 302

    page = client.get("/").get_data(as_text=True)
    assert "Mijn eerste post" in page
    assert "https://mijnblog.nl/eerste-post" in page
    assert "/go/mijn-eerste-post" in page


def test_add_post_requires_title_and_url(client):
    response = client.post("/posts", data={"title": "", "url": ""}, follow_redirects=True)

    assert response.status_code == 200
    assert "Titel en URL zijn verplicht." in response.get_data(as_text=True)


def test_add_post_rejects_invalid_url(client):
    response = client.post(
        "/posts",
        data={"title": "Post", "url": "niet-een-url"},
        follow_redirects=True,
    )

    assert "Vul een volledige URL in" in response.get_data(as_text=True)


def test_add_post_with_duplicate_custom_slug_is_rejected(client):
    client.post("/posts", data={"title": "Post A", "url": "https://x.nl/a", "slug": "post"})
    response = client.post(
        "/posts",
        data={"title": "Post B", "url": "https://x.nl/b", "slug": "post"},
        follow_redirects=True,
    )

    assert "bestaat al" in response.get_data(as_text=True)


def test_go_redirects_and_counts_clicks(client):
    client.post("/posts", data={"title": "Post", "url": "https://mijnblog.nl/post", "slug": "post"})

    first = client.get("/go/post", follow_redirects=False)
    second = client.get("/go/post", follow_redirects=False)

    assert first.status_code == 302
    assert first.headers["Location"] == "https://mijnblog.nl/post"
    assert second.status_code == 302

    page = client.get("/").get_data(as_text=True)
    assert ">2<" in page


def test_go_unknown_slug_returns_404(client):
    response = client.get("/go/onbekend")
    assert response.status_code == 404


def test_delete_post_removes_it(client):
    client.post("/posts", data={"title": "Post", "url": "https://mijnblog.nl/post", "slug": "post"})
    response = client.post("/posts/post/delete", follow_redirects=True)

    assert response.status_code == 200
    assert "verwijderd" in response.get_data(as_text=True)
    assert client.get("/go/post").status_code == 404


def test_api_stats_returns_json(client):
    client.post("/posts", data={"title": "Post", "url": "https://mijnblog.nl/post", "slug": "post"})
    client.get("/go/post")

    response = client.get("/api/stats")
    data = response.get_json()

    assert response.status_code == 200
    assert data == [
        {
            "slug": "post",
            "title": "Post",
            "url": "https://mijnblog.nl/post",
            "clicks": 1,
            "created_at": data[0]["created_at"],
            "last_clicked_at": data[0]["last_clicked_at"],
            "gsc_clicks": 0,
            "gsc_impressions": 0,
            "gsc_synced_at": None,
        }
    ]
    assert data[0]["last_clicked_at"] is not None


def test_store_add_get_remove_post(tmp_path):
    store = ClickStore(tmp_path / "clicks.db")

    store.add_post("slug", "Title", "https://x.nl")
    assert store.get_post("slug").clicks == 0
    assert store.get_post("slug").gsc_clicks == 0

    store.record_click("slug")
    assert store.get_post("slug").clicks == 1

    store.update_gsc_stats("slug", clicks=42, impressions=500)
    updated = store.get_post("slug")
    assert updated.gsc_clicks == 42
    assert updated.gsc_impressions == 500
    assert updated.gsc_synced_at is not None

    assert store.remove_post("slug") is True
    assert store.get_post("slug") is None
    assert store.remove_post("slug") is False


def test_manage_cli_add_list_remove(tmp_path, capsys):
    db_path = tmp_path / "clicks.db"

    manage_main(["--db", str(db_path), "add", "post", "Post", "https://x.nl/post"])
    manage_main(["--db", str(db_path), "list"])
    output = capsys.readouterr().out
    assert "post" in output
    assert "0 clicks" in output

    manage_main(["--db", str(db_path), "remove", "post"])
    output = capsys.readouterr().out
    assert "Verwijderd." in output


# --- Google Search Console-integratie ---


def test_gsc_get_stats_for_url_returns_parsed_stats():
    service = FakeSearchConsoleService(
        {
            "https://mijnblog.nl/post": [
                {"clicks": 12, "impressions": 340, "ctr": 0.0353, "position": 4.2}
            ]
        }
    )
    gsc_client = SearchConsoleClient(service, site_url="https://mijnblog.nl/")

    result = gsc_client.get_stats_for_url("https://mijnblog.nl/post")

    assert result.clicks == 12
    assert result.impressions == 340
    assert result.ctr == pytest.approx(0.0353)
    assert result.position == pytest.approx(4.2)

    site_url, body = service.queries[0]
    assert site_url == "https://mijnblog.nl/"
    assert body["dimensions"] == ["page"]
    assert body["dimensionFilterGroups"][0]["filters"][0]["expression"] == "https://mijnblog.nl/post"


def test_gsc_get_stats_for_url_no_rows_returns_zero():
    service = FakeSearchConsoleService({})
    gsc_client = SearchConsoleClient(service, site_url="https://mijnblog.nl/")

    result = gsc_client.get_stats_for_url("https://mijnblog.nl/onbekend")

    assert result.clicks == 0
    assert result.impressions == 0


def test_build_client_from_env_returns_none_when_unconfigured():
    assert build_client_from_env({}) is None
    assert build_client_from_env({"GSC_SITE_URL": "https://x.nl/"}) is None
    assert build_client_from_env({"GSC_CREDENTIALS_FILE": "/tmp/key.json"}) is None


def test_stats_page_shows_gsc_disabled_notice(client):
    page = client.get("/").get_data(as_text=True)
    assert "Google Search Console is niet gekoppeld" in page


def test_sync_gsc_disabled_flashes_message(client):
    client.post("/posts", data={"title": "Post", "url": "https://mijnblog.nl/post", "slug": "post"})
    response = client.post("/sync-gsc", follow_redirects=True)

    assert "niet gekoppeld" in response.get_data(as_text=True)


@pytest.fixture
def gsc_app(tmp_path):
    service = FakeSearchConsoleService(
        {"https://mijnblog.nl/post": [{"clicks": 7, "impressions": 99, "ctr": 0.07, "position": 3.1}]}
    )
    gsc_client = SearchConsoleClient(service, site_url="https://mijnblog.nl/")
    flask_app = create_app(tmp_path / "clicks.db", gsc_client=gsc_client)
    flask_app.config["TESTING"] = True
    return flask_app


def test_sync_gsc_post_updates_store(gsc_app):
    client = gsc_app.test_client()
    client.post("/posts", data={"title": "Post", "url": "https://mijnblog.nl/post", "slug": "post"})

    response = client.post("/posts/post/sync-gsc", follow_redirects=True)
    page = response.get_data(as_text=True)

    assert "Google-cijfers bijgewerkt" in page

    post = gsc_app.extensions["click_store"].get_post("post")
    assert post.gsc_clicks == 7
    assert post.gsc_impressions == 99
    assert post.gsc_synced_at is not None


def test_sync_gsc_all_updates_every_post(gsc_app):
    client = gsc_app.test_client()
    client.post("/posts", data={"title": "Post", "url": "https://mijnblog.nl/post", "slug": "post"})
    client.post("/posts", data={"title": "Ander", "url": "https://mijnblog.nl/onbekend", "slug": "ander"})

    response = client.post("/sync-gsc", follow_redirects=True)
    page = response.get_data(as_text=True)

    assert "2 blogpost(s) bijgewerkt" in page

    store = gsc_app.extensions["click_store"]
    assert store.get_post("post").gsc_clicks == 7
    assert store.get_post("ander").gsc_clicks == 0
