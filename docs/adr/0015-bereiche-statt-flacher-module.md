# 0015: builder/ nach Bereichen in Schichten, alte Importpfade bleiben gültig

Status: angenommen · Datum: 2026-12-10

## Kontext

Bis Dezember 2026 lagen 53 Module gleichrangig in `builder/`. Ob ein Modul Kern oder
Nebensache ist und wer wen importieren darf, sah man nur beim Lesen des Codes. Der Code selbst
war nicht zu groß (rund 15.000 Zeilen, kaum toter Code), aber nicht mehr zu überblicken.

## Entscheidung

- **Acht Bereiche als Unterpakete** einer Django-App: `kern`, `anbindung`, `scripting`,
  `bausteine`, `appformat`, `laufzeit`, `entwurf`, `schnittstellen`. Direkt in `builder/` bleiben
  Django-Verdrahtung, die öffentliche Schnittstelle (`models`, `hooks`, `sdk`, `testing`) und Betrieb.
- **Schichten:** Eingänge (laufzeit, entwurf, schnittstellen) → appformat → bausteine → scripting
  → anbindung → kern. Importe gehen nur nach unten. Bestehende Ausnahmen sind benannt.
- **`docs/MODULKARTE.md`** nennt jedes Modul mit Zweck; `tools/architektur_pruefen.py` prüft in
  der CI Karte, Schichten und neue Pfade.
- **Alte Importpfade bleiben gültig** (`builder/alte_pfade.py`): ein Eintrag in `sys.meta_path`
  liefert unter dem alten Namen dasselbe Modulobjekt wie unter dem neuen.

## Verworfen

- **Mehrere Django-Apps oder Dienste:** Migrationen über App-Grenzen und mehr Betrieb (Pi Zero,
  Kubernetes), ohne mehr Überblick.
- **Je eine Weiterleitungsdatei pro altem Modul:** 42 Dateien mehr in `builder/`, also genau das
  Durcheinander, das weg soll; `from x import *` würde außerdem `mock.patch` und Modulzustand teilen.

## Folgen

- Plugins, `extensions/`, offene Branches und Einträge im Cache funktionieren ohne Änderung.
- `AUTHENTICATION_BACKENDS` behält den alten Pfad: Django speichert ihn in jeder Sitzung.
- Neue Module brauchen eine Zeile in der Modulkarte, sonst schlägt die CI fehl.
- Die Weiterleitung kann entfallen, wenn keine Plugins mehr alte Pfade nutzen (frühestens mit
  der nächsten Major-Version, angekündigt im CHANGELOG).
