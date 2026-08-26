import pytest

pytest.importorskip("flask")

from blog_click_counter.app import create_app
from blog_click_counter.manage import main as manage_main
from blog_click_counter.store import ClickStore


@pytest.fixture
def app(tmp_path):
    flask_app = create_app(tmp_path / "clicks.db")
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
        }
    ]
    assert data[0]["last_clicked_at"] is not None


def test_store_add_get_remove_post(tmp_path):
    store = ClickStore(tmp_path / "clicks.db")

    store.add_post("slug", "Title", "https://x.nl")
    assert store.get_post("slug").clicks == 0

    store.record_click("slug")
    assert store.get_post("slug").clicks == 1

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
