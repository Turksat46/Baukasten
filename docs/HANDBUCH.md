# Baukasten – Handbuch

Der Baukasten ist ein Werkzeug, mit dem interne Web-Apps im Browser entstehen:
Daten festlegen, Seiten aus Bausteinen zusammenstellen, veröffentlichen. Wer
programmieren kann, ergänzt Logik in Python. Technisch ist der Baukasten eine
Django-Anwendung, die auf Kubernetes läuft.

Dieses Handbuch gibt es auch in der Oberfläche: oben rechts unter „Hilfe“. Mit
dem Sprachumschalter (**DE | EN**) wechselst du zur englischen Fassung.

## Wo fange ich an?

| Du willst … | Lies |
|---|---|
| eine fertige App benutzen | [1. Apps benutzen](#1-apps-benutzen), fünf Minuten |
| deine erste eigene App bauen | die [Einführung](#einführung-deine-erste-app) im Baukasten, oder [Schnellstart](#schnellstart-deine-erste-app-in-15-minuten), dann [2. Apps bauen](#2-apps-bauen) |
| Daten aus einer Datenbank oder Databricks anzeigen | [Daten aus Datenbanken und Databricks](#daten-aus-datenbanken-und-databricks) |
| mit einem anderen Programm auf Daten zugreifen | [API](#api) und die API-Dokumentation in der Oberfläche |
| Tableau-Dashboards anzeigen | [Tableau](#tableau) |
| KI-Agenten wie n8n anbinden | [MCP-Server](#mcp-server-ki-agenten-n8n) |
| Logik programmieren | [Skripte](#skripte) und [3. Entwickeln](#3-entwickeln) |
| fertige Beispiele ansehen | [Beispiel-Apps](#beispiel-apps) |
| den Baukasten auf dem eigenen Rechner in Kubernetes ausprobieren | [Lokal mit Kubernetes](#lokal-mit-kubernetes-docker-desktop) |
| den Baukasten installieren oder betreiben | [4. Betreiben](#4-betreiben) |
| eine schnelle Antwort | [Häufige Fragen](#häufige-fragen) |

## Die Begriffe in einem Bild

```
Baukasten
└── App  „Inventar“                     ← eine Anwendung für einen Zweck
    ├── Tabellen   „Geräte“, „Räume“    ← welche Daten es gibt
    │   └── Felder  Bezeichnung, Preis …    ← was zu jedem Eintrag gehört
    │       └── Einträge  „Beamer“, „Oszilloskop“ …   ← die eigentlichen Daten
    ├── Seiten     „Übersicht“, „Geräte“ ← was Nutzer sehen
    │   └── Bausteine  Liste, Diagramm, Formular …
    ├── Skripte    Python oder JavaScript ← eigene Logik
    ├── Abfragen   SQL an Datenbanken    ← Daten von außen
    ├── API-Schlüssel                    ← Zugang für andere Programme
    ├── Übersetzungen                    ← die Texte der App in weiteren Sprachen
    └── Versionen                        ← gespeicherte Stände des Aufbaus
```

## Die vier Teile

| Teil | Für wen |
|---|---|
| [1. Apps benutzen](#1-apps-benutzen) | alle, die mit fertigen Apps arbeiten |
| [2. Apps bauen](#2-apps-bauen) | Designer: Fachabteilungen, die Apps anlegen |
| [3. Entwickeln](#3-entwickeln) | Entwickler: Skripte, Python-Erweiterungen, API, MCP, Python-Bibliothek, Aufbau des Codes |
| [4. Betreiben](#4-betreiben) | Betrieb: Installation, Kubernetes, Datenquellen, Keycloak, Sicherheit |

Am Ende stehen [Häufige Fragen](#häufige-fragen),
[Grenzen des jetzigen Stands](#grenzen-des-jetzigen-stands) und ein
[Glossar](#glossar).

---

## Beispiel-Apps

| App | Zeigt | Anlegen |
|---|---|---|
| Inventar | Tabellen, Formulare, Kennzahlen, Diagramme, Datenquelle, Python- und JavaScript-Skripte | `python manage.py demo` |
| Aufnahme-Einwilligung | Ablauf über mehrere Personen: Veranstaltung anlegen, Link verschicken, zustimmen oder ablehnen, Auswertung | `python manage.py beispiel_einwilligung` |
| Personaleinsatz | Schichten per Drag-and-drop planen, Linien mit Priorität, Rückfragen bei Überplanung, Wochenübersicht, Kanban-Board | `python manage.py beispiel_einsatzplanung` |
| Agenten-Berichte | Berichte von n8n-Agenten, Teams-Workflows und Copilot mit Text, Emojis, Tabellen und Diagrammen im Berichte-Feed, siehe [Berichte aus n8n, Teams und Copilot](#berichte-aus-n8n-teams-und-copilot) | `python manage.py beispiel_berichte` |
| 31 Werks-Apps | Erfundene Apps aus einem Lenkungswerk, vom Werker bis zur Werksleitung: Kantine, Schichtbuch, Andon, 5S, TPM, 8D, SPC, SMED, Nachschub, Qualifikation, Sicherheit, Kostenstellen, OEE, Anlauf, Ideen, Besucher, Energie, Prüfmittel, LPA, Shopfloor-Tafel und für die Linie Fehlerteile & Sperrung, Stunden-Tafel und Fahrzeug-Tagescheck (Scannen, Fotos, Shopfloor-Darstellung), Schichtstart & Arbeitsplatzfreigabe, Linien-TV, Prozessabweichungen, Rückverfolgbarkeit, Werkzeug-Standzeiten, Störungswissen und automatischer Schichtbericht; dazu die gemeinsamen Stammdaten. Übersicht in `beispiele/werk/README.md` | `python manage.py beispiel_werk` |

**Aufnahme-Einwilligung** im Einzelnen:

- Auf der Startseite „Veranstaltungen“ legt die verantwortliche Person eine
  Veranstaltung an: Titel, Datum, Ort, Art der Aufnahmen und Zweck.
- Das Skript „Teilnahme-Link erzeugen“ (nach dem Speichern) trägt den Link
  `/a/einwilligung/p/teilnahme/?event=<Nummer>` und die verantwortliche Person
  ein. Beide Felder stehen nicht im Formular.
- Die Seite „Teilnahme“ steht nicht im Menü. Ein Seitenskript liest die Nummer
  aus der Adresse und zeigt Titel, Datum, Aufnahmen, Zweck und die bisherige
  Antwort der angemeldeten Person.
- Die Buttons „Ich stimme den Aufnahmen zu“ und „Ich lehne ab“ starten je ein
  Python-Skript. Es speichert Name, E-Mail, Entscheidung und Zeitpunkt. Je
  Person und Veranstaltung gibt es genau eine Antwort; eine neue Antwort
  ersetzt die alte.
- **Gäste ohne Konto**, gebaut nur mit Baukasten-Funktionen: Das Skript
  „Teilnahme-Link erzeugen“ gibt jeder Veranstaltung mit `token()` einen
  geheimen Code und trägt den Gast-Link `/a/einwilligung/p/gast/?code=<Code>`
  ein. Die Seite „Gast“ ist eine [öffentliche Seite](#öffentliche-seiten) mit
  zwei Eingabefeldern (Name, E-Mail) und den Buttons „Ich stimme zu“ / „Ich
  lehne ab“. Das Seitenskript „Gast-Seite füllen“ sucht die Veranstaltung zum
  Code; die Button-Skripte „Gast stimmt zu“ / „Gast lehnt ab“ speichern die
  Antwort mit der Herkunft „Gast“ und merken sich ihre Nummer in `session`.
  Lädt der Gast die Seite neu, sieht er seine Entscheidung; ein erneuter Klick
  ändert die Antwort, statt eine zweite anzulegen. Alles lässt sich im Designer
  ändern.
- Grenzen des Gast-Links: Niemand prüft, ob der Name stimmt; wer den Link hat,
  kann in fremdem Namen antworten. Ändern kann ein Gast seine Antwort nur im
  selben Browser; in einem anderen Browser oder nach dem Löschen der Cookies gilt
  er als neue Person, und es entsteht ein weiterer Eintrag. Der Gast-Link gilt, bis die
  Veranstaltung gelöscht oder die App nicht mehr veröffentlicht ist.
- Antworten entstehen nur über diese Seiten: In der Tabelle „Antworten“ sind
  Anlegen, Bearbeiten und Löschen abgeschaltet.
- Startseite und „Antworten“ zeigen, wie viele zugestimmt und abgelehnt haben,
  je Veranstaltung und als Liste mit CSV-Export.

**Wichtig vor echtem Einsatz:** Rechte gelten im Baukasten je App. Wer die
Teilnahme-Seite öffnen darf, kann auch die Seiten „Veranstaltungen“ und
„Antworten“ öffnen und sieht damit, wer abgelehnt hat. Für echte Einwilligungen
also die App auf die Organisatoren beschränken. Seiten lassen sich zwar inzwischen auf Gruppen
beschränken ([Wer eine Seite sieht](#wer-eine-seite-sieht)), das schützt aber nicht die Daten:
Dafür zusätzlich das Leserecht der Tabelle „Antworten“ einschränken
([Wer eine Tabelle liest und ändert](#wer-eine-tabelle-liest-und-ändert)). Ist die App auf die
Organisatoren beschränkt, funktioniert der Gast-Link trotzdem: Öffentliche
Seiten brauchen keine Rechte an der App, nur dass sie veröffentlicht ist.

## Schnellstart: deine erste App in 15 Minuten

Als Beispiel baust du eine App für Urlaubsanträge. Du brauchst das Recht
„Designer“ (siehe [Rechte](#rechte)). Lieber mit Begleitung direkt in der
Oberfläche? Dann starte die [Einführung](#einführung-deine-erste-app).

**1. App anlegen (1 Minute).** Auf der Startseite „Neue App bauen“ klicken (oder oben
rechts „Designer“ öffnen und „Neu anlegen“ nutzen). Den Namen *Urlaub* und ein Symbol,
etwa 🌴, eintragen, „App anlegen“. Du landest in
der Übersicht der App mit drei nummerierten Kästen.

**2. Daten festlegen (5 Minuten).** Im Kasten „1 Daten: Tabellen“ die Tabelle
*Anträge* anlegen. Sie bekommt automatisch das Feld „Bezeichnung“. Füge rechts
unter „Feld hinzufügen“ diese Felder hinzu:

| Bezeichnung | Typ | Pflichtfeld |
|---|---|---|
| Von | Datum | ja |
| Bis | Datum | ja |
| Tage | Ganze Zahl | ja |
| Status | Auswahl, Werte: *offen*, *genehmigt*, *abgelehnt* (je eine Zeile) | ja |

**3. Seite erzeugen (1 Minute).** Oben „Seite aus dieser Tabelle erzeugen“
klicken. Die Seite „Anträge“ hat jetzt eine Liste mit Suche, „Neu“,
„Bearbeiten“ und „Löschen“. Mit „App öffnen“ siehst du sie so, wie Nutzer sie
sehen. Lege zwei, drei Anträge zum Ausprobieren an.

**4. Startseite gestalten (5 Minuten).** Zurück im Designer die Seite „Start“
öffnen. Im Seiten-Designer:

- den Text-Baustein entfernen (anklicken, rechts „Entfernen“),
- zwei *Kennzahlen* daneben setzen, Breite je „½“: „Anträge gesamt“
  (Anzahl) und „Beantragte Tage“ (Summe über das Feld *Tage*),
- ein *Kreisdiagramm* „Nach Status“, gruppiert nach *Status*,
- „Speichern“.

**5. Freigeben (1 Minute).** In der App unter „3 Einstellungen und Freigabe“
den Haken „Veröffentlicht“ setzen. Ohne Auswahl bei „Gruppen“ sehen jetzt alle
angemeldeten Personen die App; mit Auswahl nur die Mitglieder dieser Gruppen.

**6. Stand sichern (30 Sekunden).** Unter „Versionen“ eine Version mit der Notiz
*erste Fassung* speichern. Wenn ein späterer Umbau misslingt, holst du diesen
Stand mit „Wiederherstellen“ zurück.

Das war's. Nächste Schritte, wenn du willst: ein [Skript](#skripte), das den
Status nach dem Speichern prüft, oder die [API](#api-freischalten), damit Excel
oder ein anderes Programm die Anträge lesen kann.

---

## 1. Apps benutzen

### Anmelden

Öffne die Adresse des Baukastens. Je nach Einrichtung meldest du dich mit dem
Firmenkonto an („Mit Firmenkonto anmelden“, läuft über Keycloak) oder mit einem
lokalen Benutzernamen und Passwort.

### Startseite

Nach der Anmeldung siehst du eine Begrüßung mit dem heutigen Datum, optional deine
persönlich angepinnten Widgets (**Meine Widgets**, die asynchron nachgeladen werden;
„+ Widget“ öffnet eine Auswahl wie unter Android, nach Apps gruppiert, mit Suche
und Vorschau – ein Klick pinnt das Widget an, „×“ entfernt es wieder; **„Anordnen“**
verschiebt Widgets per Ziehen oder mit den Pfeilen und stellt ihre Breite ein: ⅓, ½, ⅔
oder ganz. „Fertig“ speichert die Anordnung, „Abbrechen“ verwirft sie; am Handy stehen
alle Widgets untereinander; zur Auswahl stehen Auswertungen, Listen, Karten, Checklisten,
Hinweise, Abfragen, Ausgaben und eigene Bausteine)
und deine Apps als Kacheln, jede mit eigener Farbe, der Zahl ihrer Seiten sowie
wichtigen Hinweisen (`notice`-Bausteine) aus ihren Seiten. Du siehst nur Apps, die
veröffentlicht und für dich freigegeben sind; Designer sehen zusätzlich ihre Entwürfe
und bei fehlgeschlagenen Skripten oder Abgleichen ein Fehler-Badge.

- **Suche:** Das Suchfeld oben findet Apps und ihre Seiten; Pfeiltasten wählen, Enter öffnet.
  **Strg+K** (Mac: ⌘K) springt von jeder Seite hierher ins Suchfeld, auf der Startseite auch „/“.
- **Favoriten:** Der Stern oben rechts auf einer Kachel merkt die App als Favorit; Favoriten
  stehen vorne.
- **Neu:** Das Badge „Neu“ steht an Apps, die für dich dazugekommen sind: neu angelegt, installiert,
  veröffentlicht oder für dich freigegeben. Es verschwindet, sobald du die App öffnest, spätestens
  14 Tage nachdem du sie zum ersten Mal auf der Startseite gesehen hast. Bei deinem ersten Besuch
  der Startseite gelten alle vorhandenen Apps als bekannt.
- **Zuletzt geöffnet:** die letzten fünf Apps, die du benutzt hast, jeweils mit der zuletzt
  geöffneten Seite.
- **Für Designer:** **„Neue App bauen“** öffnet ein kleines Fenster direkt auf der Startseite:
  Name, Symbol und Beschreibung eintragen, „App anlegen“, und du landest in der neuen App im
  Designer. Automatisierungen und Apps aus einer Datei legst du weiter in der Designer-Übersicht an
  (Link im Fenster). **„Weiterbearbeiten: ‹App›“** führt direkt zu der App, die du zuletzt im
  Designer geändert hast (letzte 90 Tage, nur Apps, die du noch bearbeiten darfst). Bloßes Öffnen
  zählt nicht. Hast du noch nichts geändert, fehlt der Knopf. Die ganze Designer-Übersicht
  erreichst du über „Designer“ in der Kopfleiste.

  ![Anlege-Fenster „Neue App bauen“ auf der Startseite](bilder/startseite-neue-app.png)
- **Für mich zu tun:** Einträge, in denen du in einem Feld vom Typ **Person** stehst und die noch
  offen sind. Als erledigt gilt ein Eintrag, wenn ein Auswahlfeld „erledigt“, „abgeschlossen“,
  „geschlossen“, „fertig“, „storniert“, „abgelehnt“ oder „abgebrochen“ (oder das englische
  Gegenstück) zeigt. Du siehst höchstens acht, zuletzt geänderte zuerst, und nur aus Tabellen, die
  du lesen darfst.

![Suche auf der Startseite mit Trefferliste](bilder/startseite-suche.png)

Unter den Kacheln führt der
**Schnellzugriff** zum Handbuch, zum Profil, zur API-Dokumentation und für Designer zu
den eigenen Bausteinen. Ein Klick auf eine Kachel öffnet die App; über das Logo oben
links kommst du jederzeit zurück.

### In einer App arbeiten

Oben stehen die Seiten der App. Was eine Seite zeigt, hat die Person festgelegt,
die die App gebaut hat. Typisch sind:

- **Listen:** Einträge mit Suchfeld. „Neu“ legt einen Eintrag an, „Bearbeiten“
  und „Löschen“ stehen am Ende jeder Zeile, sofern erlaubt.
- **Formulare:** neue Einträge direkt auf der Seite erfassen. Pflichtfelder
  werden beim Speichern geprüft.
- **Auswertungen:** Kennzahlen, Diagramme (mit Cross-Filtering per Klick),
  Liniendiagramme (optional mit ±1σ-Konfidenzband, Schwellenwert und
  Anomalie-Punkten), Verläufe sowie für Data-Science-Auswertungen **Streudiagramme
  / Bubble-Charts** (mit Regressionslinie, r und R²), **Boxplots** (Quantile
  und Ausreißer), **Heatmaps / Korrelationsmatrizen** und **Spec-Charts**
  (Vega-Lite-JSON auf Tabelle oder `DataQuery`). Sie rechnen immer mit den aktuellen Daten.
- **CSV-Export:** lädt die Einträge einer Tabelle für Excel herunter, mit allen Feldern. Ist die
  Seite gerade gefiltert, nur die gefilterten.
- **Tableau-Dashboards**, wenn eure Firma Tableau nutzt.

### Sprache

Die Oberfläche gibt es auf Deutsch und Englisch. Mit „DE | EN“ oben rechts
wechselst du; die Wahl wird gemerkt. Ohne eigene Wahl gilt die Sprache deines
Browsers. Übersetzt ist die Oberfläche des Baukastens; die Inhalte einer App
(Seitentitel, Feldnamen, Auswahlwerte, Bausteintexte) erscheinen auf Englisch,
wenn ihr Designer [Übersetzungen](#übersetzungen) eingetragen hat. Erfasste
Daten bleiben so, wie sie eingegeben wurden.

### Hell und Dunkel

Das Symbol neben „DE | EN“ schaltet das Erscheinungsbild um: Automatisch (halber
Kreis, folgt der Einstellung des Betriebssystems), Hell (Sonne), Dunkel (Mond).
Dasselbe geht im Profil unter „Einstellungen“. Die Wahl merkt sich der Browser;
sie gilt auf allen Seiten, auch in der Verwaltung unter `/admin/` und in der
API-Dokumentation.

### Als App installieren

Der Baukasten lässt sich wie eine App auf Handy, Tablet oder PC installieren: mit
eigenem Symbol auf dem Startbildschirm, ohne Adressleiste, im eigenen Fenster.
Unten auf jeder Seite steht dafür **„Als App installieren“**.

- **Android (Chrome), Windows und macOS (Chrome, Edge):** Der Knopf öffnet den
  Installationsdialog des Browsers.
- **iPhone und iPad:** In Safari auf das Teilen-Symbol und dann auf „Zum
  Home-Bildschirm“ tippen; der Knopf erklärt das.
- **Firefox:** über das Browsermenü, sofern Firefox es anbietet.

Eine echte Installation geht nur über **HTTPS**, also mit der Adresse des
Betriebs (z. B. `https://baukasten.firma.de`). Über eine `http`-Adresse im
eigenen Netz legt der Browser nur eine Verknüpfung an. Die installierte App
zeigt immer den aktuellen Stand; ohne Verbindung erscheint ein Hinweis
„Keine Verbindung“. Daten der Apps werden auf dem Gerät nicht gespeichert.

### Seitenwechsel

Beim Wechsel zwischen Seiten blendet der Baukasten sanft über: Die Kopfzeile
bleibt stehen, die Markierung unter dem aktiven Reiter wandert mit, und der
Inhalt gleitet in Leserichtung herein (nach rechts weiter, nach links zurück).
Das funktioniert in Chrome, Edge und Safari; andere Browser wechseln ohne
Animation. Wer in den Einstellungen des Betriebssystems „Bewegung reduzieren“
eingeschaltet hat, bekommt keine Animation.

### Führung

Beim ersten Besuch startet auf wichtigen Seiten eine kurze Führung. Das
Fragezeichen oben rechts startet sie erneut. Mit Esc beendest du sie.

### Mein Profil

Ein Klick auf deinen Namen oben rechts öffnet dein Profil. Dort steht alles, was
zu dir gehört:

- **Rechte:** wie viele Apps du benutzen darfst, ob du Designer bist, ob du die
  Verwaltung (`/admin/`) öffnen darfst, und deine Gruppen. Gruppen, die jede
  Person automatisch hat, sind mit „Standard“ markiert.
- **Meine Apps:** alle Apps, die du öffnen darfst, und die, die du selbst
  angelegt hast.
- **Meine API-Schlüssel:** jeder Schlüssel, den du erzeugt hast, mit App,
  Rechten und letzter Nutzung. Eigene Schlüssel lassen sich hier löschen.
- **Meine Skripte:** mit dem Ergebnis des letzten Laufs und den letzten
  Fehlern, damit du Probleme früh siehst.
- **Meine Abfragen und Bausteine.**
- **Apps mit KI bauen** (nur Designer): dein persönlicher KI-Zugang, siehe
  [Apps mit KI bauen](#apps-mit-ki-bauen-mcp-für-den-designer).
- **Einstellungen:** Sprache, Erscheinungsbild (Hell, Dunkel, System),
  Führungen wieder anzeigen und, bei einem lokalen Konto, das Passwort ändern.

---

## 2. Apps bauen

Den Designer sieht, wer das Recht dazu hat (siehe [Rechte](#rechte)). Der Link
„Designer“ steht oben rechts. Im Designer siehst du die Apps, die dir gehören
oder zu denen du als Mitbearbeiter eingeladen bist.

### In drei Schritten zur App

1. **App anlegen:** Im Designer Name und Symbol eintragen, „Anlegen“.
2. **Daten festlegen:** Eine Tabelle anlegen (zum Beispiel „Geräte“) und ihr
   Felder geben.
3. **Seite erzeugen:** In der Tabelle auf „Seite aus dieser Tabelle erzeugen“
   klicken. Damit gibt es sofort eine Liste mit Suche, Anlegen, Bearbeiten und
   Löschen.

Danach passt du Seiten im Seiten-Designer an und veröffentlichst die App.

### Einführung: deine erste App

Die Einführung führt dich in etwa 20 Minuten durch den Bau einer
Urlaubsantrag-App, direkt im Baukasten statt nur im Handbuch. Du startest sie im
Designer („Neu hier? → Einführung starten“) oder auf der Startseite im
Schnellzugriff („Einführung“).

Danach steht unten rechts ein **Begleiter**. Er sperrt nichts; du arbeitest ganz
normal und er zeigt dir, was als Nächstes kommt:

| # | Schritt | Was du lernst |
|---|---|---|
| 1 | App „Urlaub“ anlegen (Name und Symbol sind vorausgefüllt) | Apps anlegen |
| 2 | Tabelle „Anträge“ anlegen | Tabellen |
| 3 | Felder Von, Bis (Datum), Tage (Zahl), Status (Auswahl) | Feldtypen |
| 4 | Seite aus der Tabelle erzeugen | fertige Listen-Seiten |
| 5 | zwei Anträge in der App erfassen | die App aus Sicht der Nutzer |
| 6 | Startseite mit Kennzahl und Diagramm | Seiten-Designer, Auswertungen |
| 7 | Skript „nach dem Speichern“: Tage ausrechnen, Status „offen“ | Skripte (Code zum Kopieren ist dabei) |
| 8 | veröffentlichen | Freigabe |
| 9 | Version speichern | Versionen |

- **„Hierhin“** springt zur Seite, auf der der Schritt passiert; dort zeigt
  **„Zeig mir wo“** die Stelle und lässt sie kurz aufleuchten.
- Ein Schritt **hakt sich von selbst ab**, sobald die App ihn enthält. Gezählt
  wird, was in der App steht, nicht welche Knöpfe du gedrückt hast. Wer etwas in
  anderer Reihenfolge macht, kommt trotzdem weiter.
- Übungs-App ist die erste App, die du nach dem Start anlegst. Sie ist eine ganz
  normale App: Du kannst sie behalten, umbauen oder löschen.
- Am Ende schlägt der Begleiter nächste Schritte vor: Übersetzungen,
  Mitbearbeiter, API und MCP. „Einführung beenden“ blendet ihn jederzeit aus;
  im Designer lässt sie sich neu starten.
- Solange die Einführung läuft, starten die kurzen Führungen der Seiten nicht
  von selbst (das Fragezeichen oben rechts startet sie weiterhin).

### Tabellen und Felder

Eine Tabelle beschreibt eine Art von Einträgen. Jedes Feld ist eine Angabe pro
Eintrag. Das erste Feld dient als Name des Eintrags, etwa in Verweisen.

| Feldtyp | Eingabe | Hinweis |
|---|---|---|
| Text | einzeilig | bis 500 Zeichen |
| Langer Text | mehrzeilig | |
| Formatierter Text (HTML) | HTML oder Markdown | fett, Listen, Tabellen, Links, Bilder; wird beim Speichern bereinigt, eingebettete Bilder speichert der Baukasten selbst. Listen zeigen den Anfang als Text, Detailansicht und Berichte-Feed formatiert |
| Ganze Zahl | Zahl ohne Komma | für Summe und Durchschnitt nutzbar |
| Kommazahl | Zahl mit Komma | für Summe und Durchschnitt nutzbar |
| Datum | Datumsauswahl | für „Verlauf“ und „Liniendiagramm“ nutzbar |
| Ja/Nein | Kästchen | |
| Auswahl | feste Werte | ein Wert pro Zeile unter „Auswahlwerte“ |
| E-Mail, Link | geprüfte Eingabe | |
| Verweis auf Tabelle | Eintrag einer anderen Tabelle | Zieltabelle unter „Verweist auf“ wählen |
| Foto | Kamera oder Bilddatei | am Handy öffnet sich die Kamera; große Fotos werden vor dem Hochladen verkleinert, bis 5 MB (JPEG, PNG, GIF, WebP). Listen verlinken das Foto, Karten und Detailansicht zeigen es |
| Person | Auswahl mit Suche | ein Konto im Baukasten; gespeichert wird der Benutzername, angezeigt der Name. Wer in einem solchen Feld steht, sieht den Eintrag auf der Startseite unter „Für mich zu tun“. Mit Keycloak erst nach der ersten Anmeldung der Person auswählbar |
| Checkliste | je Prüfpunkt i. O., n. i. O. oder entfällt | siehe [Checkliste und Freigabe](#checkliste-und-freigabe) |

Zu jedem Feld gehört ein technischer Kurzname (zum Beispiel `anschaffung`). Er
entsteht aus der Bezeichnung, bleibt danach fest und wird in der API und in
Python-Erweiterungen verwendet. Im Designer steht er grau neben der Bezeichnung.

Bei jedem Feld lässt sich außerdem festlegen, ob es **in Listen** und **im
Formular** erscheint. Felder, die ein Skript füllt (zum Beispiel ein erzeugter
Link), schaltest du im Formular ab; ihr Wert bleibt beim Bearbeiten erhalten.
Felder vom Typ „Link“ sind in Listen anklickbar. Die Reihenfolge der Felder (↑ und ↓ in der Tabelle)
gilt auch für Spalten und Formular. Den Typ eines Felds änderst du am besten nur, solange noch keine
Daten erfasst sind.

**Berechnete Felder (Formel):** Bei Zahlenfeldern („Ganze Zahl“ und „Kommazahl“)
kannst du unter **„Formel (optional)“** einen arithmetischen Ausdruck hinterlegen,
z. B. `preis * menge`, `round(ausschuss - prognose, 2)`, `abs(ist - soll)` oder
`max(0, bestand - mindestbestand)`. Erlaubt sind `+`, `-`, `*`, `/` sowie die
Funktionen `round`, `abs`, `min` und `max` mit den Kurznamen (`key`) anderer Felder
derselben Tabelle. Der Wert wird bei jedem Speichern eines Eintrags (Formular, API,
CSV-Import, Skript) sicher über den Syntaxbaum (AST, ohne `eval`) berechnet.
Im Formular erscheint das Feld nicht. Fehlt ein Wert oder wird durch 0 geteilt, bleibt es leer.
Legst du die Formel erst später an oder änderst sie, rechnen vorhandene Einträge erst beim nächsten
Speichern neu.

**Mit Datumsfeldern rechnen:** Datumsfelder zählen in Formeln als Tage. Ein Feld vom
Typ „Datum“ kann selbst eine Formel haben, z. B. „Nächste Fälligkeit“ =
`letzte + intervall` (Intervall in Tagen) oder „Nächste Kalibrierung“ =
`add_months(letzte, 12)` (der 31. wird im kürzeren Monat zum Monatsletzten). Ein
Zahlenfeld mit `ende - start` ergibt die Dauer in Tagen. Was sich täglich ändert
(„Tage seit dem letzten Unfall“), rechnet eine Formel nicht, weil sie nur beim
Speichern läuft – dafür gibt es die Kennzahl „Tage seit/bis“ (siehe [Bausteine](#bausteine)).

Pro Tabelle lässt sich abschalten, ob Einträge angelegt, bearbeitet oder
gelöscht werden dürfen. Das gilt für die Oberfläche und für die API.

**Wichtig:** Wird ein Feld gelöscht, verschwindet es aus Listen und Formularen;
die bereits erfassten Werte bleiben gespeichert. Wird eine Tabelle gelöscht,
sind ihre Einträge endgültig weg.

**Vorbelegung:** Unter **„Vorbelegung (optional)“** trägst du ein, was in einem neuen
Formular schon im Feld steht. Das ist nur ein Vorschlag, die Person kann ihn ändern; API,
Skripte und CSV-Import setzen ihn nicht. Möglich ist ein fester Wert (bei Auswahl einer der
Auswahlwerte, bei Verweisen der Name des Eintrags, bei Ja/Nein `ja` oder `nein`) oder ein Wort.
Foto und Checkliste haben keine Vorbelegung.

| Wort | Wert | Feldtyp |
|---|---|---|
| `heute` | heutiges Datum | Datum |
| `schichttag` | Tag, an dem die laufende Schicht begonnen hat (nachts um 2 Uhr also gestern) | Datum |
| `aktuelle-schicht` | Name der laufenden Schicht, z. B. „Früh“ | Text, Auswahl, Verweis |
| `aktuelle-stunde` | angefangene Stunde, z. B. „06:00“ | Text, Auswahl, Verweis |
| `meine-linie`, `meine-station` | Platz dieses Geräts, siehe [Schicht und Arbeitsplatz](#schicht-und-arbeitsplatz) | Text, Auswahl, Verweis |
| `ich` | angemeldete Person | Person |

Fehlt ein Wert gerade (keine Schicht, kein Platz eingestellt) oder steht er nicht zur Wahl, bleibt
das Feld leer. Werte aus der Adresse (`?feld=wert`) gehen vor und verstehen dieselben Wörter.

### Checkliste und Freigabe

**Feldtyp „Checkliste“:** Prüfpunkte als Teil eines Eintrags, etwa für Erstteilprüfung, 5S-Rundgang
oder Schichtübergabe. Die Punkte stehen entweder fest am Feld (unter „Auswahlwerte“, einer pro
Zeile) oder in einer eigenen Tabelle (unter „Verweist auf“; ihr erstes Feld ist der Text).

- **Punkte je Station:** Haben Prüfpunkt-Tabelle und Formular ein Feld mit demselben Kurznamen, zum
  Beispiel `station`, erscheinen nur die Punkte mit diesem Wert und die ohne Wert. Am besten kommt
  der Wert aus der Adresse (`…/neu/?station=10`, etwa vom Baustein „Scannen“). Wechselt jemand die
  Station im Formular, wird nicht gespeichert, sondern die passende Liste gezeigt.
- **Ausfüllen:** „n. i. O.“ verlangt eine Bemerkung. Bei einem Pflichtfeld müssen alle Punkte
  beantwortet sein. Gibt es für die Angaben keine Punkte, lässt sich ein Pflichtfeld nicht speichern.
- **Nachweis:** Der Text der Punkte wird mitgespeichert. Änderst du die Prüfpunkte später, bleiben
  alte Einträge, wie sie waren.
- **Auswerten:** Listen zeigen „5 von 6 i. O. · 1 n. i. O.“, die Detailansicht eine Tabelle. In
  Bedingungen, Filtern und Diagrammen zählt der Status: `pruefung = n. i. O.`, `= i. O.` oder
  `= offen`. In Python-Skripten liefert `checkliste_status(eintrag["pruefung"])` `"nio"`, `"io"` oder
  `"offen"`.
- **API und Skripte** schicken eine Liste oder kurz `{"Maß prüfen": "io"}`; beim Ändern bleiben nicht
  genannte Punkte dann stehen. Der KI-Chat füllt keine Checklisten aus.
- **Nicht verwechseln:** Der *Baustein* „Checkliste“ hakt Einträge einer Tabelle ab (Ja/Nein-Feld,
  z. B. Aufgaben). Der *Feldtyp* hält Prüfergebnisse in einem Eintrag fest.

**Freigabe mit Rolle:** An einem Auswahlfeld legst du im Designer (Tabelle → Feld anklicken →
„Freigabe“) fest, wer einen Wert setzen darf, zum Beispiel „Freigegeben“ nur die Gruppe „Qualität“.
Bei einem neuen Feld erscheint der Abschnitt, sobald es mit seinen Auswahlwerten gespeichert ist.

| Einstellung | Wirkung |
|---|---|
| Gruppen | nur ihre Mitglieder setzen den Wert; nichts gewählt: alle mit Schreibrecht |
| Vier Augen | nicht die Person, die den Eintrag angelegt hat |
| Sperre | solange der Wert gesetzt ist, ändern, löschen und zurücksetzen ihn nur Berechtigte |

- Die Regeln gelten überall: Formular, Kanban, Status-Leiste, JavaScript, CSV-Import, KI-Chat, „Daten“
  im Designer und `/admin/`. Bearbeiter der App und Administratoren sind **nicht** ausgenommen; sie
  brauchen die Gruppe.
- **API- und MCP-Schlüssel und Gäste** können geschützte Werte nie setzen und gesperrte Einträge
  nicht ändern. Tabellen mit Regeln lassen sich nicht aus einer Datenquelle füllen.
- **Python-Skripte der App dürfen alles**, auch freigeben. Sie laufen mit den Rechten der App, nicht
  mit denen der Person. Ein Button-Skript, das freigibt, prüft deshalb selbst, zum Beispiel mit
  `if "Qualität" not in user["groups"]: raise ScriptError("Nur die Qualität")`.
- Unter Status-Leiste, Detailansicht und Formular steht der Nachweis: „Freigegeben“ gesetzt durch wen und
  wann. Er lässt sich nicht ändern.
- Hat ein Eintrag keine anlegende Person (API, Gast), greift „Vier Augen“ nicht.
- Eine Gruppe, die es nicht (mehr) gibt, berechtigt niemanden. Benennst du ein Team um, ziehen die
  Regeln mit; bei Gruppen aus Keycloak passt du die Regel im Designer an.
- Wer die App bearbeitet, kann auch die Regeln ändern. Das steht im Änderungsprotokoll. Ein Feld mit
  Regeln lässt sich erst löschen, wenn die Regeln entfernt sind.
- **Versionen und Dateien:** Nimmt ein eingespielter Stand Regeln weg oder ändert er sie, sagt es ein
  Hinweis, und es steht im Änderungsprotokoll. Der KI-Zugang darf solche Stände nicht wiederherstellen
  und an vorhandenen Feldern keine Regeln anlegen.
- **Lange offenes Formular:** Hat inzwischen jemand freigegeben und du änderst nur andere Felder, bleibt
  die Freigabe stehen; eine Meldung nennt den jetzigen Wert. Wählst du selbst einen anderen Wert, gilt er,
  sofern du ihn setzen darfst.
- In `/admin/` zählen in solchen Feldern nur die Auswahlwerte, genau geschrieben. Typ und Auswahlwerte
  ändert nur der Designer.

### Seiten-Designer

Links wählst du Bausteine, in der Mitte ordnest du sie an, rechts stellst du
den gewählten Baustein ein.

- **Hinzufügen:** Baustein auf die Seite ziehen oder anklicken.
- **Verschieben:** Baustein auf der Seite an eine andere Stelle ziehen, oder
  rechts „Nach vorn“ / „Nach hinten“.
- **Duplizieren und Entfernen:** rechts am gewählten Baustein. Die Kopie steht direkt dahinter.
  Rückgängig machen lässt sich ein Schritt nicht; vor dem Speichern holt „Verwerfen“ beim
  Seitenwechsel oder Neuladen den gespeicherten Stand zurück.
- **Tastatur:** Pfeiltasten gehen von Baustein zu Baustein, Enter wählt aus, `Alt` + Pfeiltaste
  verschiebt, `Entf` entfernt, `Esc` hebt die Auswahl auf, `Strg+S` speichert.
- **Breite:** Eine Seite hat zwölf Spalten. Bausteine belegen ein Viertel, ein
  Drittel, die Hälfte, zwei Drittel oder die ganze Breite. Auf schmalen
  Bildschirmen stehen alle untereinander.
- **Automatisch aktualisieren:** Jeder Baustein kann sich auf der offenen Seite selbst neu laden,
  von „alle 10 Sekunden“ bis „alle 5 Minuten“. Voreingestellt ist „Aus“.
- **Vorschau:** Die Arbeitsfläche zeigt jeden Baustein mit echten Daten, noch
  bevor gespeichert ist.
- **Speichern:** Änderungen gelten erst nach „Speichern“. „Vorschau“ öffnet die
  ganze Seite in einem neuen Tab, mit deinen noch nicht gespeicherten Änderungen.
  Ein Hinweis oben kennzeichnet sie als Vorschau. Gespeichert oder veröffentlicht
  wird dabei nichts, und die Vorschau ist nur zum Ansehen: Formulare, Buttons und
  Seitenskripte sind abgeschaltet. Was Nutzer gerade sehen, zeigt die Seite selbst.
- **Nicht gespeichert?** Titel und Bausteine merkt sich dein Browser. Beim nächsten Öffnen der Seite
  bietet der Designer „Wiederherstellen“ oder „Verwerfen“ an. Hat inzwischen jemand anderes die
  Seite gespeichert, wird dein Speichern abgelehnt, bis du neu lädst.
- **„Im Menü anzeigen“:** Ohne den Haken fehlt die Seite im Menü und in den „Seitenkacheln“, etwa
  weil sie nur über eine Liste geöffnet wird. Geschützt ist sie dadurch nicht, der Link geht weiter.
- **Darstellung:** „Shopfloor“ oben in der Leiste zeigt die Seite groß, für
  Linien-PCs, Terminals und Handys (siehe [Shopfloor](#shopfloor-scannen-fotos-große-darstellung)).
- **Seite wechseln:** Hat die App mehrere Seiten, steht oben neben „Zurück zu …“
  eine Auswahlliste mit allen Seiten. Damit springst du direkt zur nächsten
  Seite, ohne Umweg über die App-Übersicht. Hast du noch nicht gespeichert,
  fragt der Designer erst: „Speichern und wechseln“, „Verwerfen“ oder
  „Hierbleiben“.

![Seiten-Designer: links die Bausteine, in der Mitte die Seite mit echten Daten, rechts die Einstellungen](bilder/designer-hell.png)

![Vorschau mit noch nicht gespeicherten Änderungen, gekennzeichnet als Vorschau](bilder/designer-vorschau-entwurf.png)

### Shopfloor: Scannen, Fotos, große Darstellung

Für Apps, die direkt an der Linie benutzt werden, an Linien-PCs, Terminals mit
Handscanner oder am Handy.

- **Darstellung „Shopfloor“** (Seiten-Designer, oben): große Schrift,
  Schaltflächen und Eingabefelder ab 52 Pixel Höhe, große Häkchen, nichts hängt
  am Darüberfahren mit der Maus. Auch mit Handschuhen bedienbar. Formulare, die
  man von einer solchen Seite aus öffnet, erscheinen ebenfalls groß.
- **Baustein „Scannen“:** Das Eingabefeld hat sofort den Fokus. Handscanner
  arbeiten wie eine Tastatur: scannen, der Scanner drückt Enter, fertig. Am
  Handy (Chrome, über HTTPS) erscheint zusätzlich „Kamera“. Einstellungen:
  - *Feld mit dem Code:* Text, Zahl, Auswahl oder Verweis. Bei einem Verweis
    sucht der Baukasten den Code im Namen (erstes Feld) der verknüpften Tabelle,
    z. B. die Fahrzeugnummer „STP-01“. Groß-/Kleinschreibung zählt nicht,
    Steuerzeichen aus DataMatrix-Codes werden entfernt.
  - *Nach dem Scannen:* „Eintrag öffnen“ (Formular des Eintrags oder eine
    Zielseite mit `?id=…`; bei mehreren Treffern wird die Liste danach
    gefiltert) oder „Neuen Eintrag anlegen, Code vorbelegt“.
  - *Zielseite:* Sie bekommt neben `?id=…` auch den gescannten Code als `code=…`.
    Eine Liste mit der Bedingung `Teile-ID = {code}` zeigt dann alles zu diesem Teil.
    Mit „Zielseite auch öffnen, wenn nichts gefunden wurde“ öffnet sie sich auch
    bei einem unbekannten Code, dann nur mit `code=…`.
  - *Unbekannten Code neu anlegen:* Gibt es bei „Eintrag öffnen“ keinen Treffer, erscheint das
    Formular für einen neuen Eintrag mit dem Code.
  - *Weitere Vorbelegung:* z. B. `datum=heute; schicht=aktuelle-schicht`. Es gelten
    die Wörter der Vorbelegung (siehe [Tabellen und Felder](#tabellen-und-felder)).
  - Rechte wie sonst auch: Wer die Tabelle nicht lesen darf, kann nicht
    scannen; Anlegen und Ändern prüfen die Formulare.
- **Feldtyp „Foto“:** Siehe [Tabellen und Felder](#tabellen-und-felder). Fotos
  liegen wie Bilder aus formatiertem Text in der Datenbank. Sehen kann sie, wer
  die App benutzen darf. Über API und Skripte lässt sich ein Foto als
  `data:image/jpeg;base64,…` übergeben.
- **Beispiele:** die Werks-Apps „Fehlerteile & Sperrung“, „Stunden-Tafel“ und
  „Fahrzeug-Tagescheck“ (`python manage.py beispiel_werk`).

<img src="bilder/shopfloor-handy.png" alt="Shopfloor-Seite am Handy: Teil scannen und Fehlerteil melden" width="320">

![Fehlerteile entscheiden: Kennzahlen und Einträge nach Status](bilder/shopfloor-entscheiden.png)

### Schicht und Arbeitsplatz

**Schichtmodell.** Verwalter tragen unter `/admin/` → Einstellungen → „Schichtmodell“ je Zeile
eine Schicht ein. Ohne Eintrag gilt:

```
Früh=06:00-14:00
Spät=14:00-22:00
Nacht=22:00-06:00
```

Das Modell gilt für alle Apps und jeden Tag gleich. Lücken sind erlaubt (dann läuft keine Schicht),
Überlappungen nicht. Der **Schichttag** ist der Tag, an dem die Schicht beginnt: Was die
Nachtschicht um 02:00 Uhr erfasst, gehört zum Vortag.

**Baustein „Arbeitsplatz“.** Er zeigt „Dieser Platz: Linie … · Station …“ und lässt beides
auswählen, einmal beim Einrichten des Linien-PCs. Die Auswahlwerte kommen aus einem Feld deiner App
(Auswahlfeld oder Verweis, z. B. „Linie“ in der Tabelle „Meldungen“). Der Platz ist **im Browser**
gemerkt, nicht bei der Person: Er gilt für jede Schicht an diesem Gerät und in allen Apps. Gekoppelte
Geräte bringen ihren Platz mit; dort zeigt der Baustein ihn nur an.

**Zusammen** heißt das: Felder mit der Vorbelegung `meine-linie` und `aktuelle-schicht` füllen sich
selbst, und eine Liste mit `Linie = meine-linie` zeigt an jeder Linie nur deren Einträge, mit
einer einzigen Seite für alle Linien. Der Platz ist eine Arbeitshilfe, kein Zugriffsschutz: Wer die
Tabelle lesen darf, kann den Platz umstellen.

### Tafeln: Bildschirme in der Halle

Eine **Tafel** ist ein Bildschirm an der Linie, der Seiten zeigt, ohne dass sich
jemand anmeldet: im Vollbild, reihum, nur zum Ansehen. Die Seiten müssen dafür
nicht öffentlich sein und sollten es auch nicht. Das ganze Prinzip mit Bildern, Fehlersuche und
Prüfliste für den ersten Bildschirm: [Tafeln](TAFELN.md).

1. **Gerät anlegen:** Designer → **Geräte**, Name und Ort eintragen.
2. **Seiten freigeben:** Seiten anhaken, die Zahl bestimmt die Reihenfolge. Zur
   Auswahl stehen Seiten der Apps, die du bearbeiten darfst. Darunter steht, was
   auf der Tafel anders ist. „Seitenwechsel“: 5 bis 3600 Sekunden.
3. **Koppeln:** „Neuen Code erzeugen“, am Bildschirm `/tafel/` öffnen, Code
   eintippen. Der Code gilt 15 Minuten und einmal. Die Kopplung hält, bis du sie
   entziehst oder das Gerät über ein Jahr aus ist.

Die Tafel stellt die Schriftgröße so ein, dass die Seite möglichst ohne Scrollen
passt; längere Seiten blättert sie in Abschnitten durch. Baue Tafel-Seiten deshalb
knapp: wenige Kennzahlen, kurze Listen. Unten steht links das Baukasten-Logo mit App und Seite, rechts
Seitenzahl und Uhr. Der schmale Balken darüber füllt sich bis zum nächsten Seitenwechsel. Fällt das Netz aus, bleibt das letzte Bild stehen, darüber steht „Keine Verbindung
seit …“.

Was eine Tafel darf und was nicht:

- **Nur freigegebene Seiten** veröffentlichter Apps, nie Seiten „Nur
  Eigentümer der App“. Tabellen, die nur bestimmte Gruppen lesen dürfen, bleiben gesperrt.
- **Tabellen anderer Apps** mit ihren Fotos nur, wenn sie für die App der Seite
  [freigegeben](#stammdaten-für-mehrere-apps) sind. Namen hinter Verweisen erscheinen, wenn auch die
  Tabelle dahinter freigegeben ist.
- **Nichts ändern.** Buttons, Formulare und Filter fehlen. Python-Skripte der
  Seite laufen nur lesend und ohne `session`, JavaScript-Skripte gar nicht.
- **Externe Webseiten nur ansehen:** Eine Seite mit dem Baustein „Einbettung“ zeigt eine fremde
  Webseite, allein auf der Seite bildschirmfüllend (die eingestellte Höhe zählt dann nicht). Klicks und Tasten erreichen sie nicht, Anmeldungen gehen nicht. Den Host
  gibt der Betrieb über `EMBED_HOSTS` frei. Verbietet die Webseite das Einbetten, steht der Grund auf der Tafel:
  [Externe Webseiten zeigen](TAFELN.md#externe-webseiten-zeigen).
- **Keine Leistung einzelner Personen**, auch nicht über Namen in einer Liste. In
  der Halle lesen alle mit.

**Zugang entziehen** (oder „Aktiv“ aus) wirkt sofort; der Bildschirm merkt es in
höchstens 20 Sekunden. Verwalten dürfen ein Gerät, wer es angelegt hat, und
Verwalter. Wer eine App bearbeitet, sieht unter „Geräte“ auch fremde Tafeln, die
ihre Seiten zeigen, und kann die Freigabe zurücknehmen. Kopplung, Entzug und
Freigaben stehen im [Änderungsprotokoll](#änderungsprotokoll).

**Tafel-Modus für Angemeldete:** Unter jeder Seite steht „Tafel-Modus“ (oder
`?ansicht=tafel` an die Adresse hängen): dieselbe Seite im Vollbild ohne Kopf- und
Fußzeile, mit deinen Rechten und bedienbar. Zurück mit „Tafel-Modus verlassen“ oder `Esc`.

### Wer eine Seite sieht

Oben im Seiten-Designer steht **„Sichtbar für: alle“**. Ein Klick öffnet die
Liste der Gruppen. Ist nichts angehakt, sehen alle die Seite, die die App
benutzen dürfen. Sind Gruppen angehakt, sehen sie nur deren Mitglieder, z. B.
die Seite „Kosten“ nur die Gruppe „Controlling“.

- Für alle anderen fehlt die Seite im Menü, in Seitenlinks und bei den
  Widgets der Startseite; ein direkter Aufruf wird abgelehnt (Fehler 403). Ist die
  erste Seite gesperrt, öffnet die App mit der ersten Seite, die man sehen darf.
- Wer abgelehnt wird, sieht die Seite „Dafür fehlt dir die Berechtigung“. Sie
  nennt die App und wer sie betreut, und führt zurück zur App (wenn man sie
  benutzen darf) oder zur Startseite.
- Eigentümerin, Mitbearbeiter und Verwalter sehen immer alle Seiten, außer
  denen „Nur Eigentümer der App“ (siehe unten).
- Eine öffentliche Seite („Ohne Anmeldung erreichbar“) sieht jeder; die
  Gruppen spielen dann keine Rolle.
- **Nur Eigentümer der App:** Ganz oben in der Liste steht dieser Haken, z. B.
  für eine Prüf- oder Verwaltungsseite. Dann sehen die Seite nur die
  Eigentümerin der App und Verwalter, auch Mitbearbeiter nicht. Die Gruppen
  gelten dann nicht, und die Seite ist nie ohne Anmeldung erreichbar. Für alle
  anderen gilt dasselbe wie oben (fehlt im Menü, Aufruf mit Fehler 403); auch im
  Designer öffnen Mitbearbeiter die Seite nicht, sie steht dort mit 🔒 und
  „nur Eigentümer“. Den Haken setzen und entfernen nur Eigentümerin und
  Verwalter, auch beim Einspielen einer Version oder Datei. In der Textform
  heißt er `nur-eigentümer: ja`.
- **Wichtig:** Das schützt die Seite, nicht die Daten. Wer die App benutzen
  darf, erreicht ihre Tabellen weiter über andere Seiten und den Export. Die
  Daten selbst schützen die [Tabellenrechte](#wer-eine-tabelle-liest-und-ändert).

### Wer eine Tabelle liest und ändert

In den Einstellungen einer Tabelle (Designer → Tabelle) stehen zwei Listen mit
Gruppen:

- **Lesen dürfen:** Wer Einträge sehen darf, in Listen, Kennzahlen, Diagrammen,
  Kalendern und allen anderen Bausteinen, im Bearbeiten-Formular und im
  CSV-Export. Alle anderen sehen statt des Bausteins den Hinweis „Für die
  Tabelle … fehlt dir die Berechtigung“; Export und Bearbeiten werden
  abgelehnt (Fehler 403).
- **Ändern dürfen:** Wer Einträge anlegen, bearbeiten und löschen darf (dazu
  kommen wie bisher die Schalter „Anlegen erlaubt“ usw.). Wer nur lesen darf,
  sieht keine Knöpfe zum Anlegen, Bearbeiten und Löschen.

Ist nichts angehakt, gilt es für alle, die die App benutzen dürfen.
Bearbeiter der App dürfen immer alles.

- **Anlegen ohne Lesen:** Ein Formular braucht nur das Recht zum Ändern. So
  schickt jeder eine Meldung ab, lesen darf sie nur z. B. das Controlling.
  Bestehende Einträge bearbeiten oder löschen braucht beide Rechte.
- **Gäste** auf öffentlichen Seiten gehören zu keiner Gruppe: Eingeschränkte
  Tabellen sehen sie nicht, Formulare gehen nur, wenn „Ändern dürfen“ leer ist.
- **JavaScript-Skripte** laufen mit den Rechten der angemeldeten Person und
  halten sich an die Tabellenrechte.
- **Nicht eingeschränkt** sind Python-Skripte, gespeicherte SQL-Abfragen und
  API-Schlüssel. Sie legen Bearbeiter an, und sie laufen mit deren Rechten.
  Eine Abfrage, die eine geschützte Tabelle liest, gehört deshalb auf eine
  Seite, die nur die richtigen Gruppen sehen.
- Verweise auf einen Eintrag einer geschützten Tabelle zeigen weiter dessen
  Namen an.

### Stammdaten für mehrere Apps

Linien, Anlagen oder Stationen pflegst du einmal und nutzt sie in anderen Apps,
auch für eine Kennzahl auf einer Tafel.

1. **Freigeben:** In der App, der die Tabelle gehört, Designer → Tabelle → „Für
   andere Apps freigeben (nur lesen)“ die Apps anhaken. Zur Wahl stehen Apps, die
   du selbst bearbeiten darfst.
2. **Nutzen:** In der anderen App steht die Tabelle bei Bausteinen und beim Feldtyp
   „Verweis auf Tabelle“ als „App › Tabelle“ zur Auswahl. In Skripten heißt sie
   `app.table("werk:linien")` (App und Tabelle mit ihren Kurznamen).

Was gilt:

- Die andere App **liest nur**. Anlegen, Ändern, Löschen, Import und CSV-Export
  gehen nur in der App, der die Tabelle gehört. API und MCP der anderen App
  geben sie nicht aus.
- Wer die andere App benutzen darf, sieht die Einträge dort, auch ohne Zugang zur
  ersten App. „Lesen dürfen“ der Tabelle gilt weiter. Gäste öffentlicher Seiten
  sehen sie nie.
- Zeigt die Tabelle selbst auf eine weitere Tabelle, erscheint deren Name nur,
  wenn auch sie freigegeben ist, sonst „#12“.
- **Freigabe entzogen oder App gelöscht:** Bausteine zeigen einen Hinweis,
  Verweise behalten ihren Wert und zeigen „#12“ statt des Namens. Unter „Genutzt
  von“ steht vorher, welche Apps betroffen sind.
- Freigaben stehen nicht in Versionen und Dateien. Eine duplizierte oder
  importierte App braucht eine eigene Freigabe; bis dahin nennt eine Warnung, was
  leer bleibt. Danach stimmen die Verweise von selbst wieder.

### Öffentliche Seiten

Oben im Seiten-Designer macht der Haken **„Ohne Anmeldung erreichbar“** eine
Seite öffentlich: Jeder mit dem Link kann sie öffnen, auch ohne Konto und ohne
Rechte an der App. Damit baust du Anmeldeformulare, Umfragen oder Einwilligungen
für Externe. In der Seitenliste der App steht dann „öffentlich“.

Was Gäste dürfen und was nicht:

- **Nur diese Seite.** Alle anderen Seiten der App führen zur Anmeldung; das
  Menü zeigt Gästen nur öffentliche Seiten.
- **Formulare** auf der Seite dürfen sie absenden: Der Eintrag landet in der
  Tabelle des Formulars (wenn „Anlegen erlaubt“ an ist). Bearbeiten, Löschen
  und CSV-Export bleiben angemeldeten Personen vorbehalten.
- **Skript-Buttons** auf der Seite dürfen sie auslösen. Skripte bekommen für
  Gäste `user = None`; prüfe Eingaben im Skript selbst. JavaScript-Skripte
  funktionieren für Gäste nicht.
- **Achtung bei Daten:** Listen, Karten, Kennzahlen, Diagramme und Abfragen auf
  einer öffentlichen Seite zeigen ihre Daten allen. Der Designer warnt, sobald
  der Haken gesetzt ist.
- Die App muss veröffentlicht sein. Je Adresse sind höchstens 120 Anfragen pro
  Minute möglich (`PUBLIC_RATE`).

**Eingaben für Skripte.** Der Baustein **Eingabefeld** (Gruppe „Skripte“) hat
einen Namen, z. B. `vorname`. Klickt jemand einen Skript-Button derselben Seite,
gehen alle Eingabefelder mit; das Skript liest sie als `params["vorname"]`.
Pflichtfelder prüft schon der Browser. Werte aus der Adresse (`?vorname=Ada`)
füllen das Feld vor.

**Wiedererkennen ohne Konto.** Skripte haben `session`, einen Merkzettel je
Besucher und App, der über Seitenaufrufe erhalten bleibt (Sitzungs-Cookie, auch
für Gäste). Ein Button-Skript merkt sich z. B. `session["antwort"] = neu["id"]`,
das Seitenskript zeigt dann beim Neuladen die gespeicherte Antwort und blendet
Eingaben aus. So entstehen keine doppelten Einträge durch zweimal Klicken. Der
Merkzettel gilt nur in diesem Browser.

**Geheime Links.** Für Seiten wie „Gast“ der Beispiel-App, die nur mit einem
bestimmten Link funktionieren sollen: Im Skript mit `token()` einen
Zufallscode erzeugen, im Eintrag speichern, als `?code=…` an den Link hängen
und auf der Seite mit `app.table("…").first(gast_code=params["code"])`
prüfen.

### Bausteine

| Gruppe | Baustein | Zweck |
|---|---|---|
| Inhalt | Überschrift | Titel in drei Größen, optional mit Unterzeile |
| | Text | Absatz mit Zeilenumbrüchen |
| | Hinweis | farbiger Kasten: Information, Erfolg, Warnung, Wichtig |
| | Bild | Bild von einer https-Adresse oder aus `/static/` |
| | Begrüßung | „Hallo <Name>“ mit Datum |
| | Aufklappbereich | Überschrift, die beim Klick einen Text aufklappt, z. B. für Fragen und Antworten |
| Daten | Liste | Tabelle mit Suche, Blättern, Anlegen, Bearbeiten, Löschen; optional nach einem Feld sortiert (z. B. höchste zuerst), mit ausgewählten Spalten in eigener Reihenfolge und mit einer Seite, die ein Eintrag öffnet (`?id=…&code=<Name>`). Neben „Neu“ steht „CSV-Import“ |
| | Karten | dieselben Einträge als Karten, auch mit Sortierung und Zielseite; das erste Feld ist die Überschrift, dazu bis zu vier weitere Felder „in Listen“ und das erste Foto |
| | Formular | neuen Eintrag direkt auf der Seite erfassen |
| | CSV-Export | Einträge einer Tabelle mit allen Feldern herunterladen; ein Filter der Seite gilt mit |
| | CSV-Import | Einträge aus einer CSV-Datei in die Tabelle laden, mit Vorschau, siehe [unten](#csv-import) |
| | Suchbox | Schnellsuche über ein Feld, optional mit Sprung auf eine Zielseite; filtert dort wie die Filterleiste |
| | Scannen | Code mit dem Handscanner oder der Handy-Kamera erfassen, dann den Eintrag öffnen oder einen neuen mit dem Code anlegen, siehe [Shopfloor](#shopfloor-scannen-fotos-große-darstellung) |
| | Arbeitsplatz | Linie und Station dieses Geräts anzeigen und einstellen, siehe [Schicht und Arbeitsplatz](#schicht-und-arbeitsplatz) |
| | Detailansicht | alle Felder eines einzelnen Eintrags (`?id=…`), auch die in Listen und Formular ausgeblendeten, z. B. als Zielseite einer Liste; lange Texte über die ganze Breite mit ihren Zeilenumbrüchen |
| | Unterliste | Einträge einer anderen Tabelle, die auf den aktuellen Eintrag verweisen (`?id=…`) |
| | Filterleiste | bis zu vier Felder zum Filtern; gilt für alle Bausteine derselben Tabelle auf der Seite, siehe [Filtern](#filtern) |
| | Schieberegler | ein Regler je Eintrag, der ein Zahlenfeld direkt ändert (z. B. Fortschritt in %), mit Bereich und Schrittweite |
| | Berichte-Feed | Einträge mit formatiertem Text als Zeitleiste, neueste zuerst, mit Schnellfilter nach Quelle (z. B. Agent), siehe [Berichte aus n8n, Teams und Copilot](#berichte-aus-n8n-teams-und-copilot) |
| Planung | Einsatzplanung | Einträge (z. B. Mitarbeitende) per Drag-and-drop Zielen (z. B. Schichten) zuordnen, je Tag; mit Kapazität, Gruppen mit Priorität und Rückfragen, siehe [Planen mit Drag-and-drop](#planen-mit-drag-and-drop) |
| | Wochenübersicht | Belegung und Kapazität je Ziel und Tag einer Woche, farbig nach offen, voll, überplant; Klick öffnet die Tagesplanung |
| | Kanban-Board | Einträge per Drag-and-drop zwischen den Werten eines Auswahlfelds (z. B. Status) verschieben, optional mit Höchstzahl je Spalte |
| | Kalender | Monatsansicht nach einem Datumsfeld, optional mit Enddatum (mehrtägig) und Farbe nach Auswahlfeld; „+“ legt einen Eintrag für den Tag an |
| | Checkliste | Ja/Nein-Feld per Häkchen setzen, mit Fortschritt; Erledigte optional ausblenden |
| | Zeitstrahl | Einträge als Balken zwischen Start- und Enddatum über vier Wochen (Gantt), optional gruppiert und farbig |
| | Status-Leiste | Fortschritts- und Freigabeschritte eines Eintrags (`?id=…`) nach einem Auswahlfeld; ein Klick auf einen Schritt setzt den Wert, wenn du ändern darfst |
| Auswertung | Kennzahl | Anzahl, Summe, Durchschnitt oder „Tage seit dem letzten / bis zum nächsten Datum“, optional mit Einheit, Ampel (gelb/rot ab, „Was ist schlecht?“) und Vergleich mit dem Vorzeitraum (z. B. diese gegen letzte Woche, mit Trendpfeil). Mit Vergleich zählt auch die Zahl selbst nur die eingestellten letzten Tage |
| | Fortschritt | Wert im Verhältnis zu einem Zielwert |
| | Balkendiagramm | Anzahl, Summe oder Durchschnitt je Wert eines Feldes, als Rangliste oder in der Reihenfolge der Auswahlwerte (z. B. Stunden einer Schicht); optional mit Vergleichswert je Balken (Marke, z. B. Soll) oder als Pareto mit kumuliertem Anteil. Zeigt die 12 größten Werte, in Reihenfolge der Auswahlwerte bis zu 24 |
| | Kreisdiagramm | Anteile der fünf häufigsten Werte, Rest als „Sonstige“ |
| | Kreuztabelle | Pivot-Auswertung: Anzahl, Summe oder Durchschnitt nach Zeilen- und Spaltenfeld |
| | Verlauf | Einträge pro Monat, nach einem Datumsfeld oder dem Erfassungsdatum |
| | Liniendiagramm | Anzahl, Summe oder Durchschnitt je Tag, Woche oder Monat als Linie, optional mit Konfidenzband (±1σ), Schwellenwert und Anomalie-Markierung; mit oberer und unterer Grenze eine Regelkarte (OEG/UEG), Punkte außerhalb werden rot |
| | Streudiagramm | X/Y-Zahlenfelder (oder Live-Abfrage) mit Bubble-Größe, Farbgruppen, Trendlinie, Pearson-r und Bestimmtheitsmaß R² |
| | Boxplot & Verteilung | Median, Quartile (Q1, Q3), Mittelwert, Whisker und 1,5 × IQR-Ausreißer, optional gruppiert |
| | Heatmap & Korrelation | Pearson-Korrelationsmatrix über alle Zahlenfelder oder farbcodierte Kreuztabelle |
| | Histogramm & Drift | Häufigkeitsverteilung in 3–20 Intervallen (Bins) mit optionalem Gruppenvergleich und **Population Stability Index (PSI)** zur Drift-Erkennung |
| | Spec-Chart (Vega-Lite) | Balken, Linie, Fläche oder Punkte aus Tabelle oder Live-Abfrage. Der „Diagramm-Assistent“ stellt Diagrammart, Achsen und Berechnung (auch Median, Minimum, Maximum) per Auswahl ein; darunter lässt sich die JSON-Beschreibung (`mark`, `encoding`) von Hand ändern |
| Navigation | Button | öffnet eine Seite oder einen Link, oder führt ein Skript oder eine Python-Aktion aus |
| | Seitenkacheln | Kacheln zu allen Seiten der App |
| Layout | Trennlinie, Abstand | gliedern die Seite |
| Anbindung | Web-Request | ruft JSON von einer freigegebenen Adresse ab und zeigt es |
| | KI-Chat | Chatfenster mit einem KI-Modell (LiteLLM, Model Farm …), das mit den Rechten der Person in den Tabellen der App nachsehen und Einträge zum Speichern vorschlagen kann, siehe [KI-Chat](#ki-chat) |
| | Datenbank-Abfrage | Live-Daten aus einer Datenquelle, siehe [unten](#daten-aus-datenbanken-und-databricks) |
| | Einbettung | Dashboard oder Seite eines anderen Systems (Power BI, Grafana …) im iframe, nur von Hosts aus `EMBED_HOSTS`; Plugins bringen weitere Anbieter mit. Auf Tafeln [nur zum Ansehen](TAFELN.md#externe-webseiten-zeigen) |
| | Tableau-Ansicht | bettet ein Dashboard von eurem Tableau-Server oder Tableau Cloud ein, optional mit Filtern aus der Adresse (siehe [Tableau](#tableau)) |
| Skripte | Ausgabe | zeigt Werte, Text oder Tabellen, die ein Skript setzt |
| | Eingabefeld | Text, E-Mail, Zahl, langer Text, Schieberegler, Datum, Auswahl oder Ja/Nein, den ein Skript-Button mitschickt (`params["…"]`; Ja/Nein als `"1"` oder leer) |
| Eigene Bausteine | siehe unten | |

**Werte ablesen:** Zeigst du mit der Maus auf einen Balken, ein Kreissegment, einen Punkt oder
eine Zelle eines Diagramms, erscheint ein Kästchen mit Beschriftung und genauem Wert (mit Einheit,
falls eingestellt). Auf Tablet und Handy genügt Tippen, Tippen daneben schließt es. Mit der
Tastatur führt Tab auf das Diagramm, die Pfeiltasten wandern durch die Werte, Esc schließt.

![Liniendiagramm mit Kästchen für Datum und Wert](bilder/tooltip-linie-hell.png)

**Viele Einträge:** Manche Bausteine zeigen nur einen Teil einer großen Tabelle, meist ohne Hinweis.
Checkliste, Schieberegler und Zeitstrahl nehmen die 200 ältesten passenden Einträge, das Kanban-Board
die 500 ältesten, Kalender und Kreuztabelle die 2.000 ältesten. Neue Einträge fehlen dann. Grenze
solche Bausteine mit einer Bedingung ein, zum Beispiel `Status != Erledigt` (siehe [Filtern](#filtern)).
Streudiagramm und Spec-Chart rechnen mit den 500 neuesten Einträgen, Boxplot, Heatmap und Histogramm
mit den 1.000 neuesten.

#### CSV-Import

- **Datei:** UTF-8 (in Excel „CSV UTF-8“), Trennzeichen Semikolon, Komma oder Tabulator, erste Zeile
  mit den Spaltennamen, höchstens 2 MB und 2.000 Zeilen.
- **Zuordnen:** Spalten, die wie ein Feld heißen (Bezeichnung oder Kurzname), sind schon zugeordnet.
  Alles auf „— ignorieren —“ bleibt draußen.
- **Werte:** Datum als `2026-12-24` oder `24.12.2026`, Kommazahlen mit Komma oder Punkt, auch mit
  Tausendertrennung (`1.234,50` oder `1,234.50`). Ein einzelner Punkt gilt als Komma: `1.234` ist 1,234. Ja/Nein als `ja`/`nein` oder `1`/`0`, Verweise mit Name oder Nummer des Eintrags,
  Personen mit dem Benutzernamen.
- **Immer neue Einträge:** Der Import ändert keine vorhandenen. Dieselbe Datei zweimal geladen ergibt
  alles doppelt.
- **Fehler:** Eine fehlerhafte Zeile bricht den ganzen Import ab, außer du setzt den Haken „Fehlerhafte
  Zeilen überspringen“.
- **Danach:** Formeln werden berechnet. Skripte „nach dem Speichern“ und Webhooks laufen beim Import nicht.

Ein CSV-Export ist keine Sicherung und lässt sich nicht immer wieder einlesen: Personen stehen dort
mit Anzeigenamen, das Datum bei englischer Oberfläche als `12/24/2026`, formatierter Text gekürzt und Fotos nur als „📷 Foto“.

### Filtern

Die **Filterleiste** zeigt für bis zu vier Felder einer Tabelle je ein
Eingabefeld: Auswahl- und Verweisfelder als Liste, Ja/Nein als Ja/Nein, Datum als
Zeitraum von–bis, Text als „enthält“. Eine Änderung filtert sofort. Der Filter
steht in der Adresse, z. B. `?aufgaben.status=Offen&aufgaben.faellig.von=2026-11-01`,
lässt sich also als Link weitergeben. Er gilt für **alle** Bausteine derselben
Tabelle auf der Seite: Liste, Karten, Kennzahl, Fortschritt, Diagramme, Verlauf,
Liniendiagramm, Kreuztabelle, Kanban-Board, Kalender, Zeitstrahl, Checkliste, Schieberegler,
Unterliste, Berichte-Feed und CSV-Export. Andere Parameter der Adresse bleiben beim Filtern erhalten.

**Filtern per Klick:** Ein Klick auf einen Balken, einen Eintrag in der Legende von Kreis- oder
Streudiagramm, eine Gruppe im Boxplot oder eine Zeile der Heatmap setzt denselben Filter für die ganze
Seite. Ein zweiter Klick nimmt ihn zurück.

**Feste Bedingung je Baustein:** Liste, Karten, Kennzahl, Fortschritt, die Diagramme (außer
Spec-Chart), Kreuztabelle, Kanban-Board, Kalender, Zeitstrahl, Checkliste, Schieberegler und
Berichte-Feed haben die Einstellung **„Nur Einträge, für die gilt“**. Eine Bedingung je Zeile, alle
müssen zutreffen. Erlaubt sind bis zu 50 Zeilen; bei mehr zeigt der Baustein eine
Fehlermeldung statt Daten:

```
Status != Erledigt
Fällig < heute
```

Felder per Bezeichnung oder Kurzname; Vergleiche `=`, `!=`, `<`, `<=`, `>`, `>=`,
`enthält`, `ist leer`, `ist nicht leer`. `=` und `!=` nehmen mehrere Werte mit Komma
(`Status = Offen, In Arbeit`). Rechts darf auch ein anderes Feld stehen
(`Bestand < Mindestbestand`). Datumswörter: `heute`, `wochenanfang`, `monatsanfang`,
`quartalsanfang`, `jahresanfang`, jeweils mit `+N`/`-N` Tagen (`heute+7`). Ja/Nein-Felder
mit `ja`/`nein`. Die Bedingung gilt nur für ihren Baustein, die Filterleiste kommt
noch dazu. So zeigt dieselbe Seite „Offen“, „Überfällig“ und „Fällig in 7 Tagen“
ohne ein Skript.

Dazu kommen Schicht, Platz und Adresse:

| Bedingung | zeigt |
|---|---|
| `Datum >= schichtbeginn` | ab dem Schichttag der laufenden Schicht (in einer Lücke: der letzten); auch `schichtbeginn-1` |
| `Schicht = aktuelle-schicht` | die laufende Schicht |
| `Linie = meine-linie`, `Station = meine-station` | den [Platz](#schicht-und-arbeitsplatz) dieses Geräts |
| `Teile-ID (DMC) = {code}` | den Parameter `?code=…` aus der Adresse der Seite |

`aktuelle-schicht`, `meine-linie` und `meine-station` gibt es für Text, Auswahl und Verweis; bei
Verweisen zählt der Name (erstes Feld) des Eintrags. Bei einem Verweis ist `{id}` die Nummer des
Eintrags, jeder andere Parameter sein Name. Fehlt ein solcher Wert, trifft die Zeile auf nichts zu, auch
bei `!=`; ist kein Platz eingestellt, sagt der Baustein, wo man das tut. Was in der Adresse steht,
wird nur verglichen, nie als Bedingung gelesen. Ein Zugriffsschutz ist das nicht: Die Adresse kann jeder ändern.

Ein **„Neu“-Link kann Felder vorbelegen**: `…/t/<tabelle>/neu/?faellig=2026-12-24`
füllt das Feld „faellig“ im Formular vor (so arbeitet das „+“ im Kalender). Ein Baustein
„Formular“ übernimmt genauso `?feld=wert` aus der Adresse seiner Seite.

### Planen mit Drag-and-drop

Die Bausteine der Gruppe **Planung** arbeiten mit Tabellen, die du selbst
anlegst. Im Beispiel „Personaleinsatz“ (`python manage.py beispiel_einsatzplanung`):

| Rolle | Beispiel | braucht |
|---|---|---|
| Quelle: wer wird eingeplant | Mitarbeitende | ein Namensfeld; optional Zusatzinfo und ein Ja/Nein-Feld „Aktiv“ |
| Ziel: wohin | Schichten (Früh, Spät, Nacht je Linie) | ein Zahlenfeld für die Kapazität; optional einen Verweis auf eine Gruppe |
| Gruppe mit Priorität | Linien | ein Zahlenfeld „Priorität“ (1 = am wichtigsten) |
| Zuordnung | Einsätze | Verweis auf die Quelle, Verweis auf das Ziel, optional ein Datum |

Mit Datum plant die **Einsatzplanung** je Tag (Blättern oben rechts, Adresse
`?datum=2026-11-19`); die Ziele sind dann Vorlagen, die jeden Tag gelten. Ohne
Datum gilt die Zuordnung dauerhaft, etwa „wer gehört zu welchem Team“.

- **Einplanen:** Eintrag aus der linken Liste auf ein Ziel ziehen. Ohne Maus
  (Handy, Tastatur): Eintrag antippen oder mit Enter wählen, dann „Hier einplanen“.
- **Verschieben:** einen eingeplanten Namen auf ein anderes Ziel ziehen.
- **Entfernen:** × am Namen oder den Namen zurück in die linke Liste ziehen.
- **Rückfragen** im Dialog, einstellbar am Baustein:
  - Das Ziel ist schon voll. „Wenn ein Ziel schon voll ist“: *Nachfragen*
    (Standard), *Verhindern* oder *Erlauben*.
  - Die Person ist am selben Tag schon an anderer Stelle eingeplant.
  - Eine Gruppe mit höherer Priorität hat noch offene Plätze.

  Zweimal in dasselbe Ziel einplanen geht nie.

Gruppen erscheinen nach Priorität sortiert (Priorität 1 oben). Die Felder für
Kapazität, Gruppe und Priorität wählst du im Seiten-Designer; für die Priorität
bietet er die Felder der Tabelle an, auf die das Gruppenfeld verweist.

Die **Wochenübersicht** nutzt dieselben Einstellungen und zeigt je Ziel und Tag
„eingeplant / Kapazität“: rot unbesetzt oder überplant, gelb teilweise, grün voll.
Unten stehen die Summen je Tag, oben Auslastung, offene und überplante Plätze.
Mit „Klick auf eine Zelle öffnet diese Seite“ führt ein Klick zur Tagesplanung.

Das **Kanban-Board** zeigt Einträge in Spalten nach den Werten eines
Auswahlfelds. Verschieben ändert den Wert. Mit „Höchstens Karten je Spalte“ fragt
der Baukasten nach, wenn eine Spalte voll ist.

Gespeichert wird mit den Rechten der Person: Ist in der Zuordnungs-Tabelle
Anlegen, Bearbeiten oder Löschen abgeschaltet, geht auch das Einplanen,
Verschieben oder Entfernen nicht. Alles steht im [Änderungsprotokoll](#änderungsprotokoll).
In der Vorschau des Designers sind die Bausteine nur zum Ansehen.

### Eigene Bausteine

Wenn die mitgelieferten Bausteine nicht reichen, gibt es zwei Wege ohne
Programmierung. Beide findest du unter **Designer → Eigene Bausteine**; die
Ergebnisse stehen im Seiten-Designer aller Apps.

**Vorlagen** sind fertig eingestellte Standard-Bausteine. Stelle im
Seiten-Designer einen Baustein ein, trage rechts unter „Wiederverwenden“ einen
Namen ein und klicke „Als Vorlage speichern“. Die Vorlage erscheint links unter
„Vorlagen“. Beim Einfügen entsteht eine unabhängige Kopie: Spätere Änderungen
an einer Seite ändern die Vorlage nicht, und umgekehrt. In einer anderen App wählst du Tabelle
und Felder neu.

**HTML-Bausteine** bestehen aus eigenem HTML und aus Einstellungen, die du
selbst festlegst:

- *Einstellungen:* eine pro Zeile im Format `Bezeichnung = Standardwert` (optional
  mit Typ: `Bezeichnung : number = 5`, `checkbox`, `textarea` oder `select(a, b)`)
  oder als JSON-Liste. Jede Einstellung wird im Seiten-Designer zu einem Eingabefeld.
- *HTML:* Wo `{{ bezeichnung }}` steht, erscheint später der eingestellte Wert.
  Der Platzhalter ist die Bezeichnung in Kleinbuchstaben, Leerzeichen werden
  zu Unterstrichen (`Ansprech Partner` → `{{ ansprech_partner }}`). Im Editor
  lassen sich Platzhalter per Klick einfügen, Start-Vorlagen übernehmen und die
  Live-Vorschau samt Hinweisen zur Sicherheitsbereinigung direkt prüfen.
- *Immer verfügbar:* `{{ nutzer }}` (angemeldete Person), `{{ app }}` (Name
  der App), `{{ datum }}` (heutiges Datum).

Anders als eine Vorlage bleibt ein HTML-Baustein verbunden: Änderst du sein HTML, ändern sich alle
Seiten, auf denen er steht. Löschst du ihn, zeigen diese Seiten ihn nicht mehr.

Beispiel:

```
Einstellungen:
  Titel = Wartung
  Text = Am Freitag ist das System ab 16 Uhr nicht erreichbar.

HTML:
  <div class="card">
    <h3>{{ titel }}</h3>
    <p>{{ text }}</p>
  </div>
```

Aus Sicherheitsgründen wird das HTML beim Speichern und bei jeder Anzeige
bereinigt. Erlaubt sind übliche Tags (`div`, `span`, `p`, `h1`–`h4`, `strong`,
`em`, `ul`, `ol`, `li`, `a`, `img`, `table` und verwandte) mit den Attributen
`class`, `title`, `style`, bei Links `href`, bei Bildern `src` und `alt`.
Entfernt werden Skripte, Ereignis-Attribute wie `onclick`, eingebettete
Fremdinhalte (`iframe`) sowie Adressen, die nicht mit `https://`, `/`,
`mailto:` oder `#` beginnen. Eingetragene Werte werden immer als Text
eingesetzt, nie als HTML.

Die Klassen der Oberfläche kannst du mitverwenden, zum Beispiel `card`, `btn`,
`btn-secondary`, `muted`, `small`, `badge`, `notice`.

Wer mehr braucht (Daten abfragen, rechnen), schreibt einen Baustein in Python,
siehe [Erweiterungen](#erweiterungen-in-python).

### Veröffentlichen und freigeben

In den Einstellungen der App:

- **Veröffentlicht:** Erst mit Haken sehen Nutzer die App. Vorher ist sie ein
  Entwurf und nur für Designer sichtbar.
- **Gruppen:** Ohne Auswahl dürfen alle angemeldeten Nutzer die App verwenden.
  Mit Auswahl nur Mitglieder dieser Gruppen. Mit Keycloak kommen die Gruppen
  von dort; [Teams](#teams) pflegt ihr selbst im Baukasten und wählt sie hier genauso aus.

### Eigentümer und Mitbearbeiter

Wer eine App anlegt, ist ihre **Eigentümerin** bzw. ihr **Eigentümer**. Im Designer der
App, Abschnitt „Mitbearbeiter“:

- Die Eigentümerin lädt Designer ein oder fügt eine ganze Gruppe hinzu. Zum Einladen ins
  Feld zwei Buchstaben von Name, Benutzername oder E-Mail tippen und die Person aus der
  Liste wählen; den Benutzernamen direkt eintippen geht weiterhin. Die Liste zeigt nur
  Personen, die sich einladen lassen (Designer-Recht, bei Automatisierungen zusätzlich
  Automatisierer), und nur Eigentümerin und Verwalter bekommen sie zu sehen
  (Bild unten). Mit
  Keycloak-Anmeldung gibt es ein Konto erst nach der ersten Anmeldung im Baukasten: Wer sich
  noch nie angemeldet hat, steht nicht in der Liste und muss sich zuerst einmal anmelden.
  Eingeladene brauchen das Designer-Recht; Gruppenmitglieder ohne dieses Recht
  können die App nicht bearbeiten.
- Mitbearbeiter dürfen die App ändern, bis auf Folgendes: Nur Eigentümer/in und Verwalter
  (Superuser) ändern die Liste der Mitbearbeiter, Schutzklasse und Data Owner, die KI-Modelle und
  den Haken „Nur Eigentümer der App“ an Seiten, leeren eine ganze Tabelle und löschen die App.
- Andere Designer sehen die App im Designer nicht. Benutzen dürfen sie sie wie alle
  anderen, sobald sie veröffentlicht und für ihre Gruppe freigegeben ist.
- Apps ohne Eigentümer/in (vor dieser Funktion angelegt, oder das Konto wurde gelöscht)
  bleiben für alle Designer offen, auch zum Löschen. Jeder Designer kann eine solche App
  mit „App übernehmen“ an sich nehmen; danach brauchen andere eine Einladung.
- Verwalter ändern die Eigentümerin unter `/admin/` → Apps.

![Mitbearbeiter einladen: Auswahlliste mit Suche](bilder/mitbearbeiter-auswahl.png)

### Teams

Gruppen aus Keycloak (oneIdm) ändert nur die IT, und der Baukasten übernimmt sie bei jeder
Anmeldung neu. Für feine Rechte in einer App gibt es deshalb **Teams**: Gruppen, deren
Mitglieder ihr selbst im Baukasten pflegt, ohne Antrag. Die Anmeldung lässt Teams stehen.

- **Anlegen:** Designer unter **Teams** (Designer-Startseite oder `/teams/`), mit Name und kurzer
  Beschreibung. Wer anlegt, ist **verantwortlich**. Den Namen einer Gruppe, die es schon gibt
  (auch aus Keycloak), kann ein Team nicht bekommen, ebenso wenig die Namen der Gruppen mit
  Sonderrolle („Baukasten-Designer“, „Automatisierer“, Standardgruppen wie „Viewer“).
- **Mitglieder pflegen:** die verantwortliche Person, ihre **Vertretung** und Verwalter. Zwei
  Buchstaben tippen und die Person aus der Liste wählen; wer sich noch nie angemeldet hat,
  erscheint erst nach der ersten Anmeldung.
- **Umbenennen, weitergeben, löschen:** nur die verantwortliche Person und Verwalter. Die
  Vertretung pflegt nur Mitglieder. Ist die verantwortliche Person gegangen, setzen Verwalter
  unter `/admin/` → Herkunft der Gruppen eine neue ein.
- **Verwenden:** Ein Team ist eine Gruppe wie jede andere. Ihr wählt es überall, wo Gruppen
  gewählt werden: Gruppen der App, „Sichtbar für“ einer Seite, Lese- und Schreibgruppen einer
  Tabelle, Mitbearbeiter-Gruppe, [Freigabe-Regeln](#checkliste-und-freigabe) eines Auswahlfelds.
  Die Team-Seite zeigt, wo das Team Rechte hat.
- **Löschen** geht erst, wenn das Team nirgends mehr eingetragen ist. Sonst wäre eine App, die
  nur für das Team freigegeben war, plötzlich für alle offen.
- **Protokoll:** Jede Änderung (Mitglied hinzugefügt oder entfernt, Verantwortliche gewechselt,
  umbenannt, gelöscht) steht als „Freigabe“ im Änderungsprotokoll; die letzten Einträge zeigt die
  Team-Seite, alle stehen unter `/admin/` → Änderungsprotokoll.
- **Gleicher Name in Keycloak:** Schickt Keycloak eine Gruppe, die genauso heißt wie ein Team,
  kommt die Person dadurch **nicht** ins Team. Ins Team kommt man nur über die Team-Seite.
- Im Profil steht bei jeder Gruppe, die ein Team ist, „Team“.

### Schutzklasse und Data Owner

Jede App hat eine **Schutzklasse** (SC1, SC2 oder SC3) und einen **Data Owner**: die Person aus dem
Fachbereich, die für die Daten und dafür, wer sie sieht, verantwortlich ist. Das kann die
Eigentümerin selbst sein. Beides steht im Designer der App in der Karte **Schutzklasse und Data
Owner**. Noch ohne Regeln: Die Schutzklasse wird festgehalten und angezeigt, sie sperrt nichts.
Was später je Klasse gilt, steht im [Rechtekonzept](RECHTE_UND_SCHUTZKLASSEN.md).

- **Neue Apps:** Beim Anlegen (Designer und Fenster „Neue App bauen“ auf der Startseite) ist die
  Schutzklasse Pflicht, vorausgewählt ist **SC2**.
- **Bestehende Apps** stehen auf SC1 und zeigen „Bitte einstufen“, bis jemand die Einstufung
  speichert. Importierte Apps übernehmen die Schutzklasse aus der Datei und zeigen ebenfalls
  „Bitte einstufen“; ein Duplikat übernimmt Einstufung und Data Owner des Originals.
- **Wirksame Schutzklasse:** das Maximum aus der Einstufung der App und den
  [Datenquellen](#daten-aus-datenbanken-und-databricks), die ihre Abfragen oder Skripte
  (`db.query("quelle", …)`) nutzen. Wer eine
  SC2-Quelle einbindet, macht die App damit zu SC2; die Karte zeigt, welche Quelle sie erhöht.
- **Wer ändert:** Eigentümerin und Verwalter (wie bei den Mitbearbeitern). Auf **SC3** stufen nur
  Verwalter (Superuser) ein, auch beim Anlegen. **Herunterstufen** geht nur mit Begründung; sie steht im
  Änderungsprotokoll.
- Versionen und Exporte enthalten die Schutzklasse, den Data Owner nicht. Eine Version
  wiederherstellen oder einen Stand einspielen ändert die Schutzklasse nicht.

### Übersetzungen

Eine App baust du in einer Sprache, der Quellsprache (Deutsch). Für jede weitere
Sprache der Oberfläche (zurzeit Englisch) trägst du Übersetzungen ein; wer oben
auf **EN** umschaltet, sieht dann auch die App auf Englisch.

1. Im Designer der App, Abschnitt „Übersetzungen“, auf **Übersetzungen
   bearbeiten** klicken.
2. Die Seite listet automatisch alle Texte der App: App-Name und Beschreibung,
   Tabellen, Feldnamen, Auswahlwerte, feste Prüfpunkte, Seitentitel und die Texte der Bausteine
   (Überschriften, Hinweise, Beschriftungen, Buttons). Daneben steht, wo der Text
   vorkommt.
3. Übersetzung eintragen, speichern. Leere Felder zeigen den Originaltext.
   „Nur fehlende Übersetzungen zeigen“ blendet Erledigtes aus.

Gut zu wissen:

- **Gleicher Text, gleiche Übersetzung.** Kommt „Status“ an drei Stellen vor,
  genügt eine Übersetzung.
- **Text geändert, Übersetzung weg.** Ändert jemand den Originaltext, fehlt die
  Übersetzung, bis sie neu eingetragen ist.
- **Daten bleiben, wie sie sind.** Ein Auswahlwert „Zustimmung“ steht so in der
  Datenbank, in der API, im CSV-Export und in Skripten; nur die Anzeige und das
  Formular zeigen „Consent“. Filter und Skripte funktionieren in jeder Sprache
  gleich.
- **Nicht übersetzt** werden erfasste Daten (z. B. der Titel einer
  Veranstaltung), Texte, die Skripte setzen (`ui.set`, `message`), eigene
  HTML-Bausteine und der Designer selbst. In Python-Skripten hilft
  `app.t("Text")`; `user["language"]` sagt, welche Sprache die Person gewählt
  hat.
- **Für Übersetzer ohne Designer-Zugang:** „Als CSV herunterladen“, in Excel die
  Spalte `en` ausfüllen, unter „CSV einlesen“ wieder hochladen. Übernommen
  werden nur ausgefüllte Zellen zu Texten, die es in der App gibt.
- **Von einer KI eintragen lassen:** Mit einem [KI-Zugang](#apps-mit-ki-bauen-mcp-für-den-designer)
  übersetzt z. B. Claude Code eine App oder alle deine Apps in einem Rutsch. Auftrag etwa: „Trag bei allen
  meinen Apps die fehlenden englischen Übersetzungen ein.“ Was schon übersetzt ist, bleibt; ersetzt wird nur, wenn du
  es ausdrücklich verlangst. Die Übersetzungen gelten sofort, auch in veröffentlichten Apps, also danach
  kurz auf **EN** nachsehen.
- **Nicht in der Liste** stehen reine Zahlen und Zeichen (`%`) und Einstellungen, die der
  Baukasten auswertet: Bedingungen, Spaltenlisten, Grenzwerte, Vorbelegungen.
- Übersetzungen gehören zu Versionen und zum App-Export.

### Versionen

Eine Version hält den **Aufbau** einer App fest: Einstellungen, Tabellen, Felder,
Seiten, Skripte, Abfragen und Übersetzungen. Die erfassten Daten gehören nicht dazu, ebenso wenig
Mitbearbeiter, API-Schlüssel, Abonnements, KI-Modelle, Data Owner und die Freigaben für Tafeln und
andere Apps.

- **Speichern:** In der App unter „Versionen“ optional eine Notiz eintragen und
  „Version speichern“ klicken. Versionen werden fortlaufend nummeriert.
- **Unterschiede prüfen (Versions-Diff):** Unter jeder gespeicherten Version
  zeigt „Unterschiede zum aktuellen Stand“ aufklappbar alle Abweichungen an
  (`+` wird wiederhergestellt, `−` entfällt, `~` geändert – für Tabellen, Felder,
  Seiten, Skripte und Abfragen).
- **Wiederherstellen:** bringt Einstellungen, Felder und Seiten auf den
  gespeicherten Stand. Vorher wird der aktuelle Stand automatisch als neue
  Version gesichert, das Zurückgehen lässt sich also selbst zurücknehmen. Wer die App benutzen
  darf, bleibt dabei, wie es ist.
- **Daten bleiben erhalten:** Einträge werden nie gelöscht. Tabellen, die es in
  der alten Version noch nicht gab, bleiben mitsamt ihren Daten bestehen; der
  Baukasten weist darauf hin. Felder, die es damals nicht gab, verschwinden aus
  der Oberfläche, ihre Werte bleiben gespeichert.
- **Herunterladen und importieren:** „Herunterladen“ liefert die Version als
  Datei. Auf der Startseite des Designers legt „App aus Datei anlegen“ daraus
  eine neue App an, zum Beispiel um eine App von der Test- in die
  Produktivumgebung zu bringen. Die neue App ist zunächst ein Entwurf. Eine Datei
  darf höchstens 5 MB groß sein.
- **Gruppen in der Datei:** Die Datei nennt die Gruppen der App, ihrer Seiten und Tabellen mit
  Namen. Gibt es eine Gruppe am Ziel nicht, legt der Baukasten sie ohne Mitglieder an und nennt sie
  in einem Hinweis. Bis Mitglieder eingetragen sind, sehen nur Bearbeiter der App, was die Gruppe
  schützt. Lass sie eintragen oder wähle im Designer andere Gruppen. Mehr als 50 fehlende Gruppen lehnt der
  Baukasten ab. Ältere Dateien nennen die Gruppen der App noch nicht: Prüfe dort vor dem
  Veröffentlichen, wer die App sieht.
- **Datei in eine bestehende App einspielen:** In der Karte „Versionen“ unter
  „Heruntergeladene Version einspielen“ eine Datei wählen. Die App bekommt den
  Stand der Datei; der jetzige Stand wird vorher als Version gesichert, Einträge
  bleiben erhalten. Eine Automatisierung lässt sich nur in eine Automatisierung
  einspielen und umgekehrt.
- **Ältere Dateien:** Dateien und gespeicherte Versionen aus älteren
  Baukasten-Versionen werden beim Einspielen automatisch auf das aktuelle Format
  gehoben; ein Hinweis sagt das. Bausteine, die es in dieser Version nicht gibt,
  nennt er ebenfalls: Sie bleiben gespeichert und erscheinen erst nach einem
  passenden Update. Dateien aus einem *neueren*
  Baukasten lehnt er ab: dann zuerst den Baukasten aktualisieren.

Versionen entstehen nicht automatisch bei jeder Änderung. Speichere eine, bevor
du größere Umbauten beginnst.

### Daten ansehen

Unter **Daten ansehen** (App-Übersicht im Designer, je Tabelle, oder auf der Seite
einer Tabelle) siehst du alle gespeicherten Einträge jeder Tabelle, ungefiltert:
Filter und Bedingungen von Seiten gelten hier nicht. Suche nach Text oder nach der
Nummer eines Eintrags (`#12`); je Seite stehen 50 Einträge. Jede Zeile führt zum
Bearbeiten und zum Verlauf im Änderungsprotokoll, oben gibt es den CSV-Export.
Die Ansicht sehen nur Personen, die die App bearbeiten dürfen; sie ist keine Seite
der App und taucht weder im Menü noch im Export auf.

![Daten ansehen: alle Einträge einer Tabelle mit Suche, Bearbeiten, Verlauf und CSV-Export](bilder/daten-ansicht.png)

**Einträge löschen:** Einen einzelnen Eintrag löschst du mit **Löschen** in seiner
Zeile, neben „Verlauf“. Für mehrere setze Haken vor die Einträge, die weg sollen (der Haken im
Spaltenkopf wählt alle Einträge der angezeigten Seite), und klicke **Ausgewählte
löschen**. Nach einer Rückfrage sind sie gelöscht; jeder steht einzeln im
Änderungsprotokoll.

**Alle Daten der Tabelle löschen:** Unter der Liste leert die Karte **Alle Daten der
Tabelle löschen** die gewählte Tabelle auf einmal, z. B. nach einer Testphase. Aufbau,
Felder, Seiten und Rechte bleiben. Das darf nur die Eigentümerin oder der Eigentümer der
App (und Admins); zur Bestätigung tippst du den Namen der Tabelle genau ein, erst dann
lässt sich der Knopf drücken. Verweisen andere Tabellen auf diese, steht ein Hinweis da:
deren Verweise zeigen danach ins Leere. Im Änderungsprotokoll steht ein Eintrag mit der
Zahl der gelöschten Einträge. Rückgängig machen lässt sich das nicht; lade die Daten
vorher mit **Als CSV herunterladen**, wenn du sie noch brauchst.

Ist ein Eintrag durch eine [Freigabe](#checkliste-und-freigabe) gesperrt und du darfst ihn nicht
ändern, löscht der Baukasten in beiden Fällen gar nichts und nennt den Grund.

Fotos und Bilder, die nach dem Löschen in keinem Eintrag und auf keiner Seite der App
mehr vorkommen, löscht der Baukasten gleich mit.

![Alle Daten einer Tabelle löschen: Name zur Bestätigung eintippen](bilder/daten-loeschen.png)

### Apps als Text (.baukasten)

Neben der JSON-Datei gibt es jede Version auch als **Text**: „als Text“ neben
„Herunterladen“ liefert eine Datei `.baukasten`. Sie enthält dasselbe, ist aber
für Menschen geschrieben: eine Zeile je Feld, eine je Einstellung eines
Bausteins, Skripte als normaler, eingerückter Code.

```
app "Urlaubsanträge"
  symbol: 🏖️

tabelle antraege "Anträge"
  person verweis "Person" -> mitarbeitende pflicht
  art auswahl "Art" [Urlaub, Gleitzeit, Sonderurlaub] pflicht
  tage zahl "Tage" nicht-im-formular formel="bis - von + 1"

seite start "Übersicht"
  stat 4
    label: Offene Anträge
    entity: antraege
    where: status = Offen
```

- **Wofür:** Apps in Git ablegen und Änderungen im Review lesen, kleine
  Änderungen von Hand machen (Auswahlwert ergänzen, Bezeichnung ändern), Apps
  per KI ändern lassen.
- **Einspielen:** Eine `.baukasten`-Datei lässt sich überall dort wählen, wo
  auch eine JSON-Datei geht: „App aus Datei anlegen“ und „Heruntergeladene
  Version einspielen“. Fehler nennen Zeile und Spalte.
- **Feldtypen:** text, langtext, html, zahl, kommazahl, datum, janein, auswahl,
  email, link, verweis, foto, person, checkliste.
- **Freigabe-Regeln** stehen eingerückt unter dem Feld:
  `freigabe "Freigegeben" gruppen=[Qualität] vier-augen sperre`. Fehlen sie im Text, bleiben
  vorhandene Regeln beim Einspielen stehen; entfernen geht nur im Designer.
- **Baustein-IDs** stehen nicht im Text; der Baukasten vergibt sie beim
  Einspielen neu. Der Versions-Diff zählt das nicht als Änderung.

| Teil | Angaben |
|---|---|
| `app` | `symbol`, `beschreibung`, `art` (`app`, `automatisierung`), `schutzklasse`, `gruppen`, `übersetzungen` (JSON) |
| `tabelle` | `anlegen`, `bearbeiten`, `löschen`, `api` (`ja`/`nein`), `lesen`, `schreiben` (Gruppen, z. B. `[Qualität]`) |
| Feld (eine Zeile) | `-> tabelle` oder `-> app:tabelle`, `[Auswahlwerte oder Prüfpunkte]`, `pflicht`, `nicht-in-liste`, `nicht-im-formular`, `formel="…"`, `vorbelegung="…"` |
| `seite` | `navigation`, `öffentlich`, `darstellung` (`standard`, `shopfloor`), `gruppen`, `nur-eigentümer` |
| Baustein (Kopfzeile) | Typ und Breite (3, 4, 6, 8, 12), `name=…` für Skripte, `aktualisieren=…` in Sekunden; darunter seine Einstellungen |
| `skript` | `sprache`, `auslöser` (`seite`, `button`, `speichern`, `zeitplan`, `täglich`, `ständig`, `manuell`), `seite`, `tabelle`, `intervall`, `uhrzeit`, `werktags`, `zeitlimit`, `aktiv`, `code` |
| `abfrage` | `quelle`, `sql`, `cache`, `sync-tabelle`, `schlüsselspalte`, `sync-intervall` |

Eingerückt wird mit Leerzeichen, nicht mit Tabulatoren. Mehrzeiliger Text und Code stehen eingerückt
unter `code: |`. Zeilen mit `#` am Anfang sind Kommentare.

Auf dem Server oder in einer Pipeline geht dasselbe per Befehl. Ohne `--app` legt `einspielen` eine
neue App an; `umwandeln` macht aus JSON Text und umgekehrt:

```
python manage.py textform export <app> -o app.baukasten
python manage.py textform pruefen app.baukasten
python manage.py textform einspielen app.baukasten --app <app>
```

### Änderungsprotokoll

Jede App hat ein **Änderungsprotokoll**: wer hat wann was geändert, und auf welchem Weg.
Erfasst wird automatisch, egal ob über die Oberfläche, den Designer, die API, den
MCP-Server, einen KI-Zugang, den KI-Chat, ein Skript, eine Automatisierung oder `/admin/`.

| Was | Was im Protokoll steht |
|---|---|
| Einträge angelegt, geändert, gelöscht | jedes geänderte Feld mit altem und neuem Wert |
| Aufbau: Einstellungen, Tabellen, Felder, Seiten, Skripte, Abfragen, API-Schlüssel | welche Einstellung sich wie geändert hat; bei Code und Seiten-Layout nur, dass sie sich geändert haben |
| Schutzklasse, Data Owner, KI-Modelle, Abonnements (Webhooks) | die Änderung, beim Herunterstufen mit Begründung; Schlüssel erscheinen nie |
| Freigaben: Mitbearbeiter, Nutzergruppen, App übernommen, Rechte an Tabellen und Seiten, Tabellen für andere Apps, Seiten auf Tafeln | wer oder was hinzukam oder entfernt wurde |
| Automatisierungen gestartet oder gestoppt | von wem, per Knopf, Webhook oder MCP |
| Version wiederhergestellt, App importiert, KI-Änderung, Abgleich mit einer Datenquelle, CSV-Import, Tabelle geleert | **ein** zusammenfassender Eintrag, nicht einer je Feld oder Zeile |
| Tabelle oder App gelöscht | ein Eintrag (bei Tabellen mit der Zahl der Einträge); der Name der App bleibt im Protokoll erhalten |
| CSV-Export einer Tabelle, einer Abfrage oder des Protokolls selbst | „exportiert“, wer und wann, dazu die aktiven Filter (z. B. `Filter: geraete.kategorie=IT`); die Zahl der Zeilen steht nicht dabei |

Als **Person** steht dort das Konto, als **Womit** ein API-Schlüssel, KI-Zugang oder Skript,
bei Gästen „Gast“. Ändert ein Skript „nach dem Speichern“ einen Eintrag, steht die Person
*und* das Skript im Protokoll. Geänderte Formeln hält das Protokoll nicht fest, Übersetzungen nur,
wenn eine KI sie über den Designer-MCP einträgt (als Anzahl).

**Ansehen:** Im Designer der App, Karte „Änderungsprotokoll“ → „Ganzes Protokoll“. Dort lässt
sich nach Einträgen, Aufbau oder Exporten filtern, suchen und alles als CSV herunterladen
(auch dieser Download landet im Protokoll). Im
Formular eines Eintrags zeigt „Verlauf“ dessen letzte Änderungen. Beides sehen nur Personen,
die die App bearbeiten dürfen. Verwalter finden das Protokoll aller Apps, auch gelöschter,
unter `/admin/` → Änderungsprotokoll. Nur dort steht, was zu keiner App gehört: Teams, Geräte
(gekoppelt, Zugang entzogen), KI-Zugänge und die Einstellungen des Baukastens. Ändern oder löschen
lässt es sich dort nicht.

Lesen über die API oder den MCP-Server steht **nicht** im Protokoll, nur die CSV-Exporte der
Oberfläche und des Designers.

**Aufbewahrung:** Das Protokoll enthält geänderte Werte, also auch personenbezogene Daten.
Einträge werden nach `AUDIT_RETENTION_DAYS` Tagen gelöscht (Standard 365, `0` = nie).
Die Frist mit dem Datenschutz abstimmen.

### App duplizieren und löschen

Oben rechts im Designer einer App (oder Automatisierung) legt **„App duplizieren“**
sofort eine vollständige Kopie des Aufbaus (Tabellen, Felder, Formeln, Seiten,
Skripte, Abfragen und Übersetzungen – ohne Datensätze) als neuen Entwurf
`„<Name> (Kopie)“` an. Die Kopie gehört dir. Was nicht zu einer [Version](#versionen) gehört, kommt
nicht mit, nur der Data Owner bleibt. Die Gruppen, die die App benutzen dürfen, gelten auch für die Kopie.

Eine App löschst du in der App-Liste des Designers („Löschen“) oder in der App
ganz unten („App löschen“). Das dürfen nur Eigentümerin und Verwalter. Gelöscht werden Tabellen, Daten, Seiten, Versionen
und API-Schlüssel. Das lässt sich nicht rückgängig machen. Lade vorher eine
Version herunter, wenn du den Aufbau behalten willst.

### API freischalten

Unter „Schnittstelle (API)“ in der App:

1. Tabellen anhaken, die erreichbar sein sollen, und „Freigaben speichern“.
2. Einen Schlüssel erzeugen. Er wird **nur einmal** angezeigt; kopiere ihn
   sofort. Ohne Haken bei „Darf schreiben“ kann der Schlüssel nur lesen.
3. Den Schlüssel an das Programm oder die Person geben, die ihn braucht.

**API-Dokumentation.** „API-Dokumentation öffnen“ (in der App unter
„Schnittstelle (API)“, im Profil oder unter `/api-doku/`) zeigt für jede App
eine Seite mit allen Adressen, allen Feldern samt Typ und einer Swagger-
Oberfläche, in der sich jede Anfrage direkt ausprobieren lässt: „Authorize“
anklicken, Schlüssel eintragen, bei einer Anfrage „Try it out“ und „Execute“.
**Vorsicht:** Ausprobierte Anfragen wirken auf echte Daten. Die Dokumentation
entsteht automatisch aus den Tabellen und ist daher immer aktuell.

Im selben Abschnitt steht auch die Adresse des [MCP-Servers](#mcp-server-ki-agenten-n8n)
der App für KI-Agenten. Wie die API im Einzelnen funktioniert, steht in
[Teil 3](#api).

### Ereignisse an andere Systeme (Webhooks)

Im Designer der App unter „Schnittstelle (API)“, Abschnitt „Ereignisse an andere Systeme“,
legt ein Designer ein **Abonnement** an: eine Adresse, die Ereignisse und optional eine Tabelle.
Der Hintergrunddienst schickt dann bei jedem Ereignis ein JSON per POST, mit Wiederholung bei
Fehlern (nach 1, 5, 15, 60 … Minuten, nach acht Versuchen Alarm). So reagieren n8n, Power
Automate oder ein ERP-Adapter auf Änderungen, ohne regelmäßig nachzufragen.

| Ereignis | wann |
|---|---|
| `record.created`, `record.updated`, `record.deleted` | Eintrag angelegt, geändert, gelöscht (über jeden Weg außer dem CSV-Import; der Abgleich mit einer Datenquelle meldet nur Löschungen) |
| `app.published` | App wurde veröffentlicht |
| `script.failed` | ein Skript der App oder Automatisierung ist fehlgeschlagen (auch Zeitlimit und Abbruch, nicht „Stoppen“ von Hand); `script`, `name` und `error` nennen Skript und Ursache |

```json
{"id": "…", "event": "record.created", "time": "2026-11-29T10:15:00+01:00",
 "app": "stoerungen", "table": "meldungen", "record": {"id": 42, "data": {"titel": "Band 3 steht"}}}
```

Jede Nachricht trägt `X-Baukasten-Signatur: sha256=<HMAC>` über den Inhalt, gebildet mit dem
Geheimnis des Abonnements (nur beim Anlegen sichtbar). Der Empfänger prüft sie, bevor er dem
Inhalt traut. `X-Baukasten-Ereignis` nennt das Ereignis, `X-Baukasten-Zustellung` die Nummer der
Zustellung. Bei einer Wiederholung bleibt `id` im Inhalt gleich; daran erkennt der Empfänger
Doppeltes. Als Fehler zählen keine Verbindung und Antworten ab 400. Mit gewählter Tabelle kommen nur
deren Einträge, nicht `app.published` und `script.failed`. Beim Löschen steht in `record` der letzte
Stand. Zieladressen müssen in `HTTP_ALLOWED_HOSTS` stehen. Das Ereignis entsteht in
derselben Transaktion wie die Änderung; was zurückgerollt wird, wird nie verschickt.

### Berichte aus n8n, Teams und Copilot

Agenten in n8n, Teams-Workflows (Power Automate) oder Copilot schreiben Berichte oft
nur in einen Teams-Kanal. Der Baukasten nimmt **dieselbe Nachricht** zusätzlich an und
zeigt sie im Baustein **Berichte-Feed**: durchsuchbar, filterbar nach Agent und mit
Diagrammen, Tabellen und Emojis wie in Teams.

**Schnell ausprobieren:** `python manage.py beispiel_berichte --schluessel` legt die App
„Agenten-Berichte“ mit Beispielberichten an und gibt einen API-Schlüssel mit
Schreibrecht aus (nur dieses eine Mal).

**Selbst einrichten:**

1. Eine Tabelle anlegen, z. B. „Berichte“, mit den Feldern **Titel** (Text),
   **Agent** (Text, optional) und **Inhalt** (Formatierter Text (HTML)).
2. Die Tabelle unter „Schnittstelle (API)“ freischalten und einen Schlüssel mit
   „Darf schreiben“ erzeugen.
3. Auf einer Seite den Baustein **Berichte-Feed** einfügen und als „Quelle“ das Feld
   „Agent“ wählen. Dann erscheint je Agent ein Schnellfilter.

**Eingang:** `POST /api/v1/<app>/<tabelle>/eingang/` mit dem Schlüssel im Kopf
`Authorization: Bearer bk_…`. Der Inhalt landet im ersten Feld vom Typ „Formatierter
Text“, die Überschrift in einem Feld mit dem Kurznamen `titel` oder `title` (sonst im
ersten Textfeld). Schickt der Absender keine Überschrift mit, wird die erste
Überschrift des Inhalts zum Titel, sonst der Anfang des Textes. Andere Felder füllst
du über ihren Kurznamen, als JSON-Schlüssel oder in der Adresse
(`…/eingang/?agent=Vertrieb`).

| Absender schickt | Beispiel | wird zu |
|---|---|---|
| HTML (`Content-Type: text/html`) | `<h2>Wochenbericht 📈</h2><p><b>71</b> Aufträge</p>` | HTML, bereinigt |
| Text oder Markdown (`text/plain`) | `**71** Aufträge ✅` | HTML |
| Teams-Webhook (JSON) | `{"title": "…", "text": "<b>…</b>"}` | HTML; Text ohne HTML gilt als Markdown |
| Adaptive Card (Teams-Workflows) | `{"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": {…}}]}` | Textblöcke, Überschriften, Fakten als Tabelle, Bilder, Tabellen, Links |
| MessageCard (alte Connectoren) | `{"@type": "MessageCard", "sections": [{"facts": […]}]}` | Abschnitte, Fakten, Bilder, Links |
| Graph-Nachricht (Teams-Kanal) | `{"body": {"contentType": "html", "content": "…"}, "hostedContents": […]}` | HTML mit den mitgeschickten Bildern |

**In n8n:** Neben den Teams-Knoten einen Knoten „HTTP Request“ setzen: Methode `POST`,
die Eingangs-Adresse, unter „Headers“ `Authorization` mit `Bearer bk_…`, als Body
dasselbe HTML oder JSON wie für Teams. Wer schon einen Webhook-Aufruf an Teams hat,
kopiert ihn und ändert nur Adresse und Kopfzeile.

**Bilder und Diagramme:** Am besten **eingebettet** schicken, als
`<img src="data:image/png;base64,…">` (in n8n z. B. aus dem Binärfeld eines
Diagramm-Knotens). Der Baukasten speichert solche Bilder in der Datenbank und zeigt
sie unter `/a/<app>/bild/…` nur Personen, die die App benutzen dürfen (bei Apps mit
öffentlichen Seiten auch Gästen). Erlaubt sind PNG, JPEG, GIF und WebP bis 5 MB je
Bild; SVG wird aus Sicherheitsgründen nicht übernommen. Bilder mit `https://`-Adresse
bleiben Links. Sie müssen für alle Betrachter erreichbar sein; Bildadressen aus Teams
selbst brauchen eine Anmeldung bei Microsoft und erscheinen deshalb oft nicht.
Eine Nachricht darf höchstens 10 MB groß sein.

**Sicherheit:** Formatierter Text wird beim Speichern und bei der Anzeige bereinigt:
Skripte, Ereignis-Attribute (`onclick` …), eingebettete Fremdinhalte und unsichere
Adressen fallen weg, wie bei [eigenen Bausteinen](#eigene-bausteine).

**Copilot:**

- **Copilot Studio** kann den [MCP-Server](#mcp-server-ki-agenten-n8n) der App als
  Werkzeug einbinden. Das Tool `create_<tabelle>` legt einen Bericht an; HTML oder
  Markdown im Inhaltsfeld wird wie beim Eingang umgewandelt. Mit `list_<tabelle>`
  liest Copilot vorhandene Berichte, z. B. für „Fass die Berichte dieser Woche
  zusammen“. Ein Schlüssel ohne Schreibrecht erlaubt nur das Lesen.
- **Microsoft 365 Copilot** (deklarativer Agent mit API-Plugin) und eigene Connectoren
  nutzen die OpenAPI-Beschreibung der App (`/api/v1/<app>/openapi.json`); der Eingang
  steht dort als `<tabelle>_bericht_ablegen`.

### KI-Chat

Der Baustein **KI-Chat** (Gruppe „Anbindung“) setzt ein Chatfenster auf eine Seite. Die
Fragen gehen an ein KI-Modell. Woher es kommt:

- **KI-Modelle der App** (App-Übersicht im Designer, Karte „KI-Modelle“): Verwalter der App
  (Eigentümerin, Admins) wählen einen **Anbieter** (LiteLLM oder Bosch Model Farm), tragen den
  **API-Schlüssel** der App ein und wählen **Modelle**: „Modelle vom Anbieter laden“ fragt die
  Liste beim Anbieter ab (`/v1/models`), alternativ tippt man die Namen ein. Der Schlüssel wird
  verschlüsselt gespeichert, nie wieder angezeigt und gehört nicht zu Versionen, Export oder
  Duplikat der App. Adresse und höchste Schutzklasse je Anbieter legt der Betrieb fest
  (`KI_LITELLM_URL` …, siehe [Konfiguration](#konfiguration)); eine eigene Adresse
  je App geht nur zu Hosts aus `HTTP_ALLOWED_HOSTS`.
- **Verbindungen für alle Apps**, die der Betrieb unter `/admin/` → **Verbindungen** einrichtet
  (Art „KI-Modell“, siehe [Verbindungen](#verbindungen)).

Modelle der App haben Vorrang. Jede Schnittstelle im OpenAI-Format passt, z. B. LiteLLM vor
Azure OpenAI oder eine interne Model Farm.

- **Schutzklasse der Daten:** Pflicht. Der Chat nutzt nur Modelle, deren höchste
  Schutzklasse mindestens so hoch ist. Passt keins, zeigt der Baustein einen Hinweis.
- **KI-Modell:** Auswahl aus den Modellen der App und den freigegebenen Verbindungen; leer nimmt
  das erste Modell, das die Schutzklasse verarbeiten darf.
- **Anweisung an das Modell:** was der Assistent tun soll, z. B. „Hilf bei der Suche nach
  Fehlerteilen und schlage Ursachen vor. Antworte in Stichpunkten.“
- **In Tabellen nachsehen:** Das Modell bekommt lesende Werkzeuge (suchen, Eintrag lesen) für
  die Tabellen der App, **mit den Rechten der angemeldeten Person**. Es sieht nie mehr als sie.
  „Nur diese Tabellen“ grenzt weiter ein. Das Modell muss Werkzeuge unterstützen (Häkchen „Kann
  Werkzeuge aufrufen“ an der Verbindung).
- **Einträge anlegen und ändern (nur nach Bestätigung der Person):** standardmäßig aus. Ist es an,
  darf der Chat Einträge ausfüllen, z. B. „Trag ein: Bremssattel, 2 Stück, Linie 3, gesperrt“
  oder „Setz Eintrag 12 auf erledigt“. Er **speichert dabei nichts selbst**: Unter seiner Antwort
  erscheint eine Karte mit den Werten (bei Änderungen alt → neu) und den Knöpfen **Speichern**
  und **Verwerfen**. Erst „Speichern“ legt den Eintrag an bzw. ändert ihn.
  - Es gelten die Rechte der Person und die Schalter der Tabelle („Anlegen erlaubt“, „Bearbeiten
    erlaubt“): Wo sie nicht anlegen oder ändern darf, bekommt der Chat das Werkzeug gar nicht,
    und beim Speichern wird noch einmal geprüft.
  - Die Werte prüft der Baukasten wie das Formular (Pflichtfelder, Auswahlwerte, Datum, Verweise).
    Passt etwas nicht, erfährt es das Modell und fragt nach, statt etwas zu erfinden.
  - Formelfelder, Fotos, Checklisten und Felder, die nicht im Formular stehen, füllt der Chat
    nicht. Löschen kann er nichts. Freigegebene Tabellen anderer Apps sieht er nicht.
  - Ein Vorschlag gilt eine Stunde und lässt sich nur einmal speichern. Hat jemand den Eintrag
    inzwischen geändert, wird er nicht überschrieben; man fragt den Chat neu.
  - Im [Änderungsprotokoll](#änderungsprotokoll) steht die Person, als Weg „KI-Chat“.

Kann das Modell keine Werkzeuge aufrufen, beantwortet der Chat nur Fragen, ohne nachzusehen
oder etwas vorzuschlagen. Unter jeder Antwort steht, in welchen Tabellen der Chat nachgesehen hat. Den Verlauf hält nur
der Browser, bis der Tab geschlossen wird; der Baukasten speichert keine Fragen und Antworten.
Je Person und Tag sind höchstens `KI_ANFRAGEN_PRO_TAG` Fragen möglich (Standard 200); für die
Kosten zählt `/metrics` nur Summen je App, nie je Person.

### Daten aus Datenbanken und Databricks

Apps können Daten aus bestehenden Datenbanken anzeigen, etwa aus PostgreSQL,
SQL Server, MySQL, MariaDB oder einem Databricks SQL-Warehouse. Welche **Datenquellen**
es gibt, legt der Betrieb fest (siehe [Datenquellen einrichten](#datenquellen-einrichten));
im Designer siehst du sie bei jeder Abfrage unter „Eingerichtete Datenquellen“.
Zugangsdaten bekommst du dabei nie zu sehen.

**Abfrage anlegen.** In der App unter „Datenquellen“ eine neue Abfrage
anlegen: Name, Datenquelle und SQL. Erlaubt ist eine einzelne lesende Abfrage,
die mit `SELECT` oder `WITH` beginnt. „Speichern und testen“ zeigt die ersten
Zeilen des Ergebnisses.

```sql
SELECT linie, SUM(stueck) AS stueck, MAX(zeitpunkt) AS letzte_meldung
FROM werk.ausstoss
WHERE tag = current_date()
GROUP BY linie
```

Werte, die sich ändern sollen, gehören nicht direkt ins SQL, sondern werden als
Parameter `:name` geschrieben und von einem Skript übergeben (siehe unten).

Es gibt zwei Arten, die Daten zu nutzen:

| | Live anzeigen | In eine Tabelle spiegeln |
|---|---|---|
| Wie | Baustein „Datenbank-Abfrage“ | Abfrage mit „In Tabelle spiegeln“ |
| Aktualität | bei jedem Seitenaufruf, optional alle 10 s bis 5 min automatisch | im eingestellten Intervall, frühestens jede Minute, oder per Knopfdruck |
| Last auf der Datenbank | höchstens eine Abfrage je Zwischenspeicher-Zeit, egal wie viele zuschauen | eine Abfrage pro Abgleich |
| Weiterverwenden | nur anzeigen; in Skripten mit `db.saved(…)` | wie jede Tabelle: Listen, Diagramme, Kennzahlen, Suche, CSV-Export, API, Skripte |
| Gut für | aktuelle Stände, kleine Ergebnisse (bis 2.000 Zeilen) | Auswertungen, größere Datenmengen (bis 50.000 Zeilen) |

**Live anzeigen.** Im Seiten-Designer den Baustein „Datenbank-Abfrage“ einfügen
und die Abfrage wählen; oben rechts im Baustein lädt **„CSV“** das aktuelle
Abfrageergebnis direkt als CSV-Datei herunter (`/a/<app>/q/<abfrage>/export.csv`).
Außerdem können die Data-Science-Bausteine (**Streudiagramm**, **Boxplot**,
**Heatmap**, **Histogramm & Drift** und **Spec-Chart**) unter „Oder Datenbank-Abfrage
(DataQuery)“ direkt auf einer Live-Abfrage statt auf einer Tabelle arbeiten.
Unter „Automatisch aktualisieren“ (gilt für jeden
Baustein) lädt sich der Baustein im Browser regelmäßig neu, ohne dass die Seite
neu lädt. „Ergebnis zwischenspeichern“ an der Abfrage legt fest, wie lange ein
Ergebnis wiederverwendet wird; so fragen 50 offene Browser die Datenbank nicht
50-mal ab.

Damit eine langsame Datenquelle die App nicht ausbremst, gilt außerdem:

- Die Seite erscheint sofort. Der Baustein zeigt kurz „Daten werden geladen …“
  und füllt sich, sobald das Ergebnis da ist.
- Fragen viele Personen gleichzeitig dieselbe Abfrage an, geht sie trotzdem nur
  einmal an die Datenquelle; alle bekommen dasselbe Ergebnis.
- Ist die Datenquelle ausgelastet, wartet der Baustein und versucht es
  selbstständig erneut.
- Antwortet die Datenquelle nicht, zeigt der Baustein den letzten Stand mit
  einem gelben Hinweis, statt leer zu bleiben.
- Live-Abfragen dürfen höchstens 25 Sekunden dauern (einstellbar durch den
  Betrieb). Was länger braucht, gehört gespiegelt.

**In eine Tabelle spiegeln.** Bei der Abfrage „In Tabelle spiegeln“ wählen
(oder leer lassen: beim ersten Abgleich entsteht eine neue Tabelle mit dem Namen
der Abfrage) und ein Intervall eintragen. Die Felder entstehen aus den Spalten
der Abfrage. Mit einer **Schlüsselspalte** (zum Beispiel `id`) werden geänderte
Zeilen aktualisiert, neue ergänzt und verschwundene entfernt; Einträge behalten
dabei ihre Nummer. Ohne Schlüsselspalte wird die Tabelle bei jedem Abgleich neu
befüllt. Gespiegelte Tabellen sind zum Lesen da: Anlegen, Bearbeiten und Löschen
sind abgeschaltet, denn der nächste Abgleich würde Änderungen überschreiben. Liefert
die Abfrage mehr als 50.000 Zeilen, schlägt der Abgleich fehl und die Tabelle bleibt,
wie sie war. Löschst du die Abfrage, bleibt die Tabelle mit ihren Einträgen stehen.

**Databricks.** Ein SQL-Warehouse, das gerade schläft, braucht zum Starten oft
einige Minuten. Für Live-Anzeigen eignet sich daher ein Warehouse, das läuft;
sonst ist Spiegeln die bessere Wahl: Der Abgleich im Hintergrund darf bis zu
5 Minuten warten.

**Faustregel:** Alles, was minutenaktuell sein darf, spiegeln. Live nur für
kleine Ergebnisse, die wirklich sekundenaktuell sein müssen, und dann mit
„Ergebnis zwischenspeichern“ von mindestens 30 Sekunden. Tabellen sprichst du mit `katalog.schema.tabelle`
an, oder der Betrieb legt Katalog und Schema in der Datenquelle fest.

### Skripte

Mit Skripten rechnest du Werte aus, füllst Bausteine, prüfst oder ergänzt
Einträge und erledigst Aufgaben im Hintergrund. Es gibt sie in **Python** (läuft
auf dem Server) und **JavaScript** (läuft im Browser). Angelegt werden sie in der
App unter „Skripte“; ein Testlauf zeigt Ausgabe, Fehler mit Zeilennummer und
welche Bausteine gefüllt wurden. **Testläufe arbeiten mit echten Daten.**

| Auslöser | Python | JavaScript |
|---|---|---|
| Beim Öffnen einer Seite (eine bestimmte oder alle) | ✓ vor der Anzeige | ✓ nach dem Laden |
| Per Button (Button-Baustein, „Skript ausführen“) | ✓ | ✓ ohne Neuladen der Seite |
| Nach dem Speichern eines Eintrags | ✓ | – |
| Zeitgesteuert im Hintergrund | ✓ | – |

Faustregel: **Python**, wenn es um Daten, Abfragen mit Parametern, andere
Systeme oder Hintergrundarbeit geht. **JavaScript**, wenn etwas auf Knopfdruck
sofort auf der Seite passieren soll.

**Bausteine füllen.** Gib dem Baustein im Seiten-Designer unter „Name für
Skripte“ einen Namen, etwa `ergebnis`. Ein Skript setzt dann dessen Inhalt:

```python
offen = app.table("antraege").count(status="offen")
ui.set("ergebnis", value=offen, unit="offen")
```

| Wert | Wirkt bei |
|---|---|
| `value`, `unit`, `label` | Ausgabe, Kennzahl |
| `rows` (Liste von Dictionaries) | Ausgabe: wird als Tabelle gezeigt |
| `text`, `title`, `subtitle` | Überschrift, Text, Hinweis, Ausgabe |
| `tone` (`info`, `success`, `warning`, `danger`) | Hinweis |
| `label` | Button |
| `values` (`{"feld": wert}`) | Formular: Felder vorbelegen |
| `ui.hide("name")` | jeder Baustein: ausblenden |

Für reine Skript-Ergebnisse gibt es den Baustein **Ausgabe** (Gruppe „Skripte“).
Er zeigt einen Wert, einen Text oder eine Tabelle, je nachdem, was das Skript
setzt.

**Nach dem Speichern** bekommt das Skript den Eintrag als `record` und darf ihn
ändern; die Änderung wird übernommen:

```python
if not record.get("standort"):
    record["standort"] = "Lager"
```

Das gilt für Eingaben über Formulare und über die API, nicht für den CSV-Import und
den Abgleich mit einer Datenquelle. Was ein Skript selbst
speichert, löst keine weiteren Skripte aus, damit keine Schleifen entstehen.

**Zeitgesteuert** laufen Skripte im eingestellten Intervall, etwa um nachts
Daten zu verdichten oder einen Wert von einem anderen System abzuholen. Dafür
muss der [Hintergrunddienst](#hintergrundarbeiten) laufen.

Alle Befehle stehen in der Kurzreferenz neben dem Code-Feld und in
[Teil 3](#skripte-referenz).

### Automatisierungen

Eine **Automatisierung** ist die zweite Art von App: keine Seiten, keine
Nutzer, nur Python-Skripte, die im Hintergrund laufen. Typisch sind Abgleiche
mit anderen Systemen, Exporte, Prüfungen oder ein Dienst, der ständig auf etwas
wartet. Anders als die Skripte normaler Apps laufen sie mit **echtem Python**:
alle Bibliotheken der gemeinsamen Umgebung (etwa `requests`, `openpyxl`),
Dateien im eigenen Arbeitsordner (er wird nach jedem Lauf gelöscht), Threads,
beliebig lange Läufe.

Anlegen dürfen sie nur Mitglieder der Gruppe **Automatisierer** und Verwalter
(siehe [Rechte](#rechte)). Für sie hat die Karte „Neu anlegen“ auf der
Designer-Startseite den Reiter „Automatisierung“. Normale Nutzer sehen Automatisierungen nirgends.

**Wann ein Skript läuft:**

| Auslöser | Verhalten |
|---|---|
| Zeitgesteuert, alle N Minuten | Termine im Abstand N. Läuft der vorige Lauf noch, entfällt der Termin; der nächste Lauf startet zum nächsten Termin nach dem Ende. Es wird nichts nachgeholt. |
| Täglich zu einer Uhrzeit | wahlweise nur Montag bis Freitag, in der Zeitzone des Baukastens |
| Läuft ständig | ohne Zeitlimit. Endet das Skript oder stürzt es ab, startet es von selbst neu; nach Fehlern mit wachsender Wartezeit (10 Sekunden, 30 Sekunden, 2, 5, 10 Minuten). „Ausschalten“ stoppt es. |
| Nur von Hand oder per Webhook | per Knopf „Jetzt starten“, über die API oder den MCP-Server |

Ein Skript läuft **nie zweimal gleichzeitig**, auch nicht, wenn es von Hand
gestartet wird, während ein geplanter Lauf arbeitet. Jeder Lauf hat ein
**Zeitlimit** in Minuten (Standard 30, höchstens 240), danach wird er
abgebrochen. Beispiel: Ein Skript alle 15 Minuten braucht 20 Minuten. Dann
läuft es um 10:00, der Termin 10:15 entfällt (das Protokoll vermerkt ihn als
„übersprungen“), der nächste Lauf startet um 10:30.

**Übersicht und Live-Protokoll.** Die Seite der Automatisierung zeigt jedes
Skript mit Zeitplan, Zustand (läuft, wartet, aus, Fehler), letztem Lauf und
nächstem Termin, mit den Knöpfen „Jetzt starten“ und „Stoppen“ (bei
Dauerläufern „Einschalten“ und „Ausschalten“). Im Skript-Editor erscheint
alles, was das Skript mit `print()` ausgibt, nach ein bis zwei Sekunden im
Live-Protokoll; dazu die letzten 15 Läufe. „Speichern und jetzt starten“
probiert eine Änderung sofort aus. Neuer Code gilt ab dem nächsten Lauf;
Dauerläufer übernehmen ihn nach Aus- und Einschalten.

```python
import requests

antwort = requests.get("https://erp.example.com/api/auftraege",
                       headers={"Authorization": "Bearer " + secret("ERP_TOKEN")}, timeout=60)
antwort.raise_for_status()
neu = 0
for auftrag in antwort.json():
    if not app.table("auftraege").first(nummer=auftrag["id"]):
        app.table("auftraege").create(nummer=auftrag["id"], kunde=auftrag["kunde"])
        neu += 1
print(neu, "neue Aufträge")
```

Ein Dauerläufer ist meist eine Schleife:

```python
import time

while True:
    for datei in neue_dateien():          # eigene Funktion
        verarbeite(datei)
    time.sleep(30)
```

Beim Stoppen und am Zeitlimit wirft der Baukasten im Skript `Stopped`. Zum Aufräumen
(`except Stopped:` oder `finally:`) bleiben 10 Sekunden, dann wird der Lauf hart beendet.

**Tabellen als Speicher.** Eine Automatisierung kann Tabellen haben, etwa für
Ergebnisse, Zähler oder „zuletzt gesehen“. Seiten dazu gibt es nicht; die Daten
siehst du unter [Daten ansehen](#daten-ansehen) oder über die API.

**Von außen starten (Webhook).** Mit einem API-Schlüssel der Automatisierung,
der schreiben darf:

```
curl -X POST -H "Authorization: Bearer SCHLÜSSEL" -H "Content-Type: application/json" \
  -d '{"auftrag": 42}' https://baukasten.example.com/api/v1/<automatisierung>/ausloesen/<skript>/
```

Antwort `202`: Start angenommen; der Lauf beginnt innerhalb weniger Sekunden.
`409`: Für das Skript wartet schon ein Start, oder es läuft ständig. Der
JSON-Inhalt steht im Skript in `event["daten"]` (höchstens 256 KB). Der
MCP-Server der Automatisierung bietet dieselben Starts als Tools
`start_<skript>` an, dazu `automation_status` mit dem Zustand aller Skripte.

**Zugangsdaten** gehören nie in den Code. Der Betrieb richtet sie als
Geheimnis ein (siehe [Hintergrunddienst](#hintergrundarbeiten)), das Skript
liest sie mit `secret("NAME")`.

**Bibliotheken.** Alle Automatisierungen teilen sich eine Umgebung: die
Bibliotheken aus `requirements.in` und `requirements-automation.in`. Fehlt
eine, trägt der Betrieb sie in `requirements-automation.in` ein, erzeugt die Lockdatei neu und baut das
Image neu. Eigene Installationen je Skript gibt es bewusst nicht.

Versionen, Export und Import, Mitbearbeiter und Löschen funktionieren wie bei
normalen Apps. Eine exportierte Automatisierung lässt sich nur von
Automatisierern importieren.

---

## 3. Entwickeln

### Lokal starten

Voraussetzung: Python 3.11 oder neuer.

```
python -m venv .venv
.venv\Scripts\activate            (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.in -r requirements-automation.in

$env:DEBUG=1                      (cmd: set DEBUG=1, Linux/macOS: export DEBUG=1)
python manage.py migrate
python manage.py createsuperuser
python manage.py demo             (Beispiel-App „Inventar“; mit --neu wird sie ersetzt)
python manage.py beispiel_einwilligung   (Beispiel-App „Aufnahme-Einwilligung“)
python manage.py runserver
```

Automatisierungen, zeitgesteuerte Skripte und das Spiegeln von Abfragen
erledigt der Hintergrunddienst. Beim Entwickeln in einem zweiten Terminal
starten:

```
python manage.py hintergrund --dauerhaft
```

Mit `DEBUG=1` legt `python manage.py demo` zusätzlich eine kleine
Beispiel-Datenquelle `demo` an (Datei `demo-datenquelle.sqlite3`) und die Seite
„Live-Daten“ mit einem Python- und einem JavaScript-Skript.

Tests: `python manage.py test` (mit `DEBUG=1`).

### Aufbau des Codes

```
config/              Einstellungen, URLs
builder/
  models.py          App, Entity (Tabelle), Field, Record (Eintrag), Page,
                     CustomBlock, ApiKey, AppVersion
  hooks.py           Erweiterungspunkte für Python
  kern/              Regeln für alle: policy.py (wer darf was), forms.py (RecordForm entsteht aus
                     den Feldern einer Tabelle), audit.py (Änderungsprotokoll), auth.py (Keycloak),
                     freigabe.py, checkliste.py, app_i18n.py, sanitize.py
  bausteine/         blocks.py (Schema, Datenabfrage, Prüfung des Layouts), planning.py,
                     widgets.py, datascience.py, reports.py, tableau.py, embeds.py;
                     neue Bausteine je in einem eigenen Ordner
  entwurf/           Designer: Apps, Tabellen, Felder, Seiten, Geräte, KI-Modelle, Führungen
  laufzeit/          Startseite, Seiten, Einträge, CSV, öffentliche Seiten, Tafeln, Teams, Profil
  schnittstellen/    api.py (JSON-API), openapi.py, mcp.py (je App), mcp_designer.py
  anbindung/         datasources.py (Abfragen, Spiegeln), connections.py, services.py (Web-Requests
                     mit Host-Freigabe), events.py (Webhooks), ki.py, alerts.py, plugins.py
  appformat/         versions.py, ai_designer.py (Prüfung für die KI), dsl/ (Textform)
  scripting/         python.py startet den abgeschotteten Prozess, child.py läuft darin,
                     ops.py beantwortet Tabellen-Anfragen, triggers.py legt fest, wann Skripte
                     laufen, automation.py und worker.py für Automatisierungen
  sdk/               öffentliche Schnittstelle für Plugins
  management/        Befehle für manage.py
  locale/en/         englische Übersetzung
  static/builder/    CSS, JavaScript, Schrift, Logo; gemeinsam genutzt:
                     modal.js (Dialog BaukastenDialog.confirm/alert für alle Seiten),
                     dnd.js (Drag-and-drop BaukastenDnD, mit Maus, Touch und Tastatur),
                     planning.js (BaukastenBlocks.act), runtime.js (JavaScript-Skripte)
  templates/         Vorlagen
  tests/             automatische Tests, eine Datei je Bereich
extensions/          eigene Python-Erweiterungen
plugins/             mitgelieferte Plugins (Beispiel, Maschinendaten)
beispiele/           Beispiel-Apps
clients/python/      Python-Bibliothek baukasten-client für die API
tools/               Prüfungen für die CI
docs/                dieses Handbuch (Deutsch und Englisch) und weitere Dokumente
k8s/                 Kubernetes-Manifeste (app, migrate-job, worker, optional redis,
                     lokal/ für Docker Desktop)
gunicorn.conf.py     Prozesse, Threads und Zeitlimits des Webservers
```

Jedes Modul mit einer Zeile steht in der [Modulkarte](MODULKARTE.md). Alte Importpfade wie
`builder.blocks` gelten weiter.

Zwei Entwurfsentscheidungen sollte man kennen:

- **Einträge liegen als JSON** in einer gemeinsamen Tabelle (`Record.data`).
  Dadurch braucht eine im Designer geänderte Tabelle keine Datenbank-Migration.
  Für sehr große Datenmengen oder komplexe Abfragen ist ein normales
  Django-Modell die bessere Wahl.
- **Eine Seite ist eine Liste von Bausteinen** (`Page.layout`), jeder mit
  `id`, `type`, `width` und `props`. `blocks.clean_layout` übernimmt aus dem
  Designer nur bekannte Bausteine und bekannte Einstellungen.

### Erweiterungen in Python

Jede Python-Datei im Ordner `extensions/` wird beim Start geladen. Beispiele
stehen in `extensions/beispiel.py`. Nach einer Änderung muss die Anwendung neu
starten (in Kubernetes: neues Image ausrollen).

```python
from builder import hooks
from builder.anbindung.services import http_json
```

| Dekorator | Wirkung | Signatur der Funktion |
|---|---|---|
| `@hooks.action("name", label="…")` | Aktion, die ein Button auslöst | `(request, app)` → Meldungstext oder `HttpResponse` |
| `@hooks.on_save(entity="…", app="…")` | läuft nach jedem Speichern eines Eintrags | `(record, created, user)` |
| `@hooks.block("name", label="…", icon="🧩", fields=[…], hint="…")` | eigener Baustein im Seiten-Designer; `fields` sind seine Einstellungen | `(request, app)` oder `(request, app, props)` → Text oder `format_html(...)` |
| `@hooks.api("name", methods=("GET",), write=False)` | eigener API-Endpunkt | `(request, app, daten)` → Dictionary oder Liste |

`entity` und `app` bei `on_save` sind die Kurznamen aus der Adresse (zum
Beispiel `gerate` für „Geräte“) und schränken den Hook ein; ohne Angabe gilt er
für alles. Beim CSV-Import und beim Abgleich mit einer Datenquelle läuft er nicht.
Fehler in einem Hook werden protokolliert und brechen das Speichern nicht ab.

Einträge liest und schreibt man über das Modell:

```python
from builder.models import Record

@hooks.action("inventur", label="Inventur abschließen")
def inventur(request, app):
    geraete = Record.objects.filter(entity__app=app, entity__slug="gerate")
    aktiv = geraete.filter(data__aktiv=True).count()
    return f"{aktiv} aktive Geräte gezählt."
```

**Web-Requests** an andere Systeme laufen über `http_json(url)` oder
`http_request(method, url, …)` aus `builder.anbindung.services`. Aufrufe gehen nur an
Hosts, die in der Einstellung `HTTP_ALLOWED_HOSTS` stehen; alles andere wird
abgelehnt, und Weiterleitungen folgt er nicht. Das gilt auch für den Baustein „Web-Request“.

### Plugins

Plugins erweitern den Baukasten, ohne den Kern zu ändern: eigene Python-Pakete, die sich über
einen Entry Point anmelden und nur `builder.sdk` benutzen (Hintergrund: ADR 0013). Ein Plugin
lohnt sich, wenn Nutzer eine Anbindung im Designer bedienen sollen. Abläufe zwischen Systemen
gehören dagegen in die Integrationsplattform; sie nutzen API, MCP und Webhooks.

| Schnittstelle | Wofür | Beispiel |
|---|---|---|
| `NotificationChannel` | Alarm-Kanal (`ALERT_CHANNEL`) | Webex, ServiceNow-Incident, SMS |
| `DataSourceDriver` | weitere Art von Datenquelle | Snowflake, Oracle, Historian |
| `EventSink` | Ereignisse empfangen | Kafka, MQTT, Data Lake |
| `EmbedProvider` | Anbieter im Baustein „Einbettung“ | Power BI mit Token, Grafana |
| `ScriptFunction` | `plugin("name", …)` in Skripten | Materialstamm aus SAP lesen; mit `automations_only=True` nur in Automatisierungen |
| `action`, `block`, `on_save`, `api` | Aktionen, Bausteine, Hooks, Endpunkte | wie im Ordner `extensions/` |

```python
# pyproject.toml:  [project.entry-points."baukasten.plugins"]  sap = "baukasten_sap:plugin"
from builder.sdk import Plugin, ScriptFunction


def material(app, nummer):
    return {"nummer": nummer, "text": "…"}          # z. B. aus SAP gelesen


plugin = Plugin(name="sap", version="1.0.0", sdk=">=1.0,<2",
                script_functions=[ScriptFunction("sap_material", material)])
```

Schnellster Einstieg: `python manage.py plugin_neu <name>` legt ein lauffähiges Plugin samt Test
an, Anleitung in `docs/PLUGINS.md`. Ein vollständiges Beispiel mit jeder Schnittstelle liegt in `plugins/beispiel/`. **Ins Image**
kommt ein Plugin über `requirements-plugins.in` (Paket aus der internen Paketablage, mit
Versionsgrenze), danach Lockdatei neu erzeugen und Image bauen. Unter `/verwaltung/plugins/`
sehen Verwalter, was geladen ist, was es beisteuert und welche Plugins nicht laden konnten.

Für Zähler und Störungen von Maschinen gibt es `plugins/maschinendaten/`: Ein kleines Programm an der Linie
schreibt sie je Stunde in eine Tabelle (Anleitung: `docs/anleitungen/maschinendaten.md`).

**Prüfen:** Plugin-Repositories führen die Konformitätstests des SDK in ihrer CI aus:

```python
from builder.sdk.testing import PluginContract
import baukasten_sap

class SapKonform(PluginContract):
    plugin = baukasten_sap.plugin
```

Plugins sind vertrauenswürdiger Code mit allen Rechten der Anwendung: nur geprüfte Pakete, und
nur über die Lockdatei mit Prüfsummen.

### API

Jede App hat eine JSON-API für die Tabellen, die im Designer freigeschaltet
sind. Die vollständige, immer aktuelle Beschreibung jeder App steht in der
Oberfläche unter `/a/<app>/api-doku/` (Swagger). Für Werkzeuge wie Postman,
Insomnia oder Code-Generatoren gibt es sie als OpenAPI-Datei unter
`/api/v1/<app>/openapi.json`, abrufbar mit einem Schlüssel der App.

**Bruno, Postman, Insomnia:** Diese Werkzeuge schicken beim Import per Adresse
weder Anmeldung noch Schlüssel mit. Die API-Seite der App zeigt dafür einen
Import-Link, der 24 Stunden gilt und nur den Aufbau zeigt, keine Einträge. In
Bruno: *Import Collection → OpenAPI → URL*, Link einfügen; danach im Environment
die Variable `token` auf den Schlüssel (`bk_…`) setzen. Bei einer eigenen CA
(z. B. lokales Cluster) in Bruno unter *Preferences → General* „Use custom CA
Certificate“ mit der CA-Datei einschalten. Alternativ die Datei über „OpenAPI-Datei
herunterladen“ speichern und als Datei importieren.

![API-Seite einer App mit allen Anfragen auf einen Blick](bilder/api-doku.png)

Jede Anfrage braucht einen Schlüssel der App:

```
Authorization: Bearer bk_…
```

| Methode | Adresse | Wirkung |
|---|---|---|
| GET | `/api/v1/<app>/` | beschreibt Tabellen, Felder (auch ihre Freigabe-Regeln) und eigene Endpunkte |
| GET | `/api/v1/<app>/openapi.json` | dieselbe Beschreibung als OpenAPI-Datei |
| GET | `/api/v1/<app>/<tabelle>/` | Liste der Einträge |
| POST | `/api/v1/<app>/<tabelle>/` | Eintrag anlegen |
| GET | `/api/v1/<app>/<tabelle>/<id>/` | Eintrag lesen |
| PUT | `/api/v1/<app>/<tabelle>/<id>/` | Eintrag vollständig ersetzen; fehlende Felder werden leer |
| PATCH | `/api/v1/<app>/<tabelle>/<id>/` | einzelne Felder ändern |
| DELETE | `/api/v1/<app>/<tabelle>/<id>/` | Eintrag löschen |
| POST | `/api/v1/<app>/<tabelle>/eingang/` | [Bericht](#berichte-aus-n8n-teams-und-copilot) als HTML, Markdown oder Teams-Nachricht ablegen |
| POST | `/api/v1/<app>/ausloesen/<skript>/` | Skript einer [Automatisierung](#automatisierungen) starten |
| je nach Endpunkt | `/api/v1/<app>/x/<name>/` | eigener Endpunkt aus `extensions` |

`<app>` und `<tabelle>` sind die Kurznamen, die im Designer grau angezeigt
werden.

**Liste abfragen.** Parameter: `page`, `page_size` (höchstens 200, Standard 50),
`q` (Volltextsuche) und Filter nach Feldern mit ihrem Kurznamen, bei Checklisten mit
`io`, `nio` oder `offen`. Unbekannte Parameter werden ignoriert, eine zu hohe Seitenzahl
liefert die letzte Seite. Sortiert wird nach `id`.

```
curl -H "Authorization: Bearer $KEY" \
  "https://baukasten.example.com/api/v1/inventar/gerate/?kategorie=IT&page_size=20"
```

```json
{
  "count": 3, "page": 1, "pages": 1, "page_size": 20,
  "results": [
    {"id": 6, "bezeichnung": "Beamer", "kategorie": "IT", "standort": "Besprechung A",
     "anschaffung": "2026-02-10", "preis": 640.0, "aktiv": true,
     "created_at": "2026-11-16T16:27:05+00:00", "updated_at": "2026-11-16T16:27:05+00:00"}
  ]
}
```

Datumswerte sind Text im Format `JJJJ-MM-TT`, Verweise die Nummer (`id`) des
Zieleintrags.

**Eintrag anlegen.** Der Inhalt ist ein JSON-Objekt mit den Kurznamen der
Felder. Es gelten dieselben Prüfungen wie im Formular; eine Vorbelegung setzt die API
nicht ein.

- **Person:** Benutzername oder E-Mail eines Kontos; gespeichert wird der Benutzername.
- **Foto:** `data:image/png;base64,…` schicken (bis 5 MB); beim Lesen kommt die Adresse des Bilds.
- **Checkliste:** eine Liste `[{"punkt": "Maß prüfen", "ergebnis": "nio", "bemerkung": "zu groß"}]`
  oder kurz `{"Maß prüfen": "io"}`. Ergebnisse sind `io`, `nio` und `entfaellt`; `nio` braucht eine
  Bemerkung.
- **Freigabe:** Geschützte Werte und gesperrte Einträge ändert ein Schlüssel nicht (siehe
  [Checkliste und Freigabe](#checkliste-und-freigabe)); die Antwort nennt den Grund.

```
curl -X POST -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"bezeichnung": "Kamera", "kategorie": "IT", "preis": 499.5}' \
  https://baukasten.example.com/api/v1/inventar/gerate/
```

**Antworten.**

| Status | Bedeutung |
|---|---|
| 200, 201, 204 | gelesen, angelegt, gelöscht |
| 202, 409 | Automatisierung: Start angenommen; ein Start wartet schon oder das Skript läuft ständig |
| 400 | ungültige Daten; `fields` nennt die Fehler je Feld |
| 401 | Schlüssel fehlt, ist falsch, gehört zu einer anderen App oder zu einem deaktivierten Konto |
| 403 | Schlüssel darf nur lesen, die Tabelle erlaubt die Aktion nicht, oder eine Freigabe sperrt das Löschen |
| 404 | Tabelle nicht freigeschaltet oder Eintrag nicht vorhanden |
| 405 | Methode nicht erlaubt |
| 413 | Inhalt zu groß (`eingang` 10 MB, `ausloesen` 256 KB) |
| 429 | mehr als `API_RATE` Anfragen je Minute mit diesem Schlüssel; nach `Retry-After` Sekunden erneut |
| 500 | ein eigener Endpunkt ist auf einen Fehler gelaufen |
| 503 | Schreiben während „Nur lesen (Wartung)“; nach `Retry-After` Sekunden erneut |

Fehler haben die Form `{"error": "…"}`.

**Schlüssel.** Gespeichert wird nur ein Hash; der Klartext ist nach dem
Erzeugen nicht mehr auslesbar. Ein gelöschter Schlüssel funktioniert sofort
nicht mehr. Der Designer zeigt, wann ein Schlüssel zuletzt benutzt wurde.

**Eigener Endpunkt:**

```python
@hooks.api("statistik")                                  # GET /api/v1/<app>/x/statistik/
def statistik(request, app, daten):
    return {"tabellen": {e.name: e.records.count() for e in app.entities.all()}}

@hooks.api("buchen", methods=("POST",), write=True)      # braucht einen Schlüssel mit Schreibrecht
def buchen(request, app, daten):
    ...
    return {"ok": True}
```

`daten` ist bei POST, PUT und PATCH der JSON-Inhalt, bei GET die
Abfrageparameter.

### Tableau

Der Baustein **Tableau-Ansicht** (Gruppe „Anbindung“) zeigt ein Dashboard von
eurem Tableau-Server oder aus Tableau Cloud direkt auf einer Seite. Eingebettet
wird mit der offiziellen Embedding API v3 von Tableau.

**Im Designer:**

1. Baustein „Tableau-Ansicht“ auf die Seite ziehen.
2. **Adresse des Dashboards** eintragen, so wie sie in Tableau unter „Teilen“
   steht, z. B. `https://tableau.firma.de/views/Werke/Uebersicht`.
3. Optional Titel, Höhe, Werkzeugleiste (unten, oben, aus) und „Reiter
   ausblenden“ einstellen.
4. Optional **Filter**, eine Zeile je Filter im Format `Feld = Wert`, z. B.
   `Werk = Stuttgart`. Mit `{name}` kommt der Wert aus der Adresse der Seite:
   `Werk = {werk}` und die Seite `…/p/bericht/?werk=Feuerbach` zeigt das
   Dashboard für Feuerbach. Ein leerer Wert setzt keinen Filter.

Die Vorschau im Seiten-Designer zeigt das Dashboard nicht; öffne dafür die Seite
selbst („Vorschau“).

**Anmeldung bei Tableau:** Ohne weitere Einrichtung melden sich die Nutzer
selbst bei Tableau an, beim ersten Aufruf direkt im eingebetteten Bereich (mit
SSO meist automatisch). Gesehen wird nur, was die Person auch in Tableau sehen
darf. Bequemer ist eine **Connected App** (Direct Trust): Der Baukasten meldet
angemeldete Personen dann selbst bei Tableau an, mit einem Token, das 5 Minuten
gilt und nur zum Einbetten taugt. Die Person muss in Tableau unter derselben
E-Mail-Adresse (oder demselben Benutzernamen) existieren.

**Einrichtung durch den Betrieb:**

| Einstellung | Bedeutung |
|---|---|
| `TABLEAU_HOSTS` | erlaubte Tableau-Server, kommagetrennt, z. B. `tableau.firma.de`; andere Adressen zeigt der Baustein nicht an |
| `TABLEAU_CONNECTED_APP_CLIENT_ID`, `TABLEAU_CONNECTED_APP_SECRET_ID`, `TABLEAU_CONNECTED_APP_SECRET_VALUE` | optional: Werte der Connected App aus Tableau (Server-Einstellungen → Connected Apps → Direct Trust). Den geheimen Wert ins Secret, nicht in die ConfigMap |
| `TABLEAU_USER_ATTRIBUTE` | `email` (Standard) oder `username`: womit eine Person in Tableau heißt |

In Tableau selbst muss die Einbettung für die Adresse des Baukastens erlaubt
sein (bei Connected Apps: „Domain allowlist“).

**Grenzen:** Tableau-Ansichten gibt es nur für angemeldete Personen, nicht auf
öffentlichen Seiten. Daten aus Tableau landen nicht im Baukasten; Skripte und
API sehen sie nicht.

### MCP-Server (KI-Agenten, n8n)

Jede App ist zusätzlich ein MCP-Server (Model Context Protocol) unter
`/mcp/<app>/`. Damit können KI-Agenten die Tabellen der App als Werkzeuge
nutzen: n8n („MCP Client Tool“ im AI Agent), Claude, Cursor und andere.

- **Transport:** „HTTP Streamable“ ohne Streaming. Jede Anfrage ist ein POST mit
  einer JSON-RPC-Nachricht. Server-Sent Events gibt es nicht.
- **Grenze:** höchstens `API_RATE` (600) Nachrichten je Schlüssel und Minute, zusammen mit der API; darüber `429`.
- **Anmeldung:** derselbe Schlüssel wie für die API, im Kopf
  `Authorization: Bearer bk_…`.
- **Tools entstehen automatisch** aus den für die API freigeschalteten Tabellen,
  je Tabelle mit dem Kurznamen `<tabelle>`:

| Tool | Wirkung | nur mit Schreibrecht |
|---|---|---|
| `list_<tabelle>` | suchen: Volltext `q`, Filter je Feld, `page`, `page_size` | nein |
| `get_<tabelle>` | einen Eintrag lesen (`id`) | nein |
| `create_<tabelle>` | anlegen, mit denselben Prüfungen wie im Formular | ja, und Anlegen erlaubt |
| `update_<tabelle>` | einzelne Felder ändern (`id` + Felder) | ja, und Bearbeiten erlaubt |
| `delete_<tabelle>` | löschen (`id`) | ja, und Löschen erlaubt |
| `x_<name>` | eigener Endpunkt aus `extensions` | wenn der Endpunkt schreibt |
| `automation_status` | nur Automatisierungen: Zustand, nächster und letzter Lauf aller Skripte | nein |
| `start_<skript>` | nur Automatisierungen: Skript starten, Daten in `daten`; nicht bei „Läuft ständig“ | ja |

Beschreibungen und Eingabefelder der Tools kommen aus den Feldern der Tabelle
(Bezeichnung, Typ, Pflichtfeld, Auswahlwerte). Ändert jemand im Designer ein
Feld, sieht der Agent das beim nächsten Abruf. Für einen Agenten, der nur
lesen soll, einen Schlüssel ohne „Darf schreiben“ verwenden. Für Checklisten, Fotos und
Freigaben gilt dasselbe wie bei der [API](#api).

**In n8n einrichten:**

1. Im Designer der App Tabellen freischalten und einen Schlüssel erzeugen.
2. In n8n einen „AI Agent“ anlegen und als Tool „MCP Client Tool“ hinzufügen.
3. Endpoint: `https://baukasten.example.com/mcp/<app>/`.
   Läuft n8n lokal in Docker und der Baukasten in Docker Desktop:
   `http://host.docker.internal:8080/mcp/<app>/`.
4. Server Transport: „HTTP Streamable“.
5. Authentication: „Bearer Auth“ mit dem Schlüssel.
6. Tools to Include: „All“ oder einzelne Tools auswählen.

Zum Ausprobieren ohne n8n:

```
curl -X POST -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
  https://baukasten.example.com/mcp/inventar/
```

Der Host, unter dem n8n den Baukasten aufruft, muss in `ALLOWED_HOSTS` stehen.

### Apps mit KI bauen (MCP für den Designer)

Eine KI deiner Wahl (Claude Desktop, Claude Code, Cursor, n8n …) baut über den
MCP-Server **`/mcp/designer/`** Apps: anlegen, lesen, ändern, Versionen
zurückholen. Einen eingebauten KI-Assistenten mit Anbieter-Schlüssel gibt es
bewusst nicht; Modell und Kosten bleiben bei dir.

**Einrichten.** Auf der Profilseite unter „Apps mit KI bauen“ einen
**KI-Zugang** erzeugen (Schlüssel `bkd_…`, wird nur einmal angezeigt). Die KI
bekommt damit genau deine Rechte im Designer: deine Apps, die, zu denen du
eingeladen bist, und Automatisierungen nur, wenn du Automatisierer bist. Die
Schlüssel der App-API (`bk_…`) gelten hier nicht. Beispiele:

```
claude mcp add --transport http baukasten https://baukasten.example.com/mcp/designer/ \
  --header "Authorization: Bearer bkd_…"
```

Cursor (`.cursor/mcp.json`):
`{"mcpServers": {"baukasten": {"url": "https://…/mcp/designer/", "headers": {"Authorization": "Bearer bkd_…"}}}}`.
Claude Desktop braucht für entfernte Server die Brücke `npx mcp-remote <Adresse> --header "Authorization: Bearer bkd_…"`.

**Werkzeuge:**

| Tool | Wirkung |
|---|---|
| `guide` | Format, Feldtypen, alle Bausteine mit ihren Einstellungen, Regeln, ein vollständiges Beispiel |
| `list_apps` | Apps, die du bearbeiten darfst |
| `get_app` | vollständige Definition einer App |
| `validate_app` | prüft eine Definition, ohne zu speichern |
| `create_app` | legt eine App als Entwurf an |
| `update_app` | bringt eine App auf den Stand der Definition; vorher wird eine Version gesichert |
| `list_versions`, `restore_version` | die letzten 30 Versionen ansehen und eine zurückholen; nicht, wenn sie Freigabe-Regeln ändern würde |
| `get_translations` | ohne App: wie viele Texte je App noch nicht übersetzt sind; mit App: diese Texte mit Fundort |
| `set_translations` | trägt [Übersetzungen](#übersetzungen) ein, sofort wirksam; vorhandene bleiben, außer mit `overwrite` (dann wird vorher eine Version gesichert) |
| `list_custom_blocks` | [eigene HTML-Bausteine](#eigene-bausteine) mit Einstellungen und Platzhaltern |
| `save_custom_block`, `delete_custom_block` | eigenen HTML-Baustein anlegen, ändern oder löschen; er gilt für alle Apps und heißt in Seiten `c-<kurzname>` |

Das Format ist das der Versionen, nur freundlicher: Kurznamen dürfen fehlen,
Auswahlwerte sind eine Liste, die App-Angaben stehen oben. Fehlt in einer
Änderung `entities`, `pages` oder `scripts`, bleibt dieser Teil, wie er ist.
Fehler nennen den genauen Ort und was erlaubt wäre, etwa
`pages[0].layout[2].props.entity: Eine Tabelle „geraet“ gibt es nicht.
Vorhanden: ausleihen, geraete`. So korrigiert die KI sich selbst. Statt `definition` nehmen
`validate_app`, `create_app` und `update_app` auch `text` in der
[Textform](#apps-als-text-baukasten); `get_app` liefert sie mit `as_text: true`. Grenzen je App:
30 Tabellen mit je 60 Feldern, 30 Seiten mit je 100 Bausteinen, 30 Skripte.

**Was die KI nicht darf:** veröffentlichen, Nutzergruppen setzen, Seiten
öffentlich machen, „Sichtbar für“ einer Seite setzen, Tabellen für die API oder für andere
Apps freigeben, Freigabe-Regeln an vorhandenen Feldern anlegen, Skripte einschalten,
Datenquellen ändern. Bestehende Einstellungen dieser Art
bleiben bei einer Änderung erhalten; neue oder geänderte Skripte sind aus, bis
du sie im Designer prüfst und einschaltest. Tabellen werden nie gelöscht. Je
Schlüssel sind höchstens `AI_WRITES` Änderungen in 10 Minuten erlaubt
(Standard 30). Jede Änderung steht als Version mit dem Namen des KI-Zugangs in
der App; neu eingetragene Übersetzungen stehen nur im Änderungsprotokoll.

### Skripte: Referenz

Python und JavaScript haben dieselben Befehle; in JavaScript gibt jeder Befehl,
der Daten holt, ein Promise zurück (`await` davor schreiben), und Felder werden
als Objekt übergeben.

| Python | JavaScript | Wirkung |
|---|---|---|
| `app.table("t").all()` | `await app.table("t").all()` | alle Einträge, ohne Angabe höchstens 1.000; mehr mit `limit=5000` bzw. `.all({limit: 5000})`, bis 10.000 |
| `.filter(feld=wert)` | `.filter({feld: wert})` | Einträge mit gleichem Wert; `q="…"` sucht im ganzen Eintrag, eine Checkliste vergleicht man mit `"io"`, `"nio"` oder `"offen"`. `limit=` bzw. `{limit: …}` als zweite Angabe wie oben |
| `.first(feld=wert)` / `.get(id)` | dito | ein Eintrag oder `None`/`null` |
| `.count(feld=wert)` | dito | Anzahl |
| `.sum("feld")` / `.avg("feld")` | dito | Summe / Durchschnitt eines Zahlenfelds, auch gefiltert: `.sum("feld", status="offen")` bzw. `.sum("feld", {status: "offen"})` |
| `.create(feld=wert)` | `.create({feld: wert})` | anlegen, mit denselben Prüfungen wie im Formular; Python-Skripte schreiben auch Felder, die nicht im Formular stehen |
| `.update(id, feld=wert)` | `.update(id, {feld: wert})` | einzelne Felder ändern |
| `.delete(id)` | dito | löschen |
| `app.table("app:tabelle")` | dito | [freigegebene Tabelle einer anderen App](#stammdaten-für-mehrere-apps), nur lesen |
| `db.saved("abfrage")` | `await db.saved("abfrage")` | Ergebnis einer gespeicherten Abfrage (Liste von Zeilen) |
| `db.query("quelle", sql, {"x": 1})` | – | freie lesende Abfrage mit Parametern `:x`; höchstens 1.000 Zeilen, mit `limit=` bis 50.000 |
| `http.get_json(url)` / `http.post_json(url, daten)` | – | anderes System aufrufen (nur freigegebene Hosts); Parameter der Adresse als `http.get_json(url, linie=3)` |
| `plugin("name", …)` | – | Funktion eines [Plugins](#plugins) aufrufen |
| `secret("NAME")` | – | nur [Automatisierungen](#automatisierungen): Geheimnis `SCRIPT_SECRET_NAME` lesen |
| `ui.set("name", …)` / `ui.hide("name")` | `ui.set("name", {…})` / `ui.hide("name")` | Baustein füllen bzw. ausblenden |
| `message("Text")` | `message("Text")` | Meldung für die Person, die das Skript ausgelöst hat |
| `raise ScriptError("Text")` | `throw new Error("Text")` | Skript mit einer Fehlermeldung beenden; den Text sehen nur Bearbeiter der App. Für alle anderen vorher `message(…)` aufrufen |
| `checkliste_status(wert)` | – | Status einer Checkliste: `"nio"`, `"io"` oder `"offen"` |
| `token()` / `token(32)` | – | zufälliger, nicht erratbarer Code, z. B. für geheime Links |
| `session["schlüssel"]` | – | Merkzettel je Besucher (Browser) und App, bleibt über Seitenaufrufe erhalten; auch für Gäste ohne Konto. Höchstens 4 KB, nur einfache Werte (Text, Zahlen, Listen, Dictionaries) |
| `print(…)` | `console.log(…)` | Ausgabe im Protokoll bzw. Testlauf |
| `app.name`, `app.slug` | – | Name und Kurzname der App, z. B. für Links (`"/a/" + app.slug + "/p/seite/"`) |
| `app.t("Text")` | – | Text in der Sprache der Person aus den [Übersetzungen](#übersetzungen) der App, sonst unverändert |
| `user` | `user` | angemeldete Person: `name`, `username`, `email`, `groups`, `language` (z. B. `"de"`, `"en"`; zeitgesteuert oder Gäste: `None`) |
| `event`, `params` | `event`, `params` | Auslöser und Parameter der Adresse (`?linie=3` → `params["linie"]`); Button-Skripte bekommen die Parameter der Seite, auf der der Button steht, und ihre Eingabefelder. In `event["trigger"]` steht der Auslöser, nach dem Speichern dazu `event["table"]`, `["created"]` und `["id"]` |
| `record` | – | der gespeicherte Eintrag (nur „nach dem Speichern“) |
| `schicht`, `vorige_schicht` | – | laufende und vorige Schicht beim Start des Laufs, auch in Automatisierungen: `schicht["name"]`, `["datum"]` (Schichttag), `["beginn"]`, `["ende"]` als Text, z. B. `2026-12-22T22:00:00+01:00`. `schicht` ist in einer Lücke `None` |
| `letzte_schichten` | – | die letzten bis zu 6 beendeten Schichten in derselben Form, neueste zuerst. Damit holt ein zeitgesteuertes Skript nach, was ausgefallen ist, während der Hintergrunddienst stand |
| `platz` | – | Linie und Station des Geräts, das die Seite zeigt: `platz["linie"]`, `platz["station"]`; bei Tafeln die Angaben des Geräts, sonst aus dem Baustein „Arbeitsplatz“. Ohne Platz und in Skripten ohne Seite leere Texte; in Automatisierungen gibt es `platz` nicht |

Einträge sind Dictionaries mit `id`, den Kurznamen der Felder, `created_at` und
`updated_at`.

In [Automatisierungen](#automatisierungen) gibt es `ui`, `user`, `record`, `session` und `platz` nicht;
`params` enthält dort die Daten aus `event["daten"]`. Auf [Tafeln](#tafeln-bildschirme-in-der-halle)
lesen Python-Skripte nur: Schreiben, `http.post_json` und `plugin` lehnt der Baukasten ab.

**Was Python-Skripte dürfen.** Python-Skripte laufen in einem eigenen Prozess
mit [RestrictedPython](https://restrictedpython.readthedocs.io/). Erlaubt sind
die üblichen Sprachmittel, eigene Funktionen und Klassen sowie die Module
`math`, `statistics`, `datetime`, `json`, `re`, `random`, `string`, `decimal`,
`collections`, `itertools`, `functools` (nur `reduce`, `partial`, `lru_cache`, `cache`,
`cmp_to_key` und `total_ordering`) und `time`. Nicht erlaubt sind Dateien, andere
Module, `eval`/`exec` und Namen, die mit `_` beginnen. Zugriff auf Daten gibt es
nur über die Befehle oben, und nur auf die eigene App und für sie freigegebene
Tabellen. Ein Lauf darf höchstens
10 Sekunden dauern, 512 MB Speicher belegen und 1.000 Befehle absetzen
(einstellbar, siehe [Konfiguration](#konfiguration)).

**Was JavaScript-Skripte dürfen.** JavaScript läuft im Browser der Person, die
die Seite öffnet, und mit ihren Rechten: Was sie in der Oberfläche nicht darf,
darf ihr Skript auch nicht. Der Code läuft abgeschottet (Sandbox-iframe mit
eigenem Worker): Er sieht weder die Seite noch Cookies und kann keine
Verbindungen ins Netz aufbauen. Freie SQL-Abfragen und Web-Requests gibt es
deshalb nur in Python. Der Code ist für alle, die die Seite öffnen, im Browser
lesbar: keine Passwörter oder Schlüssel hineinschreiben.

**Fehler.** Ein Fehler bricht nur das Skript ab, nie die Seite. Designer der App sehen
ihn auf der Seite mit Zeilennummer und einem Link zum Skript, andere Nutzer
nicht. Die letzten 10 Läufe stehen im Editor; bei Seitenaufrufen werden nur
fehlgeschlagene Läufe protokolliert.

### Python-Bibliothek (baukasten-client)

Für Programme außerhalb des Baukastens, etwa Auswertungen in Jupyter, Excel-
Importe oder andere Dienste, gibt es eine Python-Bibliothek ohne weitere
Abhängigkeiten. Sie spricht die [API](#api) an, und ihre Befehle heißen wie in den
Skripten, damit sich Code zwischen beiden übertragen lässt. `.sum` und `.avg` gibt es
nicht; `.all()` und `.filter()` laden ohne `limit` alles.

```
pip install ./clients/python
```

```python
from baukasten_client import Client, BaukastenError

bk = Client("https://baukasten.example.com", app="inventar", key="bk_…")
geraete = bk.table("gerate")

print(geraete.count(kategorie="IT"))
for g in geraete.iter(aktiv=True):          # lädt seitenweise nach
    print(g["bezeichnung"], g["preis"])

neu = geraete.create(bezeichnung="Kamera", kategorie="IT", preis=499.5)
geraete.update(neu["id"], standort="Lager")

try:
    geraete.create(kategorie="Unbekannt")
except BaukastenError as e:
    print(e.status, e.fields)               # 400 und die Fehler je Feld
```

Weitere Befehle: `bk.describe()` (Tabellen und Felder), `.replace(id, daten)`
(Eintrag vollständig ersetzen), `bk.call("name", …)` (eigener Endpunkt),
`bk.request("POST", "ausloesen/<skript>/", data={…})` (Automatisierung starten). Bei
einem Server mit Zertifikat einer internen Zertifizierungsstelle:
`Client(…, cafile="firmen-ca.pem")`. Einzelheiten stehen in
`clients/python/README.md`.

### Einen Baustein in den Kern aufnehmen

Ein neuer Standard-Baustein liegt in einem eigenen Ordner `builder/bausteine/<name>/` und
wird beim Start automatisch gefunden. Den Ordner legt ein Befehl an:

```
python manage.py baustein_neu kpi_ampel --label "KPI-Ampel" --gruppe Auswertung --einstellungen entity,field,grenze:number
```

| Datei | Inhalt |
|---|---|
| `__init__.py` | `register(...)`: Name, Einstellungen, Gruppe, `prepare`-Funktion für die Daten, `template=` und `svg=` (Symbol im Designer) |
| `baustein.html` | Anzeige; bekommt `p` (Einstellungen) und alles, was `prepare` liefert |
| `test_<name>.py` | Tests mit `builder.testing.render_baustein(app, "kpi_ampel", user=…, entity=…)` |

`--symbol` und `--hinweis` setzen Symbol und Kurztext in der Bausteinliste. Der Befehl trägt den
Baustein in den Bausteinvertrag ein und nennt die nächsten Schritte (Übersetzung, Tests,
Handbuch). Kommt später eine Einstellung dazu, ergänzt `python manage.py bausteinvertrag` den
Vertrag; entfernt wird darin nie etwas, damit gespeicherte Seiten weiter funktionieren.
Ansehen lässt er sich danach unter **Designer → Eigene
Bausteine → Galerie** (`/designer/bausteine/galerie/`): Dort erscheint jeder Baustein mit
Beispieldaten, ohne dass etwas gespeichert wird. Ein Beispiel für den Aufbau ist
`builder/bausteine/details/` (Aufklappbereich).

![Baustein-Galerie: jeder Baustein als Karte mit Beispieldaten, Gruppen oben und Suche](bilder/bausteine-galerie.png)

Ältere Bausteine liegen noch verteilt: `register(...)` in `builder/bausteine/blocks.py`, ein Zweig in
`builder/templates/builder/block.html`, ein Symbol in `ICONS` in `static/builder/designer.js`.
Sie ziehen nach und nach in eigene Ordner um; Schlüssel und Einstellungen bleiben dabei gleich.

Bausteine mit mehreren Tabellen geben Feld-Einstellungen ein `"of"` mit:
`{"type": "field", "of": "target"}` zeigt die Felder der Tabelle aus der
Einstellung `target`; nennt `of` ein Verweisfeld, die Felder der Tabelle, auf die
es verweist. Designer und KI-Prüfung werten das aus.

Interaktive Bausteine (Einsatzplanung, Kanban, Checkliste, Schieberegler) melden
ihre Aktion bei `register(..., action=funktion)` an und schicken Aktionen als JSON an
`/a/<app>/p/<seite>/b/<baustein>/aktion/` (`views.block_action`). Was erlaubt
ist, liest der Server aus den gespeicherten Einstellungen des Bausteins, nie aus
der Anfrage; geschrieben wird über `TableOps` mit den Rechten der Person. Eine
Antwort 409 mit `confirm: true` ist eine Rückfrage: Der Browser zeigt sie mit
`BaukastenDialog.confirm` und schickt die Aktion mit `force: true` erneut.
Ziehen und Ablegen liefert `BaukastenDnD.register(selector, {accepts, drop})`
aus `dnd.js`.

Der Test `test_every_block_type_renders` prüft automatisch, dass sich jeder
registrierte Baustein fehlerfrei anzeigen lässt.

### Übersetzungen pflegen

Deutsch ist die Ausgangssprache im Code. Texte werden mit `gettext` (Python),
`{% translate %}` (Vorlagen) und `gettext()` (JavaScript) markiert. Nach
Textänderungen, im Hauptordner:

```
python manage.py uebersetzungen pruefen       (welche Texte fehlen?)
python manage.py uebersetzungen ergaenzen     (neue Texte leer in die .po-Dateien)
(Übersetzungen in builder/locale/en/LC_MESSAGES/*.po eintragen)
python manage.py uebersetzungen kompilieren   (.mo-Dateien erzeugen)
```

Das geht ohne GNU gettext, also auch unter Windows. Der Test
`InterfaceTranslationTests` schlägt fehl, solange ein Text der Oberfläche keine
englische Übersetzung hat oder die `.mo`-Dateien nicht zu den `.po`-Dateien passen.
Datumsformate laufen ebenfalls durch die Übersetzung (`gettext("l, j. F Y")` wird
auf Englisch `l, F j, Y`). Mit GNU gettext gehen weiterhin
`django-admin makemessages -l en` und `compilemessages` im Ordner `builder/`. Die kompilierten `.mo`-Dateien sind
Build-Ausgabe und nicht im Repository: Der Start (lokal, Codespaces, Tests) erzeugt sie, wenn sie
fehlen oder älter als die `.po`-Datei sind, das Image beim Bauen; gettext ist dafür nicht nötig. Eine weitere Sprache kommt
über `LANGUAGES` in `config/settings.py` und einen neuen Ordner unter
`locale/` dazu; der Sprachumschalter in `templates/builder/_language.html`
braucht dann einen weiteren Knopf. Handbuch und Tafel-Anleitung haben je Sprache
eine Datei in `docs/` (`HANDBUCH.md`, `HANDBOOK.en.md`, `TAFELN.md`, `TAFELN.en.md`);
die Hilfe zeigt die zur Sprache der Oberfläche passende. `python manage.py doku pruefen` meldet, wenn beide in Gliederung,
Codeblöcken oder Tabellenzeilen voneinander abweichen.

---

## 4. Betreiben

### Konfiguration

Alles Umgebungsabhängige kommt aus Umgebungsvariablen. Einige Werte lassen sich zusätzlich unter `/admin/` →
Einstellungen ändern; was dort steht, geht vor (siehe [Verwaltung](#verwaltung-admin)).

| Variable | Bedeutung |
|---|---|
| `SECRET_KEY` | langer Zufallswert; Pflicht, sobald `DEBUG` nicht gesetzt ist |
| `DATABASE_URL` | z. B. `postgres://user:pass@host:5432/baukasten`; ohne Angabe SQLite |
| `SQLITE_WAL` | `1`: SQLite im Dauerbetrieb mit WAL, IMMEDIATE-Transaktionen und Zeitlimit (z. B. Raspberry Pi, `pi-zero/`) |
| `SQLITE_TIMEOUT` | Wartezeit in Sekunden bei gesperrter SQLite-Datenbank, Standard 20 (nur mit `SQLITE_WAL`) |
| `ALLOWED_HOSTS` | Hostnamen der Anwendung, kommagetrennt |
| `CSRF_TRUSTED_ORIGINS` | z. B. `https://baukasten.example.com` |
| `HTTP_ALLOWED_HOSTS` | Hosts, die Web-Requests, [Webhooks](#ereignisse-an-andere-systeme-webhooks) und KI-Modelle erreichen dürfen, kommagetrennt |
| `HTTP_TIMEOUT` | Zeitlimit für Web-Requests in Sekunden, Standard 10 |
| `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` | Anmeldung über Keycloak, siehe unten |
| `OIDC_ONLY` | `1` blendet die lokale Anmeldung aus |
| `OIDC_GROUPS_CLAIM` | Name der Angabe mit den Gruppen, Standard `groups` |
| `OIDC_PROVIDER` | `keycloak` (Standard), `entra` oder `generic`, siehe [Anmeldung über Keycloak](#anmeldung-über-keycloak) |
| `OIDC_AUTHORIZATION_ENDPOINT`, `OIDC_TOKEN_ENDPOINT`, `OIDC_USERINFO_ENDPOINT`, `OIDC_JWKS_ENDPOINT`, `OIDC_LOGOUT_ENDPOINT` | Endpunkte des Anbieters; Pflicht bei `generic`, sonst zum Überschreiben |
| `OIDC_GROUP_MAP` | Gruppen-IDs in Namen übersetzen (Entra ID): `<id>=Name,<id2>=Name2` |
| `EMBED_HOSTS` | https-Hosts, die der Baustein „Einbettung“ zeigen darf, kommagetrennt |
| `CONNECTION_CHECK_MINUTES` | Verbindungen so oft prüfen, Standard 10, 0 = nie |
| `CONNECTION_SECRET_<NAME>` | Geheimnis für Verbindungen, in den Einstellungen `{secret:NAME}` |
| `OIDC_SCOPES` | angefragte Scopes, Standard `openid email profile` |
| `OIDC_GROUP_PREFIX` | nur Gruppen mit diesem Präfix übernehmen (Präfix wird entfernt), Standard leer |
| `OIDC_VERIFY_SSL` | Zertifikat des Identity-Providers prüfen: `1` (Standard), `0` oder Pfad zu einer CA-Datei |
| `CACHE_BACKEND` | Zwischenspeicher erzwingen: `redis`, `database` oder `memory`; Standard ergibt sich aus `REDIS_URL` und `DEBUG` |
| `COOKIE_SECURE` | Cookies nur über HTTPS, Standard `true`; nur für lokale Installationen ohne TLS `false` |
| `SECURE_SSL_REDIRECT` | http auf https umleiten (sonst macht es der Ingress), Standard `false` |
| `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD` | HSTS: Browser nutzen so viele Sekunden lang nur HTTPS; Standard 0 (aus), im Manifest ein Jahr |
| `OIDC_DESIGNER_ROLE` | Rolle für den Designer, Standard `baukasten-designer` |
| `DATASOURCE_<NAME>` | eine Datenquelle, siehe [Datenquellen einrichten](#datenquellen-einrichten) |
| `SCRIPT_TIMEOUT` | Zeitlimit für Python-Skripte in Sekunden, Standard 10 |
| `SCRIPT_MEMORY_MB` | Speichergrenze je Python-Skript (nur Linux), Standard 512 |
| `SCRIPT_MAX_CALLS` | Befehle je Skriptlauf, Standard 1000 |
| `AUTOMATION_PARALLEL` | gleichzeitige Läufe von Automatisierungen (Dauerläufer zählen nicht mit), Standard 4 |
| `AUTOMATION_MEMORY_MB` | Speichergrenze je Lauf einer Automatisierung (nur Linux), Standard 2048, im Manifest 1024 |
| `AUTOMATION_MAX_TIMEOUT_MINUTES` | längstes Zeitlimit, das ein Skript einstellen darf, Standard 240 |
| `AUTOMATION_MAX_CALLS` | Befehle (`app.table`, `db`, `secret`) je Lauf, Standard 0 = unbegrenzt |
| `SCRIPT_SECRET_<NAME>` | Geheimnis für Automatisierungen, im Skript `secret("NAME")`; nur im Hintergrunddienst setzen |
| `REDIS_PASSWORD` | Passwort für Redis aus `k8s/redis.yaml` |
| `AUDIT_RETENTION_DAYS` | Änderungsprotokoll nach so vielen Tagen löschen, Standard 365, 0 = nie |
| `METRICS_TOKEN` | Schlüssel für `/metrics` (Kennzahlen für Prometheus, siehe docs/BETRIEB.md); leer = abgeschaltet |
| `AI_WRITES` | Änderungen je KI-Zugang in 10 Minuten (`/mcp/designer/`), Standard 30, 0 = keine Grenze |
| `KI_ANFRAGEN_PRO_TAG` | Fragen je Person und Tag an den Baustein KI-Chat, Standard 200, 0 = keine Grenze |
| `KI_TIMEOUT` | Gesamtzeit einer Antwort des KI-Chats in Sekunden (mehrere Modell-Aufrufe), Standard 45; unter `GUNICORN_TIMEOUT` halten |
| `KI_LITELLM_URL`, `KI_MODELFARM_URL` | Adresse der Anbieter für „KI-Modelle“ je App, bis `/v1`, z. B. `https://litellm.example.com/v1`. Der Host gilt damit als freigegeben |
| `KI_LITELLM_SCHUTZKLASSE`, `KI_MODELFARM_SCHUTZKLASSE` | höchste Schutzklasse der Daten, die an den Anbieter gehen dürfen (`SC1`–`SC3`), Standard `SC1` |
| `KI_LITELLM_WERKZEUGE`, `KI_MODELFARM_WERKZEUGE` | Modelle des Anbieters können Werkzeuge aufrufen („In Tabellen nachsehen“), Standard `1` |
| `KI_LITELLM_NAME`, `KI_MODELFARM_NAME` | Anzeigename des Anbieters, Standard „LiteLLM“ bzw. „Bosch Model Farm“ |
| `KI_SCHLUESSEL_KEY` | Schlüssel, mit dem die API-Schlüssel der Apps in der Datenbank verschlüsselt werden; leer: aus `SECRET_KEY` abgeleitet. Nach einer Änderung müssen Verwalter die API-Schlüssel neu eingeben. Vor einem Wechsel des `SECRET_KEY` hier den alten `SECRET_KEY` eintragen, dann bleiben sie lesbar |
| `PUBLIC_RATE` | Anfragen von Gästen auf öffentlichen Seiten je Adresse und Minute, Standard 120, 0 = keine Grenze |
| `TABLEAU_HOSTS`, `TABLEAU_CONNECTED_APP_*`, `TABLEAU_USER_ATTRIBUTE` | Tableau einbetten, siehe [Tableau](#tableau) |
| `DEFAULT_USER_GROUPS` | Gruppen, zu denen jede Person automatisch gehört, Standard `Viewer` |
| `REDIS_URL` | gemeinsamer Zwischenspeicher in Redis; leer = Tabelle in PostgreSQL, siehe [Skalierung](#skalierung-und-last) |
| `GUNICORN_WORKERS`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT` | Prozesse und Threads je Pod, Standard 3, 4 und 60 s |
| `GUNICORN_GRACEFUL_TIMEOUT`, `GUNICORN_MAX_REQUESTS` | Zeit für laufende Anfragen beim Beenden (Standard wie `GUNICORN_TIMEOUT`, mindestens 30 s) und Anfragen, nach denen sich ein Prozess erneuert (Standard 2000) |
| `GUNICORN_FORWARDED_ALLOW_IPS` | von diesen Adressen nimmt gunicorn Angaben eines Proxys an, Standard `127.0.0.1` |
| `DB_CONN_MAX_AGE` | wie lange Datenbankverbindungen offen bleiben, Standard 60 s |
| `QUERY_TIMEOUT` | Zeitlimit für Abfragen, auf die eine Seite wartet, Standard 25 s |
| `SYNC_TIMEOUT` | Zeitlimit für das Spiegeln im Hintergrund, Standard 300 s |
| `QUERY_PARALLEL` | gleichzeitige Abfragen je Datenquelle im ganzen Cluster, Standard 4 |
| `QUERY_PARALLEL_<NAME>` | dasselbe für eine einzelne Quelle, z. B. `QUERY_PARALLEL_DWH=2` |
| `QUERY_WAIT` | Sekunden, die eine Anfrage auf einen freien Platz wartet, Standard 2 |
| `LAZY_QUERIES` | `false` lädt Abfrage-Bausteine direkt mit der Seite statt danach |
| `ALERT_CHANNEL` | Alarmierung bei Hintergrund-Fehlern und Fehler 500: `off` (Standard), `teams` (Microsoft-Teams-Webhook), `email` oder `api` (HTTP POST); auch unter `/admin/` → Einstellungen änderbar |
| `ALERT_TARGET` | Ziel der Alarmierung: Teams-Webhook-URL, E-Mail-Adresse(n) oder API-URL |
| `ALERT_AUTH_HEADER` | optionaler `Authorization`-Header für `ALERT_CHANNEL=api` (z. B. `Bearer …`) |
| `ALERT_REPEAT_MINUTES` | derselbe Fehler höchstens einmal in dieser Zeit (Minuten, Standard 60, 0 = jedes Mal). Alarm von außen, z. B. aus einem Update-Skript: `python manage.py alarm --titel "…" --text "…" [--schluessel …]`, siehe [Betrieb](BETRIEB.md#5-überwachung-und-alarme) |
| `PROBLEM_MELDEN_URL` | Link „Problem melden“ in Fußzeile und Fehlerseite, z. B. `https://github.com/<besitzer>/<repo>/issues/new?template=fehler.yml` oder `mailto:it@firma.de`; leer = kein Link |
| `READ_ONLY` | `1` = Nur-lesen-Modus (Wartung): ansehen ja, speichern nein; auch unter `/admin/` → Einstellungen schaltbar. Nur für Major-Updates, Datenbank-Umzug, Rücksicherung |
| `READ_ONLY_TEXT` | Text im Wartungs-Band während „Nur lesen“, z. B. „Großes Update bis ca. 19 Uhr“ |
| `SHIFTS` | Schichtmodell, mit Semikolon getrennt, Standard `Früh=06:00-14:00;Spät=14:00-22:00;Nacht=22:00-06:00`; auch unter `/admin/` → Einstellungen, siehe [Schicht und Arbeitsplatz](#schicht-und-arbeitsplatz) |
| `LOGIN_MAX_FAILURES`, `LOGIN_LOCK_MINUTES` | Anmeldung nach so vielen Fehlversuchen so viele Minuten sperren, Standard 10 und 15, 0 = keine Sperre |
| `PROXY_HOPS` | so viele Proxys stehen vor der App (Ingress = 1, Load Balancer davor = 2); Anmeldesperre und `PUBLIC_RATE` nehmen dann die Adresse aus `X-Forwarded-For`. Standard 0, im Manifest 1 |
| `API_RATE` | Anfragen je API-Schlüssel und Minute, API und MCP-Server der App zusammen, Standard 600, 0 = keine Grenze |
| `CSP` | Content-Security-Policy: `on` (Standard), `report-only` oder `off` |
| `SESSION_HOURS`, `SESSION_SLIDING` | Sitzungsdauer in Stunden (Standard 336); `true` = Dauer ab der letzten Aktivität |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `EMAIL_TIMEOUT`, `DEFAULT_FROM_EMAIL` | SMTP-Relay für Alarme per E-Mail (`EMAIL_TIMEOUT` in Sekunden, Standard 10) |
| `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY` | Firmenproxy für ausgehende Verbindungen, siehe [Firmenproxy und eigene Zertifizierungsstelle](#firmenproxy-und-eigene-zertifizierungsstelle) |
| `REQUESTS_CA_BUNDLE`, `SSL_CERT_FILE` | Zertifikatsspeicher für ausgehende TLS-Verbindungen; im Image auf den Systemspeicher gesetzt |
| `LOG_LEVEL` | Standard `INFO` |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | Verwalter-Konto, das `python manage.py lokal_einrichten` anlegt; Name Standard `admin`, Passwort Pflicht, solange es das Konto nicht gibt |
| `ALLOW_SQLITE_IN_PROD` | `1` schaltet die Warnung vor SQLite ohne `DEBUG` in `check --deploy` ab |
| `DEBUG` | nur lokal auf `1` |

### Firmenproxy und eigene Zertifizierungsstelle

In vielen Firmennetzen gehen Verbindungen nach außen über einen Proxy, der TLS aufbricht und
mit einer Firmen-CA neu signiert. Interne Dienste (Keycloak, Datenbanken, Tableau) haben oft
ebenfalls Zertifikate dieser CA. Ohne Vorbereitung scheitern dann schon der Bau des Images
(`pip install`: `CERTIFICATE_VERIFY_FAILED`) und später jede ausgehende Verbindung.

**Image bauen:** Stammzertifikate als `.crt` (PEM) nach `docker/ca/` legen (nicht ins
öffentliche Repository, steht in `.gitignore`; siehe `docker/ca/LIESMICH.txt`). Proxy und
Paketspiegel gelten nur beim Bauen und landen nicht im Image:

```
docker build --build-arg HTTPS_PROXY=http://proxy.firma:8080 --build-arg NO_PROXY=.firma \
             --build-arg PIP_INDEX_URL=https://artifactory.firma/api/pypi/pypi/simple \
             -t registry.firma/baukasten:1.1.0 .
```

Das Image setzt `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE` und `PIP_CERT` auf den Zertifikatsspeicher
des Systems (`/etc/ssl/certs/ca-certificates.crt`). Damit vertrauen pip, requests, der
Keycloak-Login (`OIDC_VERIFY_SSL` kann zusätzlich auf eine eigene Datei zeigen), die
Datenbanktreiber und die Alarmierung den Firmen-Zertifikaten.

**Im Cluster:** `HTTPS_PROXY`, `HTTP_PROXY` und `NO_PROXY` in der ConfigMap setzen (Vorlage in
`k8s/app.yaml`). `NO_PROXY` muss alle Ziele im Cluster und im Firmennetz enthalten, die nicht
über den Proxy gehen, mindestens `localhost,127.0.0.1,.svc,.cluster.local` und die Namen von
Datenbank und Redis. Wer das Image nicht neu bauen will, hängt eine vollständige CA-Datei
(öffentliche und Firmen-CAs) aus einer ConfigMap ein und lässt `REQUESTS_CA_BUNDLE` und
`SSL_CERT_FILE` darauf zeigen (Beispiel ebenfalls in `k8s/app.yaml`).

**Kommunikationsmatrix** für Firewall- und Proxy-Anträge:

| Von | Nach | Port | Wozu | Einstellung |
|---|---|---|---|---|
| Ingress | Pod `baukasten` | 8000 | Oberfläche, API, MCP | `k8s/app.yaml` |
| `baukasten`, `baukasten-worker` | PostgreSQL | 5432 | Datenhaltung | `DATABASE_URL` |
| `baukasten`, `baukasten-worker` | Redis (optional, im Cluster) | 6379 | Zwischenspeicher | `REDIS_URL` |
| `baukasten` | Keycloak bzw. Identity-Provider | 443 | Anmeldung | `OIDC_ISSUER` |
| `baukasten`, `baukasten-worker` | Datenbanken, Databricks | je Quelle | lesende Abfragen, Spiegeln | `DATASOURCE_<NAME>` |
| `baukasten`, `baukasten-worker` | freigegebene Web-Dienste | 443 | Web-Request-Baustein, Skripte, Erweiterungen | `HTTP_ALLOWED_HOSTS` |
| `baukasten`, `baukasten-worker` | KI-Anbieter | 443 | KI-Chat, Prüfung der Verbindung | `KI_LITELLM_URL`, `KI_MODELFARM_URL`, `HTTP_ALLOWED_HOSTS` |
| `baukasten-worker` | Empfänger von Webhooks | 443 | Ereignisse an andere Systeme | `HTTP_ALLOWED_HOSTS` |
| Tafeln | Ingress | 443 | Seiten unter `/tafel/` | – |
| Maschinendaten-Gateway | Ingress | 443 | Stundenwerte über die API; der Baukasten braucht keinen Weg ins Maschinennetz | – |
| `baukasten` | eingebettete Seiten (optional) | 443 | prüfen, ob sich eine Webseite auf Tafeln einbetten lässt | `EMBED_HOSTS` |
| Browser, Tafeln | Tableau Server/Cloud, eingebettete Seiten | 443 | eingebettete Dashboards und Seiten | `TABLEAU_HOSTS`, `EMBED_HOSTS` |
| `baukasten` | Tableau | 443 | Connected App (Anmeldung) | `TABLEAU_CONNECTED_APP_*` |
| `baukasten`, `baukasten-worker` | Teams-Webhook, SMTP-Relay oder Alarm-API | 443/25/587 | Alarmierung | `ALERT_CHANNEL`, `ALERT_TARGET` |
| `baukasten-worker` | **alles, was Automatisierungen brauchen** | – | echtes Python; mit NetworkPolicy eng begrenzen | – |
| Build-Umgebung | PyPI bzw. Paketspiegel, Container-Registry | 443 | nur beim Bauen | `PIP_INDEX_URL`, Basis-Image |
| Monitoring | Pod `baukasten`, `/metrics` | 8000 | Kennzahlen | `METRICS_TOKEN` |

Die Oberfläche lädt nichts von fremden Servern (keine CDNs, Schriften und Skripte liegen im
Image); Browser brauchen nur den Baukasten selbst und gegebenenfalls Tableau und die `EMBED_HOSTS`.

### Lokal mit Kubernetes (Docker Desktop)

Zum Ausprobieren der Kubernetes-Installation auf dem eigenen Rechner:

1. In Docker Desktop unter „Kubernetes“ einen Cluster anlegen, Typ **Kubeadm**
   (ein Knoten, nutzt die lokal gebauten Images direkt).
2. Im Baukasten-Ordner ausführen:
   ```
   powershell -ExecutionPolicy Bypass -File k8s\lokal\deploy.ps1 -OhneBeispiele
   ```
3. http://localhost:8080 öffnen, mit `admin` anmelden. Das Passwort steht in
   `k8s\lokal\geheim.env` (`ADMIN_PASSWORD`).

Das Skript baut das Image, legt beim ersten Lauf Zufalls-Zugangsdaten an,
startet PostgreSQL im Cluster, migriert, rollt aus und legt das Konto `admin` an.
Bei späteren Läufen bleibt die Datenbank in Betrieb; stehen Migrationen an, sichert
das Skript sie vorher nach `k8s\lokal\sicherungen\`. Fehlt `geheim.env`, obwohl es
die Datenbank schon gibt, bricht es ab, statt neue Zugangsdaten anzulegen
(Abhilfe im Betriebshandbuch, Abschnitt 3).
Ohne `-OhneBeispiele` versucht es zusätzlich, die Beispiel-Apps anzulegen; die
Inventar-Demo kann im Cluster ihre Beispiel-Datenquelle nicht schreiben, daher
bricht das Skript dann am Ende ab. Die Einwilligungs-App legst du danach so an:

```
kubectl -n baukasten exec deploy/baukasten -- python manage.py beispiel_einwilligung
```

**Vom Handy oder einem anderen Gerät im selben Netz testen:** Mit dem Schalter
`-ImNetzwerk` erlaubt das Skript zusätzlich die aktuelle Adresse des PCs im lokalen
Netz und zeigt sie am Ende an, etwa `http://192.168.2.10:8080`. Diese Adresse im
Browser des Handys öffnen (gleiches WLAN). Die Adresse vergibt der Router; ändert
sie sich, das Skript mit `-ImNetzwerk` noch einmal ausführen. Ohne den Schalter
ist beim nächsten Lauf wieder nur der PC selbst erlaubt. Nur im eigenen Netz
verwenden, und das Heim-WLAN in Windows als „Privates Netzwerk“ einstufen.

Für ein Update dasselbe Skript noch einmal ausführen. Es nutzt dieselben
Manifeste wie die Produktion; was lokal anders ist (kein TLS, Dienst auf
localhost:8080, keine Registry, `host.docker.internal` für Container wie n8n
erlaubt), steht in `k8s/lokal/kustomization.yaml`.
Protokoll des letzten Laufs: `k8s\lokal\letzter-lauf.log`. Alles wieder
entfernen: `kubectl delete namespace baukasten`.

Startet Docker Desktop immer wieder neu, hat die WSL-VM meist zu wenig oder zu
viel Speicher: genug für Kubernetes geben (`memory=` in
`%USERPROFILE%\.wslconfig`), aber genug für Windows übrig lassen.

### Kubernetes

Die Anwendung ist zustandslos: Sitzungen und Daten liegen in der Datenbank.
Mehrere Replicas laufen ohne Sticky Sessions.

```
Image: ghcr.io/turksat46/baukasten:1.0.0  (baut der Workflow „Release“ beim Tag v1.0.0;
                                          eigene Registry: spiegeln und in k8s/*.yaml eintragen)

kubectl apply -f k8s/secret.yaml          (aus secret.example.yaml erstellen)
kubectl apply -f k8s/migrate-job.yaml     (legt Tabellen an bzw. aktualisiert sie)
kubectl apply -f k8s/app.yaml
kubectl apply -f k8s/worker.yaml          (Hintergrunddienst, siehe unten)
kubectl apply -f k8s/networkpolicy.yaml   (Netzwerkregeln, vorher Adressbereiche anpassen)
kubectl exec deploy/baukasten -- python manage.py createsuperuser
```

Vorher in den Manifesten Image, Hostname und Ingress-Klasse anpassen. Bei jeder
neuen Version zuerst den Migrations-Job, dann das Deployment ausrollen.
`/healthz` zeigt, dass der Prozess lebt, `/readyz` zusätzlich die Datenbankverbindung
(Readiness-Probe). TLS und die Weiterleitung von http auf https
übernimmt der Ingress.

### Skalierung und Last

**Grundsatz:** Alle Apps laufen gemeinsam in denselben Pods; eine App ist
Daten, kein eigener Dienst. Wie viele Pods laufen, hängt von der Gesamtlast ab,
nicht von der Zahl der Apps. Der Zustand liegt vollständig in PostgreSQL und im
Zwischenspeicher, daher kann jeder Pod jede Anfrage beantworten.

**Gleichzeitige Anfragen.** gunicorn läuft mit Threads (`gunicorn.conf.py`):
je Pod `GUNICORN_WORKERS × GUNICORN_THREADS` gleichzeitige Anfragen, Standard
3 × 4 = 12. Mehr Pods gibt es automatisch über den HorizontalPodAutoscaler in
`k8s/app.yaml` (2 bis 6 Pods bei 70 % CPU). Updates rollen ohne Ausfall aus
(erst neuer Pod, dann alter weg), und bei Wartung der Knoten bleibt immer ein Pod
erreichbar.

**Datenbankverbindungen mitrechnen.** Jeder Thread hält eine Verbindung zu
PostgreSQL. Grob: höchstens Pods × Workers × Threads + 5 für den Hintergrund.
Mit den Standardwerten und 6 Pods sind das 6 × 3 × 4 + 5 = 77; PostgreSQL
erlaubt standardmäßig 100. Wer mehr Pods oder Threads einstellt, erhöht
`max_connections` oder setzt einen Verbindungs-Pool wie PgBouncer davor.

**Zwischenspeicher.** Ohne weitere Einstellung liegt er in einer Tabelle der
eigenen Datenbank (`baukasten_cache`, legt der Migrations-Job an). Das reicht
für den Anfang und braucht keinen zusätzlichen Dienst. Bei vielen Pods und
vielen Live-Abfragen ist Redis schneller: `k8s/redis.yaml` einspielen oder
einen vorhandenen Redis nutzen und `REDIS_URL` im Secret setzen. Der Cache ist
nur Zwischenspeicher; fällt er aus, gehen keine Daten verloren.

**Externe Datenquellen unter Last.** Drei Schutzmechanismen sorgen dafür, dass
eine langsame Quelle (typisch: Databricks) nicht den ganzen Baukasten
ausbremst:

| Mechanismus | Wirkung | Einstellung |
|---|---|---|
| Nachladen | Seiten erscheinen sofort; Abfrage-Bausteine laden danach. Ein Baustein, der warten müsste, belegt keinen Thread, sondern der Browser fragt nach 2 Sekunden erneut. | `LAZY_QUERIES` |
| Gemeinsames Ergebnis | Dieselbe Abfrage läuft im ganzen Cluster nur einmal gleichzeitig; alle anderen bekommen ihr Ergebnis oder den letzten Stand. Bei Fehlern wird bis zu 24 Stunden der letzte Stand gezeigt. | „Ergebnis zwischenspeichern“ je Abfrage |
| Limit je Quelle | Höchstens so viele Abfragen gleichzeitig je Quelle, über alle Pods. Wer keinen Platz bekommt, erhält „ausgelastet“ statt zu warten. | `QUERY_PARALLEL`, `QUERY_PARALLEL_<NAME>`, `QUERY_WAIT` |
| Zeitlimits | Seiten warten höchstens `QUERY_TIMEOUT` (25 s). Das Spiegeln im Hintergrund darf `SYNC_TIMEOUT` (300 s) brauchen. | `QUERY_TIMEOUT`, `SYNC_TIMEOUT` |

`GUNICORN_TIMEOUT` muss über `QUERY_TIMEOUT` liegen. `QUERY_PARALLEL` richtet
sich nach dem, was die Quelle verträgt: Für ein kleines Databricks-Warehouse sind
2 bis 4 sinnvoll, für eine PostgreSQL-Replik eher 10.

**Gemessen** mit einem Pod (2 Worker × 4 Threads), Cache in PostgreSQL und
einer Datenquelle, deren Abfragen je 3 Sekunden dauern, Limit 2 gleichzeitig:
40 Personen öffnen gleichzeitig 10 verschiedene Live-Seiten.

| | ohne letzten Stand im Cache | mit letztem Stand |
|---|---|---|
| Seite sichtbar | nach 0,2 s | nach 0,2 s |
| Daten da | Median 17 s, spätestens 32 s | Median 0,4 s, spätestens 3,4 s |
| eine andere Seite nebenbei | Median 16 ms, 95 % unter 25 ms | Median 18 ms, 95 % unter 40 ms |
| Abfragen gleichzeitig an der Quelle | höchstens 2 | höchstens 2 |

Ohne Cache dauert es länger, weil die Quelle bewusst nur 2 Abfragen gleichzeitig
bekommt (10 × 3 s ÷ 2 = mindestens 15 s). Wichtig ist: Der Rest des Baukastens
bleibt dabei schnell, und die Quelle wird nie überlastet.

**Wann eine eigene Installation?** Muss eine App hart von den anderen getrennt
sein (geschäftskritisch, sehr viel Last, besondere Datenregeln), bekommt sie ein
eigenes Baukasten-Deployment mit eigener Datenbank: dasselbe Image, zweimal
installiert. Für alles andere ist die gemeinsame Installation einfacher und
günstiger.

### Datenquellen einrichten

Jede Datenquelle ist eine Umgebungsvariable `DATASOURCE_<NAME>` mit einer
Verbindungsadresse. Der Teil nach `DATASOURCE_` wird in Kleinbuchstaben zum
Namen, den Designer auswählen. Die Adressen enthalten Zugangsdaten und gehören
deshalb ins Kubernetes-Secret (`k8s/secret.example.yaml`).

```
DATASOURCE_LAGER=postgresql://leser:PASSWORT@db.example.com:5432/lager
DATASOURCE_DWH=databricks://token:dapi…@adb-123.azuredatabricks.net/sql/1.0/warehouses/abc?catalog=main&schema=werk
DATASOURCE_ALT=mssql://leser:PASSWORT@sql.example.com:1433/alt?driver=ODBC+Driver+18+for+SQL+Server
DATASOURCE_SHOP=mysql://leser:PASSWORT@mysql.example.com:3306/shop
```

Sonderzeichen in Passwort oder Token müssen URL-kodiert werden (`/` als `%2F`,
`@` als `%40`).

| Art | Treiber | Hinweis |
|---|---|---|
| PostgreSQL | `psycopg`, enthalten | Sitzung wird nur lesend geöffnet |
| Databricks | `databricks-sql-connector`, enthalten | Server-Hostname und HTTP-Pfad aus den Verbindungsdetails des SQL-Warehouse; Token eines Service Principal mit Leserechten; zusätzliche Grenze für das Zeitlimit mit `&timeout=Sekunden` |
| SQL Server | `pyodbc` plus ODBC-Treiber 18, **nicht enthalten** | im Dockerfile nachinstallieren; Verbindung mit `ApplicationIntent=ReadOnly` |
| MySQL, MariaDB | `pymysql`, enthalten | `mysql://…` oder `mariadb://…`; Sitzung wird nur lesend geöffnet |

**Wichtig:** Der Baukasten lässt nur Abfragen zu, die mit `SELECT` oder `WITH`
beginnen, und weist verändernde Befehle zurück. Diese Prüfung ist eine
Absicherung, kein Ersatz für Rechte: Lege für jede Datenquelle einen
Datenbank-Benutzer an, der **nur lesen** darf, und nur die Tabellen, die
gebraucht werden. Jede Abfrage hat ein Zeitlimit: 25 Sekunden für Seiten
(`QUERY_TIMEOUT`), 300 Sekunden beim Spiegeln (`SYNC_TIMEOUT`); bei Databricks
begrenzt `&timeout=` in der Adresse zusätzlich. Live-Ergebnisse sind auf 2.000 Zeilen begrenzt, gespiegelte auf 50.000.

Datenquellen aus der Umgebung können alle Designer nutzen; [Verbindungen](#verbindungen) lassen
sich auf einzelne Apps beschränken. Die Ergebnisse gespeicherter Abfragen kann jede Person
sehen, die die App benutzen darf. Meldet die Datenbank einen Fehler (Verbindung, SQL), sehen den
Wortlaut im CSV-Export und in JavaScript-Skripten nur Personen, die die App bearbeiten dürfen;
alle anderen lesen „Die Abfrage ist fehlgeschlagen“, die Einzelheiten stehen im
Server-Protokoll.

### Verbindungen

Statt über `DATASOURCE_<NAME>` lassen sich Datenquellen auch unter `/admin/` → **Verbindungen**
einrichten, ohne Neustart. Der Typ ist ein Treiber (eingebaut oder aus einem Plugin); das
Formular für die Einstellungen kommt vom Treiber. **Zugangsdaten nie im Klartext:** in den
Einstellungen steht `{secret:LAGER}`, der Wert kommt aus `CONNECTION_SECRET_LAGER` (Secret
`baukasten-verbindungen`, Vorlage in `k8s/secret.example.yaml`). Unter „Nur für diese Apps“
lässt sich eine Verbindung auf einzelne Apps beschränken; andere Apps sehen sie nicht und
können sie auch über Skripte nicht abfragen.

Der Hintergrunddienst prüft aktive Verbindungen alle `CONNECTION_CHECK_MINUTES` (Standard 10)
und alarmiert bei Ausfall; das Ergebnis steht in der Liste und unter `/metrics` als
`baukasten_connection_up`. Sofort prüfst du mit der Aktion „Jetzt prüfen“ in der Liste. Für Firewall- und
Proxy-Anträge listet ein Befehl alle ausgehenden Ziele (mit `--hosts` nur die Hostnamen):

```
python manage.py kommunikationsmatrix
```

**KI-Modelle** sind ebenfalls Verbindungen: Art „KI-Modell“, Typ `openai`. Einstellungen:
Basis-URL bis `/v1` (z. B. `https://litellm.example.com/v1`), Modellname, Schlüssel als
`{secret:LITELLM}`, **höchste Schutzklasse** (`SC1`, `SC2` oder `SC3`) und ob das Modell
Werkzeuge aufrufen kann. Der Host muss in `HTTP_ALLOWED_HOSTS` stehen. Die Prüfung ruft
`/models` auf. Mehrere Modelle mit unterschiedlicher Schutzklasse sind möglich, z. B. LiteLLM
bis SC2 und die interne Model Farm bis SC3. Genutzt werden sie vom Baustein [KI-Chat](#ki-chat).

**Schutzklasse einer Datenquelle:** Jede Verbindung der Art „Datenquelle“ hat unter „Freigabe“ eine
Schutzklasse (Standard SC1, Maschinendaten mindestens SC2). Apps, deren Abfragen oder Skripte die Quelle nutzen,
haben mindestens diese Schutzklasse ([Schutzklasse und Data Owner](#schutzklasse-und-data-owner)).
Für KI-Modelle gilt stattdessen die höchste Schutzklasse in den Einstellungen.

### Hintergrundarbeiten

Der **Hintergrunddienst** `python manage.py hintergrund --dauerhaft` startet,
überwacht und stoppt die Skripte der [Automatisierungen](#automatisierungen).
Alle 30 Sekunden erledigt er außerdem die zeitgesteuerten Skripte normaler Apps
und das Spiegeln von Abfragen. In Kubernetes ist das das Deployment
`baukasten-worker` aus `k8s/worker.yaml`: genau ein Pod, der dauerhaft läuft
und den früheren CronJob ersetzt (beim Umstieg
`kubectl delete cronjob baukasten-hintergrund`). Ohne `--dauerhaft` erledigt der
Befehl nur einmal die Arbeiten normaler Apps, keine Automatisierungen.

So arbeitet der Dienst:

- Jeder Lauf ist ein eigener Prozess. Bis zu `AUTOMATION_PARALLEL` Läufe
  arbeiten gleichzeitig, Dauerläufer zusätzlich. Der Pod braucht daher Speicher
  für diese Läufe; im Manifest ist die Grenze 4 GiB.
- Dass ein Skript nicht zweimal läuft, sichert eine Sperre in der Datenbank mit
  einem Lebenszeichen alle zwei Sekunden. Stirbt der Pod hart, gibt der nächste
  Dienst die Sperren nach 90 Sekunden frei und vermerkt den Lauf als
  „abgebrochen“.
- Beim Beenden (Deploy, Neustart) bekommen laufende Skripte SIGTERM und haben
  zehn Sekunden zum Aufräumen. Sie gelten dann als „abgebrochen“; Dauerläufer
  starten mit dem neuen Pod sofort wieder, geplante Skripte zum nächsten
  Termin.
- Ein Lebenszeichen in einer Datei dient der `livenessProbe`: Hängt der Dienst,
  startet Kubernetes ihn neu.

**Geheimnisse für Skripte** stehen im Secret `baukasten-skript-geheimnisse`
(Vorlage in `k8s/secret.example.yaml`, lokal `k8s\lokal\skript-geheim.env`),
je Eintrag `SCRIPT_SECRET_<NAME>`. Nur der Worker-Pod bekommt dieses Secret.
Alle Automatisierungen sehen alle Einträge; trage dort nur Zugänge ein, die
Automatisierer benutzen dürfen.

**Bibliotheken** für Automatisierungen stehen in `requirements-automation.in`
und landen beim Bauen im Image (eine Umgebung für alle).

Fehler stehen im Protokoll des Pods und in der App (bei Skripten unter „Letzte
Läufe“, bei Abfragen unter „Letzter Abgleich“).

**Außerdem** stellt der Dienst Ereignisse an [Webhooks](#ereignisse-an-andere-systeme-webhooks) zu, prüft
Verbindungen und räumt auf:

| Was | Wann gelöscht |
|---|---|
| Änderungsprotokoll | nach `AUDIT_RETENTION_DAYS` (Standard 365 Tage) |
| Ereignisse für Webhooks | nach 14 Tagen, offene bleiben |
| Skriptläufe | je Skript bleiben die letzten 20, je Automatisierung die letzten 30 |
| Abgelaufene Sitzungen | **nicht automatisch**: `python manage.py clearsessions`, siehe [Betrieb](BETRIEB.md#2-regelmäßige-aufgaben) |

### Anmeldung über Keycloak

Ohne `OIDC_`-Variablen melden sich Nutzer mit lokalen Konten an (Verwaltung
unter `/admin/`). Mit den Variablen zeigt die Anmeldeseite „Mit Firmenkonto
anmelden“.

In Keycloak:

1. Einen Client vom Typ „OpenID Connect“ mit Client-Authentifizierung anlegen.
2. Gültige Weiterleitungsadresse: `https://<host>/oidc/callback/`. Adresse nach
   dem Abmelden: `https://<host>/`.
3. Dem Client einen Mapper „Group Membership“ mit dem Namen `groups` geben und
   „Add to userinfo“ einschalten, damit Gruppen ankommen.
4. Die Rolle `baukasten-designer` anlegen und den Personen zuweisen, die Apps
   bauen.

Im Baukasten: `OIDC_ISSUER` ist die Adresse des Realms, zum Beispiel
`https://keycloak.example.com/realms/firma`. Client-ID und Secret kommen aus
dem Client.

Beim ersten Login wird der Nutzer angelegt. Name, E-Mail, Gruppen und die
Designer-Rolle werden bei **jedem** Login aus Keycloak übernommen; wer die Rolle
dort verliert, verliert sie beim nächsten Login auch hier. [Teams](#teams) bleiben dabei
unberührt, auch wenn Keycloak eine gleichnamige Gruppe schickt. Ein lokales Konto mit
Passwort wird nie von einem gleichnamigen Keycloak-Konto übernommen.

**Andere Anbieter.** `OIDC_PROVIDER=entra` für Microsoft Entra ID (Issuer
`https://login.microsoftonline.com/<tenant>/v2.0`, Gruppen als Objekt-IDs, Namen über
`OIDC_GROUP_MAP="<id>=Controlling,<id2>=Lager"`, Designer über die App-Rolle
`baukasten-designer` im Claim `roles`). Für jeden anderen Anbieter `OIDC_PROVIDER=generic`; die
Endpunkte liefert:

```
python manage.py oidc_endpunkte https://sso.example.com/realms/firma
```

### Rechte

| Wer | Darf |
|---|---|
| Nutzer | veröffentlichte Apps verwenden, die für alle oder für eine seiner Gruppen freigegeben sind; darin die Seiten, die für alle oder für eine seiner Gruppen sichtbar sind ([Wer eine Seite sieht](#wer-eine-seite-sieht)) und die Tabellen, die sie lesen oder ändern dürfen ([Tabellenrechte](#wer-eine-tabelle-liest-und-ändert)); öffentliche Seiten brauchen gar keine Anmeldung |
| Gerät (Tafel) | nur die dafür freigegebenen Seiten ansehen, siehe [Tafeln](#tafeln-bildschirme-in-der-halle) |
| Designer | eigene Apps und Apps, zu denen sie eingeladen sind, bearbeiten; neue Apps anlegen, eigene Bausteine anlegen, Teams anlegen |
| Team-Verantwortliche und Vertretung | Mitglieder ihres [Teams](#teams) pflegen; Verantwortliche zusätzlich umbenennen, weitergeben, löschen |
| Automatisierer | zusätzlich [Automatisierungen](#automatisierungen) anlegen und bearbeiten (echtes Python im Hintergrund) |
| Eigentümerin einer App | zusätzlich Mitbearbeiter verwalten, App löschen, [Schutzklasse und Data Owner](#schutzklasse-und-data-owner) setzen (SC3 nur Verwalter) |
| Verwalter (Superuser) | zusätzlich alle Apps im Designer und `/admin/`: Benutzer, Gruppen, alle Daten; Apps auf SC3 hochstufen |

Designer ist, wer in Keycloak die Designer-Rolle hat, oder lokal das Recht
„Darf Apps im Designer bearbeiten“ bzw. den Mitarbeiter-Status. Konten mit
Mitarbeiter-Status sehen außerdem den Link „Admin“ in der Kopfzeile.

Automatisierer ist, wer zur Gruppe **Automatisierer** gehört (das Update legt
sie mit beiden Rechten an; Mitglieder trägt ein Verwalter unter `/admin/` →
Gruppen ein, mit Keycloak eine gleichnamige Gruppe). Der Mitarbeiter-Status
allein reicht dafür nicht, denn Automatisierungen führen beliebigen Code auf dem
Server aus. Auch als Mitbearbeiter einladen lassen sich nur Automatisierer.

**Eigentümerin und Mitbearbeiter.** Wer eine App anlegt, ist ihre
Eigentümerin. Im Designer der App, Abschnitt „Mitbearbeiter“:

- Die Eigentümerin lädt Designer per Benutzername ein oder fügt eine Gruppe
  hinzu. Eingeladene brauchen das Designer-Recht; Gruppenmitglieder ohne dieses
  Recht können die App nicht bearbeiten.
- Mitbearbeiter dürfen alles an der App ändern, außer die Mitbearbeiter selbst,
  und sie dürfen die App nicht löschen. Das dürfen nur Eigentümerin und
  Verwalter.
- Andere Designer sehen die App im Designer nicht. Benutzen dürfen sie sie wie
  alle anderen, wenn sie veröffentlicht und für ihre Gruppe freigegeben ist.
- Apps ohne Eigentümerin (vor dieser Funktion angelegt oder deren Konto
  gelöscht wurde) bleiben wie bisher für alle Designer offen, auch zum Löschen.
  Jeder Designer kann so eine
  App mit „App übernehmen“ an sich nehmen; danach brauchen andere eine
  Einladung.
- Die Eigentümerin wechseln Verwalter unter `/admin/` → Apps.

**Standardgruppen.** Jede Person gehört automatisch zur Gruppe **Viewer**: beim
Anlegen, bei jeder Anmeldung und beim Abgleich mit Keycloak. Bestehende Nutzer
wurden beim Update aufgenommen. Welche Gruppen das sind, legt die Einstellung
`DEFAULT_USER_GROUPS` fest (kommagetrennt, leer = keine). Was die Gruppe darf,
bestimmen ihre Rechte unter `/admin/` → Gruppen. Eine App, die auf „Viewer“
beschränkt ist, ist damit für alle angemeldeten Personen offen.

Die Leserechte einer Gruppe („Kann … ansehen“) wirken nur in der Verwaltung
unter `/admin/`, und die erreicht nur, wer zusätzlich den Mitarbeiter-Status hat.
Gib einer Standardgruppe dort keine Rechte für Benutzer und Sitzungen, sonst
sieht jede Person mit Mitarbeiter-Status Daten anderer Personen.

### Verwaltung (/admin/)

Die Verwaltung ist nach Apps geordnet:

- **Startseite:** oben eine Tabelle aller Apps mit Zahl der Tabellen,
  Einträge, Seiten und Skripte, und „Daten ansehen“.
- **Daten ansehen:** zeigt jede Tabelle einer App mit echten Spalten, je 50
  Einträge pro Seite, die neuesten zuerst. Ein Klick auf die Nummer öffnet den
  Eintrag.
- **Eine App öffnen** zeigt ihre Tabellen (mit Link auf die Einträge), Seiten,
  Skripte, Abfragen, API-Schlüssel, Versionen, Eigentümerin und Mitbearbeiter
  auf einer Seite.
- **Listen** (Einträge, Felder, Skripte, Skriptläufe, Abfragen, Schlüssel,
  Versionen) lassen sich rechts nach **App** filtern, Einträge zusätzlich nach
  Tabelle. Die Suche bei Einträgen durchsucht den gesamten Inhalt.
- **Ein Eintrag** zeigt oben seine Felder lesbar und darunter den Inhalt als
  JSON zum Bearbeiten.

Apps, Tabellen, Felder und Seiten baust du besser im Designer: Dort werden
Eingaben geprüft und Seiten bleiben stimmig. Die Verwaltung ist für den
Überblick, für Korrekturen und für Benutzer und Gruppen gedacht.

**Weitere Bereiche:** „Herkunft der Gruppen“ (Teams mit Verantwortlichen und Vertretung), „KI-Zugänge zum
Designer“ (auch fremde löschen), „Verbindungen“ (nur Superuser), „Geräte“ und „Änderungsprotokoll“ (beide nur
ansehen; Tafeln verwaltest du unter `/geraete/`). Installierte Plugins und ihre Fehler sehen Superuser unter
`/verwaltung/plugins/`.

**Einstellungen** (nur Superuser): Unter `/admin/` → Einstellungen lassen sich
einige fachliche Werte ohne Neustart ändern: Anfragen von Gästen je Minute,
Änderungen je KI-Zugang, Aufbewahrung des Änderungsprotokolls, Zeitlimit und
Zugriffe von Skripten normaler Apps, längstes Zeitlimit für Automatisierungen,
das [Schichtmodell](#schicht-und-arbeitsplatz), „Nur lesen (Wartung)“ (siehe unten) sowie die **Fehler-Alarmierung bei Hintergrundarbeiten** (Aus, Microsoft-Teams-Webhook,
E-Mail oder API-Call per HTTP POST samt Zieladresse und optionalem
`Authorization`-Header).
Ein leeres Feld heißt: Es gilt der Wert aus der Umgebung (er steht beim Feld).
Änderungen wirken nach höchstens 30 Sekunden in allen Pods und stehen im
Änderungsprotokoll. Zugangsdaten und Technisches (Datenbank, Hosts, Keycloak)
gibt es hier bewusst nicht; sie bleiben in den Umgebungsvariablen (siehe
[Konfiguration](#konfiguration)).

**Release Notes:** Was eine Version Neues bringt, steht in `CHANGELOG.md`
(„Kurz gesagt“ als Titel, „Für Nutzer“ als Text) und wird beim Ausrollen
übernommen. Eigene Hinweise, etwa zu einer Wartung, legst du unter `/admin/` →
Release Notes an. Veröffentlicht erscheinen sie für alle auf der Seite **Über den Baukasten** (`/ueber/`), erreichbar über
„Baukasten 1.x · Was ist neu?“ unten auf jeder Seite. Gibt es etwas Neues, das
jemand noch nicht gesehen hat, leuchtet der Link. Entwürfe sehen nur Superuser.

**Systemmeldungen:** Für kurzfristige Hinweise an alle, etwa „Update heute 18 Uhr,
ca. 10 Minuten nicht erreichbar“, gibt es `/admin/` → **Systemmeldungen** (auch als
Link auf der Startseite der Verwaltung). Eine Meldung hat eine Art (Information,
Warnung, Wartung), optional einen Link und ein Zeitfenster: „Anzeigen ab“ leer heißt
sofort, „Anzeigen bis“ leer heißt bis jemand sie ausschaltet. Sie erscheint als
auffälliges Band unter der Kopfzeile auf jeder Seite (mit der Art als Überschrift, Symbol im
farbigen Kreis; Warnung und Wartung sind kräftiger eingefärbt, bei Wartung pulsiert das
Symbol kurz), in allen Apps und, wenn angehakt,
auch auf der Anmeldeseite. Jede Person kann sie mit × für sich ausblenden (gemerkt im
Browser); änderst du den Text, erscheint sie wieder. Für eine Wartung, die niemand
übersehen soll, „Wegklickbar“ abhaken. Die Spalte „Status“ zeigt, ob eine Meldung
gerade sichtbar, geplant, abgelaufen oder aus ist.

**Nur lesen (Wartung):** Normale Updates laufen ohne Unterbrechung, dafür braucht es nichts.
Für die seltenen Fälle, in denen das nicht geht (Major-Update mit großer Datenumstellung,
Datenbank-Umzug, Rücksicherung), gibt es unter `/admin/` → **Einstellungen** den Schalter
**„Nur lesen (Wartung)“** (oder `READ_ONLY=1`). Dann können alle ansehen, aber nichts
speichern; wer es versucht, bekommt eine Seite „Gerade nur ansehen, nicht speichern“, API und
MCP antworten mit 503 und `Retry-After`. Geplante Skripte, Abgleiche und Automatisierungen
starten nicht neu, laufende enden normal. Alle sehen ein festes Wartungs-Band, den Text legst
du mit „Text im Nur-lesen-Modus“ fest. Gekoppelte Tafeln zeigen weiter ihre Seiten; neue lassen sich nicht
koppeln, und die Geräteliste zeigt „Keine Verbindung“, weil auch das Lebenszeichen nicht gespeichert wird. Superuser dürfen weiter ändern, damit sie den Schalter
wieder ausschalten können.

![Speichern im Nur-lesen-Modus](bilder/nur-lesen.png)

![Systemmeldungen auf der Startseite: Wartung (fest) und Information (wegklickbar)](bilder/systemmeldung.png)

### Firmenlogo und Design

- **Logo:** Die offizielle Logo-Datei als `logo.svg` oder `logo.png` nach
  `builder/static/builder/brand/` legen. Sie erscheint in der Kopfzeile rechts
  neben „Baukasten“, getrennt durch eine senkrechte Linie, und auf der
  Anmeldeseite auf weißem Grund. Hinweise stehen in der Datei `LIESMICH.txt` in
  diesem Ordner. Ein Logo liegt bewusst nicht bei: Verwende die Originaldatei aus
  dem Marken-Portal und beachte dessen Vorgaben. Logodateien sind per
  `.gitignore` von Git ausgeschlossen, damit sie nicht in einem öffentlichen
  Repository landen.
- **Farben, Schrift, Rundungen:** stehen als Variablen in
  `builder/static/builder/theme.css`. Ein Firmen-Stylesheet lässt sich in
  `templates/base.html` nach `theme.css` einbinden. Die Farben für den Dunkelmodus stehen
  in derselben Datei im Block `html[data-theme="dark"]` (und noch einmal für
  „Automatisch“ in `@media (prefers-color-scheme: dark)`); wer Farben ändert,
  ändert beide Fassungen.
- **Schrift:** IBM Plex Sans liegt lokal bei (SIL Open Font License). Es wird
  nichts aus dem Internet geladen.

Nach Änderungen an statischen Dateien muss das Image neu gebaut werden
(`collectstatic` läuft im Dockerfile).

### Sicherheit

- **Anmeldung** ist für alle Seiten Pflicht, außer für Seiten, die ein Designer
  ausdrücklich öffentlich gemacht hat. API und MCP-Server verlangen einen
  Schlüssel.
- **Tafeln** melden sich als Gerät an, nicht als Person. Ihr Cookie gilt nur unter
  `/tafel/`, Code und Token liegen nur als Hash in der Datenbank, Fehlversuche beim
  Koppeln sind gedrosselt wie die Anmeldung. Der Code gilt 15 Minuten und einmal, das Cookie
  400 Tage ab der letzten Nutzung. Ein verlorenes Gerät sperrst du mit „Zugang entziehen“.
- **Arbeitsplatz:** Linie und Station eines Browsers stehen in einem signierten Cookie. Sie füllen
  Formulare vor und filtern, sind aber kein Zugriffsschutz.
- **Hochgeladene Dateien:** Bilder nur als PNG, JPEG, GIF oder WebP bis 5 MB, erkannt am Inhalt, nicht am
  Namen (kein SVG). Sie liegen in der Datenbank und werden so ausgeliefert, dass darin kein Skript laufen kann.
- **KI-Modelle:** Die API-Schlüssel der Apps liegen verschlüsselt in der Datenbank (`KI_SCHLUESSEL_KEY`) und
  werden nie wieder angezeigt. Nur der Server ruft das Modell auf, der Chat wird nicht gespeichert.
- **Im Klartext in der Datenbank** stehen die Geheimnisse der Webhooks und der `Authorization`-Header der
  Alarmierung, wenn er unter `/admin/` eingetragen ist. Sicherungen deshalb wie Zugangsdaten behandeln.
- **Rechte** werden auf dem Server geprüft: Zugriff auf Apps, Designer-Recht je
  App (Eigentümerin, Mitbearbeiter), Anlegen/Bearbeiten/Löschen je Tabelle,
  Schreibrecht des API-Schlüssels, und für Gäste nur die Formulare und
  Skript-Buttons öffentlicher Seiten.
- **Eingaben** werden in Vorlagen automatisch maskiert. HTML eigener Bausteine
  wird bereinigt (siehe oben). Der CSV-Export entschärft Zellen, die Excel als
  Formel ausführen würde.
- **Web-Requests** gehen nur an freigegebene Hosts (`HTTP_ALLOWED_HOSTS`),
  damit über den Designer keine internen Adressen abgefragt werden können.
  Tableau-Dashboards werden nur von `TABLEAU_HOSTS` eingebettet.
- **API-Schlüssel** und **KI-Zugänge** werden nur als Hash gespeichert. Ein
  KI-Zugang handelt mit den Designer-Rechten seiner Person; wer ihn hat, kann in
  ihrem Namen Apps ändern (nicht veröffentlichen, nichts öffentlich machen,
  keine Skripte einschalten). Verliert die Person das Designer-Recht, wirkt der
  Zugang nicht mehr.
- **Python-Erweiterungen** laufen mit allen Rechten der Anwendung. In den
  Ordner `extensions/` gehört nur geprüfter Code.
- **Python-Skripte aus dem Designer** laufen dagegen abgeschottet: eigener
  Prozess ohne Umgebungsvariablen (also ohne Passwörter, Schlüssel und
  Datenbankzugang), RestrictedPython, Zeit- und unter Linux Speicher- und
  Dateigrenzen. Daten erreichen sie nur über die Befehle des Baukastens und nur
  in ihrer App. Restrisiko: Ein Fehler in RestrictedPython könnte einem Skript
  mehr erlauben. Wer sich davor schützen muss, lässt Skripte in einem eigenen
  Container ohne Netzwerkzugang laufen; das ist noch nicht eingebaut.
- **Automatisierungen** führen echtes Python aus; wer sie bauen darf, kann
  beliebigen Code im Worker-Pod ausführen. Deshalb nur die Gruppe
  „Automatisierer“. Abgesichert ist trotzdem: Skripte laufen nur im Worker-Pod,
  nie im Web-Pod; sie starten ohne Umgebungsvariablen; der Dienst macht sich
  unter Linux „nicht auslesbar“ (`PR_SET_DUMPABLE`), damit ein Skript nicht über
  `/proc` an seine Zugangsdaten kommt; der Pod hat keinen Kubernetes-Token;
  läuft er als root, laufen Skripte als `nobody`. Tabellen erreichen Skripte
  nur über die Befehle des Baukastens und nur in ihrer App. **Nicht
  abgeschottet** ist das Netz: Skripte erreichen alles, was der Pod erreicht.
  Redis verlangt deshalb ein Passwort; mit NetworkPolicies lässt sich der
  Worker weiter einschränken.
- **JavaScript-Skripte** laufen im Browser in einer Sandbox ohne Zugriff auf die
  Seite, auf Cookies und auf das Netz, mit den Rechten der jeweiligen Person.
- **Datenquellen und Verbindungen:** Zugangsdaten nur in Umgebungsvariablen bzw. Secrets; sie
  erscheinen nie in der Oberfläche und werden aus Fehlermeldungen entfernt.
  Nur-Lese-Benutzer in der Datenbank sind Pflicht.
- **Öffentliche Seiten** sind auf `PUBLIC_RATE` Anfragen je Adresse und Minute
  begrenzt.
- **Änderungsprotokoll:** wer wann was geändert hat, je App, siehe
  [Änderungsprotokoll](#änderungsprotokoll). Nicht erfasst werden Änderungen direkt in der
  Datenbank.
- **Anmeldung gedrosselt:** Nach `LOGIN_MAX_FAILURES` (Standard 10) Fehlversuchen je
  Konto (je Adresse das Fünffache) ist die Anmeldung `LOGIN_LOCK_MINUTES` (15) gesperrt,
  auch mit richtigem Passwort; gilt auch für `/admin/`. Mit Keycloak und `OIDC_ONLY` übernimmt
  das Keycloak. Hinter dem Ingress zählt die Adresse aus `X-Forwarded-For` (`PROXY_HOPS`),
  sonst hätten alle Personen die Adresse des Ingress und sperrten sich gegenseitig aus.
- **API begrenzt:** höchstens `API_RATE` (600) Anfragen je Schlüssel und Minute, darüber `429`. Der MCP-Server der App zählt mit.
- **Content-Security-Policy:** Jede Seite verbietet fremde Skripte, `eval`, Plugins und das
  Einbetten in fremde Seiten; Inline-Skripte brauchen eine Nonce je Anfrage. Erlaubt sind
  zusätzlich die `TABLEAU_HOSTS`, die `EMBED_HOSTS` und der Identity-Provider. `CSP=report-only` zum Ausprobieren.
- **Sitzungen:** Standard zwei Wochen. `SESSION_HOURS=10` mit `SESSION_SLIDING=true` meldet
  nach zehn Stunden ohne Aktivität ab (so im Manifest).
- **Kubernetes:** Die Manifeste erfüllen den Pod Security Standard „restricted“ (kein root,
  schreibgeschütztes Dateisystem außer `/tmp`, keine Linux-Capabilities, Seccomp);
  `tools/manifeste_pruefen.py` prüft das in der CI. `k8s/networkpolicy.yaml` sperrt den
  Namespace ab und öffnet nur, was nötig ist; vor allem der Worker sollte nicht mehr frei ins
  Netz dürfen.

### Sicherung

Alle Inhalte liegen in der Datenbank: Apps, Daten, Fotos, Versionen, Benutzer. Sichere sie
regelmäßig. Versionen ersetzen das nicht, denn sie enthalten keine Daten.

Zusätzlich gehören die **Geheimnisse** (Kubernetes-Secrets) in eine sichere Ablage. Ohne den alten
`KI_SCHLUESSEL_KEY` (oder `SECRET_KEY`, wenn er leer ist) sind die API-Schlüssel der KI-Modelle nach dem
Zurückspielen unlesbar und müssen neu eingegeben werden. Einzelheiten:
[Betrieb](BETRIEB.md#4-sicherung-und-wiederherstellung).

---

## Häufige Fragen

**Ich sehe eine App nicht, die es geben müsste.**
Entweder ist sie noch nicht veröffentlicht, oder sie ist auf Gruppen beschränkt,
in denen du nicht bist. Dein Profil zeigt deine Gruppen; wer die App gebaut hat,
sieht unter „Einstellungen und Freigabe“, für wen sie freigegeben ist.

**Ich sehe den Link „Designer“ nicht.**
Dir fehlt das Designer-Recht. Mit Firmenkonto vergibt es Keycloak über die
Rolle `baukasten-designer`, sonst die Verwaltung.

**Ich finde eine App im Designer nicht.**
Sie gehört jemand anderem. Bitte die Eigentümerin, dich als Mitbearbeiter
einzuladen.

**Ich habe aus Versehen etwas an einer Seite kaputt gemacht.**
Wenn eine Version gespeichert ist: in der App unter „Versionen“ wiederherstellen.
Daten gehen dabei nicht verloren. Ohne Version lässt sich der Aufbau nicht
zurückholen; speichere deshalb vor größeren Umbauten eine Version.

**Ein Baustein zeigt einen rot umrandeten Hinweis.**
Ihm fehlt eine Einstellung, meist die Tabelle oder das Feld, oder die Tabelle
wurde gelöscht. Im Seiten-Designer anklicken und rechts nachtragen.

**Ein Skript meldet einen Fehler.**
Designer der App sehen den Fehler auf der Seite mit Zeilennummer und Link. Im Editor
„Speichern und testen“ zeigt Ausgabe und Fehler; „Letzte Läufe“ und dein Profil
listen frühere Fehler. Andere Nutzer sehen keine Skriptfehler, nur dass der
Baustein leer bleibt.

**Die Live-Daten aus Databricks laden sehr langsam.**
Vermutlich schläft das SQL-Warehouse und muss erst starten. Für Live-Anzeigen
ein laufendes Warehouse nehmen oder die Abfrage in eine Tabelle spiegeln.

**Ein Abfrage-Baustein zeigt „wird gerade geladen“ oder „ausgelastet“.**
Die Datenquelle bekommt gerade so viele Abfragen, wie der Betrieb erlaubt. Der
Baustein versucht es von selbst wieder. Passiert das oft: „Ergebnis
zwischenspeichern“ erhöhen, die Abfrage spiegeln oder den Betrieb bitten,
`QUERY_PARALLEL` für diese Quelle anzupassen.

**Eine Tableau-Ansicht bleibt leer.**
Prüfe, ob du bei Tableau angemeldet bist (oder die Connected App eingerichtet
ist), ob der Server in `TABLEAU_HOSTS` steht und ob Tableau die Einbettung für
die Adresse des Baukastens erlaubt. Der Link unter dem Baustein öffnet das
Dashboard direkt in Tableau.

**Mein API-Aufruf liefert 401.**
Der Schlüssel fehlt, ist falsch oder gehört zu einer anderen App. Er muss im
Kopf `Authorization: Bearer bk_…` stehen. Bei **403** darf der Schlüssel nur
lesen oder die Tabelle erlaubt die Aktion nicht, bei **404** ist die Tabelle
nicht freigeschaltet.

**Ich habe meinen API-Schlüssel nicht kopiert.**
Er lässt sich nicht wieder anzeigen. Lösche ihn (im Profil oder in der App) und
erzeuge einen neuen.

**Wie bekomme ich Daten nach Excel?**
Einmalig: Baustein „CSV-Export“ auf eine Seite setzen und herunterladen.
Regelmäßig: Power Query in Excel mit der API, oder die Python-Bibliothek.

**Wo sehe ich alle Daten einer App auf einen Blick?**
Als Verwalter unter `/admin/` → bei der App „Daten ansehen“.

**Der KI-Chat antwortet nicht oder lehnt meine Frage ab.**
Die Meldung im Chat nennt den Grund. Oft ist das Tageslimit erreicht, oder kein Modell darf Daten mit der
[Schutzklasse](#schutzklasse-und-data-owner) der App verarbeiten. Bei „nicht erreichbar“ hilft der Betrieb.

**Der Bildschirm in der Halle zeigt „Tafel koppeln“.**
Sein Zugang wurde entzogen, oder der Browser hat die Cookies gelöscht. Unter `/geraete/` einen neuen Code
erzeugen und am Bildschirm eintippen. Mehr dazu: [Tafeln](TAFELN.md#wenn-etwas-nicht-stimmt).

**Ich kann einen Status nicht setzen oder einen Eintrag nicht mehr ändern.**
Für diesen Wert gilt eine [Freigabe](#checkliste-und-freigabe): Nur bestimmte Gruppen dürfen ihn setzen, oder
du hast den Eintrag selbst angelegt („Vier Augen“). Das gilt auch für Eigentümerin und Verwalter.

**Ich kann nichts speichern, überall steht „Gerade nur ansehen, nicht speichern“.**
Der Betrieb hat für eine Wartung „Nur lesen“ eingeschaltet. Danach geht es normal weiter.

## Grenzen des jetzigen Stands

- **Getestet** mit SQLite und PostgreSQL: alle automatischen Tests (Zahl und Abdeckung in der
  CI unter „Actions“) und Durchläufe im Browser
  (Chrome), darunter Python- und JavaScript-Skripte, Live-Anzeige und Spiegeln
  mit einer SQLite-Datenquelle sowie die Python-Bibliothek gegen einen echten
  Server. Mit PostgreSQL (für den Baukasten und als Datenquelle) und gunicorn
  wie im Container lief der Lasttest aus [Skalierung](#skalierung-und-last),
  einmal mit dem Cache in PostgreSQL und einmal mit Redis. Docker-Build und die
  lokalen Manifeste laufen auf Kubernetes in Docker Desktop mit PostgreSQL 16;
  die Tableau-Einbettung ist mit Tableau Public geprüft.
  In der lokalen Produktiv-Umgebung (`k8s/lokal/plattform/`, Docker Desktop) laufen die
  Produktionsmanifeste per Argo CD mit Ingress, TLS über eine eigene Zertifizierungsstelle und
  der Anmeldung über Keycloak 26 (Realm `baukasten`, Gruppen und Designer-Rolle), durchgespielt
  im Browser. MariaDB 11.4 und MySQL 8.4 sind als Datenquelle geprüft, ebenso der Betrieb ohne
  Redis (Cache fällt aus, Anmeldung geht weiter).
  **Nicht getestet:** ein echter Produktions-Cluster mit firmeneigenem Ingress und
  Keycloak der Firma (z. B. mit Gruppen aus oneIdm), eine Tableau Connected App und
  Verbindungen zu anderen echten Datenbanken (z. B. SQL Server, Oracle). Für
  Databricks ist nur geprüft, wie die Adresse an den Treiber übergeben wird und
  wie Fehler ankommen; eine Verbindung zu einem echten Warehouse fehlt.
- **Skripte:** Jeder Python-Lauf startet einen eigenen Prozess (etwa 0,1 bis
  0,3 Sekunden). Skripte beim Seitenaufruf machen die Seite entsprechend
  langsamer. JavaScript-Skripte brauchen einen aktuellen Browser.
- **Automatisierungen:** Zeitpläne sind auf wenige Sekunden genau. Es gibt
  einen Worker-Pod; alle Skripte teilen sich seine CPU und seinen Speicher und
  eine gemeinsame Bibliotheks-Umgebung (keine eigenen Pakete je Skript).
  Geheimnisse gelten für alle Automatisierungen. Fehler zeigt der Designer;
  benachrichtigen kann die [Alarmierung](BETRIEB.md#5-überwachung-und-alarme) (Teams, E-Mail, API). Das Netz des Pods ist nur
  mit `k8s/networkpolicy.yaml` eingeschränkt. Unter Windows (Entwicklung) gibt es keine Speichergrenze, und
  „Stoppen“ beendet den Prozess sofort ohne Aufräumen.
- **Datenquellen:** werden vom Betrieb eingerichtet (Umgebungsvariablen oder Verbindungen
  unter `/admin/`), nicht im Designer; Quellen aus der Umgebung stehen allen Apps offen,
  Verbindungen lassen sich auf Apps beschränken. Gespiegelte
  Tabellen lösen keine Skripte „nach dem Speichern“ aus.
- **Rechte** gelten pro App, pro Tabelle (Lesen und Ändern nach Gruppen) und pro
  Seite (Sichtbarkeit nach Gruppen), nicht pro Eintrag oder Feld. Ausnahme sind
  [Freigaben](#checkliste-und-freigabe): Sie sperren einzelne Einträge nach Status. Im Designer gibt es
  nur „darf die ganze App bearbeiten“, keine Rechte je Seite oder Skript.
  Eigene Bausteine und Vorlagen gelten weiterhin für alle Designer.
- **Gleichzeitiges Bearbeiten:** Seiten im Seiten-Designer und Skripte im Skript-Editor
  (Apps und Automatisierungen) prüfen beim Speichern den Stand (`409 Conflict`). Hat jemand
  anderes inzwischen gespeichert, wird nichts überschrieben: Der Designer meldet einen
  Konflikt und bittet ums Neuladen; deine Fassung steht noch im Editor, damit du sie
  übernehmen kannst. Zusammengeführt wird nichts.
- **Versionen** entstehen auf Knopfdruck, dazu automatisch vor dem Wiederherstellen, vor dem Einspielen einer
  App-Datei und vor Änderungen über einen KI-Zugang. Bei normalen Änderungen im Designer nicht. Sie enthalten keine Daten.
  Tabellen werden beim Wiederherstellen nie gelöscht.
- **API:** keine Sortierung außer nach `id`, Filter nur auf Gleichheit.
- **Schichtmodell:** Es gibt eines für alle Apps und alle Wochentage, mit höchstens zwölf Schichten.
- **Freigegebene Tabellen** anderer Apps lassen sich nur lesen, nicht über API oder MCP und nicht von Gästen.
- **KI-Chat:** Er merkt sich keinen Verlauf auf dem Server und löscht keine Einträge.
  Die Schutzklasse wirkt bisher nur auf ihn; sonst ist sie ein Hinweis.
- **Tafeln, Handscanner und Maschinendaten:** noch nicht an echten Fernsehern, Handscannern oder Maschinen
  erprobt. Das Gateway ist nur mit Simulator und Testservern geprüft, unter Windows gar nicht.
- **Führung:** Bei angemeldeten Personen merkt sich der Server, dass sie die Führung gesehen
  haben (auch auf anderen Geräten); bei Gästen nur der Browser.
- **Übersetzung:** Oberfläche und Handbuch auf Deutsch und Englisch; Inhalte von
  Apps lassen sich übersetzen (siehe [Übersetzungen](#übersetzungen)). Die
  Platzhalter `nutzer`, `app`, `datum` in eigenen Bausteinen sind einsprachig.
  Die Prüfung `python manage.py uebersetzungen pruefen` (läuft in der CI) meldet keine
  fehlenden Übersetzungen der Oberfläche; Inhalte von Apps übersetzt der Designer selbst
  oder eine KI über den Designer-MCP.
- **Zugänglichkeit:** Tastaturbedienung und Beschriftungen sind berücksichtigt,
  eine Prüfung nach einem Standard (z. B. WCAG) hat nicht stattgefunden. Im
  Seiten-Designer lassen sich Bausteine per Tastatur auswählen, mit Pfeiltasten
  navigieren, mit `Alt + Pfeiltasten` verschieben, mit `Entf` entfernen und mit
  `Strg+S` speichern.

## Glossar

| Begriff | Bedeutung |
|---|---|
| App | eine Anwendung im Baukasten, bestehend aus Tabellen und Seiten |
| Tabelle | eine Art von Einträgen, zum Beispiel „Geräte“ |
| Feld | eine Angabe pro Eintrag, zum Beispiel „Preis“ |
| Eintrag | ein Datensatz in einer Tabelle |
| Seite | das, was Nutzer sehen; besteht aus Bausteinen |
| Öffentliche Seite | eine Seite, die ohne Anmeldung erreichbar ist |
| Baustein | ein Element einer Seite, zum Beispiel Liste oder Kennzahl |
| Vorlage | ein fertig eingestellter Baustein zum Wiederverwenden |
| Kurzname | technischer Name in Adressen, API und Code, zum Beispiel `gerate` |
| Version | gespeicherter Aufbau einer App, ohne Daten |
| Designer | Bereich zum Bauen von Apps; auch die Rolle der Personen, die das dürfen |
| Eigentümerin, Mitbearbeiter | die Person, die eine App angelegt hat, und die Designer, die sie zum Bearbeiten eingeladen hat |
| Standardgruppe | Gruppe, zu der jede Person automatisch gehört (Viewer) |
| OpenAPI, Swagger | Standard für API-Beschreibungen bzw. die Oberfläche, die sie anzeigt und ausprobierbar macht |
| MCP | Model Context Protocol: der Standard, über den KI-Agenten die Tabellen einer App als Werkzeuge nutzen |
| Verwaltung | der Bereich unter `/admin/` für Benutzer, Gruppen und den Überblick über alle Daten |
| Datenquelle | eine vom Betrieb eingerichtete externe Datenbank, z. B. ein Databricks SQL-Warehouse |
| Abfrage | gespeichertes SQL gegen eine Datenquelle, live angezeigt oder gespiegelt |
| Spiegeln | Ergebnis einer Abfrage regelmäßig in eine Tabelle übernehmen |
| Skript | Python- oder JavaScript-Code, der zu einem Auslöser läuft |
| Übersetzung | die englische Fassung der Texte einer App, gepflegt im Designer |
| Verbindung | Datenquelle oder KI-Modell, unter `/admin/` ohne Neustart eingerichtet |
| Automatisierung | echtes Python, das im Hintergrund nach Zeitplan oder dauerhaft läuft |
| Webhook, Ereignis | Nachricht an ein anderes System, sobald in einer App etwas passiert |
| Team | Gruppe, die ihre Verantwortlichen im Baukasten selbst pflegen |
| Schutzklasse, Data Owner | wie vertraulich die Daten einer App sind (SC1 bis SC3) und wer für sie verantwortlich ist |
| Tafel, Gerät | Bildschirm, der ohne Anmeldung einer Person freigegebene Seiten zeigt |
| Arbeitsplatz | Linie und Station, an der ein Browser oder Gerät steht |
| Schichttag | Tag, zu dem eine Schicht zählt; die Nachtschicht gehört auch nach Mitternacht zum Vortag |
| Checkliste | Feld mit Punkten zum Abhaken |
| Freigabe, Vier Augen | Regel, welche Gruppe einen Status setzen darf, auf Wunsch nicht die Person, die den Eintrag angelegt hat |
| Stammdaten | Tabelle, die andere Apps mitlesen dürfen, zum Beispiel Anlagen |
| KI-Chat | Baustein, der Fragen zu den Tabellen der App beantwortet |
| KI-Zugang | Schlüssel, mit dem eine KI im Namen einer Person Apps im Designer ändert |
| Gateway | Programm neben den Maschinen, das Stundenwerte an den Baukasten schickt |
| Systemmeldung | Hinweisband für alle, zum Beispiel vor einem Update |
| Nur lesen | Wartungsmodus: ansehen ja, speichern nein |
