# 0010: Änderungsprotokoll über Signale mit Kontext je Eingang

Status: angenommen · Datum: 2026-11-18

## Kontext

Für Apps mit Personendaten muss nachvollziehbar sein, wer wann was geändert hat. Daten und
Aufbau ändern sich auf vielen Wegen: Formulare, Designer, API, MCP, KI-Zugang, Skripte,
Automatisierungen, Abgleiche, `/admin/`. Ein Protokoll, das an jeder Stelle einzeln
aufgerufen werden muss, bekommt früher oder später Lücken.

## Entscheidung

- **Erfassung zentral über Django-Signale** (`pre_save`, `post_save`, `post_delete`) auf
  `Record` und den Modellen des Aufbaus (`builder/audit.py`). Neue Schreibwege sind damit
  automatisch abgedeckt.
- **Wer und worüber** kommt aus einem `ContextVar`, den jeder Eingang setzt: Middleware
  (Person, Weg nach Adresse), API und MCP (Schlüssel), KI-Zugang, Skripte, Worker.
- **Massenvorgänge** (Version wiederherstellen, Import, KI-Änderung, Abgleich, Löschen einer
  App oder Tabelle) schalten die Einzelerfassung ab (`quiet()`) bzw. erkennen das Löschen der
  Eltern und schreiben einen zusammenfassenden Eintrag.
- **Eigene Tabelle `AuditEntry`**, die Namen von App und Person mitspeichert, damit Einträge
  das Löschen überleben. Nur lesbar; gelöscht wird nur nach `AUDIT_RETENTION_DAYS`.
- Gespeichert werden alte und neue Werte geänderter Felder; bei Code und Seiten-Layout nur
  eine Zusammenfassung.

## Folgen

- Jede Änderung kostet eine zusätzliche Abfrage (alter Stand) und einen Schreibvorgang.
- Nicht erfasst: `QuerySet.update()`, `bulk_create`/`bulk_update` außerhalb der Abgleiche und
  Änderungen direkt in der Datenbank. Wer neuen Code mit diesen Methoden schreibt, muss selbst
  `audit.log()` aufrufen.
- Das Protokoll enthält personenbezogene Daten; die Aufbewahrungsfrist ist eine
  Datenschutz-Entscheidung, keine technische.
- Verworfen: ein Paket wie django-simple-history (Kopie jeder Tabelle, passt nicht zu einem
  JSON-Modell mit vielen Apps in einer Tabelle) und Trigger in der Datenbank (kennen weder
  Person noch Weg).

## Nachtrag 2026-12-19: CSV-Exporte

Das Rechtekonzept ([RECHTE_UND_SCHUTZKLASSEN.md](../RECHTE_UND_SCHUTZKLASSEN.md), 3.4) verlangt
ein Exportprotokoll ab SC2 und schließt es für SC1 nicht aus. Deshalb gilt es für alle Apps:

- Die CSV-Exporte (Tabelle `entity_export`, Abfrage `query_export`, Export des Protokolls im
  Designer) rufen nach der Rechteprüfung selbst `audit.log("export", …)` auf. Ein Signal gibt es
  dafür nicht, weil nichts gespeichert wird.
- Als Hinweis stehen die aktiven Filter der Anfrage (`audit.filter_note()`), **nicht** die Zahl
  der Zeilen: Die Exporte streamen, die Zahl ist vorher nicht bekannt, und eine eigene Zählung
  würde große Exporte (Lasttest: 50.000 Einträge in 1,8 s) doppelt so teuer machen.
- `action="export"` passt in das bestehende Feld (`max_length=12`, keine Choices); keine
  Migration, alte Pods zeigen den Eintrag mit dem Rohwert „export“.
- Lesen über API und MCP bleibt draußen. Das wäre ein Leseprotokoll (SC3, Schritt 5 des
  Rechtekonzepts) und braucht eine eigene Entscheidung zu Menge und Aufbewahrung.
