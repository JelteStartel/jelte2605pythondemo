import ast
import json
from pathlib import Path

import pytest


def load_roadtrips_from_source():
    module = ast.parse(Path("app.py").read_text(encoding="utf-8"))
    for node in module.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "ROADTRIPS":
                    return ast.literal_eval(node.value)
    raise AssertionError("ROADTRIPS constant was not found")


def test_source_contains_ten_roadtrips_around_3000km():
    roadtrips = load_roadtrips_from_source()

    assert len(roadtrips) == 10
    assert all(2700 <= trip["distance_km"] <= 3300 for trip in roadtrips)


def test_index_shows_all_roadtrips(tmp_path):
    pytest.importorskip("flask")
    from app import ROADTRIPS, app

    app.config["TESTING"] = True
    app.config["SELECTED_TRIPS_FILE"] = tmp_path / "selected_trips.json"

    with app.test_client() as client:
        response = client.get("/")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "10 Europese roadtrips" in page
    for trip in ROADTRIPS:
        assert trip["name"] in page


def test_save_selection_writes_json_file(tmp_path):
    pytest.importorskip("flask")
    from app import app

    selected_file = tmp_path / "selected_trips.json"
    app.config["TESTING"] = True
    app.config["SELECTED_TRIPS_FILE"] = selected_file

    with app.test_client() as client:
        response = client.post(
            "/save",
            data={"selected_trips": ["atlantic-coast", "italian-boot", "unknown-trip"]},
            follow_redirects=False,
        )

    assert response.status_code == 302
    data = json.loads(selected_file.read_text(encoding="utf-8"))
    assert data["selected_trip_ids"] == ["atlantic-coast", "italian-boot"]
    assert [trip["id"] for trip in data["selected_trips"]] == ["atlantic-coast", "italian-boot"]
