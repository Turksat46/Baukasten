# 0020: Freigaben sind Regeln am Auswahlfeld, durchgesetzt beim Schreiben des Eintrags

Status: angenommen · Datum: 2026-12-23

## Kontext

Prüfberichte, 8D-Reports oder Schichtübergaben brauchen eine Freigabe: Den Status „Freigegeben“ soll nur
die Qualität setzen, oft nicht die Person, die den Eintrag angelegt hat, und danach soll sich nichts mehr
ändern. Bisher ging das nur über Lese- und Schreibgruppen der ganzen Tabelle oder ein Skript. Einträge
entstehen auf vielen Wegen (Formular, Kanban, Status-Leiste, Skripte, API, MCP, KI-Chat, CSV-Import,
Verwaltung); eine Prüfung nur in der Oberfläche wäre wertlos.

## Entscheidung

- Regeln stehen am Auswahlfeld (`Field.approvals`): je Wert Gruppen, „Vier Augen“, „Sperre“. **Kein**
  eigener Workflow und kein eigenes Rechte-Objekt; Gruppen und Teams (ADR 0017) genügen.
- Wer darf, entscheidet die Policy (ADR 0012): `FREIGEBEN` für einen Statuswechsel, `AENDERN` und
  `LOESCHEN` jetzt auch für einen einzelnen Eintrag.
- Durchgesetzt wird an einer Stelle, `kern/freigabe.py`. `RecordForm` ruft sie beim Prüfen und noch
  einmal beim Speichern auf, dort gegen den gesperrten, neu gelesenen Stand der Datenbank. Wege ohne
  `RecordForm` (CSV-Import, Löschen, `/admin/`) rufen dieselben Funktionen auf. Der Datenquellen-Abgleich
  lehnt Tabellen mit Regeln ab.
- **Ohne Person keine Freigabe:** API- und MCP-Schlüssel sowie Gäste setzen nie einen geschützten Wert.
- **Bearbeiter der App und Superuser sind nicht ausgenommen.** Die Freigabe ist eine fachliche Aussage.
  Bearbeiter können die Regeln ändern; das steht im Änderungsprotokoll.
- **Im Zweifel nein:** Eine Gruppe, die es nicht gibt, berechtigt niemanden. Beim Einspielen einer App
  bleibt ihr Name stehen (Schreibgruppen fallen dort weg), mit Hinweis. Ein Team darf keinen Namen
  annehmen, auf den eine Regel wartet.
- **Python-Skripte der App sind ausgenommen.** Sie laufen mit den Rechten der App; nur Bearbeiter
  schreiben sie. Der Nachweis nennt dann das Skript und wer es ausgelöst hat.
- Nachweis `RecordApproval`, automatisch beim Speichern, unveränderlich, mit Klarnamen als Text (bleibt,
  wenn das Konto gelöscht wird). Das Änderungsprotokoll bleibt daneben; es hat eine Aufbewahrungsfrist.
- Fehlt `approvals` in einer Version oder Datei, bleiben vorhandene Regeln. Die KI im Designer darf Regeln
  für neue Felder vorschlagen, vorhandene aber weder ändern noch durch Umbau des Felds aushebeln, auch
  nicht durch das Zurückholen einer Version. Menschen dürfen das: Eine Version oder Datei einzuspielen ist
  ein Rettungsweg und wird nicht versperrt; weggefallene und geänderte Regeln stehen im Hinweis und im
  Änderungsprotokoll.
- **Der Wert zählt, nicht seine Schreibweise.** Steht ein Wert nicht so in der Auswahl, gilt die Regel auch
  bei anderer Groß- und Kleinschreibung, denn Bedingungen und Filter unterscheiden sie nicht.
- **Formulare schreiben unberührte geschützte Felder nicht.** Der Wert beim Öffnen geht versteckt mit
  (`<feld>-vorher`). Ist er beim Absenden derselbe, bleibt der Stand der Datenbank.

Verworfen: Prüfung per Signal vor dem Speichern (dort ist die Person nicht sicher bekannt, und
`bulk_create` löst keine Signale aus); Regeln am Baustein (die API ginge daran vorbei).

## Folgen

- Neue Wege, die `Record.data` schreiben oder Einträge löschen, müssen über `RecordForm`/`TableOps` gehen
  oder `freigabe.pruefe_aenderung()` bzw. `pruefe_loeschen()` aufrufen. `builder/tests/test_freigabe.py`
  hat je Weg einen Negativtest; dort ergänzen.
- „Vier Augen“ vergleicht mit `created_by`. Hat ein Eintrag keine anlegende Person (API, Gast, Skript ohne
  Person, gelöschtes Konto), darf jede berechtigte Person freigeben.
- Löschen einer ganzen App löscht auch freigegebene Einträge; das darf nur, wer die App verwaltet.
- Plugins und Erweiterungen sind Server-Code und können Einträge am Formular vorbei speichern; der
  Nachweis entsteht trotzdem.
- Rückweg: Eine ältere Version kennt die Regeln nicht und setzt sie nicht durch. Einträge mit Nachweis
  kann sie nicht löschen (Fremdschlüssel), ebenso ihre Tabelle und App
  (siehe [RELEASES.md](../RELEASES.md#9-rückweg-rollback)).
- Gruppen, die in `/admin/` umbenannt werden, ziehen die Regeln nicht mit (Teams schon): Danach darf
  niemand freigeben, bis die Regel im Designer angepasst ist.
