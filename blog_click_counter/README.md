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

## Google Search Console koppelen (clicks vanuit Google Zoeken)

De tracking-link hierboven telt alleen clicks op de link die je zelf deelt.
Wil je ook weten hoe vaak mensen je blogpost aanklikken **in de Google
zoekresultaten**, dan koppel je de app aan de Google Search Console API.
Zonder deze koppeling blijft de rest van de app gewoon werken; je ziet dan
alleen de kolommen met tracking-link clicks.

### 1. Zorg dat je site geverifieerd is in Search Console

Als dat nog niet zo is: ga naar <https://search.google.com/search-console>,
voeg je site toe en verifieer eigenaarschap. (Zie ook de uitleg die je al
eerder van deze assistent kreeg.)

### 2. Maak een Google Cloud service account

1. Ga naar de [Google Cloud Console](https://console.cloud.google.com/) en
   kies (of maak) een project.
2. Schakel de **Google Search Console API** in via "APIs & Services" >
   "Library".
3. Ga naar "APIs & Services" > "Credentials" > "Create credentials" >
   "Service account". Geef het een naam en rond het aanmaken af.
4. Open het zojuist aangemaakte service account, ga naar het tabblad
   "Keys" > "Add key" > "Create new key" > **JSON**. Er wordt een
   `.json`-sleutelbestand gedownload. Bewaar dit bestand **buiten de repo**
   (of geef het een naam die al door `.gitignore` genegeerd wordt, bv.
   `*-key.json`) — commit deze sleutel nooit naar git.

### 3. Geef het service account toegang tot je Search Console-property

1. Kopieer het e-mailadres van het service account (eindigt op
   `...iam.gserviceaccount.com`).
2. Ga in Search Console naar je property > Instellingen (tandwiel) >
   "Gebruikers en machtigingen" > "Gebruiker toevoegen".
3. Plak het e-mailadres, machtiging **"Restricted"** (lezen) volstaat.

### 4. Zet de omgevingsvariabelen

```bash
export GSC_CREDENTIALS_FILE=/pad/naar/jouw-service-account-key.json
export GSC_SITE_URL="https://mijnblog.nl/"
```

`GSC_SITE_URL` moet exact overeenkomen met hoe de property in Search Console
heet: een URL-prefix property (met trailing slash, bv. `https://mijnblog.nl/`)
of een domain property als `sc-domain:mijnblog.nl`.

### 5. Installeer de Google-afhankelijkheden

Deze staan al in `requirements.txt`:

```bash
pip install -r requirements.txt
```

### 6. Start de app en synchroniseer

```bash
python -m blog_click_counter.app
```

Op de startpagina zie je nu een groene balk "Google Search Console
gekoppeld" met een knop **"Alles synchroniseren met Google"**. Per
blogpost kun je ook individueel op **"Sync"** klikken. Na het synchroniseren
zie je per post het aantal Google-clicks, impressies en het tijdstip van de
laatste synchronisatie.

**Let op:**
- Google Search Console-data komt met ongeveer 2-3 dagen vertraging binnen;
  de app haalt daarom cijfers op tot en met 3 dagen geleden.
- De URL die je bij het toevoegen van een blogpost invult, moet **exact**
  overeenkomen met de URL zoals Google die geïndexeerd heeft (inclusief
  `https://`, eventuele trailing slash, etc.), anders krijg je 0 clicks
  terug ook al scoort de post wel in Google.
- Zonder `GSC_CREDENTIALS_FILE`/`GSC_SITE_URL` blijft alles gewoon werken;
  de sync-knoppen verschijnen dan simpelweg niet.

## Tests

```bash
pytest tests/test_click_counter.py
```
