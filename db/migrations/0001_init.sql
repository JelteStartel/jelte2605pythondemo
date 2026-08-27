-- Onderdeel 1: reviewtool.
--
-- gsc_daily is append-only per (url, datum): we bewaren elke dag apart, ook al
-- gebruikt onderdeel 1 alleen 12-maandtotalen. Onderdeel 2 (positiemonitoring
-- van trainingspagina's over tijd) leunt hierop en mag dit nooit hoeven
-- herbouwen.
CREATE TABLE gsc_daily (
    url         TEXT NOT NULL,
    datum       DATE NOT NULL,
    clicks      INTEGER NOT NULL,
    impressies  INTEGER NOT NULL,
    ctr         NUMERIC,
    positie     NUMERIC,
    PRIMARY KEY (url, datum)
);

-- Snelle 12-maand aggregaties per url, en snelle "laatste N dagen" upserts.
CREATE INDEX idx_gsc_daily_url ON gsc_daily (url);
CREATE INDEX idx_gsc_daily_datum ON gsc_daily (datum);

-- reviews houdt de huidige reviewstatus per url bij. Dit is bewust géén
-- geschiedenis-log: één rij per url met de laatste beoordeling. De GSC-
-- kliksdrempel (zie db/queries.py) bepaalt alleen of een blog verschijnt in
-- de kolom "te controleren"; een blog die al beoordeeld is behoudt zijn
-- status, ook als hij later onder de drempel zakt.
--
-- Later (expliciet niet nu): automatisch heropenen bij wijziging in
-- WordPress vereist een laatst_gewijzigd kolom + WP REST-koppeling. Deze
-- tabel staat dat niet in de weg (extra kolom toevoegen is een latere,
-- niet-breaking migratie).
CREATE TABLE reviews (
    url             TEXT PRIMARY KEY,
    status          TEXT NOT NULL DEFAULT 'open',
    reviewer        TEXT,
    beoordeeld_op   TIMESTAMPTZ,
    opmerking       TEXT,
    CONSTRAINT reviews_status_check CHECK (status IN ('open', 'goedgekeurd', 'afgekeurd'))
);

CREATE INDEX idx_reviews_status ON reviews (status);
