"""Streamlit-Dashboard für die generierten Verkaufsdaten.

Aufruf (im Projektordner):
    .\\.venv\\Scripts\\python.exe -m streamlit run app.py
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DATENDATEI = Path(__file__).resolve().parent / "data" / "sales.csv"

# Beide Diagramme zeigen nur eine Datenreihe, deshalb reicht eine Farbe.
FARBE = "#2a78d6"

# Auswahl im Umschalter -> (Perioden-Kürzel von pandas, Datumsformat, Titel im Tooltip)
ZEITEBENEN = {
    "Tag": ("D", "%d.%m.%Y", "Tag"),
    "Woche": ("W-SUN", "%d.%m.%Y", "Woche ab"),  # Woche von Montag bis Sonntag
    "Monat": ("M", "%m.%Y", "Monat"),
}


# ---------------------------------------------------------------------------
# Daten laden
# ---------------------------------------------------------------------------
@st.cache_data
def lade_daten():
    """Liest die CSV-Datei. Das Ergebnis wird zwischengespeichert."""
    return pd.read_csv(DATENDATEI, parse_dates=["datum"])


# ---------------------------------------------------------------------------
# Deutsche Zahlenformate
# ---------------------------------------------------------------------------
def format_zahl(wert, stellen=0):
    """1234567.891 -> '1.234.568' (deutsche Trennzeichen)."""
    text = f"{wert:,.{stellen}f}"
    # Python schreibt 1,234.56, deshalb Komma und Punkt vertauschen.
    return text.translate(str.maketrans(",.", ".,"))


def format_euro(wert):
    return f"{format_zahl(wert, 2)} €"


# ---------------------------------------------------------------------------
# Seitenleiste mit Filtern
# ---------------------------------------------------------------------------
def filtere_daten(daten):
    """Zeigt die Filter an und gibt die passenden Zeilen zurück."""
    erster_tag = daten["datum"].min().date()
    letzter_tag = daten["datum"].max().date()

    st.sidebar.header("Filter")
    zeitraum = st.sidebar.date_input(
        "Zeitraum",
        value=(erster_tag, letzter_tag),
        min_value=erster_tag,
        max_value=letzter_tag,
        format="DD.MM.YYYY",
    )
    filialen = sorted(daten["filiale"].unique())
    gewaehlte_filialen = st.sidebar.multiselect(
        "Filiale", filialen, default=filialen, placeholder="Filiale wählen"
    )
    warengruppen = sorted(daten["warengruppe"].unique())
    gewaehlte_warengruppen = st.sidebar.multiselect(
        "Warengruppe", warengruppen, default=warengruppen,
        placeholder="Warengruppe wählen",
    )

    # Während der Auswahl im Kalender gibt es kurz nur ein Datum.
    if len(zeitraum) != 2:
        st.info("Bitte im Zeitraum auch ein Enddatum wählen.")
        st.stop()
    von, bis = zeitraum

    maske = (
        daten["datum"].between(pd.Timestamp(von), pd.Timestamp(bis))
        & daten["filiale"].isin(gewaehlte_filialen)
        & daten["warengruppe"].isin(gewaehlte_warengruppen)
    )
    return daten[maske]


# ---------------------------------------------------------------------------
# Kennzahlen
# ---------------------------------------------------------------------------
def zeige_kennzahlen(daten):
    umsatz = daten["umsatz"].sum()
    menge = daten["menge"].sum()
    aktionsumsatz = daten.loc[daten["aktion"] == 1, "umsatz"].sum()
    aktionsanteil = aktionsumsatz / umsatz * 100 if umsatz else 0

    spalte1, spalte2, spalte3 = st.columns(3)
    spalte1.metric("Umsatz gesamt", format_euro(umsatz), border=True)
    spalte2.metric("Verkaufte Menge", f"{format_zahl(menge)} Stück", border=True)
    spalte3.metric(
        "Aktionsanteil",
        f"{format_zahl(aktionsanteil, 1)} %",
        help="Anteil des Umsatzes, der mit Aktionsartikeln erzielt wurde.",
        border=True,
    )


# ---------------------------------------------------------------------------
# Diagramme
# ---------------------------------------------------------------------------
def zeige_umsatz_verlauf(daten):
    st.subheader("Umsatz über Zeit")
    ebene = st.radio("Zeitebene", list(ZEITEBENEN), horizontal=True)
    kuerzel, datumsformat, titel = ZEITEBENEN[ebene]

    # Jedes Datum auf den Beginn seiner Periode setzen und dann summieren.
    # So entstehen keine Nullwerte für Sonn- und Feiertage.
    periode = daten["datum"].dt.to_period(kuerzel).dt.start_time
    verlauf = daten.groupby(periode)["umsatz"].sum().reset_index()

    diagramm = px.line(
        verlauf, x="datum", y="umsatz",
        markers=len(verlauf) <= 31,  # bei wenigen Werten Punkte anzeigen
        labels={"datum": titel, "umsatz": "Umsatz"},
        color_discrete_sequence=[FARBE],
    )
    diagramm.update_traces(
        line_width=2,
        hovertemplate=f"{titel} %{{x|{datumsformat}}}<br>"
                      "Umsatz: %{y:,.2f} €<extra></extra>",
    )
    diagramm.update_xaxes(tickformat=datumsformat)
    # Abstand der Achsenbeschriftung festlegen, damit sich bei kurzen
    # Zeiträumen keine Beschriftung wiederholt.
    if ebene == "Monat":
        diagramm.update_xaxes(dtick=f"M{max(1, len(verlauf) // 8)}")
    elif len(verlauf) <= 8:
        diagramm.update_xaxes(tickvals=verlauf["datum"])
    diagramm.update_yaxes(tickformat=",.0f", ticksuffix=" €", rangemode="tozero")
    diagramm.update_layout(separators=",.", hovermode="x")
    st.plotly_chart(diagramm, width="stretch")

    if ebene != "Tag":
        st.caption("Angeschnittene Wochen oder Monate am Rand des Zeitraums "
                   "fallen niedriger aus.")


def zeige_umsatz_je_warengruppe(daten):
    st.subheader("Umsatz je Warengruppe")
    summen = (
        daten.groupby("warengruppe")["umsatz"].sum()
        .sort_values(ascending=False)
        .reset_index()
    )
    summen["beschriftung"] = summen["umsatz"].map(format_euro)

    diagramm = px.bar(
        summen, x="warengruppe", y="umsatz", text="beschriftung",
        labels={"warengruppe": "Warengruppe", "umsatz": "Umsatz"},
        color_discrete_sequence=[FARBE],
    )
    diagramm.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{x}<br>Umsatz: %{y:,.2f} €<extra></extra>",
    )
    diagramm.update_yaxes(tickformat=",.0f", ticksuffix=" €")
    diagramm.update_layout(separators=",.", barcornerradius=4, bargap=0.35)
    st.plotly_chart(diagramm, width="stretch")


# ---------------------------------------------------------------------------
# Tabelle
# ---------------------------------------------------------------------------
def zeige_top_artikel(daten):
    st.subheader("Top 10 Artikel nach Umsatz")
    top = (
        daten.groupby(["artikel", "warengruppe"], as_index=False)[["menge", "umsatz"]]
        .sum()
        .nlargest(10, "umsatz")
    )
    top.insert(0, "rang", range(1, len(top) + 1))
    top = top.rename(columns={
        "rang": "Rang", "artikel": "Artikel", "warengruppe": "Warengruppe",
        "menge": "Menge", "umsatz": "Umsatz",
    })
    # Der Styler ändert nur die Anzeige, sortiert wird weiter nach Zahlen.
    tabelle = top.style.format({"Menge": format_zahl, "Umsatz": format_euro})
    st.dataframe(tabelle, hide_index=True, width="stretch")


# ---------------------------------------------------------------------------
# Seite aufbauen
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(page_title="Verkaufs-Dashboard", layout="wide")
    st.title("Verkaufs-Dashboard Lebensmittelhandel")

    if not DATENDATEI.exists():
        st.error("data/sales.csv fehlt. Bitte zuerst "
                 "scripts/generate_sales.py ausführen.")
        st.stop()

    daten = filtere_daten(lade_daten())
    if daten.empty:
        st.info("Für diese Filterauswahl gibt es keine Daten.")
        st.stop()

    zeige_kennzahlen(daten)
    zeige_umsatz_verlauf(daten)
    zeige_umsatz_je_warengruppe(daten)
    zeige_top_artikel(daten)


main()
