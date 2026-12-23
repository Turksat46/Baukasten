# 0019: Tafeln in der Halle melden sich als Gerät an, nicht als Person

Status: angenommen · Datum: 2026-12-23

Wie es im Alltag funktioniert: [TAFELN.md](../TAFELN.md)

## Kontext

Ein Bildschirm an der Linie soll Seiten zeigen, ohne dass sich jemand anmeldet. Möglich waren
bisher nur eine öffentliche Seite (jeder mit dem Link sieht die Daten) oder ein persönliches
Konto, das dauerhaft angemeldet ist (alle an der Tastatur handeln in dessen Namen).

## Entscheidung

- **Eigene Identität:** `Device` mit Cookie-Token. In den Ansichten unter `/tafel/` ist
  `request.user` ein `GeraeteNutzer` (Unterklasse von `AnonymousUser`) und `request.geraet` das
  Gerät. Auf allen anderen Adressen wird das Cookie nicht gelesen; der Browser schickt es dort
  auch nicht mit (`Path=/tafel/`). Ist im selben Browser eine Person angemeldet, ändert sich an
  ihren Rechten nichts, und die Tafel bekommt keine davon.
- **Rechte nur in der Policy** (ADR 0012): ein Gerät darf `SEHEN` für freigegebene Seiten
  veröffentlichter Apps und `LESEN` für Tabellen, die ein Baustein einer solchen Seite zeigt.
  Zeigt der Baustein eine Tabelle einer anderen App (ADR 0018), gelten dieselben Regeln, auch für
  Tabellen, auf die sie verweist, und für ihre Fotos.
  Alles andere ist verboten, auch künftige Aktionen. „Nur Eigentümer“-Seiten und Tabellen mit
  Lesegruppen bleiben gesperrt: Eine Tafel gehört keiner Gruppe an.
- **Koppeln mit Einmal-Code:** acht Zeichen, 15 Minuten, einmal gültig, gedrosselt wie die
  Anmeldung (eigener Zähler je Adresse). Code und Token liegen nur als Hash in der Datenbank. Das
  alte Token gilt, bis der neue Code benutzt wird.
- **Der Server wählt die nächste Seite** und liefert sie als Ausschnitt. So bleibt bei Netzausfall
  das letzte Bild stehen; ein Puls alle 20 Sekunden merkt Ausfall und Entzug.
- **Skripte nur lesend:** Python-Seitenskripte laufen mit einer Positivliste lesender Befehle und
  den Tabellenrechten des Geräts, ohne `session`. JavaScript wird nicht ausgeliefert.
- **Freigeben** darf, wer die App der Seite bearbeiten darf (`TAFEL_FREIGEBEN`); zurücknehmen auch auf
  Geräten anderer. Jede Freigabe steht im Änderungsprotokoll der App.

## Verworfen

- **Technisches Benutzerkonto je Bildschirm:** hätte die Rechte einer Person (schreiben, andere
  Apps), braucht ein Passwort in der Halle und ist mit Keycloak ein Antrag bei der IT.
- **Geheimer Link:** steht im Verlauf, in Proxy-Protokollen und auf jedem Foto des Bildschirms.
- **Cookie überall auswerten:** jede bestehende Ansicht müsste Geräte kennen; ein vergessener
  Fall wäre eine Lücke.

## Folgen

- Bausteine dürfen sich nicht darauf verlassen, dass `request.user` einen Namen oder eine
  Nummer hat; ein Test rendert alle mitgelieferten Bausteine als Gerät.
- Neue Bausteine mit Tabellen in anderen Einstellungen als `entity` brauchen einen Eintrag in
  `policy.TABELLEN_EINSTELLUNGEN`, sonst bleibt die Tabelle auf Tafeln gesperrt (ein Test meldet es).
- Rückweg: Eine ältere Version kennt die Zuordnung Seite–Gerät nicht. Seiten, die auf einer Tafel
  stehen, kann sie nicht löschen; damit scheitert auch das Einspielen einer Version der App
  (siehe [RELEASES.md](../RELEASES.md#9-rückweg-rollback)).
- Bausteine aus Erweiterungen laufen mit ihrem eigenen Code; sie müssen `request.user` selbst beachten.
- Wer die Halle betritt, liest mit. Ob eine Seite dort hingehört, entscheidet, wer sie freigibt;
  Leistung einzelner Personen gehört nie auf eine Tafel.
