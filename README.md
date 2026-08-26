# Europese roadtrip planner

Een kleine Flask-applicatie waarin je 10 Europese roadtrips van ongeveer 3000 km kunt bekijken. Je kunt één of meerdere reizen selecteren en deze selectie opslaan in `selected_trips.json`.

## Installatie

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Starten

```bash
flask --app app run --debug
```

Open daarna <http://127.0.0.1:5000> in je browser.

## Tests

```bash
pytest
```

## Blog click counter

Deze repo bevat ook een los programma dat bijhoudt hoeveel clicks je eigen
blogposts krijgen: zie [`blog_click_counter/README.md`](blog_click_counter/README.md).
