# Anleitungen: Schritt für Schritt

Rezepte für die häufigsten Aufgaben am Baukasten. Jede Anleitung hat denselben Aufbau:
**Was du brauchst** → **nummerierte Schritte** mit Befehlen → **Prüfen, ob es geklappt hat** →
**Typische Fehler**. Alle Schritte wurden im Dezember 2026 einmal komplett durchgespielt; was dabei
schiefging, steht unter „Typische Fehler“.

| Ich will … | Anleitung | Dauer |
|---|---|---|
| die Arbeitsumgebung einmal einrichten | [Vorbereitung](#vorbereitung-einmal) (unten) | 15 min |
| ein **Plugin** bauen und einbinden (eigenes Paket, z. B. für SAP) | [plugin.md](plugin.md) | 30 min |
| einen **neuen Baustein** für den Seiten-Designer bauen | [baustein.md](baustein.md) | 1–2 h |
| einen **neuen Feldtyp** einführen (z. B. „Telefon“) | [feldtyp.md](feldtyp.md) | ½ Tag |
| eine **Datenbank oder ein anderes System** als Datenquelle anbinden | [datenquelle.md](datenquelle.md) | 30 min – 2 h |
| **Maschinendaten** (Zähler, Störungen, Stückzahlen) je Stunde übernehmen | [maschinendaten.md](maschinendaten.md) | 1 h mit Simulator |
| **Teile und Chargen aus dem MES** zeigen (Rückverfolgbarkeit) | [rueckverfolgbarkeit.md](rueckverfolgbarkeit.md) | 1 h, zum Üben ohne MES |
| eine **Werks-App** als Beispiel oder Vorlage bauen | [werks-app.md](werks-app.md) | 1–3 h |
| das **Datenmodell** des Baukastens ändern (Migration) | [datenmodell.md](datenmodell.md) | 1 h |
| eine **neue Version** veröffentlichen und ausrollen | [release.md](release.md) | 1 Tag (mit Abnahme) |

Erst unsicher, wohin etwas gehört? [MODULKARTE.md](../MODULKARTE.md), Abschnitt „Wohin gehört neuer Code?“.
Faustregel: **Was nicht jeder Betrieb braucht, wird ein Plugin.** Was alle brauchen, kommt in den Kern.

## Kleines Wörterbuch

| Wort | Bedeutung |
|---|---|
| **App** | Was Fachabteilungen im Designer zusammenklicken: Tabellen, Seiten, Skripte. Nur Daten in der Datenbank, kein eigenes Programm. |
| **Baustein** | Ein Element auf einer Seite (Liste, Diagramm, Formular …). Im Code: `register(...)` plus Template. |
| **Feldtyp** | Art eines Feldes in einer Tabelle (Text, Datum, Foto …). Bestimmt Eingabe, Prüfung und Anzeige. |
| **Plugin** | Eigenes Python-Paket, das sich beim Start beim Baukasten anmeldet. Nutzt nur `builder.sdk`. |
| **Migration** | Datei in `builder/migrations/`, die die Datenbank auf den neuen Stand bringt. Erzeugt Django. |
| **Bausteinvertrag** | `builder/bausteine/bausteinvertrag.json`: Liste aller ausgelieferten Bausteine und Einstellungen. Was dort steht, darf nicht verschwinden, sonst gehen gespeicherte Seiten kaputt. |
| **CHANGELOG** | `CHANGELOG.md`: Liste der Änderungen. Daraus entstehen die Release Notes in der App. |
| **Pod** | Ein laufendes Exemplar des Baukastens in Kubernetes. Beim Ausrollen laufen alte und neue kurz nebeneinander. |
| **CI** | Die automatischen Prüfungen auf GitHub bei jedem Pull Request (Tests, Lint, Sicherheit, Doku, Image). |

## Vorbereitung (einmal)

Alle Anleitungen gehen davon aus, dass das hier einmal erledigt ist. Befehle für PowerShell;
unter Linux/macOS steht die Variante als Kommentar dahinter.

1. Repository holen und in den Ordner wechseln:
   ```powershell
   git clone https://github.com/Turksat46/Baukasten.git
   cd Baukasten
   ```
2. Eigene Python-Umgebung anlegen und Pakete installieren (Python 3.11 oder neuer):
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate                   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.in -r requirements-automation.in
   pip install "ruff==0.17.6" "packaging>=24" "pyyaml>=6" tblib
   ```
3. Entwicklungsmodus einschalten, Datenbank anlegen, Beispiel laden:
   ```powershell
   $env:DEBUG=1                             # Linux/macOS: export DEBUG=1
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py demo
   python manage.py runserver
   ```
4. http://127.0.0.1:8000 öffnen und anmelden.

**Prüfen:** `python manage.py test builder --parallel` läuft grün durch (gut eine Minute).

**Typische Fehler**

- *„SECRET_KEY fehlt“* oder ähnliche Fehler beim Start: `DEBUG=1` ist in diesem Fenster nicht
  gesetzt. Gilt nur für das aktuelle Terminal, in jedem neuen Fenster wieder setzen.
- *„No module named django“*: Die Umgebung ist nicht aktiviert (`.venv\Scripts\activate`).

## Vor jedem Pull Request (für alle Anleitungen gleich)

```powershell
ruff check .
python manage.py test builder --parallel
python manage.py makemigrations --check --dry-run
python manage.py doku pruefen
python manage.py uebersetzungen pruefen
python tools/architektur_pruefen.py
```

Dazu ein Eintrag in `CHANGELOG.md` unter „## Unveröffentlicht“, sobald Nutzer oder Betrieb etwas
davon merken. Mehr in [CONTRIBUTING.md](../../CONTRIBUTING.md).

**Gut zu wissen:** Schlägt der Übersetzungstest fehl, scheitern in derselben Testrunde manchmal
auch andere Tests mit englischen Texten (z. B. in `test_designer`). Erst den Übersetzungstest
grün machen, dann neu prüfen.
