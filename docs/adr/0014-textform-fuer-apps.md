# 0014: Textform für Apps als zweite Schreibweise des Versionsformats

Status: angenommen · Datum: 2026-12-10

## Kontext

Apps werden als Versionsstand (`baukasten-app/2`, ADR 0009) exportiert, eingespielt und von KIs
über MCP gebaut. Als JSON ist dieser Stand schwer zu lesen und zu reviewen: Skripte stehen als
ein String mit `\n`, ein Auswahlwert mehr ist eine Änderung mitten in einer Liste von Objekten,
die 20 Werks-Apps sind 400 bis 2 000 Zeilen eingerücktes JSON. Von Hand schreibt das niemand.

## Entscheidung

Eine eigene, zeilenorientierte Textform (`builder/dsl/`, Dateiendung `.baukasten`) als **zweite
Schreibweise desselben Stands**, keine neue Engine und kein neues Speicherformat:

- `dsl.parse()` liefert genau das dict, das `versions.snapshot()` liefert. Geprüft und
  geschrieben wird danach auf dem vorhandenen Weg (`upgrade()`, `apply()`, `normalize()`);
  der Parser prüft nur, was am Text selbst erkennbar ist, mit Zeile und Spalte.
- `dsl.dump()` ist kanonisch (feste Reihenfolge und Einrückung, Standardwerte weggelassen).
  Gleicher Stand ergibt gleichen Text, damit Diffs nur echte Änderungen zeigen.
- Handgeschriebener Parser ohne neue Abhängigkeit (kein YAML, kein Parser-Generator): Fehler in
  Fachsprache, keine YAML-Fallen (`no` wird `false`), passt zur Bedingungssprache (`conditions.py`).
- **Schlüsselwörter deutsch** (`tabelle`, `seite`, `pflicht`, `auswahl` …), wie der Designer und
  `conditions.py`. Schreibweisen ohne Umlaut (`loeschen`) und die internen englischen Feldtypen
  (`choice`) werden mitgelesen, ausgegeben wird nur eine Form. Eine vollständige englische
  Variante verdoppelt Grammatik und Doku und ist bewusst offen gelassen.
- Baustein-Einstellungen bleiben generisch `schlüssel: wert`, die Grammatik wächst nicht mit
  jedem Baustein oder Plugin. Unbekannte Bausteine und Einstellungen gehen nicht verloren.
- **Baustein-IDs** stehen standardmäßig nicht im Text (mit `ids=True` verlustfrei). Damit das
  Einspielen keine Scheinänderungen erzeugt, vergleicht `versions.diff()` Layouts ohne IDs.
- Ein Text beschreibt immer die **ganze** App. Anders als bei JSON über MCP gibt es kein
  „Teil weglassen heißt unverändert lassen“; wer eine App per Text ändert, holt sie vorher
  (`get_app` mit `as_text`) vollständig.
- JSON bleibt Speicher- und Austauschformat; überall, wo eine Datei hochgeladen wird, geht
  beides (`dsl.load()` erkennt JSON an `{`).

## Folgen

- Jede Änderung am Versionsformat (neuer Schlüssel, `baukasten-app/3`) muss Parser und Printer
  anfassen. Der Roundtrip-Test (`test_dsl`, alle Werks-Apps) schlägt an, wenn das vergessen wird.
- Die Textform gilt nur für das aktuelle Format; ältere Stände werden vor dem Ausgeben mit
  `upgrade()` angehoben.
- Sicherheit: Text kommt aus Uploads und über MCP. Grenzen vor dem Parsen (5 MB, 200 000 Zeilen,
  höchstens 50 gemeldete Fehler), kein `eval`, keine Includes; danach gelten dieselben Grenzen
  und Schutzregeln wie für JSON (`ai_designer.LIMITS`, `protect()`, Skripte aus).
- Nicht enthalten: Syntaxhervorhebung im Designer, Language Server, Werks-Beispiele als Text.
