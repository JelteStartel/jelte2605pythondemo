# Blog Fabriek — reviewtool (onderdeel 1)

Interne webapp voor Startel waarin een redacteur de best presterende
kennisbank-blogs nakijkt op spelling en feitelijke juistheid. Google Search
Console (GSC) bepaalt welke blogs op de lijst komen en in welke volgorde; de
reviewstatus houden we zelf bij in Postgres.

## Architectuur

Twee gescheiden processen, één repo, één database:

- **`fetcher/`** — draait als Railway cron service, 's nachts. Haalt
  GSC-data op en upsert die naar `gsc_daily`. Praat nooit met de webapp.
- **`web/`** — FastAPI-app (htmx + Jinja2). Leest alleen uit Postgres, doet
  nooit zelf een GSC-call. Een trage of gefaalde GSC-call mag de app dus
  nooit blokkeren.
- **`db/`** — het gedeelde schema, migraties en alle queryfuncties die
  beide processen gebruiken.

De koppeling tussen `gsc_daily` en `reviews` is altijd de genormaliseerde
url (nooit een rijnummer), genormaliseerd door `fetcher/normalize.py` vóór
het wegschrijven.

`gsc_daily` is bewust append-only per (url, datum) — ook al gebruikt
onderdeel 1 alleen 12-maandtotalen. Onderdeel 2 (positiemonitoring van
trainingspagina's over tijd) leunt hierop; dit schema hoeft daar niet voor
herbouwd te worden.

## Lokaal draaien

Vereist: Python 3.11+, een lokale Postgres.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env   # vul in
export $(grep -v '^#' .env | xargs)  # of gebruik python-dotenv/direnv

python -m db.migrate           # schema aanmaken
python -m fetcher.main --backfill   # eerste run: 16 maanden historie
uvicorn web.main:create_app --factory --reload
```

Open daarna <http://127.0.0.1:8000>.

Voor de dagelijkse ophaal-run (laatste 7 dagen, i.p.v. de volledige
backfill):

```bash
python -m fetcher.main
```

## Tests

```bash
pytest
```

De meeste tests draaien puur in-memory (normalisatie, GSC-paginering met
een gemockte HTTP-sessie, datumvensters). De database- en webtests hebben
een lokale Postgres nodig; ze slaan zichzelf automatisch over als die niet
bereikbaar is op `TEST_DATABASE_URL` (default:
`postgresql://blogfabriek:blogfabriek@localhost/blogfabriek_test`).

```bash
createuser blogfabriek --pwprompt   # wachtwoord: blogfabriek
createdb blogfabriek_test -O blogfabriek
pytest
```

## Environment variables

Zie `.env.example`. Kort:

| Variable | Gebruikt door | Omschrijving |
|---|---|---|
| `DATABASE_URL` | beide | Postgres-connectiestring |
| `GSC_SITE_URL` | fetcher | Site zoals geregistreerd in Search Console |
| `GSC_SERVICE_ACCOUNT_JSON_BASE64` | fetcher | Base64-encoded service-account key. **Nooit in de repo.** |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | web | OAuth-credentials voor Google-inlog |
| `SESSION_SECRET` | web | Ondertekent de sessiecookie |
| `ALLOWED_EMAILS` | web | Kommagescheiden lijst toegestane mailadressen |

GSC-authenticatie gaat via een service account, niet via OAuth: de app
draait headless, dus er kan niemand een browserflow afmaken. Het
service-account-mailadres moet je zelf handmatig als gebruiker toevoegen in
Search Console.

## Deploy op Railway

Eén repo, twee services:

1. **`web`** — een gewone Railway-service op deze repo. Het `Procfile`
   (`web: uvicorn web.main:create_app --factory --host 0.0.0.0 --port $PORT`)
   wordt automatisch opgepikt. Zet hier de web-environment variables
   (`DATABASE_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`,
   `SESSION_SECRET`, `ALLOWED_EMAILS`).
2. **`fetcher`** — een tweede Railway-service op **dezelfde repo**, met:
   - Start command: `python -m fetcher.main`
   - Cron Schedule: bv. `0 3 * * *` (elke nacht om 03:00)
   - De fetcher-environment variables (`DATABASE_URL`,
     `GSC_SITE_URL`, `GSC_SERVICE_ACCOUNT_JSON_BASE64`)

   Voor de allereerste run (backfill) draai je die service eenmalig
   handmatig met `python -m fetcher.main --backfill` (bv. via `railway run`
   of tijdelijk als start command), en zet je hem daarna terug op de
   dagelijkse cron-aanroep zonder `--backfill`.

Beide services wijzen naar dezelfde managed Postgres (`DATABASE_URL`).
Migraties (`python -m db.migrate`) draaien automatisch mee bij elke
fetcher-run; de webapp zelf voert nooit schemawijzigingen uit.

## Ontwerpkeuzes die de moeite waard zijn om te kennen

- **Titel op de kaart**: we bewaren geen blogtitel of -inhoud (buiten
  scope: geen WordPress-integratie). De getoonde titel is afgeleid van het
  laatste padsegment van de url (`web/display.py:humanize_slug`). Zodra er
  ooit een WP REST-koppeling bijkomt, is dat de plek om dit te vervangen
  door de echte titel.
- **Huisstijlkleuren**: `web/static/style.css` gebruikt plausibele
  placeholder-hexwaarden voor het oranje accent en donkerblauw — de
  opdracht liet de exacte hex nog open. Vervang `--oranje` /
  `--donkerblauw` zodra die vaststaan.
- **htmx-updates**: elke statusknop target zijn eigen kaart
  (`hx-target` op de kaart, `hx-swap="outerHTML"`); bij succes is de
  respons leeg (de kaart verdwijnt) plus een paar `hx-swap-oob`-fragmenten
  die de teller en de doelkolom bijwerken. Geen page reload, geen
  scrollpositie kwijt.
- **"Opgelost" en "terugdraaien"** zetten een blog altijd terug naar
  `open`, nooit direct naar `goedgekeurd` — anders keurt Pieter zijn eigen
  fix goed en is de controlelus zinloos. reviewer/beoordeeld_op/opmerking
  worden bij die overgang gewist: die velden horen bij de laatste
  beoordeling, en die vervalt zodra de blog weer open staat.
- **GSC-kliksdrempel is een prioriteringsfilter, geen levensduur**: een
  al beoordeelde blog blijft zichtbaar in zijn kolom, ook als hij later
  onder de 12-maandsdrempel van 6 clicks zakt.

## Buiten scope (onderdeel 1)

Contentgeneratie/tekstvoorstellen, WordPress-integratie,
positiemonitoring van trainingspagina's (dat is onderdeel 2).

**Later, expliciet niet nu**: automatisch heropenen van een goedgekeurde
blog bij een WordPress-wijziging. Vereist een WP REST-koppeling en een
`laatst_gewijzigd`-kolom op `reviews`. Het schema staat dat niet in de weg
— dat is een latere, niet-brekende migratie in `db/migrations/`.
