# CLAUDE.md

Streamlit-Lernprojekt zum Thema Lebensmittelhandel. Die Handelsdaten sind generiert, ergänzend sind öffentliche externe Daten (z. B. Wetter) erlaubt.

## Sprache
- Antworten immer auf Deutsch.

## Umgebung
- Betriebssystem ist Windows, Befehle in PowerShell-Syntax angeben und ausführen.
- Die Python-Umgebung liegt in `.venv`.
  - Aktivieren: `.\.venv\Scripts\Activate.ps1`
  - Python ohne Aktivierung: `.\.venv\Scripts\python.exe`
  - Pakete installieren: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`

## Daten
- Das Dashboard liest ausschließlich aus `data/` (keine APIs, Datenbanken oder anderen Pfade). Einzige Ausnahme: das lokale PostgreSQL aus `docker-compose.yml`, Zugriff nur über `scripts/db.py`.
- Die Umgebungsvariable `DB_BACKEND` wählt die Datenbank: `sqlite` (Standard, `data/handel.db`) oder `postgres`.
- Skripte im Ordner `scripts/` dürfen externe Quellen wie die Open-Meteo-API abrufen. Sie schreiben das Ergebnis nach `data/`. Nur das Dashboard ist beim Lesen auf `data/` und die genannte Ausnahme beschränkt.
- Firmen-, Verkaufs- und Personendaten werden ausschließlich generiert, nie echte verwendet.

## Sicherheit
- Keine Zugangsdaten im Repository (Passwörter, API-Keys, Tokens), weder im Code noch in Konfigurationsdateien.
- `.env` und `.streamlit/secrets.toml` bleiben in `.gitignore`.

## Git
- Auf `main` arbeiten und keine neuen Branches anlegen, außer es wird ausdrücklich verlangt.
- `git commit` und `git push` nur auf ausdrückliche Aufforderung ausführen.
