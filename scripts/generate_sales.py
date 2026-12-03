"""Erzeugt künstliche tägliche Verkaufsdaten und speichert sie als data/sales.csv.

Aufruf (im Projektordner):
    .\\.venv\\Scripts\\python.exe scripts\\generate_sales.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Einstellungen
# Konstanten stehen oben, damit man sie ändern kann, ohne den Code zu durchsuchen.
# ---------------------------------------------------------------------------
STARTDATUM = "2024-12-01"
ENDDATUM = "2026-11-30"  # darf verlängert werden, alte Zeilen bleiben gleich
SEED = 42

# Der Pfad wird vom Speicherort des Skripts aus berechnet. So ist es egal,
# aus welchem Ordner man das Skript startet.
ZIELDATEI = Path(__file__).resolve().parent.parent / "data" / "sales.csv"

# Kennzahlen für die getrennten Zufallsströme (siehe zufall()).
STROM_ZEILE = 1
STROM_FILIALTAG = 2
STROM_AKTION = 3

AKTION_WAHRSCHEINLICHKEIT = 0.10  # Chance je Artikel und Aktionswoche
FEIERTAGSNAEHE_FAKTOR = 1.25      # Mehrverkauf am Öffnungstag vor einem Feiertag

# ---------------------------------------------------------------------------
# Stammdaten
# Die IDs fließen in den Zufall ein. Neue Einträge bekommen eine neue ID,
# bestehende IDs nicht ändern, sonst ändern sich die Daten.
# ---------------------------------------------------------------------------
# (id, name, Größenfaktor)
FILIALEN = [
    (1, "Wien", 1.4),
    (2, "Graz", 1.1),
    (3, "Wiener Neustadt", 0.8),
]

# (id, warengruppe, artikel, Basismenge pro Tag, Normalpreis in Euro)
ARTIKEL = [
    (1, "Obst & Gemüse", "Äpfel", 60, 2.49),
    (2, "Obst & Gemüse", "Bananen", 70, 1.79),
    (3, "Obst & Gemüse", "Tomaten", 50, 2.99),
    (4, "Obst & Gemüse", "Erdbeeren", 30, 3.99),
    (5, "Molkerei", "Milch", 120, 1.49),
    (6, "Molkerei", "Butter", 55, 2.79),
    (7, "Molkerei", "Joghurt", 80, 0.89),
    (8, "Molkerei", "Bergkäse", 25, 4.49),
    (9, "Backwaren", "Semmeln", 200, 0.45),
    (10, "Backwaren", "Schwarzbrot", 45, 3.29),
    (11, "Backwaren", "Kipferl", 70, 0.95),
    (12, "Backwaren", "Krapfen", 25, 1.60),
    (13, "Getränke", "Mineralwasser", 110, 0.69),
    (14, "Getränke", "Apfelsaft", 40, 1.99),
    (15, "Getränke", "Bier", 90, 1.19),
    (16, "Getränke", "Punsch", 20, 4.99),
    (17, "Süßwaren", "Schokolade", 65, 1.69),
    (18, "Süßwaren", "Kekse", 40, 2.29),
    (19, "Süßwaren", "Gummibärchen", 35, 1.39),
    (20, "Süßwaren", "Lebkuchen", 20, 2.99),
]

# Wochentagseffekt: 0 = Montag ... 5 = Samstag (sonntags ist geschlossen).
WOCHENTAG_FAKTOR = {0: 0.95, 1: 0.92, 2: 0.98, 3: 1.05, 4: 1.30, 5: 1.45}


# ---------------------------------------------------------------------------
# Zufall
# Statt eines einzigen Zufallsgenerators für alles bekommt jede Entscheidung
# einen eigenen, dessen Startwert aus Seed, Datum und IDs besteht. Dadurch hängt
# eine Zeile nicht davon ab, wie viele Zeilen vor ihr erzeugt wurden.
# ---------------------------------------------------------------------------
def zufall(strom, datum, *ids):
    """Liefert einen Zufallsgenerator, der nur von den Argumenten abhängt."""
    return np.random.default_rng([SEED, strom, datum.toordinal(), *ids])


# ---------------------------------------------------------------------------
# Feiertage und Öffnungstage
# ---------------------------------------------------------------------------
def ostersonntag(jahr):
    """Berechnet den Ostersonntag (Gaußsche Osterformel, gregorianisch)."""
    a = jahr % 19
    b, c = divmod(jahr, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    monat, tag = divmod(h + l - 7 * m + 114, 31)
    return pd.Timestamp(jahr, monat, tag + 1)


def feiertage(jahr):
    """Die 13 gesetzlichen Feiertage in Österreich."""
    fest = [(1, 1), (1, 6), (5, 1), (8, 15), (10, 26),
            (11, 1), (12, 8), (12, 25), (12, 26)]
    tage = {pd.Timestamp(jahr, monat, tag) for monat, tag in fest}

    # Bewegliche Feiertage liegen in festem Abstand zum Ostersonntag:
    # Ostermontag, Christi Himmelfahrt, Pfingstmontag, Fronleichnam.
    ostern = ostersonntag(jahr)
    tage |= {ostern + pd.Timedelta(days=n) for n in (1, 39, 50, 60)}
    return tage


def ist_feiertag(datum):
    return datum in feiertage(datum.year)


def ist_offen(datum):
    return datum.weekday() != 6 and not ist_feiertag(datum)


def feiertagsnaehe_faktor(datum):
    """Mehr Verkauf, wenn vor dem nächsten Öffnungstag ein Feiertag liegt."""
    folgetag = datum + pd.Timedelta(days=1)
    while not ist_offen(folgetag):
        if ist_feiertag(folgetag):
            return FEIERTAGSNAEHE_FAKTOR
        folgetag += pd.Timedelta(days=1)
    return 1.0


# ---------------------------------------------------------------------------
# Saison
# Zwei Bausteine: eine Kosinuskurve für sanfte Schwankungen über das Jahr und
# eine Glockenkurve für kurze Spitzen rund um einen Termin.
# ---------------------------------------------------------------------------
def jahreskurve(datum, hoehepunkt_tag, staerke):
    """Schwankt zwischen 1 - staerke und 1 + staerke, Maximum am Höhepunkt."""
    abstand = datum.day_of_year - hoehepunkt_tag
    return 1 + staerke * np.cos(2 * np.pi * abstand / 365.25)


def spitze(datum, termin, breite_tage, hoehe):
    """1.0 weit weg vom Termin, 1 + hoehe genau am Termin."""
    abstand = (datum - termin).days
    return 1 + hoehe * np.exp(-0.5 * (abstand / breite_tage) ** 2)


def saison_faktor(datum, warengruppe, artikel):
    ostern = ostersonntag(datum.year)
    faktor = 1.0

    # Kurve der Warengruppe (Tag 196 = Mitte Juli, Tag 350 = Mitte Dezember).
    if warengruppe == "Obst & Gemüse":
        faktor *= jahreskurve(datum, 196, 0.15)
    elif warengruppe == "Molkerei":
        faktor *= jahreskurve(datum, 350, 0.04)
    elif warengruppe == "Backwaren":
        faktor *= jahreskurve(datum, 350, 0.05)
    elif warengruppe == "Getränke":
        faktor *= jahreskurve(datum, 196, 0.25)
    elif warengruppe == "Süßwaren":
        faktor *= jahreskurve(datum, 350, 0.25)
        faktor *= spitze(datum, ostern - pd.Timedelta(days=5), 8, 0.5)

    # Zusätzliche Kurve für ausgeprägte Saisonartikel.
    if artikel == "Erdbeeren":
        faktor *= jahreskurve(datum, 165, 0.85)
    elif artikel == "Tomaten":
        faktor *= jahreskurve(datum, 210, 0.30)
    elif artikel == "Punsch":
        # Hoch 4 macht aus der Kurve eine schmale Wintersaison.
        faktor *= 0.05 + 3.0 * (jahreskurve(datum, 350, 1.0) / 2) ** 4
    elif artikel == "Lebkuchen":
        faktor *= 0.05 + 3.5 * (jahreskurve(datum, 345, 1.0) / 2) ** 6
    elif artikel == "Krapfen":
        faschingsdienstag = ostern - pd.Timedelta(days=47)
        faktor *= spitze(datum, faschingsdienstag, 14, 3.0)

    return faktor


# ---------------------------------------------------------------------------
# Aktionen
# Eine Aktionswoche läuft von Donnerstag bis Mittwoch und gilt in allen
# Filialen. Gewürfelt wird mit dem Datum des Donnerstags, deshalb kommt für
# alle Tage derselben Woche dasselbe Ergebnis heraus.
# ---------------------------------------------------------------------------
def aktion_info(datum, artikel_id):
    """Gibt (aktion 0/1, Preisfaktor, Mengenfaktor) zurück."""
    donnerstag = datum - pd.Timedelta(days=(datum.weekday() - 3) % 7)
    rng = zufall(STROM_AKTION, donnerstag, artikel_id)
    if rng.random() >= AKTION_WAHRSCHEINLICHKEIT:
        return 0, 1.0, 1.0
    rabatt = rng.uniform(0.20, 0.30)
    mengenfaktor = rng.uniform(1.5, 2.2)
    return 1, 1 - rabatt, mengenfaktor


# ---------------------------------------------------------------------------
# Wetter (Platzhalter)
# ---------------------------------------------------------------------------
def wetter_faktor(datum, filiale, artikel):
    """Platz für einen späteren Temperatureffekt, derzeit ohne Wirkung.

    Idee für später: Temperatur je Filiale und Tag aus einer Datei in data/
    lesen und z. B. bei Hitze mehr Mineralwasser verkaufen.
    """
    return 1.0


# ---------------------------------------------------------------------------
# Datenerzeugung
# Drei verschachtelte Schleifen: jeder Öffnungstag, jede Filiale, jeder
# Artikel. Das ergibt je eine Zeile.
# ---------------------------------------------------------------------------
def erzeuge_verkaufsdaten(startdatum, enddatum):
    zeilen = []

    for datum in pd.date_range(startdatum, enddatum, freq="D"):
        if not ist_offen(datum):
            continue  # sonn- und feiertags gibt es keine Zeilen

        # Faktoren, die für den ganzen Tag gelten, nur einmal berechnen.
        tagesfaktor = WOCHENTAG_FAKTOR[datum.weekday()] * feiertagsnaehe_faktor(datum)

        for filiale_id, filiale, groesse in FILIALEN:
            # Gemeinsames Rauschen: manche Tage laufen in einer Filiale
            # insgesamt besser oder schlechter.
            filialrauschen = zufall(STROM_FILIALTAG, datum, filiale_id).lognormal(0, 0.08)

            for artikel_id, warengruppe, artikel, basismenge, normalpreis in ARTIKEL:
                aktion, preisfaktor, aktionsfaktor = aktion_info(datum, artikel_id)

                # Mengenformel: alle Effekte werden miteinander multipliziert.
                erwartet = (
                    basismenge
                    * groesse
                    * tagesfaktor
                    * saison_faktor(datum, warengruppe, artikel)
                    * aktionsfaktor
                    * wetter_faktor(datum, filiale, artikel)
                    * filialrauschen
                )

                # Die Poisson-Verteilung streut um den erwarteten Wert und
                # liefert immer ganze Zahlen ab 0.
                rng = zufall(STROM_ZEILE, datum, artikel_id, filiale_id)
                menge = int(rng.poisson(erwartet))

                preis = round(normalpreis * preisfaktor, 2)

                zeilen.append({
                    "datum": datum,
                    "filiale": filiale,
                    "warengruppe": warengruppe,
                    "artikel": artikel,
                    "menge": menge,
                    "preis": preis,
                    "aktion": aktion,
                    "umsatz": round(menge * preis, 2),
                })

    return pd.DataFrame(zeilen)


# ---------------------------------------------------------------------------
# Speichern und Kontrollausgabe
# ---------------------------------------------------------------------------
def main():
    daten = erzeuge_verkaufsdaten(STARTDATUM, ENDDATUM)

    ZIELDATEI.parent.mkdir(exist_ok=True)
    daten.to_csv(ZIELDATEI, index=False, encoding="utf-8",
                 date_format="%Y-%m-%d", float_format="%.2f")

    groesse_mb = ZIELDATEI.stat().st_size / 1_000_000
    print(f"Gespeichert: {ZIELDATEI}")
    print(f"Zeilen:      {len(daten)}")
    print(f"Größe:       {groesse_mb:.2f} MB")
    print(f"Umsatz:      {daten['umsatz'].sum():,.2f} Euro")


# Nur ausführen, wenn das Skript direkt gestartet wird (nicht beim Importieren).
if __name__ == "__main__":
    main()
