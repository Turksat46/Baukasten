# Einarbeitung an einem Tag

Für alle, die den Baukasten mitbetreuen oder übernehmen. Ziel: Nach einem Tag kannst du
lokal entwickeln, eine kleine Änderung bis zum Release bringen und weißt, wo du nachschlägst.
Für konkrete Aufgaben (Plugin, Baustein, Feldtyp, Datenquelle, Werks-App, Migration, Release)
gibt es Rezepte zum Abhaken: [anleitungen/](anleitungen/README.md).
Ausführlich: [TECHNISCHE_DOKUMENTATION.md](TECHNISCHE_DOKUMENTATION.md) (Aufbau),
[adr/](adr/README.md) (warum etwas so ist), [BETRIEB.md](BETRIEB.md) (Betrieb).

## Vormittag: verstehen

**Der Baukasten in fünf Sätzen.** Eine Django-Anwendung, in der Fachabteilungen Apps aus
Tabellen, Seiten und Bausteinen zusammenklicken. Eine App ist nur Daten (Modelle `App`,
`Entity`, `Field`, `Page`), kein eigener Dienst; alle Einträge liegen als JSON in einer
Tabelle `Record` ([ADR 0001](adr/0001-eintraege-als-json.md)). Eine Seite ist eine Liste von
Bausteinen; jeder Baustein hat eine `prep_…`-Funktion, die Daten liefert, und einen Zweig im
Template. Logik kommt über Python-Skripte (abgeschottet, [ADR 0002](adr/0002-python-skripte-im-kindprozess.md)),
Automatisierungen im Worker ([ADR 0004](adr/0004-automatisierungen-mit-echtem-python.md)) und
Erweiterungen im Ordner `extensions/`. Alle Rechte entscheidet `builder/kern/policy.py`
([ADR 0012](adr/0012-rechte-in-einer-policy.md)).

**Wo was liegt:** [MODULKARTE.md](MODULKARTE.md), eine Seite mit jedem Modul, seinem Zweck und
der Regel, wohin neuer Code gehört. `builder/` ist in acht Bereiche geteilt; Importe gehen nur nach unten.

**Die Dateien, die du zuerst lesen solltest** (in dieser Reihenfolge, je 10 bis 20 Minuten):

| Datei | Was drinsteht |
|---|---|
| `builder/models.py` | das Datenmodell: App, Tabelle, Feld, Eintrag, Seite, Skript, Schlüssel |
| `builder/kern/policy.py` | wer was darf; jede Ansicht fragt hier |
| `builder/laufzeit/views.py` | Seitenaufruf (`page`), Formulare, Export; so kommt eine Seite zustande |
| `builder/bausteine/blocks.py` | Register aller Bausteine (`register(...)`) und ihre `prep_…`-Funktionen |
| `builder/scripting/python.py` | wie ein Skript in einem eigenen Prozess läuft und was es darf |

Danach bei Bedarf: `entwurf/designer.py` (Designer), `schnittstellen/api.py` und `schnittstellen/mcp.py`
(Schnittstellen), `anbindung/datasources.py` (externe Datenbanken), `scripting/worker.py` (Hintergrunddienst).

**Die wichtigsten Regeln** (Details in [CONTRIBUTING.md](../CONTRIBUTING.md)):

- Texte auf Deutsch, Englisch ist Übersetzung; neue Texte brauchen einen Eintrag in
  `builder/locale/en/` (ein Test prüft das).
- Gespeicherte Seiten verweisen auf Bausteinnamen und Einstellungen; nichts davon umbenennen
  ohne Datenmigration (`builder/bausteine/bausteinvertrag.json`, ein Test prüft das).
- Beim Ausrollen laufen alte und neue Pods nebeneinander (technische Doku,
  „Rückwärtskompatibilität bei Updates“).
- Jede sichtbare Änderung bekommt einen Eintrag in `CHANGELOG.md`; Handbuch und Code müssen
  zusammenpassen (`python manage.py doku pruefen`, läuft auch als Test).

## Nachmittag: selbst machen

1. **Lokal starten** (README, „In fünf Minuten starten“) oder per Klick in Codespaces.
   Mit `python manage.py beispiel_werk` kommen 31 realistische Werks-Apps dazu, darunter elf für den Shopfloor (Scannen, Fotos, Freigaben, Tafeln, gemeinsame Stammdaten).
2. **Alle Tests einmal laufen lassen:** `python manage.py test builder` (einige Minuten).
3. **Eine kleine Änderung:** einen Text, einen Hinweis im Designer oder eine fehlende
   Einstellung eines Bausteins. Branch von `main`, Test dazu, CHANGELOG-Eintrag, Pull Request.
   Die CI zeigt, ob Lint, Sicherheit, Tests, Doku und Image passen.
4. **Ein Release üben, ohne es zu veröffentlichen:** [BETRIEB.md](BETRIEB.md), Abschnitt
   „Neue Version einspielen“, lokal mit `k8s\lokal\deploy.ps1`.
5. **Eine Wiederherstellung üben:** BETRIEB.md, Abschnitt „Wiederherstellung üben“.
6. **Optional ein Plugin oder einen Baustein anlegen:** nach [anleitungen/plugin.md](anleitungen/plugin.md)
   oder [anleitungen/baustein.md](anleitungen/baustein.md). Beides hat einen Generator
   (`plugin_neu`, `baustein_neu`), der ein lauffähiges Gerüst mit Test anlegt.

## Danach: gemeinsam betreuen

- **Zwei Personen für alles Wichtige:** Repository-Admin, Container-Registry, Namespace im
  Cluster, Secrets, Rufnummer im Störfall. Wer das ist, steht in BETRIEB.md, „Zuständigkeiten“.
- **Reviews durch die jeweils andere Person.** Jeder Pull Request wird von jemand anderem als
  dem Autor freigegeben (`.github/CODEOWNERS`); so kennen immer mindestens zwei den Code.
- **Rotation:** Dependabot-Pull-Requests, Releases und das vierteljährliche Rechte-Review
  wechseln monatlich.
- **Urlaubstest:** Einmal im Halbjahr macht die Vertretung ein Release und eine
  Wiederherstellung allein. Was dabei fehlte, kommt in diese Datei.
