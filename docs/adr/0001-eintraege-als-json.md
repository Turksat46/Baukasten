# 0001: Einträge als JSON in einer gemeinsamen Tabelle

Status: angenommen · Datum: 2026-11-17

## Kontext

Fachabteilungen legen im Designer Tabellen und Felder an und ändern sie laufend. Würde jede
App-Tabelle eine echte Datenbanktabelle, bräuchte jede Änderung eine Migration, und der
Designer müsste zur Laufzeit das Datenbankschema ändern.

## Entscheidung

Alle Einträge aller Apps liegen in einer Tabelle (`Record`), die Werte als JSON in
`Record.data`, geschlüsselt nach dem `key` des Feldes. Felder beschreibt das Modell `Field`.
Gespeichert wird mit `UnicodeJSONEncoder` (`ensure_ascii=False`), damit die Textsuche
Umlaute auf jeder Datenbank findet.

## Folgen

- Tabellen und Felder ändern sich ohne Migration und ohne Ausfall.
- Prüfung der Werte (Typ, Pflichtfeld, Auswahl) macht die Anwendung, nicht die Datenbank
  (`scripting/ops.py`, Formulare).
- Filtern und Sortieren nach Feldern ist langsamer als mit echten Spalten. Für interne Apps
  mit bis zu einigen zehntausend Einträgen je Tabelle reicht das; sehr große Datenmengen
  gehören in eine Datenquelle (ADR 0006).
- **Nicht zurückdrehen**, ohne einen Ersatz für das Ändern von Tabellen zur Laufzeit zu haben.

## Nachtrag 2026-12-07: gemessen statt geschätzt

`builder/tests/test_last.py` (mit `LASTTEST=<Anzahl>`) misst Seiten, API und Export der Beispiel-App
mit vielen Einträgen in einer Tabelle (SQLite, Laptop):

| Aufruf | 50.000 Einträge | 200.000 Einträge |
|---|---|---|
| Übersicht (Kennzahlen, Diagramme) | 0,6 s | 2,1 s |
| Seite mit Suche | 0,5 s | 2,1 s |
| Liste (Seite, API) | unter 20 ms | unter 20 ms |
| API mit Feldfilter | 50 ms | 180 ms |
| CSV-Export aller Einträge | 1,8 s | 6,4 s |

Die Zahl der Abfragen bleibt gleich; die Zeit wächst linear, weil Kennzahlen, Diagramme und Suche
jede Zeile der Tabelle lesen. **Ein Index hilft dabei nicht:** Ein GIN-Index auf `data` greift nur
bei `@>` (in Django `data__contains`), die Filter hier sind `data -> 'feld' = …`, und Summen über alle
Zeilen lesen ohnehin alle. Listen blättern seitenweise und bleiben auch bei 200.000 Einträgen schnell.

Bis etwa 100.000 Einträge je Tabelle bleibt jede Seite unter einer Sekunde. Darüber: Kennzahlen
vorberechnen (Automatisierung schreibt Tageswerte in eine eigene Tabelle) oder die Daten in eine
Datenquelle legen (ADR 0006). Die CI prüft mit PostgreSQL und 20.000 Einträgen, dass jeder Aufruf
unter 5 Sekunden bleibt.
