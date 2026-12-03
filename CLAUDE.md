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
- Das Dashboard liest ausschließlich aus `data/` (keine APIs, Datenbanken oder anderen Pfade).
- Skripte im Ordner `scripts/` dürfen externe Quellen wie die Open-Meteo-API abrufen. Sie schreiben das Ergebnis nach `data/`. Nur das Dashboard ist darauf beschränkt, ausschließlich aus `data/` zu lesen.
- Firmen-, Verkaufs- und Personendaten werden ausschließlich generiert, nie echte verwendet.

## Sicherheit
- Keine Zugangsdaten im Repository (Passwörter, API-Keys, Tokens), weder im Code noch in Konfigurationsdateien.
- `.env` und `.streamlit/secrets.toml` bleiben in `.gitignore`.

## Git
- Auf `main` arbeiten und keine neuen Branches anlegen, außer es wird ausdrücklich verlangt.
- `git commit` und `git push` nur auf ausdrückliche Aufforderung ausführen.
