"""Prüft, ob SQLite und PostgreSQL identische Werte liefern.

Vorher scripts\\load_to_db.py einmal je Backend ausführen.

Aufruf (im Projektordner):
    .\\.venv\\Scripts\\python.exe scripts\\vergleiche_db.py
"""

import sys

import pandas as pd

import db  # liegt im selben Ordner

# Erwartete Kontrollwerte für data/sales.csv
ZEILEN = 36_120
UMSATZ = 4_804_409.18


def main():
    tabellen = {}
    abweichung = False

    # 1. Jede Datenbank gegen die erwarteten Werte prüfen.
    for backend in db.BACKENDS:
        problem = db.pruefe_bereitschaft(backend)
        if problem:
            sys.exit(f"{backend}: {problem}")
        daten = db.lies_verkauf(backend)
        tabellen[backend] = daten
        umsatz = daten["umsatz"].sum()
        passt = len(daten) == ZEILEN and round(umsatz, 2) == UMSATZ
        abweichung = abweichung or not passt
        print(f"{backend:9} Zeilen: {len(daten)}  Umsatz: {umsatz:,.2f} Euro  "
              f"{'OK' if passt else 'ABWEICHUNG'}")

    # 2. Beide Datenbanken Wert für Wert vergleichen (inklusive Datentypen
    #    und Reihenfolge, ohne Rundungstoleranz).
    try:
        pd.testing.assert_frame_equal(
            tabellen["sqlite"], tabellen["postgres"], check_exact=True
        )
    except AssertionError as fehler:
        sys.exit(f"Die Datenbanken unterscheiden sich:\n{fehler}")
    print("Alle Werte, Spalten und Datentypen sind identisch.")

    if abweichung:
        sys.exit("Die erwarteten Kontrollwerte wurden nicht erreicht.")


# Nur ausführen, wenn das Skript direkt gestartet wird (nicht beim Importieren).
if __name__ == "__main__":
    main()
