# Blog click counter

Een losstaand Python/Flask-programma dat meet hoeveel clicks je blogposts
krijgen. Je voegt zelf een blogpost toe met zijn titel en URL, en krijgt
daarvoor een korte tracking-link terug. Deel die tracking-link (bijvoorbeeld
op social media of in een nieuwsbrief) in plaats van de directe URL: elke
klik erop wordt geteld voordat de bezoeker wordt doorgestuurd naar de echte
blogpost.

De gegevens (blogposts + click-aantallen) worden lokaal opgeslagen in een
SQLite-bestand (`blog_click_counter/clicks.db`), los van de bestaande
roadtrip-app in deze repo.

## Starten

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m blog_click_counter.app
```

Open daarna <http://127.0.0.1:5001> in je browser. Vul het formulier in met
de titel en URL van je blogpost om hem te registreren.

## Een blogpost toevoegen

**Via de website:** vul op de startpagina het formulier "Blogpost
toevoegen" in met een titel en de URL van je blogpost. Een slug (het stukje
achter `/go/`) wordt automatisch gegenereerd op basis van de titel, of je
geeft er zelf een op.

**Via de command line** (handig voor scripts):

```bash
python -m blog_click_counter.manage add mijn-post "Titel van mijn post" https://mijnblog.nl/mijn-post
python -m blog_click_counter.manage list
python -m blog_click_counter.manage remove mijn-post
```

## Clicks meten

Na het toevoegen krijg je een tracking-link zoals:

```
http://127.0.0.1:5001/go/mijn-post
```

Deel die link. Elke bezoeker die erop klikt, wordt automatisch doorgestuurd
naar de echte blogpost-URL, en de teller op de startpagina loopt op.

## Statistieken bekijken

- Startpagina (`/`): overzicht van alle blogposts met hun aantal clicks en
  tijdstip van de laatste click.
- `/api/stats`: dezelfde gegevens als JSON, handig om elders te gebruiken.

## Tests

```bash
pytest tests/test_click_counter.py
```
