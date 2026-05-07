from __future__ import annotations

import json
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-roadtrip-secret"
app.config["SELECTED_TRIPS_FILE"] = Path("selected_trips.json")

ROADTRIPS = [
    {
        "id": "atlantic-coast",
        "name": "Atlantische kustroute",
        "countries": ["Nederland", "België", "Frankrijk", "Spanje", "Portugal"],
        "distance_km": 3050,
        "duration_days": 18,
        "start": "Amsterdam",
        "finish": "Lissabon",
        "highlights": ["Bretagne", "Bordeaux", "San Sebastián", "Porto"],
    },
    {
        "id": "alpine-loop",
        "name": "Alpen panorama loop",
        "countries": ["Duitsland", "Oostenrijk", "Slovenië", "Italië", "Zwitserland"],
        "distance_km": 2920,
        "duration_days": 16,
        "start": "München",
        "finish": "München",
        "highlights": ["Grossglockner", "Meer van Bled", "Dolomieten", "Furka Pass"],
    },
    {
        "id": "balkan-adriatic",
        "name": "Balkan & Adriatische zee",
        "countries": ["Kroatië", "Bosnië", "Montenegro", "Albanië", "Griekenland"],
        "distance_km": 3120,
        "duration_days": 20,
        "start": "Zagreb",
        "finish": "Athene",
        "highlights": ["Plitvice", "Mostar", "Kotor", "Meteora"],
    },
    {
        "id": "scandinavian-fjords",
        "name": "Scandinavische fjorden",
        "countries": ["Denemarken", "Zweden", "Noorwegen"],
        "distance_km": 3180,
        "duration_days": 21,
        "start": "Kopenhagen",
        "finish": "Bergen",
        "highlights": ["Göteborg", "Oslo", "Geirangerfjord", "Trollstigen"],
    },
    {
        "id": "iberian-grand-tour",
        "name": "Iberische grand tour",
        "countries": ["Spanje", "Portugal"],
        "distance_km": 2980,
        "duration_days": 17,
        "start": "Barcelona",
        "finish": "Madrid",
        "highlights": ["Valencia", "Granada", "Sevilla", "Douro-vallei"],
    },
    {
        "id": "central-europe-castles",
        "name": "Kastelen van Centraal-Europa",
        "countries": ["Tsjechië", "Polen", "Slowakije", "Hongarije", "Oostenrijk"],
        "distance_km": 2870,
        "duration_days": 15,
        "start": "Praag",
        "finish": "Wenen",
        "highlights": ["Krakau", "Tatra", "Boedapest", "Wachau"],
    },
    {
        "id": "italian-boot",
        "name": "De Italiaanse laars",
        "countries": ["Italië", "San Marino", "Vaticaanstad"],
        "distance_km": 3010,
        "duration_days": 18,
        "start": "Milaan",
        "finish": "Palermo",
        "highlights": ["Cinque Terre", "Rome", "Amalfikust", "Sicilië"],
    },
    {
        "id": "baltic-circle",
        "name": "Baltische cirkel",
        "countries": ["Polen", "Litouwen", "Letland", "Estland", "Finland"],
        "distance_km": 3040,
        "duration_days": 19,
        "start": "Gdańsk",
        "finish": "Helsinki",
        "highlights": ["Vilnius", "Riga", "Tallinn", "Turku-archipel"],
    },
    {
        "id": "western-europe-capitals",
        "name": "West-Europese hoofdsteden",
        "countries": ["Nederland", "België", "Luxemburg", "Frankrijk", "Duitsland"],
        "distance_km": 2790,
        "duration_days": 14,
        "start": "Amsterdam",
        "finish": "Berlijn",
        "highlights": ["Brussel", "Luxemburg", "Parijs", "Rijnvallei"],
    },
    {
        "id": "carpathian-escape",
        "name": "Karpaten escape",
        "countries": ["Hongarije", "Roemenië", "Bulgarije", "Servië"],
        "distance_km": 3090,
        "duration_days": 18,
        "start": "Boedapest",
        "finish": "Belgrado",
        "highlights": ["Transsylvanië", "Transfăgărășan", "Sofia", "Đerdap-kloof"],
    },
]


def get_selected_file() -> Path:
    configured_path = app.config["SELECTED_TRIPS_FILE"]
    return configured_path if isinstance(configured_path, Path) else Path(configured_path)


def load_selected_trip_ids() -> list[str]:
    selected_file = get_selected_file()
    if not selected_file.exists():
        return []

    with selected_file.open(encoding="utf-8") as file:
        data = json.load(file)

    return data.get("selected_trip_ids", [])


def save_selected_trip_ids(selected_trip_ids: list[str]) -> None:
    selected_file = get_selected_file()
    selected_file.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "selected_trip_ids": selected_trip_ids,
        "selected_trips": [trip for trip in ROADTRIPS if trip["id"] in selected_trip_ids],
    }

    with selected_file.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


@app.route("/", methods=["GET"])
def index():
    selected_trip_ids = set(load_selected_trip_ids())
    return render_template("index.html", roadtrips=ROADTRIPS, selected_trip_ids=selected_trip_ids)


@app.route("/save", methods=["POST"])
def save_selection():
    valid_trip_ids = {trip["id"] for trip in ROADTRIPS}
    selected_trip_ids = [
        trip_id for trip_id in request.form.getlist("selected_trips") if trip_id in valid_trip_ids
    ]
    save_selected_trip_ids(selected_trip_ids)
    flash(f"{len(selected_trip_ids)} roadtrip(s) opgeslagen in selected_trips.json.")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
