# Eine Werks-App bauen

**Wofür:** Eine neue App für die Fertigung, z. B. Werkzeugausgabe, Schichtübergabe oder
Prüfplan. Es gibt zwei Wege, die du kombinieren kannst:

| Weg | Wann | Ergebnis |
|---|---|---|
| **A: im Designer klicken** | eine echte App für eine Abteilung | App im Baukasten; als Datei sichern mit „Herunterladen“ |
| **B: als Beispiel-App im Repository** | Vorlage, Produkttest, Vorführung | Datei `beispiele/werk/gmd-<name>.json`, lädt mit einem Befehl samt Beispieldaten |

Im Beispiel: **Werkzeugausgabe**. Wer hat welches Werkzeug, was ist überfällig, Ausleihe per Scan.

## Vorher klären (10 Minuten, spart Stunden)

1. **Wer** benutzt die App, **wo** (Büro, Linien-PC, Handy mit Handschuhen)?
2. **Welche Dinge** gibt es? Jedes Ding wird eine **Tabelle** (Werkzeuge, Ausleihen).
3. **Was wird über jedes Ding notiert?** Das werden **Felder** (Nummer, Name, Zurück bis, Zurück ja/nein).
   Verweise zwischen Tabellen statt Text abtippen (Ausleihe → Werkzeug).
4. **Was soll man auf einen Blick sehen?** Das werden **Seiten mit Bausteinen** (Scannen, Kennzahl „Überfällig“, Liste).
5. **Wer darf was?** Lesen/Schreiben je Tabelle ([RECHTE_UND_SCHUTZKLASSEN.md](../RECHTE_UND_SCHUTZKLASSEN.md)).

## Weg A: im Designer

1. **Designer → Neu anlegen** (Name, Symbol, Schutzklasse). Die Einführung „Deine erste App“ zeigt jeden Schritt.
2. **Tabellen und Felder** anlegen: `Werkzeuge` (Nummer, Bezeichnung) und `Ausleihen`
   (Werkzeug = *Verweis auf Tabelle* Werkzeuge, Name, Ausgeliehen am = *Datum*, Zurück bis = *Datum*,
   Zurück = *Ja/Nein*). Das **erste Feld** ist der Name eines Eintrags, darum bei Werkzeugen die Nummer zuerst.
3. **Seite „Ausleihe“** mit Bausteinen:
   - **Scannen**: Tabelle Ausleihen, Feld Werkzeug, Modus „Neuen Eintrag anlegen“, Vorbelegung `von=heute`.
   - **Kennzahl** „Überfällig“: Tabelle Ausleihen, Bedingung
     ```
     Zurück bis < heute
     Zurück = nein
     ```
   - **Liste** „Offene Ausleihen“: Bedingung `Zurück = nein`.
4. Am Linien-PC oder Handy: Seite auf Darstellung **„Shopfloor“** stellen (große Schrift und Flächen).
5. **Veröffentlichen**, Rechte setzen, mit einer zweiten Person ausprobieren.
6. **Sichern:** „Herunterladen“ liefert eine `.baukasten`-Datei (lesbarer Text). Die kann man
   versionieren, prüfen und woanders einspielen:
   ```powershell
   python manage.py textform export werkzeugausgabe -o werkzeug.baukasten
   python manage.py textform pruefen werkzeug.baukasten
   python manage.py textform einspielen werkzeug.baukasten          # z. B. im Test-System
   ```

## Weg B: als Beispiel-App im Repository

Alle Werks-Apps entstehen aus Python-Code, gestartet mit `beispiele/werk/erzeugen.py`. Das schreibt
je App eine JSON-Datei und die `README.md` daneben. Neuere Apps stehen in `stammdaten.py`, `welle2.py` und
`welle3.py`, die Hilfsfunktionen in `helfer.py`. **Die JSON-Dateien und die README nie von
Hand ändern**, sie werden überschrieben.

1. In `beispiele/werk/erzeugen.py` vor der Zeile `BAUSTEIN_NAMEN = {` einen Block ergänzen. Die
   Hilfsfunktionen: `t()` Tabelle, `f()` Feld, `page()` Seite, `b()` Baustein, `app()` alles zusammen.
   ```python
   # ---------------------------------------------------------------- Werkzeugausgabe
   app("gmd-werkzeug", "Werkzeugausgabe", "🔧", "Werker / Werkzeugausgabe", "einfach",
       "Wer hat welches Werkzeug ausgeliehen, was ist überfällig",
       [t("Werkzeuge", "werkzeuge", f("Nummer", "nummer", required=True), f("Bezeichnung", "bezeichnung")),
        t("Ausleihen", "ausleihen",
          f("Werkzeug", "werkzeug", "reference", ref="werkzeuge", required=True), f("Name", "name", required=True),
          f("Ausgeliehen am", "von", "date"), f("Zurück bis", "bis", "date"), f("Zurück", "zurueck", "bool"))],
       [page("Ausleihe", "ausleihe",
             b("heading", text="Werkzeugausgabe", level="1"),
             b("scan", width=6, entity="ausleihen", field="werkzeug", mode="new", prefill="von=heute"),
             b("stat", width=6, label="Überfällig", entity="ausleihen", where="Zurück bis < heute\nZurück = nein"),
             b("table", entity="ausleihen", title="Offene Ausleihen", where="Zurück = nein"),
             shopfloor=True)],
       {"werkzeuge": [{"nummer": f"WZ-{i:03d}", "bezeichnung": n}
                      for i, n in enumerate(["Drehmomentschlüssel", "Messschieber", "Abzieher"], 1)],
        "ausleihen": [{"werkzeug": "#1", "name": person(), "von": "@-5", "bis": "@-1", "zurueck": False},
                      {"werkzeug": "#2", "name": person(), "von": "@-1", "bis": "@+3", "zurueck": False}]})
   ```
   Schreibweisen in den Beispieldaten: `"@-5"` = heute minus 5 Tage, `"#1"` = erster Eintrag der
   Zieltabelle, `"bild:datei.jpg"` = Foto aus `beispiele/werk/bilder/`, `"schichttag:0"` und
   `"schicht:-1"` = laufende und vorige Schicht, `"schichtstunde:0:2"` = dritte Stunde der laufenden
   Schicht (hat sie noch nicht begonnen, entfällt der Eintrag). `"_von": 1` und `"_frei_von": 2` nennen,
   wer angelegt und wer freigegeben hat; `"_fertig": True` überspringt das Skript „Nach dem Speichern“.
   Zeitgesteuerte Skripte (`script(…, trigger="schedule", interval=15)`) laufen beim Laden einmal, im Betrieb danach nur
   mit `python manage.py hintergrund --dauerhaft`. `APPS[-1]["zeitstempel"] = {"berichte": "ende"}` datiert Einträge auf
   den Zeitpunkt in diesem Feld zurück. Eine Liste mit `sort="feld"` sortiert, mit `target_page="seite"` öffnet
   sie je Eintrag eine Seite mit `?id=…&code=…`. Welche Einstellungen ein
   Baustein hat: Galerie im Designer oder [TECHNISCHE_DOKUMENTATION.md, Anhang](../TECHNISCHE_DOKUMENTATION.md#anhang-baustein-referenz).
2. **Erzeugen und laden:**
   ```powershell
   python beispiele/werk/erzeugen.py                       # schreibt gmd-werkzeug.json und README.md
   python manage.py beispiel_werk --nur gmd-werkzeug       # mit --neu ersetzen, wenn es sie schon gibt
   ```
   Erwartet: `gmd-werkzeug: Werkzeugausgabe – 5 Einträge (/a/gmd-werkzeug/)`.

   Für eine Vorführung mit Bildschirm: `python manage.py beispiel_werk --tafel "EPS-3 Servoeinheit"`
   legt ein Gerät mit den Seiten der App „Linien-TV“ an und gibt den Kopplungscode für `/tafel/` aus.
3. **Ansehen:** http://127.0.0.1:8000/a/gmd-werkzeug/
4. **Testen:** `python manage.py test builder.tests.test_werk` lädt **alle** Werks-Apps und ruft
   jede Seite auf; ein roter Fehlerkasten auf einer Seite lässt den Test scheitern.
5. **Zahl der Apps nachziehen:** „31 Werks-Apps“ steht in `README.md`, `docs/EINARBEITUNG.md`,
   `docs/TECHNISCHE_DOKUMENTATION.md`, `docs/HANDBUCH.md` und `docs/HANDBOOK.en.md`.
6. CHANGELOG, Pull Request.

## Prüfen, ob es geklappt hat

- Die Seite zeigt keine roten Fehlerkästen.
- Scannen von `WZ-001` öffnet ein neues Ausleih-Formular mit vorbelegtem Werkzeug und Datum.
- Die Kennzahl „Überfällig“ zeigt 1 (Beispieldaten: eine Ausleihe ist seit gestern fällig).

## Typische Fehler

| Was du siehst | Ursache | Lösung |
|---|---|---|
| Verweis zeigt `#4` statt eines Namens | Eintrag `#4` gibt es in der Zieltabelle nicht | Zählung beginnt bei 1, Zieltabelle hat weniger Einträge |
| Roter Kasten „Unbekanntes Feld“ in Kennzahl/Liste | Bedingung nutzt einen Namen, den es nicht gibt | Bedingungen nennen die **Bezeichnung** („Zurück bis“) oder den Kurznamen (`bis`) |
| Änderung in `gmd-*.json` ist nach dem Erzeugen weg | JSON von Hand geändert | immer im Python-Code ändern (Weg B) |
| `beispiel_werk` meldet „gibt es schon“ | App schon geladen | `--neu` anhängen |
| Andere Werks-Apps haben plötzlich andere Beispieldaten | Zufallszahlen: neuer Block **vor** älteren Apps eingefügt | neue Apps ans Ende (vor `BAUSTEIN_NAMEN`) setzen |
