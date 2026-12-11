# Ein Plugin bauen und einbinden

**Wofür:** Alles, was den Baukasten erweitert, aber nicht in den Kern gehört: Anbindung an SAP,
ein eigener Alarm-Kanal, ein Baustein nur für ein Werk, eine Funktion für Skripte.
**Hintergrund und alle Schnittstellen:** [PLUGINS.md](../PLUGINS.md). Diese Anleitung ist der
Weg von null bis ins Image, mit den Stolpersteinen aus dem Probelauf.

**Was du brauchst:** [Vorbereitung](README.md#vorbereitung-einmal) erledigt, Terminal im
Baukasten-Ordner, Umgebung aktiviert, `DEBUG=1` gesetzt.

## Schritte

1. **Gerüst anlegen.** Der Name ist klein, mit `_` statt Leerzeichen.
   ```powershell
   python manage.py plugin_neu sap --titel "SAP" --beschreibung "Materialstamm aus SAP"
   ```
   Es entsteht `plugins/sap/` mit `pyproject.toml`, dem Code in `baukasten_sap/__init__.py`,
   einem Test in `baukasten_sap/tests.py` und einer `README.md`. Das Gerüst läuft schon: ein
   Baustein, eine Aktion, eine Skript-Funktion.

2. **Installieren**, und zwar in dieselbe Umgebung, in der der Baukasten läuft:
   ```powershell
   pip install -e plugins/sap
   ```
   `-e` heißt: Änderungen am Code gelten sofort, ohne neu zu installieren.

3. **Testen.** Der Test heißt nach dem Python-Paket, also mit `baukasten_` davor:
   ```powershell
   python manage.py test baukasten_sap
   ```
   Erwartet: `Ran 8 tests … OK`. Der Konformitätstest (`PluginContract`) prüft Name, Version,
   SDK-Grenze und Einstellungen.

4. **Ansehen.** Baukasten neu starten (`runserver` beenden und wieder starten), dann:
   - `/verwaltung/plugins/` zeigt „sap“ mit allem, was es beisteuert,
   - im Seiten-Designer gibt es unter „Eigene“ den Baustein „SAP: Hallo“.

5. **Eigenes einbauen.** In `baukasten_sap/__init__.py` nur aus `builder.sdk` importieren. Welche
   Schnittstelle wofür: Tabelle „Eigenes einbauen“ in [PLUGINS.md](../PLUGINS.md#3-eigenes-einbauen).
   Ein vollständiges Beispiel mit jeder Schnittstelle liegt in `plugins/beispiel/`.
   Eine neue Art Datenquelle: [datenquelle.md](datenquelle.md), Weg B.

6. **Eigene Tests ergänzen** in `baukasten_sap/tests.py` und Schritt 3 wiederholen.

7. **Ausliefern** (ins Image):
   1. Paket bauen (`pip install build`, dann `python -m build plugins/sap`) und die Datei aus
      `plugins/sap/dist/` in die interne Paketablage legen.
   2. In `requirements-plugins.in` eintragen, mit Versionsgrenze, z. B. `baukasten-sap>=0.1,<0.2`.
   3. Lockdatei neu erzeugen (Befehl in [CONTRIBUTING.md](../../CONTRIBUTING.md#abhängigkeiten)).
   4. Pull Request; das Image entsteht beim nächsten Release ([release.md](release.md)).

## Prüfen, ob es geklappt hat

- `python manage.py test baukasten_sap` ist grün.
- `/verwaltung/plugins/` zeigt das Plugin **ohne** roten Fehlertext.
- `python manage.py kommunikationsmatrix` listet die Hosts, die das Plugin erreichen muss
  (falls du `hosts=[…]` gesetzt hast). Diese Liste braucht der Betrieb für Firewall und NetworkPolicy.

## Typische Fehler

| Was du siehst | Ursache | Lösung |
|---|---|---|
| Plugin fehlt unter `/verwaltung/plugins/` | in eine andere Python-Umgebung installiert, oder Server nicht neu gestartet | `pip show baukasten-sap` in derselben Umgebung; Server neu starten |
| Plugin steht dort mit Fehlertext | Import- oder Programmfehler beim Laden | Text lesen, Fehler beheben; der Baukasten startet trotzdem |
| `python manage.py test sap` findet nichts | falscher Name | `test baukasten_sap` |
| Baustein im Designer hat den Untertitel „Aus dem Ordner extensions“ | `hint=` fehlt bei `@block` | `@block("sap_x", label=…, hint="Ein Satz, was er tut")` |
| Nach dem Umbenennen eines Bausteins sind Seiten leer | Seiten speichern den Schlüssel (`x-sap_hallo`) | Schlüssel nie umbenennen; neuen Baustein anlegen, alten behalten |
| HTML erscheint als Text oder ist ein Sicherheitsproblem | f-String statt `format_html` | Immer `format_html(...)` |

**Wichtig:** Ein Plugin ist vertrauenswürdiger Code mit allen Rechten der Anwendung. Nur
geprüfte Pakete einbinden, nur über die Lockdatei mit Prüfsummen.
