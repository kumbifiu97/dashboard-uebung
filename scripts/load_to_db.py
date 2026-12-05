"""Lädt data/sales.csv in die Datenbank (SQLite oder PostgreSQL, DB_BACKEND).

Das Skript darf beliebig oft laufen: Vorhandene Zeilen werden aktualisiert,
neue ergänzt, Duplikate entstehen nicht.

Aufruf (im Projektordner):
    .\\.venv\\Scripts\\python.exe scripts\\load_to_db.py
"""

import sys
from pathlib import Path

import pandas as pd

import db  # liegt im selben Ordner

# ---------------------------------------------------------------------------
# Quelle
# ---------------------------------------------------------------------------
QUELLDATEI = Path(__file__).resolve().parent.parent / "data" / "sales.csv"


def main():
    # Ohne Quelle gibt es nichts zu laden.
    if not QUELLDATEI.exists():
        sys.exit("data/sales.csv fehlt. Bitte zuerst "
                 "scripts/generate_sales.py ausführen.")

    # Das Datum bleibt Text (JJJJ-MM-TT), so wird es auch gespeichert.
    daten = pd.read_csv(QUELLDATEI, encoding="utf-8")

    # Schema anlegen, Daten laden und die Kontrollwerte abfragen. "finally"
    # schließt die Verbindung auch dann, wenn unterwegs ein Fehler auftritt.
    try:
        verbindung = db.verbinden()
    except db.DatenbankFehler as fehler:
        sys.exit(str(fehler))
    try:
        db.lege_schema_an(verbindung)
        db.upsert_verkaeufe(verbindung, daten)
        zeilen, umsatz = db.kontrollwerte(verbindung)
    finally:
        verbindung.close()

    # Kontrollausgabe: Datenbank und CSV nebeneinander.
    csv_zeilen = len(daten)
    csv_umsatz = daten["umsatz"].sum()
    print(f"Datenbank: {db.beschreibung()}")
    print(f"Zeilen:    {zeilen} (CSV: {csv_zeilen})")
    print(f"Umsatz:    {umsatz:,.2f} Euro (CSV: {csv_umsatz:,.2f} Euro)")

    # Upsert löscht nichts. Abweichungen entstehen z. B., wenn die CSV jetzt
    # weniger Zeilen enthält als bei einem früheren Lauf. Umsätze werden auf
    # Cent verglichen, weil Kommazahlen winzige Rundungsreste haben.
    if zeilen != csv_zeilen or round(umsatz - csv_umsatz, 2) != 0:
        sys.exit("Warnung: Datenbank und CSV weichen voneinander ab. "
                 f"{db.hinweis_neuaufbau()} und das Skript erneut ausführen.")


# Nur ausführen, wenn das Skript direkt gestartet wird (nicht beim Importieren).
if __name__ == "__main__":
    main()
