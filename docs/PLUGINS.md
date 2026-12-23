# Ein Plugin in 15 Minuten

Ein Plugin erweitert den Baukasten, ohne den Kern zu ändern: ein eigenes Python-Paket, das sich
beim Start anmeldet und nur `builder.sdk` benutzt (Hintergrund: [ADR 0013](adr/0013-plugins-ueber-entry-points.md)).
Zum Abhaken mit typischen Fehlern: [anleitungen/plugin.md](anleitungen/plugin.md); eine neue Art
Datenquelle: [anleitungen/datenquelle.md](anleitungen/datenquelle.md).

## 1. Anlegen (1 Minute)

```
python manage.py plugin_neu sap --titel "SAP" --beschreibung "Materialstamm aus SAP"
```

Das legt `plugins/sap/` an:

| Datei | Inhalt |
| --- | --- |
| `pyproject.toml` | Paketname und Entry Point `baukasten.plugins` – so findet der Baukasten das Plugin |
| `baukasten_sap/__init__.py` | `plugin = Plugin(...)` mit einem Baustein, einer Aktion und einer Skript-Funktion |
| `baukasten_sap/tests.py` | Konformitätstest des SDK und ein eigener Test |
| `README.md` | Kurzbeschreibung |

## 2. Einbinden und prüfen (2 Minuten)

```
pip install -e plugins/sap                  # im selben Python wie der Baukasten
python manage.py test baukasten_sap         # muss grün sein
```

Baukasten neu starten. Unter `/verwaltung/plugins/` steht das Plugin mit allem, was es
beisteuert; im Designer gibt es den Baustein „SAP: Hallo“. Lädt ein Plugin nicht, startet der
Baukasten trotzdem und zeigt dort den Grund.

## 3. Eigenes einbauen

Alles importiert nur aus `builder.sdk`. Was dort nicht steht, ist intern und kann sich ändern.

| Ich will … | Schnittstelle | Beispiel |
| --- | --- | --- |
| einen Baustein im Seiten-Designer | `@block("key", label=…, fields=[…])`, Funktion `(request, app, props)` → `format_html(...)` | `baukasten_sap.hallo` |
| einen Button „Python-Aktion ausführen“ | `@action("key", label=…)`, Funktion `(request, app)` → Meldung | `baukasten_sap.pruefen` |
| etwas nach jedem Speichern tun | `@on_save(entity="gerate")`, Funktion `(record, created, user)` | |
| einen eigenen API-Endpunkt | `@api("name", methods=("GET",))` → `/api/v1/<app>/x/<name>/` | |
| eine Funktion für Skripte | `ScriptFunction("name", fn)` in `Plugin(script_functions=[…])`, im Skript `plugin("name", …)` | `baukasten_sap.version` |
| einen Alarm-Kanal | Klasse von `NotificationChannel` mit `send()` | `plugins/beispiel` |
| eine neue Art Datenquelle | Klasse von `DataSourceDriver` mit `connect()` | `plugins/beispiel` (CSV) |
| Ereignisse empfangen (Kafka, MQTT …) | Klasse von `EventSink` mit `handle()` | `plugins/beispiel` |
| einen Anbieter für „Einbettung“ | Klasse von `EmbedProvider` | `builder/sdk/builtin.py` |

Ein vollständiges Beispiel mit jeder Schnittstelle liegt in `plugins/beispiel/`.

**Regeln, die der Konformitätstest prüft:** Name und Schlüssel klein mit `_`, eine Version,
`sdk=">=1.0,<2"` passend zum Baukasten, Einstellungen mit Typ und Titel, Methoden überschrieben.

**Andere Systeme erreichen:** Hosts, die das Plugin selbst aufruft, in `Plugin(hosts=[…])`
eintragen. Sie erscheinen unter `/verwaltung/plugins/` und in `python manage.py kommunikationsmatrix`,
damit der Betrieb Firewall und NetworkPolicy passend freigibt. HTML immer mit `format_html` bauen,
nie mit f-Strings.

**Nur im Hintergrunddienst:** `Plugin(worker_only=True)`, z. B. für einen Kanal, der Geheimnisse
braucht, die nur der Worker hat.

## Mitgeliefert: `plugins/maschinendaten/`

Maschinendaten je Stunde aus MQTT, OPC UA, SQL oder CSV. Ein Muster dafür, wie ein Plugin mit einem
Programm außerhalb des Baukastens zusammenarbeitet:

- Das **Edge-Gateway** (`python -m baukasten_maschinendaten`) importiert weder Django noch `builder` und
  schreibt über die REST-API. Der Entry Point zeigt deshalb auf ein eigenes Modul
  (`baukasten_maschinendaten.plugin:plugin`), nicht auf das Paket selbst.
- Der **Plugin-Teil** bringt den Treiber `mesdemo` mit: erfundene MES-Daten als Datenquelle zum Vorführen.

Einrichten: [anleitungen/maschinendaten.md](anleitungen/maschinendaten.md). Das Paket steht bewusst nicht
in `requirements-plugins.in`; das Gateway braucht den Baukasten auf seinem Rechner nicht.

## 4. Ausliefern

Fürs Image: Paket in die interne Paketablage legen, mit Versionsgrenze in
`requirements-plugins.in` eintragen, Lockdatei neu erzeugen (`CONTRIBUTING.md`, „Abhängigkeiten“)
und Image bauen. Plugins sind vertrauenswürdiger Code mit allen Rechten der Anwendung: nur
geprüfte Pakete, nur über die Lockdatei mit Prüfsummen.

## Plugin oder Ordner `extensions/`?

Beides nutzt dieselben Dekoratoren. Für Neues ein Plugin: Es hat eine Version, einen Test, eine
Anzeige unter `/verwaltung/plugins/` und lässt sich getrennt ausliefern. `extensions/` bleibt für
kleine, lokale Anpassungen, die nur in diesem einen Betrieb gebraucht werden.
