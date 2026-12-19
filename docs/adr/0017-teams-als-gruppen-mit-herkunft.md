# 0017: Teams sind Django-Gruppen mit Herkunft, die Anmeldung lässt sie stehen

Status: angenommen · Datum: 2026-12-19

## Kontext

Rechte in Apps hängen an Django-Gruppen (App-Gruppen, „Sichtbar für“ einer Seite, Lese- und
Schreibgruppen einer Tabelle, Mitbearbeiter-Gruppen). Mit Keycloak ersetzt `sync_groups` bei jeder
Anmeldung alle Gruppen einer Person durch die aus dem IdP. Gruppen im IdP (oneIdm) beantragt man
bei der IT; für „die fünf Leute an Linie 3“ ist das zu schwerfällig. Das Rechtekonzept
(docs/RECHTE_UND_SCHUTZKLASSEN.md, §2.3 und Schritt 1) sieht deshalb eigene Gruppen vor, die beim
Login erhalten bleiben.

## Entscheidung

- Neues Modell `GroupInfo` mit OneToOne zur Django-Gruppe: Herkunft (`idp`, `team`, später
  `regel`), verantwortliche Person, Vertretung, Beschreibung. **Kein** eigenes Rechte-Objekt:
  Teams sind gewöhnliche Gruppen, alle vorhandenen Auswahlfelder funktionieren ohne Änderung.
- **Kein Datensatz = IdP.** Bestehende Gruppen bleiben, was sie waren; neue Gruppen aus Keycloak
  brauchen keinen Datensatz. Die Migration legt nur eine Tabelle an.
- `sync_groups` ersetzt nur Gruppen, die keine Teams sind, und behält Team-Mitgliedschaften.
  Eine IdP-Gruppe mit dem Namen eines Teams wird **übergangen**: Sonst könnte jede gleichnamige
  Gruppe im IdP (oder ein umbenanntes Team) Personen an der Team-Pflege vorbei ins Team bringen.
  Umgekehrt bekommt ein neues Team nie den Namen einer bestehenden Gruppe.
- Wer was darf, steht in der Policy (ADR 0012): `TEAM_ANLEGEN` (Designer), `MITGLIEDER_PFLEGEN`
  (Verantwortliche, Vertretung, Verwalter), `TEAM_VERWALTEN` (Verantwortliche, Verwalter). Die
  Vertretung pflegt Mitglieder, gibt das Team aber nicht weiter.
- Jede Änderung ist ein Protokolleintrag `share` mit Ziel `team` (ADR 0010).
- Ein Team, das noch als Recht eingetragen ist, lässt sich nicht löschen: Eine App ohne Gruppen
  ist für alle offen, Löschen würde Rechte also erweitern statt entziehen.

Verworfen: ein Feld „Herkunft“ direkt an `auth.Group` (geht nur über ein eigenes Gruppenmodell
oder Eingriffe in `django.contrib.auth`); Rechte direkt an Personen je App (überlebt
Personalwechsel schlecht, zweite Mechanik neben Gruppen).

## Folgen

- Rückweg: Versionen ohne Teams (auch ein alter Pod beim Ausrollen) ersetzen beim Login alle
  Gruppen und löschen damit Team-Mitgliedschaften. Steht in CHANGELOG und docs/RELEASES.md
  (Abschnitt 9); nach einem Rückschritt Mitglieder anhand des Protokolls neu eintragen.
- Mitglieder, die ein Verwalter unter `/admin/` → Gruppen ändert, laufen am Protokoll vorbei, wie
  bei allen Gruppen; der Weg für Teams ist die Team-Seite.
- Regelgruppen (Herkunft `regel`, Schritt 4) und Schutzklassen bauen darauf auf.
