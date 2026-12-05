"""Gesamter Zugriff auf die SQLite-Datenbank.

Nur dieses Modul kennt den Speicherort der Datenbank und enthält SQL.
Alle anderen Skripte und app.py gehen über die Funktionen hier.
"""

import sqlite3
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Speicherort
# Der Pfad wird vom Speicherort des Moduls aus berechnet, unabhängig davon,
# aus welchem Ordner ein Skript gestartet wird.
# ---------------------------------------------------------------------------
DB_PFAD = Path(__file__).resolve().parent.parent / "data" / "handel.db"

# ---------------------------------------------------------------------------
# Schema
# Sternschema: zwei Dimensionstabellen (Stammdaten) und eine Faktentabelle
# (Verkäufe). "IF NOT EXISTS" sorgt dafür, dass das Skript beliebig oft
# laufen darf, ohne Fehler und ohne vorhandene Daten zu löschen.
# ---------------------------------------------------------------------------
SCHEMA = """
-- Filialen: jeder Name kommt genau einmal vor.
CREATE TABLE IF NOT EXISTS dim_filiale (
    filiale_id INTEGER PRIMARY KEY,
    filiale    TEXT NOT NULL UNIQUE
);

-- Artikel mit ihrer Warengruppe.
CREATE TABLE IF NOT EXISTS dim_artikel (
    artikel_id  INTEGER PRIMARY KEY,
    artikel     TEXT NOT NULL UNIQUE,
    warengruppe TEXT NOT NULL
);

-- Eine Zeile je Tag, Filiale und Artikel. SQLite hat keinen eigenen
-- Datumstyp, deshalb steht das Datum als Text im Format JJJJ-MM-TT.
CREATE TABLE IF NOT EXISTS fakt_verkauf (
    datum      TEXT    NOT NULL,
    filiale_id INTEGER NOT NULL REFERENCES dim_filiale (filiale_id),
    artikel_id INTEGER NOT NULL REFERENCES dim_artikel (artikel_id),
    menge      INTEGER NOT NULL CHECK (menge >= 0),
    preis      REAL    NOT NULL CHECK (preis >= 0),
    aktion     INTEGER NOT NULL CHECK (aktion IN (0, 1)),
    umsatz     REAL    NOT NULL CHECK (umsatz >= 0),
    PRIMARY KEY (datum, filiale_id, artikel_id)
);

-- Indizes für Abfragen je Filiale, Artikel und Warengruppe.
-- Abfragen nach dem Datum deckt bereits der Primärschlüssel ab.
CREATE INDEX IF NOT EXISTS idx_verkauf_filiale
    ON fakt_verkauf (filiale_id, datum);
CREATE INDEX IF NOT EXISTS idx_verkauf_artikel
    ON fakt_verkauf (artikel_id, datum);
CREATE INDEX IF NOT EXISTS idx_artikel_warengruppe
    ON dim_artikel (warengruppe);

-- Die View verbindet die Tabellen wieder zu den Spalten der CSV-Datei.
-- Die Sortierung entspricht der Reihenfolge in der CSV.
CREATE VIEW IF NOT EXISTS v_verkauf AS
SELECT v.datum, f.filiale, a.warengruppe, a.artikel,
       v.menge, v.preis, v.aktion, v.umsatz
FROM fakt_verkauf AS v
JOIN dim_filiale AS f ON f.filiale_id = v.filiale_id
JOIN dim_artikel AS a ON a.artikel_id = v.artikel_id
ORDER BY v.datum, v.filiale_id, v.artikel_id;
"""

# ---------------------------------------------------------------------------
# Upsert-Anweisungen
# "ON CONFLICT" greift, wenn der Schlüssel schon vorhanden ist: Dann wird die
# bestehende Zeile behalten oder aktualisiert, statt eine zweite anzulegen.
# ---------------------------------------------------------------------------
UPSERT_FILIALE = """
INSERT INTO dim_filiale (filiale) VALUES (?)
ON CONFLICT (filiale) DO NOTHING
"""

UPSERT_ARTIKEL = """
INSERT INTO dim_artikel (artikel, warengruppe) VALUES (?, ?)
ON CONFLICT (artikel) DO UPDATE SET warengruppe = excluded.warengruppe
"""

UPSERT_VERKAUF = """
INSERT INTO fakt_verkauf
    (datum, filiale_id, artikel_id, menge, preis, aktion, umsatz)
VALUES (?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (datum, filiale_id, artikel_id) DO UPDATE SET
    menge  = excluded.menge,
    preis  = excluded.preis,
    aktion = excluded.aktion,
    umsatz = excluded.umsatz
"""


# ---------------------------------------------------------------------------
# Verbindung
# ---------------------------------------------------------------------------
def verbinden():
    """Öffnet die Datenbank. Der Aufrufer schließt die Verbindung wieder."""
    DB_PFAD.parent.mkdir(exist_ok=True)
    verbindung = sqlite3.connect(DB_PFAD)
    # SQLite prüft Fremdschlüssel nur, wenn man es je Verbindung einschaltet.
    verbindung.execute("PRAGMA foreign_keys = ON")
    return verbindung


# ---------------------------------------------------------------------------
# Schreiben
# ---------------------------------------------------------------------------
def lege_schema_an(verbindung):
    """Legt fehlende Tabellen, Indizes und die View an."""
    verbindung.executescript(SCHEMA)


def als_zeilen(daten, spalten):
    """Wandelt Spalten eines DataFrames in Tupel für executemany um."""
    # tolist() liefert normale Python-Zahlen. NumPy-Zahlen würde sqlite3
    # nicht als Zahlen speichern.
    return list(zip(*(daten[spalte].tolist() for spalte in spalten)))


def upsert_verkaeufe(verbindung, daten):
    """Lädt einen DataFrame mit den Spalten der CSV in die Datenbank."""
    # "with" fasst alles zu einer Transaktion zusammen: Bei einem Fehler wird
    # nichts davon gespeichert.
    with verbindung:
        # 1. Stammdaten zuerst, weil die Verkäufe auf ihre IDs verweisen.
        #    drop_duplicates behält die Reihenfolge der CSV, so werden die IDs
        #    in der Reihenfolge des ersten Auftretens vergeben.
        filialen = daten[["filiale"]].drop_duplicates()
        verbindung.executemany(UPSERT_FILIALE, als_zeilen(filialen, ["filiale"]))
        artikel = daten[["artikel", "warengruppe"]].drop_duplicates()
        verbindung.executemany(
            UPSERT_ARTIKEL, als_zeilen(artikel, ["artikel", "warengruppe"])
        )

        # 2. Die vergebenen IDs zurücklesen und den Namen zuordnen.
        filiale_ids = pd.read_sql_query(
            "SELECT filiale_id, filiale FROM dim_filiale", verbindung
        )
        artikel_ids = pd.read_sql_query(
            "SELECT artikel_id, artikel FROM dim_artikel", verbindung
        )
        fakten = daten.merge(filiale_ids, on="filiale", how="left")
        fakten = fakten.merge(artikel_ids, on="artikel", how="left")

        # 3. Verkäufe laden.
        spalten = ["datum", "filiale_id", "artikel_id",
                   "menge", "preis", "aktion", "umsatz"]
        verbindung.executemany(UPSERT_VERKAUF, als_zeilen(fakten, spalten))


# ---------------------------------------------------------------------------
# Lesen
# ---------------------------------------------------------------------------
def lies_verkauf():
    """Liest die View v_verkauf als DataFrame, datum als Datumsspalte."""
    verbindung = verbinden()
    try:
        return pd.read_sql_query(
            "SELECT * FROM v_verkauf", verbindung,
            parse_dates={"datum": "%Y-%m-%d"},
        )
    finally:
        verbindung.close()


def kontrollwerte(verbindung):
    """Gibt (Zeilenzahl, Umsatzsumme) der View zurück."""
    # COALESCE liefert 0 statt NULL, falls die Tabelle leer ist.
    return verbindung.execute(
        "SELECT COUNT(*), COALESCE(SUM(umsatz), 0) FROM v_verkauf"
    ).fetchone()
