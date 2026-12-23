# Einen neuen Baustein bauen

**Wofür:** Ein neues Element für den Seiten-Designer, das **alle** Betriebe bekommen sollen
(z. B. eine Ampel, ein neues Diagramm). Nur für einen Betrieb oder ein Werk? Dann als
Baustein in einem [Plugin](plugin.md).

**Was du brauchst:** [Vorbereitung](README.md#vorbereitung-einmal) erledigt. Ein Beispiel zum
Abschauen: `builder/bausteine/scan/` (Scannen) oder `builder/bausteine/details/` (Aufklappbereich).

Im Beispiel bauen wir eine **„Grenzwert-Ampel“**: Durchschnitt eines Zahlenfelds, rot über einer Grenze.

## Was ein Baustein ist

Ein Ordner `builder/bausteine/<name>/` mit drei Dateien. Der Baukasten findet ihn beim Start von selbst.

| Datei | Inhalt |
|---|---|
| `__init__.py` | `register(...)`: Name, Gruppe, **Einstellungen** (was man im Designer rechts einstellt) und die Funktion `prepare`, die die Daten holt |
| `baustein.html` | die Anzeige. Bekommt `p` (die Einstellungen) und alles, was `prepare` zurückgibt |
| `test_<name>.py` | Tests |

## Schritte

1. **Gerüst anlegen.**
   ```powershell
   python manage.py baustein_neu grenzwert_ampel --label "Grenzwert-Ampel" --gruppe Auswertung `
       --hinweis "Durchschnitt eines Zahlenfelds, rot über der Grenze" `
       --einstellungen entity,value_field:field,grenze:number
   ```
   - `--einstellungen`: `name:typ`, durch Komma getrennt. Typen: `text`, `textarea`, `number`,
     `checkbox`, `entity` (Tabelle), `field` (Feld), `page`, `query`, `script`.
   - `--gruppe`: `Inhalt`, `Daten`, `Planung`, `Auswertung`, `Navigation`, `Layout`, `Anbindung`, `Skripte`, `Eigene`.
   - Der Befehl trägt den Baustein auch in den **Bausteinvertrag** ein (siehe Wörterbuch in der [Übersicht](README.md#kleines-wörterbuch)).

2. **Beschriftungen auf Deutsch prüfen.** In `__init__.py` stehen die Einstellungen. Aus
   `value_field` macht das Gerüst die Beschriftung „Value field“; ändere sie auf `_("Zahlenfeld")`.
   Jede Einstellung braucht einen `default`, sonst brechen ältere Seiten.

3. **`prepare` ausbauen.** Die Funktion bekommt `request`, `app` und `block` (die Einstellungen
   stehen in `block["props"]`) und gibt ein Dictionary zurück:
   ```python
   def prepare(request, app, block):
       entity = _entity(app, block["props"].get("entity"))
       if not entity:
           return {"error": gettext("Bitte eine Tabelle wählen.")}   # erscheint gut sichtbar im Designer
       records = filtered(request, entity)        # beachtet Filterleiste und Bedingung der Seite
       key = block["props"].get("value_field")
       werte = [r.data.get(key) for r in records]
       werte = [float(w) for w in werte if isinstance(w, (int, float)) and not isinstance(w, bool)]
       if not werte:
           return {"entity": entity, "wert": None}
       wert = sum(werte) / len(werte)
       grenze = block["props"].get("grenze")
       return {"entity": entity, "wert": round(wert, 1), "rot": grenze not in ("", None) and wert > float(grenze)}
   ```
   Daten immer über `filtered(...)` holen, nie über `entity.records.all()`: Nur so wirken
   Filterleiste und feste Bedingung. Leserechte prüft die Seite vorher.
   Die Tabelle kann einer anderen App gehören (nur lesbar, ADR 0018): Links zum Anlegen und Bearbeiten
   nur bei `entity.allow_create`/`allow_edit`, zum Schreiben `entity.adresse` an `TableOps` geben, nie
   `entity.slug`. Schreibt der Baustein nur, bekommt die Einstellung `"own": True`.
   Auf **Tafeln** ([TAFELN.md](../TAFELN.md)) ist nur die Tabelle aus der Einstellung `entity` lesbar. Heißt sie anders
   oder gibt es mehrere, in `builder/kern/policy.py` bei `TABELLEN_EINSTELLUNGEN` eintragen. Ein Baustein nur zum
   Bedienen (Button, Filter) gehört in `NUR_BEDIENUNG` und fehlt auf Tafeln.

4. **Template schreiben** (`baustein.html`). Vorhandene CSS-Klassen nutzen (`card`, `stat-value`,
   `muted`, `danger`), keine eigenen Farben: So passt der Baustein auch im dunklen Modus.
   ```django
   {% load i18n %}
   <section class="card">
     <h3 data-slot="title">{{ p.title|default:"Grenzwert-Ampel" }}</h3>
     {% if wert is None %}<p class="muted">{% translate "Noch keine Werte" %}</p>
     {% else %}<p class="stat-value{% if rot %} danger{% endif %}">{{ wert }}</p>{% endif %}
     <p class="muted small">{{ entity.name }}</p>
   </section>
   ```

5. **Testen.** Das Gerüst hat zwei Tests; ergänze einen, der das Wichtigste prüft:
   ```python
   def test_rot_ueber_grenze(self):
       self.entity.fields.create(label="Wert", key="wert", type="number")
       Record.objects.create(entity=self.entity, data={"wert": 10})
       Record.objects.create(entity=self.entity, data={"wert": 30})
       html = render_baustein(self.app, "grenzwert_ampel", user=self.user, entity=self.entity.slug,
                              value_field="wert", grenze=15)
       self.assertIn("20,0", html)     # deutsche Schreibweise mit Komma!
       self.assertIn("danger", html)
   ```
   ```powershell
   python manage.py test builder.bausteine.grenzwert_ampel
   ```

6. **Übersetzen.** Jeder neue Text braucht eine englische Fassung.
   ```powershell
   python manage.py uebersetzungen ergaenzen
   ```
   Dann `builder/locale/en/LC_MESSAGES/django.po` öffnen, ganz unten bei den neuen Einträgen die
   englische Übersetzung bei `msgstr ""` eintragen, und:
   ```powershell
   python manage.py uebersetzungen kompilieren
   python manage.py uebersetzungen pruefen       # „Alle Texte sind übersetzt.“
   ```

7. **Handbuch ergänzen.** In `docs/HANDBUCH.md` und `docs/HANDBOOK.en.md` im Abschnitt
   „Bausteine“ / „Blocks“ eine Zeile in der passenden Gruppe einfügen:
   ```
   | | Grenzwert-Ampel | Durchschnitt eines Zahlenfelds, grün bis zur Grenze, rot darüber |
   ```
   Dann die erzeugten Abschnitte (Zählungen in README und technischer Doku) aktualisieren und prüfen:
   ```powershell
   python manage.py doku aktualisieren
   python manage.py doku pruefen                  # „Doku passt zum Code.“
   ```

8. **CHANGELOG** unter „## Unveröffentlicht“: eine Zeile unter „### Für Nutzer“ (was kann man
   jetzt tun) und eine unter „### Neu“ (technisch).

9. **Ansehen** unter **Designer → Eigene Bausteine → Galerie** (`/designer/bausteine/galerie/`):
   Dort erscheint der Baustein mit Beispieldaten. Danach einmal auf einer echten Seite einbauen.

10. Alle Prüfungen aus [„Vor jedem Pull Request“](README.md#vor-jedem-pull-request-für-alle-anleitungen-gleich), dann Pull Request.

## Prüfen, ob es geklappt hat

- Galerie zeigt den Baustein ohne roten Fehlerkasten und mit sinnvollem Wert.
- `python manage.py test builder --parallel` ist grün. Darin prüft `test_every_block_type_renders`
  von selbst, dass sich jeder Baustein anzeigen lässt.

## Typische Fehler

| Was du siehst | Ursache | Lösung |
|---|---|---|
| Galerie zeigt „Noch keine Werte“ o. ä. | Die Galerie wählt Felder nach dem Namen der Einstellung. Bei `field` bekommt sie das Auswahlfeld „Kategorie“ | Namen mit `value`, `number`, `date`, `start`, `end`, `label`, `status` wählen (Liste `FIELD_HINTS` in `builder/entwurf/galerie.py`) |
| Test erwartet `20.0`, bekommt `20,0` | Die Oberfläche ist deutsch, Zahlen haben ein Komma | im Test `20,0` erwarten |
| `test_sprachen` schlägt fehl | neue Texte ohne `msgstr` | Schritt 6 |
| `test_doku` schlägt fehl: „fehlt in der Tabelle Bausteine“ | Handbuch-Zeile fehlt (DE **und** EN) | Schritt 7 |
| `test_baustein_werkzeuge` schlägt fehl: „gibt es schon“ | Dein Baustein heißt `kpi_ampel`; so heißt der Probe-Baustein im Test des Generators | anderen Namen wählen |
| `test_designer` meldet den Bausteinvertrag | Einstellung umbenannt oder entfernt, oder neue nicht eingetragen | nie umbenennen; neue eintragen mit `python manage.py bausteinvertrag` |
| `test_geraete` schlägt fehl: `test_alle_tabellen_einstellungen…` | Einstellung vom Typ `entity` heißt nicht `entity` | Schritt 3, Hinweis zu Tafeln |
| Nach dem Ausrollen sehen alte Seiten falsch aus | neue Einstellung ohne `default` | `default` setzen |

**Regeln, die du nicht brechen darfst** (Hintergrund: [TECHNISCHE_DOKUMENTATION.md](../TECHNISCHE_DOKUMENTATION.md#rückwärtskompatibilität-bei-updates)):
Schlüssel des Bausteins und seiner Einstellungen nie umbenennen oder entfernen. HTML nur über
Templates oder `format_html` erzeugen.
