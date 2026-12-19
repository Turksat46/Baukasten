# 0016: Der KI-Chat schreibt nur nach Bestätigung durch die Person

Status: angenommen · Datum: 2026-12-12

## Kontext

Der Baustein „KI-Chat“ konnte bisher nur lesen. Gewünscht ist, dass er Einträge ausfüllt
(„Trag ein: Bremssattel, 2 Stück, gesperrt“). Ein Sprachmodell kann sich irren, Werte erfinden
oder durch Text in den Daten (Prompt Injection) zu Änderungen verleitet werden. Wer ein Formular
abschickt, sieht vorher, was gespeichert wird; das soll auch für den Chat gelten.

## Entscheidung

- Schreiben ist eine eigene Einstellung des Bausteins (`write_data`), **Standard aus**.
- Das Modell bekommt `create_<tabelle>` und `update_<tabelle>` nur, wo die Person laut Policy
  `ANLEGEN` bzw. `AENDERN` darf. Löschen gibt es nicht.
- Diese Werkzeuge **speichern nie**. Sie prüfen die Werte wie das Formular
  (`ops.check_record`); Fehler gehen an das Modell zurück. Gültige Werte werden ein
  **Vorschlag**, den der Server mit `django.core.signing` signiert (Person, App, Baustein,
  Tabelle, Eintrag, Stand des Eintrags, Werte, Einmal-Kennung; 1 Stunde gültig).
- Der Browser zeigt den Vorschlag als Karte. Erst „Speichern“ schickt ihn zurück (`op=confirm`);
  der Server speichert über `TableOps(enforce_flags=True)` mit den Rechten der Person, also
  wieder mit Policy und Schaltern der Tabelle. Jeder Vorschlag lässt sich einmal speichern; hat
  sich der Eintrag seit dem Vorschlag geändert, wird abgelehnt statt überschrieben.
- Das Änderungsprotokoll nennt die Person und den Weg `chat` („KI-Chat“).

Verworfen: Das Modell speichert direkt (zu riskant, siehe oben); der Browser schickt die Werte
unsigniert zurück (die Person könnte so zwar nichts tun, was sie nicht ohnehin darf, aber die
Karte wäre nicht mehr sicher das, was das Modell vorgeschlagen und der Server geprüft hat).

## Folgen

- Jede Änderung braucht einen Klick der Person; Massenänderungen über den Chat gibt es nicht
  (höchstens 5 Vorschläge je Antwort).
- Freigabe durch andere Personen (Vier-Augen) oder Agenten ohne Person sind damit nicht gelöst;
  das ist Thema für Agenten mit eigenem Zugang (Plan K5/K6).
