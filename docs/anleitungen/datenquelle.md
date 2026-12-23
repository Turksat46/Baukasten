# Eine Datenquelle anbinden

**Wofür:** Apps sollen Daten aus einem anderen System zeigen, z. B. Lagerbestand aus einer
Datenbank oder Kennzahlen aus Databricks. Der Baukasten liest dort **nur**, er schreibt nie.

**Welcher Weg?**

| Das System ist … | Weg | Wer |
|---|---|---|
| PostgreSQL, SQL Server, MySQL/MariaDB, SQLite oder Databricks | **A**: nur einrichten, kein Code | Betrieb |
| etwas anderes (eigene Schnittstelle, Datei-Export, Snowflake …) | **B**: Treiber in einem Plugin | Entwicklung |

Hintergrund für Fachanwender: [HANDBUCH.md, „Daten aus Datenbanken und Databricks“](../HANDBUCH.md#daten-aus-datenbanken-und-databricks).

## Weg A: vorhandene Datenbank einrichten

**Was du brauchst:** Adresse der Datenbank und einen **Datenbank-Benutzer, der nur lesen darf**,
nur auf die nötigen Tabellen. Das ist die eigentliche Sicherung; der Baukasten prüft zusätzlich.

1. **Verbindung anlegen**, eine von zwei Möglichkeiten:
   - **Ohne Neustart:** `/admin/` → **Verbindungen** → Hinzufügen. Kurzname (klein, z. B. `lager`),
     Typ (z. B. `postgresql`), Einstellungen. Passwörter nie im Klartext: `{secret:LAGER}` schreiben,
     der Wert kommt aus der Umgebungsvariablen `CONNECTION_SECRET_LAGER`. Dazu die **Schutzklasse** der Daten: Jede
     App, die die Quelle nutzt, gilt mindestens als so eingestuft.
   - **Über die Umgebung:** `DATASOURCE_LAGER=postgresql://leser:PASSWORT@db.example.com:5432/lager`
     im Kubernetes-Secret (`k8s/secret.example.yaml` als Vorlage). Neustart nötig.
2. **Verbindung prüfen:** In der Liste unter **Verbindungen** auswählen → Aktion **„Jetzt prüfen“**.
3. **Im Designer nutzen:** App öffnen → **Datenquellen** → neue Abfrage: Name, Datenquelle `lager`,
   SQL, z. B. `SELECT nr, bestand FROM teile WHERE bestand < :min`. „Speichern und testen“ zeigt die
   ersten Zeilen.
4. **Auf eine Seite bringen:** Baustein **„Datenbank-Abfrage“** einfügen und die Abfrage wählen.
   Oder an der Abfrage „In Tabelle spiegeln“ einstellen; dann wirkt sie wie eine normale Tabelle.

**Lokal ausprobieren** (ohne echte Datenbank, mit einer SQLite-Datei):
```powershell
$env:DATASOURCE_TEST = "sqlite:///C:/daten/lager.sqlite3"     # Linux: sqlite:////pfad/lager.sqlite3
python manage.py runserver
```

### Typische Fehler (Weg A)

| Was du siehst | Ursache | Lösung |
|---|---|---|
| Quelle fehlt im Designer | Variable im falschen Fenster/Pod gesetzt, oder kein Neustart | Neustart; bei `/admin/`-Verbindung: „Aktiv“ angehakt? Auf bestimmte Apps beschränkt? |
| „Anmeldung fehlgeschlagen“ trotz richtigem Passwort | Sonderzeichen im Passwort | URL-kodieren: `@` → `%40`, `/` → `%2F` |
| SQL Server: Treiber fehlt | `pyodbc` und ODBC-Treiber 18 sind nicht im Image | im Dockerfile nachinstallieren |
| „Erlaubt sind nur lesende Abfragen …“ | SQL beginnt nicht mit `SELECT` oder `WITH` | so gewollt; Daten ändern geht nur im Quellsystem |
| „ausgelastet“ oder langsam | zu viele gleichzeitige Abfragen | Zwischenspeicher-Zeit der Abfrage erhöhen, `QUERY_PARALLEL` ([BETRIEB.md](../BETRIEB.md#67-abfragen-sind-langsam-oder-melden-ausgelastet)) |
| „Die interne Datenbank des Baukastens darf nicht …“ | SQLite-Adresse zeigt auf `db.sqlite3` | eigene Datei nehmen |
| Unbekannter Host wird blockiert | Firewall/NetworkPolicy | `python manage.py kommunikationsmatrix` zeigt, was freizugeben ist |

## Weg B: neue Art Datenquelle als Plugin

Ein **Treiber** macht aus einer Adresse eine Verbindung, auf der SQL läuft (Python-Standard
„DB-API“). Für Systeme ohne SQL ist der einfachste Weg, die Daten zu holen und in eine
SQLite-Datenbank im Arbeitsspeicher zu laden. So arbeitet der CSV-Treiber in `plugins/beispiel/`.

**Was du brauchst:** ein Plugin ([plugin.md](plugin.md), Schritte 1–3).

1. **Treiber schreiben** in `plugins/<name>/baukasten_<name>/__init__.py`. Beispiel: eine
   JSON-Datei aus einem SAP-Export als Tabelle `material`:
   ```python
   import json
   import sqlite3
   from pathlib import Path
   from urllib.parse import urlparse

   from builder.sdk import DataSourceDriver, Plugin


   class MaterialDriver(DataSourceDriver):
       schemes = ("sapjson",)               # Adressen sapjson://…; zugleich der „Typ“ unter /admin/
       label = "SAP-Export (JSON)"
       settings_schema = {                  # daraus entsteht das Formular unter /admin/ → Verbindungen
           "datei": {"type": "string", "title": "JSON-Datei", "required": True, "help": "z. B. /daten/material.json"},
       }

       def build_url(self, settings):
           return "sapjson://" + str(settings.get("datei") or "")

       def connect(self, url, timeout):     # muss eine DB-API-Verbindung liefern, nur lesend
           rows = json.loads(Path(urlparse(url).path).read_text(encoding="utf-8"))
           conn = sqlite3.connect(":memory:")
           columns = list(rows[0]) if rows else ["leer"]
           conn.execute(f"CREATE TABLE material ({', '.join(columns)})")
           conn.executemany(f"INSERT INTO material VALUES ({', '.join('?' * len(columns))})",
                            [[r.get(c) for c in columns] for r in rows])
           return conn

       def hosts(self, url):
           return []                        # Hosts, die der Treiber erreicht (für die Firewall)
   ```
   Und im `Plugin(...)` eintragen: `drivers=[MaterialDriver()]`.
2. **Echte Systeme:** Zeitlimit `timeout` (Sekunden) an die Verbindung weitergeben, nur lesend
   verbinden, Zugangsdaten über `{secret:NAME}` in den Einstellungen. Vorbilder für richtige
   Datenbanken: die eingebauten Treiber in `builder/anbindung/datasources.py`.
3. **Testen:** Test in `tests.py`, der `connect()` mit einer kleinen Beispieldatei aufruft;
   `python manage.py test baukasten_<name>`.
4. **Einrichten** wie Weg A, Schritt 1–4, mit Typ `sapjson`.

**Prüfen** (durchgespielt): `/verwaltung/plugins/` zeigt unter dem Plugin „drivers: sapjson“.
Eine Abfrage `SELECT nr, text FROM material WHERE bestand < :min` lieferte die erwarteten Zeilen,
`DELETE FROM material` wurde abgewiesen.

### Typische Fehler (Weg B)

| Was du siehst | Ursache | Lösung |
|---|---|---|
| Typ unter `/admin/` unbekannt | Plugin nicht geladen | `/verwaltung/plugins/` ansehen ([plugin.md](plugin.md)) |
| Abfrage mit Parameter `:min` scheitert | falscher `paramstyle` | `paramstyle` des Treibers passend setzen (`qmark` für `?`, `pyformat` für `%(name)s` …) |
| Verbindung bleibt nach Entfernen des Plugins in der Liste und scheitert | Verbindungen gehören nicht zum Plugin | unter `/admin/` → Verbindungen deaktivieren oder löschen |
| Seite hängt | Treiber ignoriert `timeout` | Zeitlimit umsetzen (der CSV-Treiber zeigt, wie es bei SQLite geht) |
