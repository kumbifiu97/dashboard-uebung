"""Streamlit-Dashboard für die generierten Verkaufsdaten.

Die Daten kommen aus der View v_verkauf der SQLite-Datenbank. Vorher einmal
scripts\\load_to_db.py ausführen.

Aufruf (im Projektordner):
    .\\.venv\\Scripts\\python.exe -m streamlit run app.py
"""

import pandas as pd
import plotly.express as px
import streamlit as st

from scripts import db  # gesamter Datenbankzugriff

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
    """Liest die View v_verkauf. Das Ergebnis wird zwischengespeichert."""
    return db.lies_verkauf()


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
# Detail-Dialoge
# ---------------------------------------------------------------------------
def tabelle_je_artikel(daten):
    """Summiert die gefilterten Zeilen je Artikel."""
    # Der Umsatz zählt nur dann als Aktionsumsatz, wenn aktion == 1 ist.
    daten = daten.assign(aktionsumsatz=daten["umsatz"] * daten["aktion"])
    return daten.groupby(["artikel", "warengruppe"], as_index=False)[
        ["umsatz", "menge", "aktionsumsatz"]
    ].sum()


def anteil_prozent(teil, gesamt):
    """Anteil in Prozent. Funktioniert mit einzelnen Werten und ganzen Spalten."""
    return teil / gesamt * 100


def format_prozent(wert):
    return f"{format_zahl(wert, 1)} %"


# Spaltenüberschrift -> Formatfunktion
FORMATE = {
    "Umsatz (€)": format_euro,
    "Menge": format_zahl,
    "Anteil am Gesamtumsatz (%)": format_prozent,
    "Aktionsumsatz (€)": format_euro,
    "Gesamtumsatz (€)": format_euro,
    "Aktionsanteil (%)": format_prozent,
}


def formatiere(tabelle):
    """Deutsche Anzeige, die Werte bleiben für das Sortieren Zahlen."""
    formate = {name: f for name, f in FORMATE.items() if name in tabelle}
    return tabelle.style.format(formate)


def als_csv(daten):
    """CSV für deutsches Excel: Semikolon, Dezimalkomma, UTF-8 mit BOM."""
    text = daten.to_csv(index=False, sep=";", decimal=",",
                        float_format="%.2f", date_format="%d.%m.%Y")
    return text.encode("utf-8-sig")


def zeige_details(daten, tabelle, summen):
    """Gemeinsamer Inhalt aller Dialoge: Artikeltabelle und Rohzeilen.

    daten:   die gefilterten Zeilen
    tabelle: fertig sortierte Tabelle je Artikel
    summen:  Werte der Summenzeile (Spaltenüberschrift -> Zahl)
    """
    tab_artikel, tab_roh = st.tabs(["Nach Artikel", "Rohzeilen"])

    with tab_artikel:
        st.dataframe(formatiere(tabelle), hide_index=True, width="stretch")
        # Eigene Tabelle, damit die Summe beim Umsortieren unten bleibt.
        summenzeile = pd.DataFrame([{"Artikel": "Summe", "Warengruppe": "", **summen}])
        st.dataframe(formatiere(summenzeile), hide_index=True, width="stretch")

    with tab_roh:
        st.caption(f"{format_zahl(len(daten))} Zeilen")
        st.dataframe(
            daten, hide_index=True, width="stretch",
            column_config={
                "datum": st.column_config.DateColumn("Datum", format="DD.MM.YYYY"),
                "filiale": "Filiale",
                "warengruppe": "Warengruppe",
                "artikel": "Artikel",
                "menge": "Menge",
                "preis": st.column_config.NumberColumn("Preis", format="euro"),
                "aktion": "Aktion",
                "umsatz": st.column_config.NumberColumn("Umsatz", format="euro"),
            },
        )
        st.download_button(
            "CSV herunterladen", als_csv(daten), file_name="rohzeilen.csv",
            mime="text/csv", on_click="ignore",  # Dialog bleibt offen
        )


def details_umsatz_menge(daten, sortierspalte):
    """Inhalt für 'Umsatz gesamt' und 'Verkaufte Menge'."""
    gesamtumsatz = daten["umsatz"].sum()
    tabelle = tabelle_je_artikel(daten).rename(columns={
        "artikel": "Artikel", "warengruppe": "Warengruppe",
        "umsatz": "Umsatz (€)", "menge": "Menge",
    })
    tabelle["Anteil am Gesamtumsatz (%)"] = anteil_prozent(
        tabelle["Umsatz (€)"], gesamtumsatz
    )
    spalten = ["Artikel", "Warengruppe", "Umsatz (€)", "Menge",
               "Anteil am Gesamtumsatz (%)"]
    tabelle = tabelle[spalten].sort_values(sortierspalte, ascending=False)
    zeige_details(daten, tabelle, {
        "Umsatz (€)": gesamtumsatz,
        "Menge": daten["menge"].sum(),
        "Anteil am Gesamtumsatz (%)": 100.0,
    })


@st.dialog("Details: Umsatz gesamt", width="large")
def dialog_umsatz(daten):
    details_umsatz_menge(daten, "Umsatz (€)")


@st.dialog("Details: Verkaufte Menge", width="large")
def dialog_menge(daten):
    details_umsatz_menge(daten, "Menge")


@st.dialog("Details: Aktionsanteil", width="large")
def dialog_aktion(daten):
    tabelle = tabelle_je_artikel(daten).rename(columns={
        "artikel": "Artikel", "warengruppe": "Warengruppe",
        "aktionsumsatz": "Aktionsumsatz (€)", "umsatz": "Gesamtumsatz (€)",
    })
    tabelle["Aktionsanteil (%)"] = anteil_prozent(
        tabelle["Aktionsumsatz (€)"], tabelle["Gesamtumsatz (€)"]
    )
    spalten = ["Artikel", "Warengruppe", "Aktionsumsatz (€)",
               "Gesamtumsatz (€)", "Aktionsanteil (%)"]
    tabelle = tabelle[spalten].sort_values("Aktionsanteil (%)", ascending=False)

    aktionsumsatz = tabelle["Aktionsumsatz (€)"].sum()
    gesamtumsatz = daten["umsatz"].sum()
    zeige_details(daten, tabelle, {
        "Aktionsumsatz (€)": aktionsumsatz,
        "Gesamtumsatz (€)": gesamtumsatz,
        # Aus den Summen berechnet, nicht als Mittelwert der Artikelanteile.
        "Aktionsanteil (%)": anteil_prozent(aktionsumsatz, gesamtumsatz),
    })


# ---------------------------------------------------------------------------
# Kennzahlen
# ---------------------------------------------------------------------------
def zeige_kennzahlen(daten):
    umsatz = daten["umsatz"].sum()
    menge = daten["menge"].sum()
    aktionsumsatz = daten.loc[daten["aktion"] == 1, "umsatz"].sum()
    aktionsanteil = anteil_prozent(aktionsumsatz, umsatz) if umsatz else 0

    spalte1, spalte2, spalte3 = st.columns(3)
    spalte1.metric("Umsatz gesamt", format_euro(umsatz), border=True)
    spalte2.metric("Verkaufte Menge", f"{format_zahl(menge)} Stück", border=True)
    spalte3.metric(
        "Aktionsanteil",
        format_prozent(aktionsanteil),
        help="Anteil des Umsatzes, der mit Aktionsartikeln erzielt wurde.",
        border=True,
    )

    # Je ein Button unter jeder Kennzahl.
    if spalte1.button("Details", key="details_umsatz"):
        dialog_umsatz(daten)
    if spalte2.button("Details", key="details_menge"):
        dialog_menge(daten)
    if spalte3.button("Details", key="details_aktion"):
        dialog_aktion(daten)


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

    # Ohne Datenbank abbrechen und erklären, wie man sie erzeugt.
    if not db.DB_PFAD.exists():
        st.error("Die Datenbank fehlt. Bitte zuerst "
                 "scripts/generate_sales.py und dann "
                 "scripts/load_to_db.py ausführen.")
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
