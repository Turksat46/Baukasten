# Änderungen

Alle nennenswerten Änderungen am Baukasten. Versionen nach [Semantic Versioning](https://semver.org/lang/de/):
**Major** bei Änderungen, die Apps, API oder Betrieb brechen; **Minor** bei neuen Funktionen;
**Patch** bei Fehlerbehebungen. Die laufende Version steht in `config/settings.py`
(`BAUKASTEN_VERSION`) und unter `/metrics` (`baukasten_info`).

Neue Einträge oben unter „Unveröffentlicht“ sammeln und beim Release zur Version machen
(Ablauf: docs/BETRIEB.md, „Neue Version einspielen“).

**Diese Datei ist die einzige Quelle für Release Notes.** Je Version gehören dazu:

- `**Kurz gesagt:** …` – ein Satz, wird zum Titel unter „Was ist neu“ (`/ueber/`) und im GitHub-Release;
- `### Für Nutzer` – in einfacher Sprache, wird unter `/ueber/` angezeigt;
- `### Neu`, `### Behoben` … – technische Einzelheiten für Entwicklung und Betrieb.

Beim Ausrollen gleicht `migrate` die Release Notes im Baukasten ab: Versionen bis zur laufenden
`BAUKASTEN_VERSION` sind veröffentlicht, „Unveröffentlicht“ sehen nur Verwalter als Entwurf. Ein
Test prüft, dass die neueste Version hier und `BAUKASTEN_VERSION` übereinstimmen; ein Tag
`v1.2.3` erzeugt das GitHub-Release aus demselben Abschnitt.

## Unveröffentlicht

**Kurz gesagt:** KI-Chat und KI-Modelle je App, neue Startseite mit Suche, Daten löschen, Seiten nur für Eigentümer, Shopfloor

### Für Nutzer
- **Apps von einer KI übersetzen lassen:** Mit deinem KI-Zugang trägt z. B. Claude Code die fehlenden Übersetzungen einer
  App oder aller deiner Apps ein. Vorhandene Übersetzungen bleiben, außer du verlangst ausdrücklich, sie zu ersetzen.
- **Übersetzungsliste aufgeräumt:** Bedingungen, Spaltenlisten, Grenzwerte, reine Zahlen und Zeichen stehen nicht
  mehr in der Liste der zu übersetzenden Texte.
- **Personen auswählen am Handy:** Das Feld „Data Owner“ in der App-Übersicht und „Verantwortlich“ und „Vertretung“ im Team
  haben wieder die volle Breite. Vorher waren sie neben Beschriftung und Hilfetext eingequetscht.
- **Hilfe vollständiger:** Unter „Hilfe“ erscheinen jetzt auch die Bilder, und Verweise führen ans Ziel. Die Anleitung zu
  Tafeln öffnet sich direkt im Baukasten (auch über „Geräte“) und gibt es auch auf Englisch. Neu beschrieben sind unter
  anderem CSV-Import, Tastatur im Seiten-Designer, Filtern per Klick, Obergrenzen bei vielen Einträgen und die Textform.
- **Englische Oberfläche ohne deutsche Reste:** Fehlermeldungen beim App-Import, Hilfetexte in den Einstellungen, Alarm-Mails
  und Kurzreferenzen sind übersetzt; „Änderungsprotokoll“ heißt überall „Audit log“.
- **App importieren, ohne etwas zu öffnen:** Fehlen Gruppen am Ziel, werden sie leer angelegt und in einem Hinweis
  genannt. Bisher fielen sie still weg, und Seiten oder Tabellen standen nach dem Veröffentlichen allen offen. Wer die App
  benutzen darf, kommt beim Import und beim Duplizieren jetzt mit.
- **CSV-Import liest exportierte Zahlen:** `1.234,50` und `1,234.50` werden erkannt.
- **Feste Bedingungen:** Es gelten bis zu 50 Zeilen je Baustein. Bisher zählten nur die ersten zehn, der Rest wurde still
  übergangen; Bausteine mit mehr Zeilen zeigen jetzt also weniger Einträge.
- **Webhook „Skript fehlgeschlagen“** kommt jetzt auch bei Automatisierungen.
- **„Löschen“ in der Detailansicht** funktioniert wieder und führt danach zur Startseite der App.
- **Badge „Neu“ auf der Startseite:** Apps, die für dich dazugekommen sind (angelegt, installiert, veröffentlicht oder
  freigegeben), tragen ein Badge, bis du sie öffnest, höchstens 14 Tage. Apps, die es vor dem Update schon gab, gelten als bekannt.
- **Sieben neue Shopfloor-Apps** (`python manage.py beispiel_werk`, jetzt 31 Werks-Apps):
  - **Schichtstart & Arbeitsplatzfreigabe:** Station scannen, Poka-Yoke, Erstteil und Prüfmittel prüfen, Freigabe durch
    Einrichter oder Meister mit Name und Zeit. Ohne Freigabe steht die Station rot, auch wenn noch niemand etwas eingetragen hat.
  - **Linien-TV:** vier Seiten für den Bildschirm an der Linie. Jeder gekoppelte Bildschirm zeigt seine eigene Linie, ohne Namen.
  - **Prozessabweichungen & Sonderfreigaben:** befristet, Freigabe nur durch die Qualität und nie durch die Person, die
    beantragt hat. Nach dem Ablaufdatum gilt sie von selbst nicht mehr.
  - **Rückverfolgbarkeit:** Teil oder Charge scannen und sehen, ob es weiterverwendet werden darf, mit Prozessdaten, Fehlerteilen
    und Sperrungen (erfundene MES-Daten; Anbindung in docs/anleitungen/rueckverfolgbarkeit.md).
  - **Werkzeug-Standzeiten:** fällige Wechsel nach gefertigter Stückzahl, Wechsel per Scan buchen, Ist gegen Soll.
  - **Störungswissen:** bewährte Lösungen je Störcode und Anlage, Reihenfolge nach „Hat geholfen“, Gefahrenhinweis immer zuerst.
  - **Automatischer Schichtbericht:** eine Viertelstunde nach Schichtende ein kurzer Bericht, Auffälliges oben, ohne Namen.
- LPA und Fahrzeug-Tagescheck fragen Punkt für Punkt ab; ein Mangel an Bremse oder Gabel sperrt das Fahrzeug. Bei Fehlerteilen
  setzt „Sonderfreigabe“ und „Freigegeben“ nur die Qualität. Die Stunden-Tafel kennt die laufende Schicht.
- Listen: Spalten auswählen, nach einem Feld sortieren, je Eintrag eine Seite öffnen. Balkendiagramm mit Vergleichswert (Soll).
  Die Detailansicht behält Zeilenumbrüche in langen Texten.
- **Tafeln in der Halle:** Ein Bildschirm an der Linie zeigt jetzt Seiten im Vollbild, ohne dass
  sich jemand anmeldet. Designer legen ihn unter „Geräte“ an, geben Seiten dafür frei und koppeln
  ihn mit einem Code, der 15 Minuten gilt. Die Tafel wechselt die Seiten selbst, aktualisiert sie
  und zeigt bei Netzausfall „Keine Verbindung seit …“ über dem letzten Stand. Sie kann nichts
  ändern, sieht nur freigegebene Seiten, und „Zugang entziehen“ wirkt sofort. Leistung einzelner
  Personen gehört nicht auf eine Tafel.
- **Baukasten-Logo auf den Tafeln:** in der Fußzeile jeder Tafel und groß beim Koppeln.
- **Restzeit auf den Tafeln:** Ein schmaler Balken über der Fußzeile füllt sich bis zum nächsten Seitenwechsel.
- **Tafeln erklärt:** `docs/TAFELN.md` beschreibt das Prinzip an einem Stück, mit Bildern, Anleitung, Tipps für gute
  Tafel-Seiten, Fehlersuche und Prüfliste für den ersten Bildschirm.
- **Externe Webseiten auf Tafeln:** Eine Seite mit dem Baustein „Einbettung“ füllt auf der Tafel den ganzen Bildschirm, nur zum
  Ansehen: Klicks und Tasten erreichen die Webseite nicht. Verbietet sie das Einbetten, steht der Grund auf der Tafel und
  schon beim Freigeben. Hosts gibt der Betrieb über `EMBED_HOSTS` frei. Die „Höhe in Pixeln“ zählt dann nicht; das steht
  jetzt auch am Feld im Designer.
- **Tafel-Modus:** Unter jeder Seite steht „Tafel-Modus“: dieselbe Seite im Vollbild ohne Kopf-
  und Fußzeile, mit deinen Rechten.
- **Schicht und Arbeitsplatz:** Der Baukasten kennt jetzt eure Schichten (Verwalter: `/admin/` →
  Einstellungen → „Schichtmodell“, Standard Früh/Spät/Nacht ab 6 Uhr). Der neue Baustein
  „Arbeitsplatz“ merkt sich Linie und Station des Geräts, nicht der Person.
- **Felder vorbelegen:** Jedes Feld kann im neuen Formular schon gefüllt sein, mit einem festen Wert
  oder mit `heute`, `schichttag`, `aktuelle-schicht`, `aktuelle-stunde`, `meine-linie`,
  `meine-station`, `ich`. Die Person kann den Vorschlag ändern.
- **Listen für die eigene Linie:** Bedingungen kennen `Linie = meine-linie`, `Schicht =
  aktuelle-schicht`, `Datum >= schichtbeginn` und `Teil = {code}` (Parameter der Adresse). Eine Seite
  reicht so für alle Linien.
- **Scannen:** Die Zielseite bekommt auch den gescannten Code (`code=…`) und öffnet sich auf Wunsch
  auch bei einem unbekannten Code.
- **Checkliste im Formular:** Prüfpunkte mit i. O., n. i. O. oder entfällt direkt im Eintrag ausfüllen, mit großen Knöpfen und je Station den passenden Punkten.
- **Freigabe mit Rolle:** Einen Status wie „Freigegeben“ kann nur die festgelegte Gruppe setzen, auf Wunsch nie die Person, die den Eintrag angelegt hat. Danach ist der Eintrag gesperrt; wer wann freigegeben hat, steht darunter.
- **Status-Leiste:** Ein Klick auf einen Schritt speichert wieder.
- **Stammdaten für mehrere Apps:** Linien, Anlagen oder Stationen pflegt ihr einmal und nutzt sie in
  anderen Apps: in Listen, Kennzahlen, Diagrammen und Verweisfeldern, auch auf Tafeln. Freigeben unter
  Designer → Tabelle → „Für andere Apps freigeben (nur lesen)“; dort steht auch, welche Apps die Tabelle
  nutzen. Die andere App liest nur, ändern geht weiter nur in der App, der die Tabelle gehört.
- **Maschinendaten je Stunde:** Gutteile, Ausschuss, Stillstand und Störcodes einer Linie können jetzt ohne
  Abtippen in eine Tabelle kommen. Ein kleines Programm an der Linie liest sie aus Steuerung, MQTT, MES oder
  CSV-Datei, fasst sie je Stunde zusammen und trägt sie ein. Zum Ausprobieren gibt es einen Simulator.
- **Schutzklasse und Data Owner:** Jede App hat jetzt eine Schutzklasse (SC1, SC2, SC3) und einen
  Data Owner, die fachlich verantwortliche Person. Beim Anlegen einer App ist die Schutzklasse
  Pflicht (vorausgewählt SC2); bestehende Apps zeigen im Designer „Bitte einstufen“. Nutzt eine App
  eine Datenquelle mit höherer Schutzklasse, gilt die höhere. Noch ohne Regeln: Die Schutzklasse
  sperrt nichts. Auf SC3 stufen nur Verwalter hoch, Herunterstufen braucht eine Begründung.
- **Teams:** Gruppen, deren Mitglieder ihr selbst im Baukasten pflegt, ohne Antrag bei der IT.
  Designer legen ein Team unter „Teams“ an und sind dafür verantwortlich; Verantwortliche und
  ihre Vertretung fügen Personen hinzu oder entfernen sie. Teams wählt ihr überall aus, wo heute
  Gruppen gewählt werden (App, Seite, Tabelle, Mitbearbeiter). Die Anmeldung über Keycloak lässt
  Teams stehen, und jede Änderung steht im Änderungsprotokoll.
- **CSV-Exporte im Änderungsprotokoll:** Lädt jemand eine Tabelle, eine Abfrage oder das
  Protokoll selbst als CSV herunter, steht das jetzt im Änderungsprotokoll der App („exportiert“),
  mit Person, Zeit und den Filtern, die dabei aktiv waren. Der neue Bereich „Exporte“ in der
  Protokoll-Ansicht zeigt nur diese Einträge.
- **Startseite für Designer:** „Neue App bauen“ öffnet jetzt ein Anlege-Fenster direkt auf der
  Startseite und führt danach gleich in die neue App. Statt „Zum Designer“ (führte auf dieselbe
  Seite wie „Neue App bauen“) steht dort „Weiterbearbeiten: ‹App›“ mit der App, die du zuletzt im
  Designer geändert hast. Die Designer-Übersicht bleibt über „Designer“ in der Kopfleiste erreichbar.
- **Systemmeldungen auffälliger:** Das Band unter der Kopfzeile ist größer, zeigt die Art
  (Information, Warnung, Wartung) als Überschrift und das Symbol in einem farbigen Kreis.
  Warnung und Wartung sind kräftiger eingefärbt; bei Wartung pulsiert das Symbol kurz.
- **Daten einer Tabelle löschen:** In „Daten ansehen“ im Designer löschst du einen Eintrag mit
  „Löschen“ in seiner Zeile (neben „Verlauf“). Für mehrere setzt du Haken vor die Einträge (oder
  oben vor alle der Seite) und klickst „Ausgewählte löschen“. Darunter leert
  „Alle Daten der Tabelle löschen“ eine ganze Tabelle auf einmal, z. B. nach einem Test; Aufbau,
  Felder und Seiten bleiben. Das darf nur die Eigentümerin der App, und sie muss dafür den Namen der
  Tabelle eintippen. Fotos, die danach nirgends mehr vorkommen, verschwinden mit.
- **Seiten nur für Eigentümer:** Unter „Sichtbar für“ im Seiten-Designer gibt es den Haken „Nur
  Eigentümer der App“. Dann sehen die Seite nur die Eigentümerin der App und Verwalter, auch keine
  Mitbearbeiter, z. B. für eine Prüfseite. Umstellen dürfen das nur Eigentümerin und Verwalter.
- **Seite wechseln im Designer:** Oben im Seiten-Designer wählst du jetzt direkt eine andere Seite
  der App aus einer Liste. Mit ungespeicherten Änderungen fragt der Designer vorher, ob er
  speichern, verwerfen oder dableiben soll.
- **KI-Modelle je App:** In der App-Übersicht im Designer gibt es die Karte „KI-Modelle“. Dort
  wählen Verwalter der App einen Anbieter (LiteLLM oder Bosch Model Farm), tragen den
  API-Schlüssel der App ein und wählen Modelle aus der Liste des Anbieters oder tippen sie ein.
  Der Schlüssel wird verschlüsselt gespeichert und nie wieder angezeigt. Im Baustein „KI-Chat“
  wählt man das Modell dann aus einer Liste.
- **KI-Chat:** Der neue Baustein „KI-Chat“ setzt ein Chatfenster auf eine Seite. Der Assistent
  beantwortet Fragen und sieht dafür in den Tabellen der App nach, aber nur in denen, die du selbst
  sehen darfst. Unter jeder Antwort steht, wo er nachgesehen hat. Ändern kann er nichts, und deine
  Fragen werden nicht gespeichert.
- **KI-Chat füllt Einträge aus:** Ist es im Baustein eingeschaltet, kann der KI-Chat Einträge
  anlegen oder ändern, z. B. „Trag ein: Bremssattel, 2 Stück, gesperrt“. Er zeigt dir die Werte
  als Karte; gespeichert wird erst, wenn du „Speichern“ drückst. Er darf dabei nur, was du auch
  darfst, und löschen kann er nichts.
- **Hinweise für alle:** Steht ein Update oder eine Wartung an, siehst du das jetzt als Band
  oben auf jeder Seite. Mit × blendest du eine Meldung für dich aus.
- **Startseite:** Suche über alle Apps und Seiten (auch mit Strg+K), Favoriten per Stern,
  „Zuletzt geöffnet“ und „Für mich zu tun“ mit den Einträgen, für die du eingetragen bist.
- **Neues Feld „Person“:** Personen aus einer Liste mit Suche auswählen statt Namen abzutippen.
- **Apps für die Linie:** Seiten lassen sich auf „Shopfloor“ stellen: alles groß, auch mit
  Handschuhen bedienbar. Mit dem neuen Baustein „Scannen“ scannst du einen Code mit dem
  Handscanner oder der Handy-Kamera und landest direkt im richtigen Eintrag oder Formular. Das
  neue Feld „Foto“ öffnet am Handy die Kamera. Zum Ausprobieren: die Werks-Apps „Fehlerteile &
  Sperrung“, „Stunden-Tafel“ und „Fahrzeug-Tagescheck“.
- **Vorschau zeigt deine Änderungen:** Der Knopf „Vorschau“ im Seiten-Designer öffnet die Seite
  jetzt so, wie sie mit deinen noch nicht gespeicherten Änderungen aussieht, statt der gespeicherten
  Seite. Ein Hinweis oben kennzeichnet die Vorschau; sie ist nur zum Ansehen und ändert keine Daten.
- **Werte in Diagrammen ablesen:** Zeige mit der Maus auf einen Balken, ein Kreissegment oder
  einen Punkt der Linie, und ein Kästchen zeigt Beschriftung und genauen Wert. Auf Tablet und
  Handy genügt Tippen, mit der Tastatur Tab und die Pfeiltasten.
- **Fehlerseite mit Kennung:** Geht etwas schief, zeigt der Baukasten eine Fehlerkennung. Nenne
  sie bei deiner Meldung, dann findet der Betrieb den Fehler schnell. Ist es eingerichtet, gibt es
  unten auf jeder Seite den Link „Problem melden“.
- **Apps als Text:** Jede Version gibt es jetzt auch „als Text“ (`.baukasten`): eine Zeile je
  Feld, eine je Einstellung, Skripte als normaler Code. Gut lesbar, gut für Git und Reviews, von
  Hand änderbar. Solche Dateien lassen sich wie JSON-Dateien importieren und einspielen; Fehler
  nennen Zeile und Spalte.
- **Diagramm-Assistent:** Den Baustein „Spec-Chart“ stellst du jetzt per Klick ein: Diagrammart
  (Balken, Linie, Fläche, Punkte), X-Achse, Berechnung (Anzahl, Summe, Durchschnitt, Median,
  Minimum, Maximum), Wert und Reihenfolge. Die Spalten kommen aus der gewählten Tabelle oder
  Datenbank-Abfrage, die Vorschau aktualisiert sich sofort. Die Beschreibung von Hand bleibt unter
  „Beschreibung von Hand bearbeiten“ erreichbar.
- **Liniendiagramm mit Konfidenzband:** Rot markiert sind jetzt nur echte Ausreißer, also Tage, die
  deutlich vom Durchschnitt abweichen, nach oben wie nach unten. Bisher galt jeder Wert über der
  Schwellenwert-Linie als Ausreißer; im OEE-Cockpit, dessen Ziel bei 75 % liegt, waren deshalb
  alle Tage rot. Die Punkte sind außerdem wieder rund statt in die Breite gezogen.
- **Mitbearbeiter aus einer Liste wählen:** Beim Einladen musst du den Benutzernamen nicht mehr
  kennen. Tippe zwei Buchstaben von Name, Benutzername oder E-Mail und wähle die Person aus der
  Liste. Angeboten werden nur Personen mit Designer-Recht.
- **Daten ansehen:** Im Designer zeigt „Daten ansehen“ alle Einträge jeder Tabelle einer App,
  ungefiltert, mit Suche nach Text oder Nummer (#12), 50 Einträge je Seite und Links zum Bearbeiten,
  zum Verlauf und zum CSV-Export. Nur wer die App bearbeiten darf, sieht diese Seite.
- **Sanfter Wechsel zwischen Hell und Dunkel:** Beim Umschalten breitet sich das neue
  Erscheinungsbild als Kreis vom Knopf aus, statt hart umzuspringen. Mit „Bewegung reduzieren“ im
  System wechselt es wie bisher sofort.

### Neu
- **Pi Zero: Bescheid bei fehlgeschlagenem Update** (`pi-zero/aktualisieren.sh`): Schlägt die
  Vorbereitung, der Start oder die Migration einer Version fehl, geht der Pi auf die vorherige zurück
  oder pausieren Updates, löst das Skript einmal je Commit `python manage.py alarm` aus (Kanal aus
  `ALERT_CHANNEL`/`ALERT_TARGET`). Ohne Kanal passiert nichts.
- **Pi Zero: Updates ohne Unterbrechung** (`pi-zero/aktualisieren.sh`, neu `pi-zero/dienste.sh`): Jede
  Version bekommt einen eigenen Ordner (`/opt/baukasten/versionen/…`), die Dienste laufen über den Verweis
  `/opt/baukasten/aktuell`. Pakete (in einer Kopie der Python-Umgebung unter `/opt/baukasten/venvs/`),
  statische Dateien und Migration laufen, während die alte Version weiterläuft. Zum Umschalten startet
  gunicorn einen Worker mit der neuen Version (`TTIN`) und beendet den alten erst, wenn der neue bereit ist
  (`TTOU`; Bereit-Meldung per `post_worker_init` in `gunicorn.conf.py`, nur mit `GUNICORN_BEREIT_DIR`).
  Wartungsseite nur noch bei Migrationen, die Spalten oder Tabellen entfernen oder umbenennen. Neustarts
  (geänderte Pakete) überbrückt Caddy mit `lb_try_duration 60s`. Bestehende Pis stellen sich beim ersten
  Lauf selbst um; starten die Dienste mit den neuen Einstellungen nicht, kommen die alten zurück und
  Updates pausieren.
- **Pi Zero: Wartungsseite statt „Internal Server Error“** (`pi-zero/wartung.html`, `pi-zero/caddy.sh`):
  Mit `DOMAIN` zeigt Caddy während eines Updates (Merker `/var/lib/baukasten-www/wartung.aktiv`, setzt
  `aktualisieren.sh` vom Austausch des Codes bis zum Start der neuen Version) und bei 502/504 eine Seite
  im Baukasten-Stil mit Status 503, die sich von selbst neu lädt. Das Caddyfile schreibt jetzt `caddy.sh`
  (geprüft mit `caddy validate`), auch bei jedem Update.
- **Pi Zero: Beispiel-Apps ohne SSH:** Ändert sich `pi-zero/beispiele.stand`, installiert
  `aktualisieren.sh` beim nächsten Lauf alle Beispiel-Apps (`demo`, `beispiel_*`), oder nur die Befehle, die in
  der Datei unter der Zahl stehen. Vorher sichert es die Datenbank.
- **Designer-MCP: `get_translations` und `set_translations`** (`app_i18n.merge`, `ai_designer.translate`): Stand je App, fehlende
  Texte mit Fundort, Eintragen ohne Überschreiben; `overwrite` sichert vorher eine Version. Eintrag im Änderungsprotokoll.
- **Externe Webseiten auf Tafeln:** `builder/anbindung/einbettung.py` fragt `X-Frame-Options` und `frame-ancestors` ab (nur Hosts aus `EMBED_HOSTS`,
  zehn Minuten gemerkt; der Web-Pod braucht dafür Ausgang auf 443, sonst fehlt nur der Hinweis). Tafeln ohne View Transitions.
  Ändert sich die Content-Security-Policy (z. B. ein neuer Host in `EMBED_HOSTS`), lädt sich eine laufende Tafel selbst neu;
  sonst blockiert der Browser den neuen Host weiter.
- **Doku gegen den Code abgeglichen:** Handbuch (DE/EN), Betriebshandbuch (Störfälle 6.14 bis 6.19, was außer der Datenbank zu
  sichern ist), technische Doku (rund 30 Umgebungsvariablen, neue Modelle und Adressen), Rechtekonzept (Ist-Stand),
  Anleitungen, SECURITY.md, ADR 0021 (KI-Modelle je App), `docs/TAFELN.en.md`.
- `/hilfe/tafeln/` und `/hilfe/bilder/<name>` (`laufzeit/help.py`): relative Verweise aus `docs/` werden für die Oberfläche
  umgeschrieben. `doku pruefen` prüft jetzt alle Dokumente auf tote Verweise und die Gliederung beider Tafel-Anleitungen.
- **Badge „Neu“** (Migration 0041): `AppUsage.first_seen_at` hält fest, wann eine App zum ersten Mal auf der Startseite einer
  Person stand; `startseite.neue_apps()` und `NEU_TAGE`. Der erste Besuch nach dem Update setzt den Ausgangspunkt.
- Bausteine „Liste“ und „Karten“: `columns` (nur Liste), Sortierung und Zielseite je Eintrag (`?id=…&code=…`). Balkendiagramm:
  `target_field`, `order`.
- Python-Skripte: `platz` (Linie und Station des Geräts, auch auf Tafeln), `letzte_schichten` (bis zu 6 beendete Schichten zum
  Nachholen); `app.table(…)` schreibt auch Felder, die nicht im Formular stehen.
- `beispiel_werk --tafel "EPS-3 Servoeinheit"` legt einen Bildschirm an und gibt den Kopplungscode aus; zeitgesteuerte Skripte
  laufen nach dem Laden einmal.
- **Geräte-Zugang** (`/geraete/`, `/tafel/`, ADR 0019, Migration 0037): Modelle `Device` und
  `DevicePage`; Token und Kopplungscode nur als Hash, Cookie nur unter `/tafel/`, Kopplung
  gedrosselt über `LOGIN_MAX_FAILURES`/`LOGIN_LOCK_MINUTES`. In den Tafel-Ansichten ist
  `request.user` ein `GeraeteNutzer`, `request.geraet` das Gerät. Neue Policy-Aktionen
  `GERAET_ANLEGEN`, `GERAET_VERWALTEN`, `TAFEL_FREIGEBEN`. Python-Seitenskripte laufen dort nur lesend.
  Kopplung, Entzug und Freigaben stehen im Änderungsprotokoll.
- **Schichtmodell** (Migration 0038): `PlatformSettings.shifts`, Umgebungsvariable `SHIFTS`,
  `builder/kern/schicht.py` (`aktuelle()`, `vorige()`, `schichttag()`; Schichttag = Tag des Beginns,
  Zeitumstellung berücksichtigt). Python-Skripte und Automatisierungen haben `schicht` und `vorige_schicht`.
- **Vorbelegung** `Field.default` (Migration 0038), auch in Versionen, Textform (`vorbelegung="…"`),
  KI-Designer und Protokoll; einzige Auswertung ist `kern/kontext.py: vorbelegung()`. API, Skripte und
  CSV-Import setzen sie nicht. Der Baustein „Formular“ übernimmt jetzt auch `?feld=wert` seiner Seite.
- **Arbeitsplatz** im signierten Cookie `baukasten_platz` (HttpOnly, je Browser); gekoppelte Geräte gehen vor.
- **Bedingungen:** `conditions.parse(text, entity, request)` setzt Kontextwörter und `{parameter}` ein, eingesetzte
  Werte werden nie gedeutet. Verweisfelder lassen sich mit dem Namen vergleichen (`Linie = Linie 3`, `enthält`);
  ein unbekannter Name traf bisher leere Einträge, jetzt keinen.
- Feldtyp „Checkliste“ (`checklist`, Textform `checkliste`): Prüfpunkte fest oder aus einer Tabelle, gefiltert über gleichnamige Felder; gespeichert mit Text. Filter, Bedingungen und Diagramme nach Status (io, nio, offen), `checkliste_status()` in Python-Skripten.
- Freigabe-Regeln am Auswahlfeld (`Field.approvals`: Gruppen, Vier Augen, Sperre) mit Nachweis `RecordApproval`, durchgesetzt auf allen Schreibwegen (ADR 0020). API- und MCP-Schlüssel sowie Gäste setzen nie geschützte Werte.
- Version oder App-Datei einspielen: Fallen Freigabe-Regeln weg oder ändern sie sich, steht ein Hinweis da und im Änderungsprotokoll. Der KI-Zugang darf solche Versionen nicht wiederherstellen. Ein Feld mit Regeln lässt sich erst nach dem Entfernen der Regeln löschen.
- Migration `0039_checkliste_und_freigabe`. Rückweg: Ältere Versionen setzen Freigabe-Regeln nicht durch und können Einträge mit Nachweis nicht löschen.
- **Tabellen anderer Apps** (Migration 0040, ADR 0018): `Entity.shared_apps`, Adresse `app:tabelle` in Bausteinen,
  Verweisfeldern, `app.table(…)` (nur lesend, auch JavaScript und Automatisierungen), Versionen, Textform und KI-Designer.
  Auflösung in `kern/freigaben.py`, Leserecht in `policy.darf_lesen_in(user, app, entity)`. REST, MCP je App, CSV-Export
  und Gäste bekommen sie nicht.
- Freigaben stehen nie in Dateien. Fehlt sie nach Import, Kopie oder Löschen der Quelle, merkt sich
  `Field.reference_offen` das Ziel und wird mit der Freigabe wieder ein echter Verweis; eine Warnung nennt die Stellen.
- Einstellungen vom Typ `entity` kennen `"own": True` (nur eigene Tabellen: Formular, CSV-Import, CSV-Export).
- Aktionen eines Bausteins, den die Person nur gesperrt sieht, lehnt der Server jetzt schon vor dem Baustein ab (403).
- `plugins/maschinendaten/`: Edge-Gateway ohne Django (`python -m baukasten_maschinendaten --config gateway.toml`)
  - MQTT-Mengen (`art = "menge"`) brauchen `zeit_feld`, sonst startet das Gateway nicht: Ohne Zeit zählten erneut zugestellte Nachrichten doppelt.
  mit Quellen Simulator, MQTT, OPC UA, SQL und CSV (nur lesend). Verdichtet je Stunde in die Tabelle
  `maschinenstunden`, puffert bei Netzausfall (SQLite) und zählt nach Neustart nichts doppelt. Dazu der
  Datenquellen-Treiber `mesdemo` mit erfundenen MES-Daten. Nicht im Image (`requirements-plugins.in` unverändert).
  Anleitung: `docs/anleitungen/maschinendaten.md`.
- **Schutzklasse und Data Owner (Rechtekonzept Schritt 2):** Migration 0035, nur neue Spalten mit
  `db_default`: `App.schutzklasse` (SC1), `App.eingestuft` (False, Hinweis „Bitte einstufen“),
  `App.data_owner` (optional), `Connection.schutzklasse` (SC1, nur für Datenquellen, setzt der Betrieb
  unter `/admin/`). `App.wirksame_schutzklasse` = Maximum aus Einstufung und den Datenquellen der
  gespeicherten Abfragen und Skripte (`db.query("quelle", …)`, Name als Zeichenkette im Code). Konstanten und Rang (`SCHUTZKLASSEN`, `schutzklasse_rang`,
  `hoechste_schutzklasse`) liegen jetzt in `builder/models.py`; `ki.SCHUTZKLASSEN` und `ki.rang`
  bleiben als Namen. `NewAppForm` hat das Pflichtfeld Schutzklasse (SC3 nur mit `SC3_EINSTUFEN`).
  Neue Policy-Aktionen `EINSTUFEN` (wer die App verwaltet) und `SC3_EINSTUFEN` (nur Superuser), mit
  Zeilen im Matrix-Test. Karte im Designer (`builder/entwurf/einstufung.py`); Herunterstufen nur mit
  Begründung, ein `AuditEntry` mit Begründung als Hinweis. Das Änderungsprotokoll erfasst die neuen
  Felder auch bei Änderungen unter `/admin/`. App-Format: `app.schutzklasse` in Versionen, Export
  und Textform (`schutzklasse: SC2`), optional, ohne neue Formatversion; Import übernimmt sie (ohne
  Angabe SC1) und zeigt „Bitte einstufen“, Wiederherstellen ändert sie nicht. Der Baustein KI-Chat
  nutzt weiter seine eigene Angabe.
- **Teams (Rechtekonzept Schritt 1, ADR 0017):** neues Modell `GroupInfo` (Migration 0034, nur
  neue Tabelle) mit OneToOne zur Django-Gruppe: Herkunft `idp` oder `team` (später `regel`),
  verantwortliche Person, Vertretung. Gruppen ohne Datensatz gelten als IdP, für bestehende
  Installationen ändert sich nichts. `KeycloakBackend.sync_groups` ersetzt nur noch IdP-Gruppen und
  behält Team-Mitgliedschaften; eine IdP-Gruppe mit dem Namen eines Teams wird übergangen
  (Warnung im Log), niemand kommt so ins Team. Team-Seiten unter `/teams/` und `/teams/<id>/`
  (`builder/laufzeit/teams.py`), Personensuche `/teams/personen.json`. Rechte in der Policy:
  `TEAM_ANLEGEN` (Designer), `MITGLIEDER_PFLEGEN` (Verantwortliche, Vertretung, Verwalter),
  `TEAM_VERWALTEN` (Verantwortliche, Verwalter), Zeilen im Matrix-Test. Jede Änderung schreibt
  einen `AuditEntry` mit `action="share"`, Ziel `team`. Löschen nur, wenn das Team nirgends als
  Recht eingetragen ist. Verwaltung: `/admin/` → Herkunft der Gruppen. Teams dürfen nicht
  „Baukasten-Designer“, „Automatisierer“ oder wie eine Standardgruppe heißen (auch wenn es die
  Gruppe noch nicht gibt); ein Team mit solchem Namen bekommt weder das Designer-Recht noch beim
  Login automatisch Mitglieder.
- **Exportprotokoll:** `entity_export`, `query_export` und der CSV-Export des Änderungsprotokolls
  schreiben nach der Rechteprüfung einen `AuditEntry` mit `action="export"` (Ziel `entity`, `query`
  bzw. `audit`, Hinweis „Filter: …“ aus `audit.filter_note()`). Keine Zeilenzahl, damit der
  gestreamte Export nicht doppelt teuer wird. Protokoll-Ansicht: `?bereich=export`; „Aufbau“
  blendet Exporte aus, „Weiterbearbeiten“ auf der Startseite zählt sie nicht als Änderung. Keine
  Migration (`action` ist ein freies Feld). Lesen über API und MCP wird weiterhin nicht erfasst (Leseprotokoll, Schritt 5 im Rechtekonzept). Siehe Nachtrag in ADR 0010.
- Befehl `python manage.py alarm --titel … [--text …|-] [--quelle …] [--schluessel …]` löst die
  Alarmierung (`ALERT_CHANNEL`/`ALERT_TARGET`) von außen aus, z. B. aus einem Update-Skript. Ohne
  Kanal passiert nichts; Exit-Code immer 0, auch ohne Datenbank. Wiederholungsschutz über `ALERT_REPEAT_MINUTES`, mit
  `--schluessel` über einen eigenen Schlüssel (`alerts.notify_failure(..., key=…)`, optional).
  Ein nicht erreichbarer Zwischenspeicher verhindert den Alarm nicht mehr (`notify_failure` sendet dann).
- Daten-Ansicht im Designer: Einträge auswählen und löschen
  (`POST /designer/<app>/daten/<tabelle>/loeschen/`, Recht wie der Designer, höchstens 500 je
  Aufruf, je Eintrag ein Protokolleintrag) und Tabelle leeren
  (`POST /designer/<app>/daten/<tabelle>/leeren/`, nur `policy.VERWALTEN`, Feld `bestaetigung` muss
  dem Tabellennamen entsprechen; ein zusammenfassender Protokolleintrag unter `audit.quiet()`).
  Beides räumt danach Bilder der App weg, auf die kein Eintrag und keine Seite mehr zeigt
  (`kern.rich.remove_unused_images`). Ereignisse `record.deleted` gehen wie bisher je Eintrag raus.
  Hinweis in der Ansicht, wenn andere Tabellen auf die Tabelle verweisen.
- Seiten „Nur Eigentümer“ (`Page.owner_only`, Migration 0033): `Page.user_can_view`/`visible_to`
  lassen nur `App.user_can_manage` durch, damit gilt es über `policy` für Seite, Menü, Seitenlinks,
  Einzelbausteine und Startseiten-Widgets. Im Designer liefern Arbeitsfläche, Vorschau, Entwurf
  und Löschen für Mitbearbeiter 403. Schließt `public` aus. In Versionen (`owner_only`), Versions-Diff
  und Textform (`nur-eigentümer: ja`, auch `nur-eigentuemer`); Einspielen durch Nicht-Verwalter
  behält den Haken der bestehenden Seiten (`versions.keep_owner_only`).
- Seitenwechsel im Seiten-Designer (`#page-switch`), mit Rückfrage bei ungespeicherten Änderungen;
  `BaukastenDialog.confirm` kennt dafür einen dritten Knopf (`alt`, liefert `"alt"`).
- KI-Modelle je App (`AppKiZugang`, Migration 0032, `builder/entwurf/ki_zugang.py`): Anbieter aus
  `KI_LITELLM_*`/`KI_MODELFARM_*` (Adresse, Schutzklasse, Werkzeuge), API-Schlüssel mit Fernet
  verschlüsselt (`builder/anbindung/geheim.py`, Schlüssel `KI_SCHLUESSEL_KEY` oder aus `SECRET_KEY`),
  Modelle über `/v1/models` laden oder eintippen. Nur Verwalter der App; nicht in Versionen,
  Export oder Duplikat. Modelle der App haben im KI-Chat Vorrang vor Verbindungen aus `/admin/`.
- KI-Modelle als Verbindung (Art „KI-Modell“, Typ `openai`, `builder/anbindung/ki.py`): jede
  OpenAI-kompatible Schnittstelle (LiteLLM, Azure über LiteLLM, interne Model Farm), Schlüssel als
  `{secret:…}`, höchste Schutzklasse SC1–SC3, Freigabe je App, Prüfung über `/models`.
- Baustein „KI-Chat“ (`builder/bausteine/chat/`): Schutzklasse der Daten ist Pflicht, lesende
  Werkzeuge mit den Rechten der Person, höchstens 5 Werkzeug-Runden, Verlauf nur im Browser.
  Neue Einstellungen `KI_ANFRAGEN_PRO_TAG` und `KI_TIMEOUT`, Kennzahlen `baukasten_ki_anfragen`
  und `baukasten_ki_tokens` je App.
- KI-Chat schreibend (Einstellung `write_data`, Standard aus): Werkzeuge `create_<tabelle>` und
  `update_<tabelle>` nur bei `ANLEGEN`/`AENDERN` für die Person. Sie speichern nicht, sondern prüfen
  wie das Formular (`ops.check_record`) und liefern signierte Vorschläge (`proposals`, gültig 1 h,
  einmalig, an Person, App und Baustein gebunden). `op=confirm` speichert über `TableOps` mit den
  Rechten der Person und lehnt veraltete Änderungen ab. Änderungsprotokoll mit Weg `chat`
  („KI-Chat“). Höchstens 5 Vorschläge je Antwort; Löschen gibt es nicht.
- **Schritt-für-Schritt-Anleitungen für Entwickler** in `docs/anleitungen/`: Plugin, Baustein,
  Feldtyp, Datenquelle, Werks-App, Datenmodell (Migration) und Release, je mit Voraussetzungen,
  Befehlen, Prüfung und typischen Fehlern aus einem echten Probelauf. Dazu: Test
  `test_feldtypen` meldet einen neuen Feldtyp ohne Namen in der Textform oder ohne API-Schema;
  `uebersetzungen ergaenzen` sagt deutlich, dass neue Einträge noch übersetzt werden müssen;
  OpenAPI nennt Foto und Person ausdrücklich (unverändert `string`); `plugins/*/dist/` wird nicht eingecheckt.
- **API in Bruno importieren:** Die API-Seite einer App zeigt einen Import-Link
  (`/a/<app>/api-doku/import/<token>/openapi.json`, 24 h gültig, signiert, gebunden an Person
  und App, prüft die Rechte bei jedem Abruf). Bruno, Postman und Insomnia können die
  Beschreibung so per Adresse importieren, ohne Schlüssel im Kopf. Die OpenAPI-Beschreibung ist
  jetzt auch formal gültig: kein leeres `required`, keine leere `enum`, keine doppelten
  Parameter (Feld „q“, „page“, „page_size“), eindeutige Schemanamen, keine Beispielwerte an
  Filtern (Bruno setzte sie als aktiven Filter, die Liste blieb leer).
- **Systemmeldungen:** Unter `/admin/` → Systemmeldungen (Modell `Announcement`, Migration 0029)
  legen Verwalter eine Meldung für alle an, z. B. „Update heute 18 Uhr, kurze Unterbrechung“: Art
  Information, Warnung oder Wartung, optional Link und Zeitfenster („Anzeigen ab/bis“). Sie
  erscheint als schmales Band unter der Kopfzeile auf jeder Seite (Startseite, alle Apps, auf
  Wunsch auch auf der Anmeldeseite), nicht in `/admin/`, API und MCP. Pro Person wegklickbar,
  gemerkt im Browser; nach einer Änderung erscheint sie wieder. Die aktiven Meldungen liegen 60 s im
  Cache, ein Signal leert ihn beim Speichern. Ohne Eintrag ändert sich nichts.
- **Startseite:** Suche über Apps und Seiten mit Trefferliste (Pfeiltasten, Enter), **Strg+K**
  von jeder Seite (`menu.js` → `/?suche`). **Favoriten** per Stern auf der Kachel und **Zuletzt
  geöffnet** (Modell `AppUsage`, höchstens ein Schreibzugriff je Minute und Seite). **Für mich zu
  tun:** offene Einträge, in denen die Person in einem Feld vom Typ „Person“ steht
  (`builder/laufzeit/startseite.py`). Migration 0030.
- **Feldtyp „Person“** (`person`, Textform `person`): Auswahl mit Suche (`personenwahl.js`, neue
  Route `/a/<app>/personen.json`, nur mit Zugriff auf die App, ohne E-Mail-Adressen); gespeichert
  wird der Benutzername, Listen zeigen den vollen Namen. Eingabe von Benutzername oder E-Mail wird
  auf den Benutzernamen gebracht, unbekannte Personen werden abgelehnt.
- **Nur lesen (Wartung):** Schalter unter `/admin/` → Einstellungen oder `READ_ONLY=1`
  (`builder/kern/nur_lesen.py`). Ändernde Anfragen bekommen 503 mit `Retry-After` (API/MCP als
  JSON), Hintergrund und Automatisierungen starten nichts Neues, alle sehen ein festes
  Wartungs-Band. Superuser, An-/Abmelden und Sprache bleiben frei. Nur für Major-Updates,
  Datenbank-Umzug, Rücksicherung; normale Updates brauchen ihn nicht.
- **Shopfloor (Welle 1):** Seiten-Darstellung „Shopfloor“ (`Page.display`, Migration 0028) mit
  großer Schrift und Touch-Flächen ab 52 px, auch für Formulare, die man von dort öffnet. Neuer
  Baustein **„Scannen“** (`builder/bausteine/scan/`, Ansicht `/a/<app>/t/<tabelle>/scan/`):
  Handscanner (Tastatur-Emulation) oder Handy-Kamera (`BarcodeDetector`), Eintrag öffnen oder
  mit vorbelegtem Code anlegen, Verweise über den Namen. Neuer Feldtyp **„Foto“** (`photo`):
  Kamera am Handy, Verkleinerung im Browser (`shopfloor.js`), Ablage als `Attachment`, über API
  und Skripte als `data:image/…`. Format, Textform (`foto`, `darstellung: shopfloor`), KI-Designer
  und Versionen kennen beides; ältere Stände bleiben „standard“.
- Drei neue Werks-Apps: `gmd-fehlerteile`, `gmd-stundentafel`, `gmd-fahrzeugcheck`, mit
  schematischen Beispielfotos (`beispiele/werk/bilder/`). `beispiel_werk` speichert Verweise jetzt
  als Zahl wie das Formular; Listen und Karten der Werks-Apps zeigen dadurch den Namen statt „#id“.
- **Tooltips in Diagrammen:** Balken-, Kreis-, Linien-, Verlaufs-, Streu-, Boxplot-, Heatmap-,
  Histogramm- und Spezifikationsdiagramme sowie der Gantt-Plan zeigen Beschriftung, Wert (mit
  Einheit) und ggf. Anteil beim Überfahren, beim Tippen (Touch) und per Tastatur (Fokus,
  Pfeiltasten, Esc). Neues Skript `builder/static/builder/chart_tips.js`, Markup über
  `data-tip`, `data-tip-value`, `data-tip-note`, `data-tip-group`. Das native `title` bleibt als
  Rückfall ohne JavaScript.
- Eigene 404-Seite im Baukasten-Design statt der nackten Standardseite; `/verwaltung/` führt zur Verwaltung unter `/admin/`.
- **Redis darf ausfallen:** Ist der Cache nicht erreichbar, gilt jeder Zugriff als Fehltreffer
  statt als Fehler (`builder/kern/cache.py`). Bisher konnte sich dann niemand anmelden, und
  `migrate` brach beim Ausrollen ab. Nach einem Fehler fragt jeder Prozess Redis 10 Sekunden lang
  nicht; neue Kennzahl `baukasten_cache_up`, Alarmvorschlag und Störfall 6.13 in `docs/BETRIEB.md`.
  Solange Redis fehlt, zählen Anmeldesperre und API-Begrenzung nicht.
- **Plugins mit einem Befehl:** `python manage.py plugin_neu <name>` legt unter `plugins/<name>/`
  ein lauffähiges Plugin an (Entry Point, Baustein, Aktion, Skript-Funktion, Konformitätstest).
  Anleitung „Ein Plugin in 15 Minuten“: `docs/PLUGINS.md`.
- **Lokale Produktiv-Umgebung:** `k8s/lokal/plattform/plattform.ps1` richtet auf Docker Desktop
  ingress-nginx, cert-manager mit eigener CA, Keycloak (Realm `baukasten`, Anmeldeseite im
  Baukasten-Stil), Argo CD und Rancher ein, alle mit Anmeldung über Keycloak. Argo CD rollt den
  Baukasten per GitOps aus `k8s/gitops-lokal` aus (https://baukasten.localhost). Nur für die
  lokale Erprobung, ändert nichts am Produktivbetrieb.
- **Fehler erkennen und melden:** Fehler 500 im Web-Teil gehen jetzt auch an den Alarmkanal
  (`ALERT_CHANNEL`). Eine eigene Fehlerseite zeigt eine Fehlerkennung, die auch im Log und im
  Alarm steht. Mit `PROBLEM_MELDEN_URL` (GitHub-Issue oder `mailto:`) gibt es in der Fußzeile
  und auf der Fehlerseite den Link „Problem melden“ mit Version, Seite und Kennung. Dazu
  Issue-Vorlagen unter `.github/ISSUE_TEMPLATE/` und Log-Zeilen mit Zeitstempel und Stufe.
- **MariaDB als Datenquelle:** `pymysql` ist jetzt im Image, MySQL und MariaDB lassen sich ohne
  eigenes Image anbinden (`DATASOURCE_<NAME>=mariadb://leser:…@host:3306/db`, auch `mysql://`).
  Die Sitzung wird nur lesend geöffnet; trotzdem einen Benutzer nur mit Leserechten anlegen.
  Das Zeitlimit (`QUERY_TIMEOUT`) gilt auch auf dem Datenbank-Server: Eine abgebrochene Abfrage
  läuft dort nicht weiter.
- Hell/Dunkel-Übergang (`theme.js`, `theme.css`): beim aktiven Umschalten eine View Transition mit
  Kreis vom Knopf aus, ohne View Transitions eine kurze Farbüberblendung (`.theme-blende`). Beim
  Laden, bei Wechseln aus anderen Tabs und bei `prefers-reduced-motion: reduce` keine Animation.
- Textform für Apps (`builder/dsl/`, ADR 0014): `dsl.parse()` / `dsl.dump()` zwischen Text und
  Versionsstand `baukasten-app/2`, Roundtrip-Test über alle Werks-Apps. Designer: Download
  `?als=text`, Import und „Version einspielen“ nehmen `.baukasten` an. MCP-Designer: `text` statt
  `definition` bei `validate_app`, `create_app`, `update_app`; `get_app` mit `as_text`; `guide`
  enthält `text_syntax`. Neuer Befehl `manage.py textform export|pruefen|umwandeln|einspielen`.
- `versions.diff()` vergleicht Seitenlayouts ohne Baustein-IDs (Einspielen aus Text oder Datei
  zeigt keine Scheinänderungen mehr).
- **Diagramm-Assistent im Designer:** Schreibt `props.spec` (Vega-Lite-Teilmenge) aus Feldern statt
  von Hand. Neuer Endpunkt `designer/<app>/abfrage/<slug>/spalten/` liefert die Spalten einer
  Datenbank-Abfrage mit erkanntem Typ (nur für Designer). Spec-Chart versteht jetzt
  `encoding.x.sort` (`ascending`, `descending`, `-y`, `y`, `null`) und zeigt höchstens 24 Gruppen.
- **Personensuche beim Einladen:** `designer/<app>/personen.json?q=…` (`designer_people_search`,
  `builder/entwurf/personen.py`) liefert bis zu 10 einladbare Konten (aktiv, Designer-Recht, bei
  Automatisierungen Automatisierer, noch nicht dabei); jedes Wort muss auf Benutzername, Vor-,
  Nachname oder E-Mail passen, ab 2 Zeichen. Nur für Eigentümerin und Admins der App (`VERWALTEN`),
  sonst 403. Das Feld `username` bleibt, Freitext geht weiter (auch ohne JavaScript).
- **Daten-Ansicht im Designer:** `designer/<app>/daten/?tabelle=<slug>` (`designer_data`), geschützt
  mit `designer_required`. Wird nicht als Seite gespeichert, erscheint also nicht in Export,
  Versionen oder Menü der App.
- **Doku und Bildschirmfotos auf dem neuen Stand:** README, Handbuch (DE/EN), technische Doku,
  Betriebshandbuch und Einarbeitung beschreiben die Funktionen seit 1.0.0; alle Bilder in
  `docs/bilder/` sind neu aufgenommen (Startseite, Designer, Inventar, Planung, Woche, Cockpit,
  Simulator in Hell und Dunkel), dazu neue Bilder für Shopfloor, Daten-Ansicht, Baustein-Galerie
  und API-Seite. „Grenzen des jetzigen Stands“ nennt, was inzwischen lokal mit Keycloak, Ingress
  und TLS sowie mit MySQL/MariaDB geprüft ist.

### Rückwärtskompatibel bei Updates
- **Freigaben, Tafeln und gemeinsame Tabellen:** Während des Rolling Updates und nach einem Rückweg kann der
  alte Code manches nicht löschen (docs/RELEASES.md, Abschnitt 9).
- **Schutzklasse und alte Pods:** Migration 0035 fügt nur Spalten mit Standardwert in der Datenbank
  hinzu; ältere Pods legen Apps weiter an (SC1, „Bitte einstufen“) und ignorieren `schutzklasse` in
  App-Dateien. Ein Formular „Neue App“ aus einer alten Seite ohne Schutzklasse zeigt beim neuen Pod
  den Hinweis „Pflichtfeld“ und lässt sich gleich erneut absenden.
- **Teams und alte Pods:** Ein Pod mit älterem Stand (auch ein Rückschritt auf 1.0.0) kennt Teams
  nicht. Meldet sich eine Person dort an, ersetzt er alle Gruppen durch die aus Keycloak und
  **löscht damit ihre Team-Mitgliedschaften**; schickt Keycloak eine Gruppe mit dem Namen eines
  Teams, nimmt er die Person sogar ins Team auf. Das Ausrollen kurz halten; nach einem Rückschritt
  die Team-Mitglieder neu eintragen (Protokoll unter `/admin/` → Änderungsprotokoll, Ziel „team“).
  Die Tabelle von Migration 0034 stört die alte Version nicht. Siehe docs/RELEASES.md, Abschnitt 9.

### Geändert
- Teil-Updates (Skripte, API PATCH, MCP) schreiben nur die genannten Felder.
- **GitOps lokal: KI-Modelle mit eigenem API-Schlüssel** (`k8s/gitops-lokal/kustomization.yaml`):
  `HTTP_ALLOWED_HOSTS` erlaubt `api.anthropic.com` und `api.openai.com`, damit App-Verwalter auf
  https://baukasten.localhost im Designer unter „KI-Modelle“ eine eigene Adresse mit eigenem
  Schlüssel nutzen können (der Schlüssel liegt verschlüsselt in der Datenbank). Die Annotation
  `baukasten/konfiguration` am Pod-Template von Web und Worker lässt Argo CD die Pods neu starten,
  wenn sie nach einer Änderung der ConfigMap hochgezählt wird.
- **Lokales Ausrollen ohne Datenbank-Neustart, mit Sicherung vorher:** `k8s/lokal/deploy.ps1`
  startet die Datenbank nicht mehr bei jedem Lauf neu (`rollout restart deploy/baukasten-db`
  entfällt, nur noch `rollout status`), Apps bleiben während des Updates erreichbar. Vor dem
  Migrieren prüft es mit `migrate --plan` im neuen Image (Job `baukasten-migrate-plan`), ob
  Migrationen anstehen, und sichert dann mit `sicherung.ps1 -OhneProbe`; schlägt die Sicherung
  fehl, wird nicht migriert. Fehlt `geheim.env`, obwohl der PVC `baukasten-db` existiert, bricht
  es ab, statt neue Zufalls-Zugangsdaten anzulegen. `k8s/lokal/plattform/ausrollen.ps1` sichert
  den GitOps-Baukasten vor jedem Image-Wechsel.
- **`k8s/lokal/sicherung.ps1` für alle lokalen Datenbanken:** `-Ziel baukasten|gitops|keycloak|alle`
  (Standard `baukasten` wie bisher; bei `alle` wird übersprungen, was fehlt, ein nicht
  erreichbares Kubernetes endet aber mit Fehler), Dateinamen mit
  Präfix je Ziel, Probe für Keycloak über `realm`/`user_entity`, immer Kontext `docker-desktop`,
  Aufbewahrung `-Behalten 20` je Ziel. Rücksicherung von Keycloak und bewusster Wechsel des
  Datenbank-Passworts in `docs/BETRIEB.md`.
- **Keycloak-Anmeldeseite (lokal):** eigenes Layout statt einer Kopie von `/accounts/login/`:
  Kopfleiste „Zentrale Anmeldung“, Karte mit „Weiter zu <App>“ (Client-Name) und Hinweis zur
  gemeinsamen Anmeldung. Farben, Schrift und Hell/Dunkel bleiben wie im Baukasten.
- **Baustein-Galerie luftiger:** `/designer/bausteine/galerie/` zeigt jeden Baustein als eigene
  Karte (Kopf mit Name und Schlüssel, Vorschaufläche, aufklappbare Einstellungen) in einem
  Raster, das die Bildschirmbreite nutzt; Tabellen und Planungsansichten bekommen die ganze
  Zeile. Gruppen als feste Leiste oben, dazu ein Suchfeld.
- **`builder/` nach Bereichen geordnet:** Die 53 Module lagen flach in einem Ordner, jetzt in acht
  Bereichen (`kern/`, `anbindung/`, `scripting/`, `bausteine/`, `appformat/`, `laufzeit/`,
  `entwurf/`, `schnittstellen/`). `docs/MODULKARTE.md` sagt je Modul, wofür es da ist und wohin
  neuer Code gehört; `tools/architektur_pruefen.py` (CI) hält Karte und Schichten aktuell. Kein
  Verhalten ändert sich: alte Importpfade wie `builder.blocks` oder `builder.services` zeigen auf
  dasselbe Modul am neuen Ort (`builder/alte_pfade.py`), Plugins und `extensions/` laufen
  unverändert. `bausteinvertrag.json` liegt jetzt in `builder/bausteine/`.
- **Spec-Chart sortiert standardmäßig aufsteigend nach X** (Zahlen nach Wert, sonst Text), wie
  Vega-Lite. Bisher galt die Reihenfolge der Daten; wer die behalten will, setzt `"sort": null`.
  Punkte und Linienpunkte sind rund, ganze Summen erscheinen ohne „,00“.

### Behoben
- **Übersetzungen:** `app_i18n.NOT_TEXT` nimmt ausgewertete Einstellungen aus (`where`, `columns`, `prefill`, `options` …). Eine
  übersetzte Vorbelegung im Baustein „Scannen“ wäre sonst in der englischen Ansicht ungültig gewesen.
- **Personenwahl:** `.person-picker` ist ein Flex-Container und umschließt jetzt nur noch das Eingabefeld, nicht mehr
  Beschriftung und Hilfetext. `.facts` mit `<div>`-Zeilen (Schutzklasse, Profil) steht wieder untereinander statt im Raster.
- **`script.failed` bei Automatisierungen:** Läufe beginnen mit `ok=True` und enden per `update()`, das Signal sah den Fehler
  nie. `worker.execute` meldet ihn jetzt selbst, unter denselben Bedingungen wie den Alarm (nicht bei „Stoppen“).
- **CSV-Import:** Tausendertrennung in Kommazahlen; `nan` und `inf` werden abgelehnt.
- **Feste Bedingungen:** `conditions.MAX_LINES` ist 50 (vorher 10), darüber gibt es eine Fehlermeldung statt stiller Kürzung.
- **Baustein „Detailansicht“:** „Löschen“ war ein Link (GET), `record_delete` nimmt nur POST (405). Jetzt ein Formular mit Rückfrage.
- **Redis-Ausfall legte Alarme und Live-Abfragen lahm:** `cache.add` meldete dann immer „schon vergeben“. Damit gingen keine
  Alarme hinaus, Live-Abfragen galten als ausgelastet, Verbindungsprüfung und KI-Vorschläge blieben liegen. Während des
  Ausfalls führt jeder Prozess diese Merker selbst (`_LokaleMerker` in `builder/kern/cache.py`), Störfall 6.13 angepasst.
- **Hilfe:** Bilder im Handbuch und Verweise auf andere Dokumente liefen in der Oberfläche ins Leere (404).
- **Baustein „Einbettung“:** Die Anbieter-Auswahl blieb in der englischen Oberfläche deutsch.
- **Kamera beim Scannen und bei Fotos:** Der Header `Permissions-Policy: camera=()` sperrte die
  Kamera auch für den Baukasten selbst; jetzt `camera=(self)`.
- **Begrüßung auf öffentlichen Seiten:** Der Baustein „Begrüßung“ zeigt Gästen keine leere Anrede mehr.
- Automatisch aktualisierte und nachgeladene Bausteine behalten die Filter und Parameter der Seite.
- `?feld=0` hakt ein Ja/Nein-Feld im neuen Formular nicht mehr an.
- Scannen eines Verweises findet unter SQLite auch Namen mit Umlauten in Großschreibung.
- Die Status-Leiste schickte Klicks an eine falsche Adresse (`data-url` statt `data-action-url`), der Status wurde nicht gespeichert.
- Ein Speichern-Skript überschreibt keine Werte mehr, die jemand geändert hat, während es lief.
- **Skript-Sandbox (Sicherheit):** Python-Skripte bekommen aus `functools` nur noch `reduce`,
  `partial`, `lru_cache`, `cache`, `cmp_to_key` und `total_ordering`, aus `string` nicht mehr
  `Formatter`. Helfer wie `functools.update_wrapper` setzten Attribute am Schutz der Sandbox
  vorbei und machten so die Module des Skriptprozesses erreichbar. Skripte, die `wraps` oder
  `update_wrapper` nutzen, melden jetzt einen Fehler.
- **KI-Zugang löschte Seitenrechte:** `update_app` über MCP legte die Seiten neu an und verlor dabei
  „Sichtbar für“ (Gruppen). `ai_designer.protect` übernimmt Gruppen, „Nur Eigentümer“ und
  „öffentlich“ jetzt von den bestehenden Seiten; neue Seiten sind für alle mit App-Zugriff sichtbar.
- **Designer-Vorschau zeigte die Live-Seite:** „Vorschau“ war ein Link auf die gespeicherte Seite.
  Jetzt schickt der Designer Layout und Titel per POST an `designer/<app>/seite/<pk>/entwurf/`
  (`designer_page_draft`, Bearbeitungsrecht nötig). Die Seite wird nur im Speicher geändert und mit
  `inert`-Raster, ohne Seitenskripte und ohne Laufzeit-Skripte gerendert (`Cache-Control: no-store`).
- **Verweise bleiben in ihrer Tabelle:** Namen verknüpfter Einträge (Listen, Karten, Pivot,
  Gruppen, Einsatzplanung) werden nur noch in der Zieltabelle des Verweisfelds gesucht. Ein Verweis
  auf die Nummer eines Eintrags aus einer anderen App zeigt dessen Namen nicht mehr an.
- **Anomalien im Liniendiagramm:** Mit „Konfidenzband“ markiert der Baustein Werte außerhalb von
  Mittelwert ± 1,8σ auf beiden Seiten. Die Schwellenwert-Linie ist nur noch eine Linie (Ziel);
  feste Grenzen setzt die Regelkarte mit oberer und unterer Grenze. Die Punkte sind Striche der
  Länge 0 mit `vector-effect: non-scaling-stroke` und bleiben im gestreckten SVG rund.
- **Veralteter Entwurf unter „Was ist neu“:** Nach einem Release blieb der Entwurf „Unveröffentlicht“
  in der Datenbank stehen, und Verwalter sahen ihn unter `/ueber/` weiter. Der Abgleich nach
  `migrate` löscht ihn jetzt, sobald der CHANGELOG keinen Abschnitt „Unveröffentlicht“ mehr hat.
- **Handbuch (DE/EN), „Grenzen“:** Dort stand, Skripte würden beim gleichzeitigen Bearbeiten ohne
  Warnung überschrieben. Der Skript-Editor (Apps und Automatisierungen) prüft aber wie der
  Seiten-Designer den Stand (`expected_version`, `409 Conflict`); das Handbuch sagt das jetzt.

### Sicherheit
- **MCP je App ohne Grenze:** `/mcp/<app>/` zählt jetzt zu `API_RATE` (Standard 600 je Schlüssel und Minute, gemeinsam mit der
  API, jede Nachricht eines Stapels einzeln); darüber `429` mit `Retry-After`.
- **Änderungsprotokoll:** „Nur lesen“ samt Text und die Alarmierung unter `/admin/` → Einstellungen fehlten. Alarm-Ziel und
  Authorization-Header stehen nur als „gesetzt“ darin.
- **Fehlende Gruppen öffnen nichts mehr:** Import, Einspielen und Wiederherstellen ließen Gruppen weg, die es nicht gibt;
  ohne Gruppe sind Seite und Tabelle für alle da. `versions._gruppen` legt sie leer an (höchstens 50 je Datei), Hinweis und
  Änderungsprotokoll nennen sie. Der Stand enthält jetzt auch die Nutzergruppen der App (Textform: `gruppen`).
- **Django 6.1.4** (vorher 6.1.3) und **cryptography 51.0.1** (vorher 50.0.2, Versionsgrenze in
  `requirements.in` jetzt `<52`): Sicherheitsupdates über Dependabot, in der Lockdatei seit dem
  2026-12-09. Für Apps und Betrieb ändert sich nichts.

### Rückwärtskompatibel bei Updates
- **Neue Pflichtfelder mit Standardwert in der Datenbank:** `Page.display` (0028) und
  `Page.owner_only` (0033) haben jetzt auch einen `db_default` (Migration 0036, nur
  `ALTER … SET DEFAULT`, keine Daten ändern sich). Vorher kannte nur Django den Standardwert:
  Ein alter Pod (1.0.0), der während des Rolling Updates eine Seite anlegt (neue Seite, App
  duplizieren, Version einspielen), lässt die Spalten weg und scheiterte an `NOT NULL`. Ebenso
  `PlatformSettings.read_only_text` (0030): 1.0.0 legt die Einstellungen unter `/admin/` an, falls
  es noch keine gibt.
- **Rückweg auf 1.0.0 und „Nur Eigentümer“:** 1.0.0 kennt den Haken nicht. Nach einem Rückschritt
  sind solche Seiten wieder für alle sichtbar, die die App benutzen dürfen (und für alle
  Mitbearbeiter); die Gruppen der Seite gelten dann wieder. Eine Migration kann das nicht lösen,
  weil der alte Code die Spalte nicht liest. Vor dem Rückweg betroffene Seiten prüfen und, wenn
  nötig, unter `/admin/` → Seiten eine Gruppe ohne Mitglieder bei „Sichtbar für Gruppen“ setzen;
  die neue Version beachtet Gruppen bei „Nur Eigentümer“ ohnehin nicht. Ablauf:
  `docs/RELEASES.md`, Abschnitt 9.

### Sicherheit
- **CodeQL-Meldungen abgearbeitet:**
  - ReDoS: `rich.title_from_html`, `split_report` und `_inline` suchen Überschriften und Absätze
    ohne Ausdrücke mit verschachtelten Quantoren; viele „<h1“ ohne „>“ in einem Bericht kosten
    keine quadratische Laufzeit mehr. Ergebnis unverändert.
  - Weiterleitungen: `tutorial_stop` prüft `next` auch auf https bei https-Seiten; „Neu beginnen“
    im CSV-Import übernimmt `next` nur, wenn es eine Adresse dieses Servers ist, und kodiert es.
  - Meldungen des Datenbanktreibers (Verbindung, SQL) sehen in der Skript-Brücke und im CSV-Export
    einer Abfrage nur Personen, die die App bearbeiten dürfen; alle anderen bekommen einen festen
    Text, die Einzelheiten stehen im Server-Protokoll (`builder.anbindung.datasources`, WARNING).
    Eigene Meldungen des Baukastens (z. B. fehlender Parameter) bleiben für alle sichtbar.
  - `runtime.js` lädt die Skript-Sandbox nur von einer Adresse desselben Ursprungs.

## 1.0.0 – 2026-12-07

**Kurz gesagt:** Erste Version: Apps bauen, automatisieren und mit KI erweitern

Erste Version für den produktiven Einsatz.

### Für Nutzer
Der Baukasten ist da. Fachabteilungen bauen ihre internen Apps selbst im Browser.

- Tabellen und Felder festlegen, daraus per Klick eine fertige Seite mit Liste, Suche und Formular
- Seiten-Designer mit 24 Bausteinen: Kennzahlen, Diagramme, Formulare, Tableau und mehr
- Öffentliche Seiten für Gäste ohne Konto, z. B. Anmeldungen oder Einwilligungen
- Versionen, Übersetzungen, Mitbearbeiter und eine geführte Einführung „Deine erste App“
- Skripte in Python und JavaScript; Automatisierungen mit echtem Python im Hintergrund
- REST-API, MCP-Server für KI-Agenten, Apps mit einer KI deiner Wahl bauen
- Datenbanken und Databricks live anzeigen oder regelmäßig spiegeln

- **Seiten nur für bestimmte Gruppen:** Im Seiten-Designer legt „Sichtbar für“ fest, welche Gruppen
  eine Seite sehen, z. B. „Kosten“ nur für das Controlling. Für alle anderen fehlt sie im Menü, in
  Seitenlinks und Widgets.
- **Widgets anordnen:** Auf der Startseite verschiebt „Anordnen“ die eigenen Widgets (Ziehen oder
  Pfeile) und stellt ihre Breite ein (⅓, ½, ⅔, ganz). Die Widgets sehen ruhiger aus: keine Karte
  in der Karte, gleich hoch je Reihe, lange Titel werden gekürzt. Neue Widgets kommen ans Ende.
- **Verständliche Seite bei fehlenden Rechten:** Statt der kahlen Fehlerseite steht dort jetzt
  „Dafür fehlt dir die Berechtigung“, wer die App betreut, und ein Weg zurück zur App oder zur
  Startseite.
- **Tabellen nur für bestimmte Gruppen:** In den Einstellungen einer Tabelle legen „Lesen dürfen“
  und „Ändern dürfen“ fest, wer Einträge sieht und wer sie anlegt, bearbeitet oder löscht. Wer nicht
  lesen darf, sieht in Listen, Kennzahlen und Diagrammen nur einen Hinweis und kommt auch über
  Export und Formulare nicht an die Daten. Ein Formular zum Anlegen geht auch ohne Leserecht.
- **Nur bestimmte Einträge zeigen:** Liste, Kennzahl, Diagramme, Kalender und Co. haben die
  Einstellung „Nur Einträge, für die gilt“, z. B. `Status != Erledigt` und `Fällig < heute`.
  „Offen“, „Überfällig“ oder „Fällig in 7 Tagen“ brauchen damit kein Skript mehr.
- **Kennzahl mit Ampel und Trend:** gelb/rot ab einem Wert, und auf Wunsch der Vergleich mit dem
  Vorzeitraum (z. B. diese gegen letzte Woche) mit Pfeil. Neu auch „Tage seit dem letzten Datum“
  (Tage ohne Unfall) und „Tage bis zum nächsten Datum“ (Tage bis SOP).
- **Balkendiagramm mit Summe, Durchschnitt und Pareto:** z. B. Stillstandsminuten je Ursache,
  absteigend mit kumuliertem Anteil.
- **Regelkarte:** Das Liniendiagramm hat eine untere Grenze; Punkte außerhalb von OEG/UEG werden rot.
- **Mit Datumsfeldern rechnen:** „Nächste Fälligkeit = Zuletzt + Intervall“ oder
  `add_months(letzte, 12)` als Formel in einem Datumsfeld.
- **20 Werks-Apps zum Ausprobieren** (Schichtbuch, Andon, OEE, SPC, TPM, Shopfloor-Tafel …):
  `python manage.py beispiel_werk`.
- **Ladebalken:** Beim Seitenwechsel, Speichern und bei Skripten zeigt ein dünner Balken oben,
  dass etwas passiert. Buttons drehen sich, bis die Antwort da ist, und lassen sich nicht doppelt
  drücken; dauert ein Skript länger, steht daneben „läuft … 5 s“.
- **Startbildschirm:** Als App installiert, begrüßt der Baukasten beim Start kurz mit seinen vier
  Bausteinen, bis die erste Seite bereit ist (höchstens 2,5 s, einmal je Start).
- **Berichte aus n8n, Teams und Copilot:** Agenten legen ihre Berichte mit Text, Emojis, Tabellen
  und Diagrammen direkt im Baukasten ab; der Baustein „Berichte-Feed“ zeigt sie als Zeitleiste.
- **Neue Diagramme für Auswertungen:** Streudiagramm mit Trendlinie, Boxplot, Korrelations-Heatmap,
  Histogramm mit Drift-Erkennung und frei beschreibbare Diagramme. Ein Klick auf einen Balken oder
  eine Gruppe filtert die ganze Seite.
- **Meine Widgets:** Kennzahlen, Diagramme und Hinweise aus allen Apps auf die eigene Startseite holen.
- **Planen per Drag-and-drop:** Schichten belegen, Wochenübersicht, Kanban-Board, Kalender und Checkliste.
- **Berechnete Spalten:** Felder wie `preis * menge` rechnen sich beim Speichern selbst aus.
- **Änderungsprotokoll:** Wer hat wann was geändert? Je App, als „Verlauf“ in jedem Eintrag und als CSV.
- **Versionen vergleichen und Apps duplizieren:** vor dem Wiederherstellen sehen, was sich ändert;
  eine App per Klick als Kopie anlegen.
- **Fehler-Alarme:** Läuft eine Automatisierung auf einen Fehler, kommt auf Wunsch eine Nachricht
  in Teams, per E-Mail oder an ein anderes System.
- **Führung nur einmal:** Wer die Führung gesehen hat, bekommt sie auch auf anderen Geräten und
  in anderen Browsern nicht noch einmal. Über das Fragezeichen startet sie jederzeit neu.
- **Was-wäre-wenn live:** Beim Ziehen eines Schiebereglers rechnen Prognosen und Diagramme sofort
  mit, ohne die Seite neu zu laden.
- **Englisch vollständig** und viele Fehler behoben, unter anderem bei Filtern per Klick, Kommazahlen
  und dem CSV-Export.

### Apps bauen
- Tabellen mit zehn Feldtypen, daraus per Klick fertige Seiten mit Liste, Suche, Anlegen, Bearbeiten
- Seiten-Designer mit 24 Bausteinen (Listen, Formulare, Kennzahlen, Diagramme, Liniendiagramm,
  Tableau-Einbettung, Eingabefelder …), eigene HTML-Bausteine und Vorlagen
- Öffentliche Seiten für Gäste ohne Konto, mit Anfragebegrenzung
- Versionen, Export und Import von Apps; Übersetzungen der App-Inhalte (auch per CSV)
- Mitbearbeiter je App (Personen und Gruppen), Eigentümer/in
- Geführte Einführung „Deine erste App“, Führungen durch die Oberfläche

### Logik und Anbindung
- Skripte in Python (abgeschottet, RestrictedPython) und JavaScript (Sandbox im Browser)
- Automatisierungen: zweite App-Art mit echtem Python im Hintergrunddienst, zeitgesteuert,
  täglich, ständig laufend oder per Webhook/MCP, mit Live-Protokoll und Stoppen
- REST-API je App mit OpenAPI und Swagger, Python-Bibliothek `baukasten-client`
- MCP-Server je App; MCP-Server für den Designer: Apps mit einer KI nach Wahl bauen
- Datenquellen (PostgreSQL, Databricks, SQL Server, MySQL, SQLite) live oder gespiegelt

### Betrieb
- Docker-Image, Kubernetes-Manifeste (Web mit Autoscaling, Worker, Migrations-Job, optional Redis)
- Anmeldung lokal oder über Keycloak (OpenID Connect) mit Gruppen und Designer-Rolle
- Überwachung über `/metrics` (Prometheus), Health-Check `/healthz`
- CI mit Tests gegen SQLite und PostgreSQL, automatische Abhängigkeits-Updates (Dependabot)
- Betriebshandbuch mit Störfällen, Sicherungsskript mit Probe-Wiederherstellung,
  Entscheidungsprotokoll (docs/adr/)

### Rückwärtskompatibel bei Updates
- Bausteine und Einstellungen, die eine Version nicht kennt, gehen beim Speichern nicht mehr
  verloren. Betroffen sind entfernte Bausteine, abgeschaltete Erweiterungen und Seiten aus einer
  neueren Version. Sie werden aus dem gespeicherten Stand übernommen, auch beim Einspielen von
  App-Dateien und Versionen.
- Der Designer stürzte bei einem unbekannten Baustein ab. Er zeigt jetzt einen Platzhalter, den
  man löschen kann.
- Wurde während des Bearbeitens ein Update eingespielt, bittet der Designer nach dem Speichern
  ums Neuladen.
- Ungespeicherte Änderungen bleiben als Entwurf im Browser und werden nach dem Neuladen
  angeboten, auch nach einem Bearbeitungskonflikt.
- `builder/bausteinvertrag.json` und ein Test verhindern, dass ausgelieferte Bausteine oder
  Einstellungen verschwinden; `python manage.py bausteinvertrag` trägt neue ein.

### Neu
- **Plugins und SDK (ADR 0013):** Weitere Werkzeuge lassen sich als eigene Python-Pakete anbinden, ohne den
  Kern zu ändern. Schnittstellen in `builder.sdk`: Alarm-Kanäle, Datenbank-Treiber, Ereignis-Empfänger,
  Einbettungen, Skript-Funktionen (`plugin("name", …)`) sowie Bausteine, Aktionen, Hooks und Endpunkte.
  Übersicht unter `/verwaltung/plugins/`, Beispiel-Plugin in `plugins/beispiel/`, Konformitätstests in
  `builder/sdk/testing.py`, Einbindung ins Image über `requirements-plugins.in`.
- **Verbindungen** unter `/admin/`: Datenquellen ohne Neustart, Geheimnisse nur als `{secret:NAME}`,
  Freigabe je App, regelmäßige Prüfung mit Alarm und `baukasten_connection_up`;
  `python manage.py kommunikationsmatrix` für Firewall- und Proxy-Anträge.
- **Ereignisse an andere Systeme (Webhooks):** Abonnements je App im Designer, signiert (HMAC), mit
  Outbox und Wiederholung; `record.*`, `app.published`, `script.failed`.
- **Baustein „Einbettung“** für Power BI, Grafana und andere (`EMBED_HOSTS`).
- **Anmeldung mit Microsoft Entra ID oder jedem OIDC-Anbieter:** `OIDC_PROVIDER=entra|generic`,
  `OIDC_*_ENDPOINT`, `OIDC_GROUP_MAP`, `python manage.py oidc_endpunkte`.
- **Härtung für den Produktivbetrieb:**
  - Anmeldung gedrosselt: nach `LOGIN_MAX_FAILURES` Fehlversuchen `LOGIN_LOCK_MINUTES` gesperrt (auch `/admin/`).
  - Content-Security-Policy mit Nonce auf allen Seiten (`CSP=on|report-only|off`), Permissions-Policy.
  - API: `API_RATE` Anfragen je Schlüssel und Minute, darüber `429`.
  - Sitzungen: `SESSION_HOURS`, `SESSION_SLIDING` (Leerlauf-Abmeldung); SMTP über `EMAIL_*` einstellbar
    (Alarme per E-Mail gingen bisher an `localhost`).
  - Kubernetes: Pod Security Standard „restricted“ (Seccomp, schreibgeschütztes Dateisystem, `/tmp` als
    `emptyDir`), Readiness über `/readyz`, Startup-Probe, HSTS und Sitzungsdauer in der ConfigMap,
    Ingress mit Klasse, Größen- und Ratenbegrenzung; neue `k8s/networkpolicy.yaml`;
    `tools/manifeste_pruefen.py` prüft die Manifeste in der CI.
- **Firmenproxy und eigene Zertifizierungsstelle:** Stammzertifikate als `.crt` in `docker/ca/`
  übernimmt das Image in den Systemspeicher; `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE` und `PIP_CERT`
  zeigen darauf. So baut das Image hinter einem Proxy mit TLS-Inspektion, und Keycloak, Datenquellen,
  Alarmierung und Web-Requests vertrauen der Firmen-CA. Neu: `--build-arg PIP_INDEX_URL` für einen
  internen Paketspiegel, Vorlagen für `HTTPS_PROXY`/`NO_PROXY` und eine CA aus einer ConfigMap in
  `k8s/app.yaml`, Handbuch-Abschnitt mit Kommunikationsmatrix für Firewall- und Proxy-Anträge.
- Seitenrechte: `Page.groups` (Migration 0023), `Page.user_can_view()` und `Page.visible_to()`.
  Geprüft beim Seitenaufruf, für Einzelbausteine (`/b/`), Baustein-Aktionen, Menü, Seitenlinks und
  Startseiten-Widgets; Bearbeiter der App sehen alles, öffentliche Seiten bleiben öffentlich.
  Versionen speichern die Gruppen mit Namen; Änderungen stehen im Protokoll.
- Rechte-Policy (ADR 0012): `builder/policy.py` mit `darf()`, `pruefe()` und `sichtbare_seiten()`
  trifft alle Rechte-Entscheidungen; Ansichten, `render_block`, `TableOps`, Berichte und Designer
  fragen nur noch dort. `tests/test_policy.py` prüft jede Rolle gegen jeden Zugriffsweg (Policy und
  HTTP müssen übereinstimmen). Kleine Änderung: Gäste, die über ein öffentliches Formular in eine
  Tabelle mit ausgeschaltetem „Anlegen erlaubt“ schreiben wollen, landen bei der Anmeldung statt bei 403.
- Widgets anordnen: `POST /start/widgets/anordnen/` (`views.home_widgets_arrange`) speichert
  Reihenfolge und Breite (`WIDGET_WIDTHS` 4/6/8/12) der eigenen Widgets; fremde IDs und ungültige
  Breiten werden übergangen. `home_widget_add` hängt neue Widgets hinten an.
- Eigene Fehlerseite 403: `handler403` → `views.permission_denied`, Vorlage `templates/403.html`
  (App und Eigentümerin aus der Adresse, Link zur App nur mit App-Zugriff).
- Tabellenrechte: `Entity.read_groups` und `Entity.write_groups` (Migration 0024),
  `Entity.user_can_read()` / `user_can_write()`. Geprüft in `render_block` für alle Einstellungen vom
  Typ „Tabelle“ (Formulare nur Schreibrecht; nur lesbare Tabellen blenden Anlegen/Bearbeiten/Löschen
  aus), in Eintrag anlegen/bearbeiten/löschen, CSV-Export und -Import, API-Doku und `TableOps` mit
  `enforce_flags=True` (JavaScript-Skripte, Planung, Widget-Aktionen). Python-Skripte, gespeicherte
  Abfragen und API-Schlüssel bleiben uneingeschränkt (von Bearbeitern angelegt). Versionen und
  Protokoll enthalten die Gruppen; ältere Versionen ohne Tabellenrechte lassen sie unverändert.
- `builder/conditions.py`: Einstellung `where` für 19 Datenbausteine, ausgewertet in
  `blocks.filtered()`; Fehler in der Bedingung zeigt der Baustein selbst an.
- Kennzahl: `direction`, `warn_at`, `alarm_at` (Ampel), `compare_field`/`compare_days` (Trend),
  Berechnung `days_since`/`days_until`. Balkendiagramm: `agg`, `value_field`, `pareto`.
  Liniendiagramm: `threshold_low`; `threshold` versteht jetzt auch Dezimalkomma.
- Formeln: Datumsfelder zählen als Tage, Zieltyp „Datum“ erlaubt, Funktion `add_months`.
- Designer zeigt einen Hilfetext unter Einstellungen (`help` in der Bausteindefinition).
- `python manage.py beispiel_werk [--neu] [--nur gmd-oee,…]` lädt die Werks-Apps aus
  `beispiele/werk/*.json`; `beispiele/werk/erzeugen.py` erzeugt sie samt Bericht
  (`beispiele/werk/README.md`: welche Bausteine fehlten und welche jetzt eingebaut sind).
- Ladebalken und Wartezustand (`builder/static/builder/progress.js`): automatisch bei Links,
  abgeschickten Formularen und schreibenden `fetch`-Aufrufen; Downloads und `data-no-progress`
  ausgenommen. Eigene Skripte nutzen `BaukastenProgress.start()/done()/busy(button, true)`.
- Startbildschirm der installierten App (`splash.js`, `builder/_splash.html`): nur bei
  `display-mode: standalone`, einmal je Start, ohne Firmenlogo; zum Ansehen `?splash=1` anhängen.
  Bei reduzierter Bewegung ohne Animation.
- **Berichte aus n8n, Teams und Copilot:** Eingang `POST /api/v1/<app>/<tabelle>/eingang/` nimmt
  dieselbe Nachricht an, die sonst an Teams geht (HTML, Text/Markdown, Teams-Webhook-JSON,
  Adaptive Card, MessageCard, Graph-Nachricht mit Bildern), und legt sie als Eintrag ab.
- Neuer Feldtyp **Formatierter Text (HTML)**: wird beim Speichern bereinigt, Markdown wird
  umgewandelt, eingebettete Bilder (PNG, JPEG, GIF, WebP) speichert der Baukasten in der Datenbank
  und liefert sie nur an Berechtigte aus. Detailansicht zeigt ihn formatiert, Listen als Text.
- Neuer Baustein **Berichte-Feed**: Zeitleiste der Berichte, neueste zuerst, mit Schnellfilter
  nach Quelle (z. B. Agent). Beispiel-App: `python manage.py beispiel_berichte`.
- OpenAPI und MCP-Server beschreiben das neue Feld; der Eingang steht in der OpenAPI-Datei
  (für Copilot-Connectoren und API-Plugins).
- **Führung pro Person:** Ob jemand eine Führung gesehen hat, merkt sich der Baukasten jetzt auf
  dem Server (neue Tabelle, Migration `0022`). Die Führung startet daher auf anderen Geräten und in
  anderen Browsern nicht erneut von selbst. Ein bisher nur im Browser gemerkter Wert wird beim
  nächsten Besuch einmalig übernommen. Gäste ohne Konto merken es sich weiter im Browser, und das
  Fragezeichen startet die Führung wie bisher erneut.

- **Data-Science-Visualisierungen (Stufe 1 & 2) & Tableau-Bidirektionalität:**
  - Neue Bausteine unter „Auswertung“: **Streudiagramm (`scatter`)** (X/Y-Zahlenfelder, Bubble-Größe,
    Farbgruppen, lineare Regression mit Trendlinie, Pearson-$r$ und $R^2$), **Boxplot & Verteilung (`boxplot`)**
    (Quantile $Q_1$/Median/$Q_3$, Mittelwert, Whisker und $1{,}5\times\text{IQR}$-Ausreißer, optional gruppiert),
    **Heatmap & Korrelation (`heatmap`)** (Pearson-Korrelationsmatrix über alle Zahlenfelder oder
    farbcodierte Kreuztabelle), **Histogramm & Drift (`histogram`)** (Häufigkeitsverteilung in 3–20 Intervallen
    mit automatischer Berechnung des **Population Stability Index / PSI** zum Erkennen von Data Drift) und
    **Spec-Chart (`spec_chart`)** (deklarative Vega-Lite-JSON-Spezifikation).
  - **Live-Datenquellen in allen Data-Science-Bausteinen:** `scatter`, `boxplot`, `heatmap`, `histogram` und
    `spec_chart` arbeiten wahlweise auf einer Baukasten-Tabelle oder direkt auf einer Live-`DataQuery` (SQL / Databricks).
  - **Berechnete Felder (`Field.formula`):** Zahlenfelder berechnen ihren Wert beim Speichern automatisch per
    sicherem arithmetischem Ausdruck aus anderen Feldern des Datensatzes (z. B. `preis * menge`,
    `round(ausschuss - prognose, 2)`).
  - **CSV-Export für Abfragen & aktive Filter:** Der Baustein „Datenbank-Abfrage“ hat einen „CSV“-Button
    (`/a/<app>/q/<query>/export.csv`); der Tabellen-CSV-Export berücksichtigt aktive Seitenfilter (`?tabelle.feld=wert`).
  - **Liniendiagramm (`line`)** erweitert um optionales **Konfidenzband ($\pm 1\,\sigma$)**,
    **Schwellenwert-Linie** und automatische **Anomalie-Markierung**.
  - **Cross-Filtering per Klick:** Klick auf Balken (`chart`), Segmente (`donut`), Heatmap-Zellen,
    Boxplot-Gruppen oder Scatter-Cluster filtert alle Bausteine derselben Tabelle auf der Seite (`?tabelle.feld=wert`).
  - **Tableau-Ansicht (`tableau`):** Neue Zuordnung `selection_map` („Tableau-Feld = URL-Parameter“),
    die bei Klick im Tableau-Dashboard (`markselectionchanged`) die Baukasten-Seite und Write-Back-Formulare filtert.
  - **Beispiel-App:** `python manage.py beispiel_datascience` legt das „Qualitäts- & Modell-Cockpit“
    (`/a/datascience/`) mit Drift-Analyse, Histogramm/PSI, Formelspalte, What-If-Simulator und Write-Back an.
- **Designer- & Betriebskomfort + Fehler-Alarmierung:**
  - **Versions-Diff im Designer:** Jede gespeicherte `AppVersion` zeigt vor dem Wiederherstellen aufklappbar alle
    Unterschiede zum aktuellen Stand (hinzugefügte/entfernte/geänderte Tabellen, Seiten, Skripte und Abfragen).
  - **App duplizieren (`app_clone`):** Apps und Automatisierungen lassen sich im Designer per Klick samt Tabellen,
    Feldern, Formeln, Seiten, Skripten und Abfragen als neuer Entwurf (`„<Name> (Kopie)“`) klonen.
  - **Überschreib-Schutz für Skripte (`409 Conflict`):** Verhindert im Skript-Editor (Apps & Automatisierungen)
    stilles Überschreiben, wenn zwei Personen dasselbe Skript gleichzeitig bearbeiten.
  - **Fehler-Alarmierung (Microsoft Teams, E-Mail oder API-Call):** Schlägt im Hintergrunddienst eine Automatisierung,
    ein zeitgesteuertes Skript oder ein Datenquellen-Abgleich fehl, sendet der Baukasten auf Wunsch einen Alarm per
    **Microsoft Teams (MessageCard-Webhook)**, **E-Mail** oder **API-Call (HTTP POST mit optionalem Authorization-Header)**
    — einstellbar ohne Neustart unter `/admin/` → Einstellungen oder über `ALERT_CHANNEL`, `ALERT_TARGET` und `ALERT_AUTH_HEADER`.
- **Startseite:** Persönliche Widgets („Meine Widgets“) zum Anpinnen von Kennzahlen, Diagrammen, Hinweisen,
  Abfragen und eigenen Bausteinen mit asynchronem Nachladen (`HomeWidget`); Auswahl über ein
  Widget-Sheet wie unter Android (je App aufklappbar, mit Suche und Live-Vorschau); App-Kacheln zeigen
  Hinweise (`notice`-Bausteine) der Seiten sowie für Designer Fehler-Badges bei fehlgeschlagenen Skripten
  oder Abgleichen; „Neue App bauen“ springt direkt zum Anlege-Formular (`?neu=app#neu-anlegen`).
- **Seiten-Designer:** Drag-and-drop mit Vor-/Nach-Indikatoren je Blockhälfte, Quell-Markierung,
  Auto-Scroll und No-Op-Schutz; vollständige Tastaturbedienung auf Bausteinen (Pfeiltasten zur
  Navigation, `Alt+Pfeil` zum Verschieben, `Entf` zum Entfernen, `Strg+S`/`Cmd+S` zum Speichern,
  `Escape` zum Abwählen) samt Kürzel-Hinweis; Überschreib-Schutz (`Page.version` / HTTP `409 Conflict`
  mit Konflikt-Hinweis); Seiten-Footer im Designer ausgeblendet.
- **Eigene Bausteine (Mensch & KI):** Live-Vorschau beim Tippen, klickbare Platzhalter-Chips,
  Start-Vorlagen (Snippets) und Sanitizer-Hinweise (`sanitize_html_report`); typisierte Einstellungen
  (`Name : typ = Wert` mit `number`, `checkbox`, `textarea`, `select(...)` sowie JSON-Format);
  `@hooks.block` unterstützt `fields` und `hint` sowie `(request, app, props)`; MCP-Designer-Tools
  `list_custom_blocks`, `save_custom_block` und `delete_custom_block` samt `design_system`- und
  HTML-Regel-Referenz in `guide`.
- Englische Oberfläche vollständig: rund 530 fehlende Texte übersetzt (auch aus Änderungsprotokoll,
  Einstellungen, App-Installation, Automatisierungen, Übersetzungsseite), Datumsformate je Sprache.
- `python manage.py uebersetzungen pruefen|ergaenzen|kompilieren` pflegt Übersetzungen ohne GNU
  gettext; ein Test meldet fehlende Übersetzungen.
- Bausteingruppe **Planung**: „Einsatzplanung“ (Einträge per Drag-and-drop Zielen je Tag
  zuordnen, mit Kapazität, Gruppen mit Priorität und Rückfragen bei Überplanung,
  Doppelbelegung oder offenen Plätzen in wichtigeren Gruppen), „Wochenübersicht“ (Belegung
  und Kapazität je Tag) und „Kanban-Board“ (Status per Drag-and-drop, Höchstzahl je Spalte).
  Beispiel-App: `python manage.py beispiel_einsatzplanung`.
- Neue Bausteine: „Filterleiste“ (filtert alle Bausteine derselben Tabelle auf der Seite über
  `?tabelle.feld=wert`), „Kalender“ (Monatsansicht, mehrtägig, Farben, „+“ zum Anlegen),
  „Checkliste“ (Ja/Nein per Häkchen), „Schieberegler“ (Zahlenfelder direkt ändern) und
  „Aufklappbereich“. Das Eingabefeld kann jetzt auch Schieberegler, Datum, Auswahl und Ja/Nein.
- „Neu“-Links belegen Felder aus der Adresse vor (`…/neu/?feld=wert`).
- Dialog `BaukastenDialog` (modal.js) für alle Seiten; Rückfragen wie „Eintrag wirklich
  löschen?“ erscheinen jetzt darin statt im Fenster des Browsers.
- Wiederverwendbares Drag-and-drop `BaukastenDnD` (dnd.js), auch ohne Maus bedienbar.
- Feld-Einstellungen von Bausteinen können sich auf andere Tabellen beziehen (`"of"`),
  auch über ein Verweisfeld; Seiten-Designer und KI-Prüfung verstehen das.
- Änderungsprotokoll: wer hat wann was geändert und auf welchem Weg (Oberfläche, Designer, API,
  MCP, KI-Zugang, Skript, Automatisierung, Abgleich, Verwaltung). Je App im Designer mit Filter,
  Suche und CSV-Export, „Verlauf“ im Formular eines Eintrags, alle Apps unter `/admin/`.
  Massenvorgänge als ein zusammenfassender Eintrag. Aufbewahrung über `AUDIT_RETENTION_DAYS`
  (Standard 365 Tage).
- Heruntergeladene Versionen in eine bestehende App einspielen; ältere Dateien und gespeicherte
  Versionen werden automatisch auf das aktuelle Format gehoben (Format 2), weggefallene
  Bausteine werden genannt, Dateien aus neueren Baukasten-Versionen klar abgelehnt.
- Fachliche Einstellungen unter `/admin/` ohne Neustart (Gäste-Grenze, KI-Grenze,
  Aufbewahrung, Zeitlimits); leer = Wert aus der Umgebung.
- Als App installieren (Progressive Web App): Manifest, App-Symbole, Service Worker nur für
  statische Dateien und eine Offline-Seite; Knopf „Als App installieren“ unten auf jeder Seite.
- Seite „Über den Baukasten“ (`/ueber/`) mit Version und Release Notes; Hinweis „Was ist neu?“
  unten auf jeder Seite.
- Release Notes kommen aus dieser Datei: `migrate` gleicht sie beim Ausrollen ab
  (`python manage.py release_notes`), ein Test prüft CHANGELOG und `BAUKASTEN_VERSION`, ein Tag
  `v…` erzeugt das GitHub-Release. Unter `/admin/` sind diese Einträge nur noch lesbar.

### Entwicklung
- **Smoke-Test im Browser:** `builder/tests/test_browser.py` geht die Checkliste vor einem Release
  mit Playwright in Chromium durch (Anmelden, Startseite, Seiten, Eintrag anlegen/ändern/löschen,
  CSV-Export, Seitenrechte, Designer, „Was ist neu“) und meldet jeden JavaScript- oder CSP-Fehler.
  Die CI führt ihn als eigenen Job „Browser (Playwright)“ mit PostgreSQL aus. Ohne Playwright oder
  ohne Browser wird er lokal übersprungen.
- **Python 3.11 oder neuer, RestrictedPython 9:** Python 3.10 bekommt seit Oktober 2026 keine
  Sicherheitsupdates mehr, RestrictedPython 9 setzt 3.11 voraus. Skripte können `bytes`, `sorted`,
  `tuple` und `zip` weiter nutzen (ADR 0002). Das Image nutzt unverändert Python 3.13.
- **Komplexitätsgrenze:** ruff prüft `C901` mit höchstens 20 Verzweigungen je Funktion. Die fünf
  Funktionen darüber sind aufgeteilt (Liniendiagramm, CSV-Import, Heatmap, Automatisierungslauf,
  KI-Designer-Werkzeuge); `validate_app` prüft eine Definition dabei nur noch einmal statt zweimal.
- **Übersetzungen ohne `.mo` im Repository:** Die kompilierten Dateien sind Build-Ausgabe. Das Image
  erzeugt sie beim Bauen, lokal und in den Tests der Start, wenn sie fehlen oder veraltet sind. Beim
  Mergen gibt es damit keine Konflikte in Binärdateien mehr.
- **Tests parallel:** `python manage.py test builder --parallel` (auch in der CI) braucht rund 2 statt
  6 Minuten. Testklassen erben von `TestCase` aus `builder/tests/base.py`, der vor jedem Test den
  Cache leert; vorher konnte ein Test zwischengespeicherte Abonnements eines anderen sehen.
- **Tests unter Windows grün:** Das Beispiel-Plugin versteht Windows-Pfade (`csv://C:/daten`).
- **Image beim Release:** Ein Tag `v1.2.3` baut das Image im Workflow „Release“ und legt es als
  `ghcr.io/turksat46/baukasten:1.2.3` ab; der Digest steht im GitHub-Release. Vorher prüft der
  Workflow, dass die Image-Tags in `k8s/*.yaml` zur Version passen. Die Manifeste zeigen auf dieses
  Image statt auf `registry.example.com`.
- **Lasttest:** `builder/tests/test_last.py` misst Seiten, API und Export mit vielen Einträgen
  (`LASTTEST=50000`); die CI prüft mit PostgreSQL und 20.000 Einträgen. Ergebnisse und Grenzen in
  ADR 0001.
- **`compose.yaml` entfernt:** Ausgerollt wird nur auf Kubernetes (lokal über `k8s/lokal/deploy.ps1`).
- **Bausteine einfacher entwickeln:** Ein Baustein kann ganz in `builder/bausteine/<name>/` liegen
  (Code, Template, Symbol, Tests) und wird automatisch gefunden; der Aufklappbereich ist als Beispiel
  umgezogen. `python manage.py baustein_neu` legt einen solchen Ordner an, `builder.testing.render_baustein`
  rendert Bausteine in Tests, und die **Baustein-Galerie** (`/designer/bausteine/galerie/`) zeigt jeden
  Baustein mit Beispieldaten.
- **Doku bleibt aktuell:** `python manage.py doku pruefen` (läuft auch als Test) prüft Handbücher und
  Betriebshandbuch gegen den Code: Umgebungsvariablen, Kennzahlen, Bausteine, gleiche Gliederung von
  Deutsch und Englisch, Verweise, überholte Grenzen. `doku aktualisieren` erzeugt die Bausteinzahl in
  der README und die Baustein-Referenz der technischen Dokumentation. Die erste Prüfung fand
  10 undokumentierte Einstellungen, fehlende Bausteine und zwei fehlende Handbuch-Abschnitte.
- **Mehr als eine Person:** `docs/EINARBEITUNG.md` (Einarbeitung an einem Tag), Vorlage für Pull
  Requests, `.github/CODEOWNERS` für Pflicht-Reviews, Rotation und Urlaubstest im Betriebshandbuch;
  die CI verlangt zu Codeänderungen einen CHANGELOG-Eintrag (Label `keine-doku` zum Überspringen).
- **Sicherheit in der CI:** bandit (Code, ab „medium“) und pip-audit (Lockdatei) im Job „Codeprüfung“,
  Testabdeckung mit Untergrenze (`.coverage-grenze`, heute 86 %), Stückliste (SBOM, CycloneDX) und
  Trivy-Scan des Images, CodeQL für Python und JavaScript; das Release bekommt eine SBOM der
  Python-Abhängigkeiten. Das Image enthält kein pip mehr.
- **Codespaces startet wieder:** `.devcontainer/devcontainer.json` installierte aus der nicht vorhandenen
  Datei `requirements-automation.txt`; jetzt aus der Lockdatei `requirements.txt` (enthält beide `.in`-Dateien).
  Der Codespace lädt zusätzlich die Beispiel-Apps „Agenten-Berichte“ und die Werks-Apps.
  `tools/devcontainer_pruefen.py` prüft in der CI, dass alle dort genannten Dateien existieren.
- **Lockdatei:** `requirements.txt` hält jetzt genaue Versionen mit Prüfsummen und wird aus
  `requirements.in` und `requirements-automation.in` erzeugt (früher standen dort Bereiche). Das
  Image installiert nur noch aus der Lockdatei, derselbe Commit baut also immer dasselbe Image.
  Lokal installieren: `pip install -r requirements.in -r requirements-automation.in`.
- **Codeprüfung mit ruff** (Regeln in `pyproject.toml`) und Prüfung der Lockdatei als eigener CI-Job.
- **Tests aufgeteilt:** `builder/tests.py` ist jetzt das Paket `builder/tests/` mit einer Datei je Bereich.
- **CONTRIBUTING.md:** Einrichten, Prüfungen vor dem Pull Request, Abhängigkeiten pflegen.

### Behoben
- **Anmeldesperre hinter dem Ingress:** Die Sperre je Adresse und `PUBLIC_RATE` zählten nach
  `REMOTE_ADDR`, hinter dem Ingress also alle Personen als eine Adresse. 50 Fehlversuche von irgendwem
  sperrten die Anmeldung für alle. Neu: `PROXY_HOPS` (im Manifest 1) nimmt die Adresse aus
  `X-Forwarded-For`, und zwar nur den Eintrag, den der Ingress angehängt hat; was die Person selbst
  mitschickt, zählt nicht.
- **Geheimnisse in Meldungen von Verbindungen:** Die Prüfung einer Verbindung ersetzte ein Geheimnis
  nur in der Schreibweise aus der Umgebungsvariable. Stand es als Teil eines Pfads in der
  Windows-Schreibweise (`\`) in der Fehlermeldung, war es unter `/admin/` → Verbindungen lesbar.
- **Seiten mit vielen Einträgen schneller:** Die Bezeichnung eines Eintrags (`str(record)`) fragte für jeden
  Eintrag das erste Feld neu ab. Eine Data-Science-Seite mit 460 Einträgen brauchte so rund 1400 Abfragen.
  `Entity.label_key()` merkt sich das Feld je Tabelle; ein Test (`test_leistung.py`) hält die Zahl der
  Abfragen unabhängig von der Zahl der Einträge.
- Histogramm und Boxplot: Bei kleinen Bereichen (Messwerte 24,001–24,012 mm) hießen alle Klassen
  „24,00–24,00“. Die Nachkommastellen richten sich jetzt nach der Spannweite; ebenso bei der
  Kennzahl „Durchschnitt“ eines Kommazahlfelds.
- Liniendiagramm: Lagen alle Werte weit über 0, war die Linie flach. Die Achse beginnt jetzt knapp
  unter dem kleinsten Wert.
- Kreuztabelle und Widgets: Zahlen mit Dezimalpunkt und ohne Tausenderpunkt („1364.5“) – jetzt „1.364,5“.
- Summe eines Ganzzahl-Felds zeigte „180,00“, jetzt „180“.
- Filterleiste auf dem Handy: Das zweite Datumsfeld (bis) ragte über den Bildschirmrand.
- Widgets auf der Startseite und neu geladene Bausteine: Ein Klick auf einen Punkt, Balken oder
  eine Legende öffnete das nackte HTML des Bausteins (`…/b/<id>/`) statt der Seite. Filter-Links und
  Rücksprünge (`next=`) zeigen jetzt immer auf die Seite (`builder/page_path.py`).
- Anmeldeseite auf dem Handy: Der farbige Kopf nahm fast die halbe Höhe ein. Er ist jetzt nur so
  hoch wie sein Inhalt, das Formular steht direkt darunter.
- Installierte App (Windows, Android): Logo, Reiter und Knöpfe saßen in der Kopfzeile zu weit
  unten. Der Abstand für die Statusleiste gilt jetzt nur noch, wo es eine gibt (iPhone).
- Container: gunicorn meldete bei jedem Start „Control server error: Permission denied“, weil es
  ab Version 25.1 eine Steuer-Socket im Home-Verzeichnis anlegen will, das der App-Nutzer nicht
  hat. Die Socket ist jetzt abgeschaltet (`control_socket_disable`); ältere gunicorn-Versionen
  ignorieren die Einstellung.
- Schieberegler (u. a. What-If-Simulator im „Qualitäts- & Modell-Cockpit“): Ergebnisse
  aktualisierten sich erst nach dem Neuladen der Seite. Ursache: Der Regler speicherte nur beim
  Loslassen (`change`) und lud danach nur sich selbst neu. Die Prognose kommt aber aus einem
  Seitenskript, das nur beim Aufbau der Seite lief. Jetzt speichert der Regler schon beim Ziehen,
  kurz verzögert (`input`, Debounce), und lädt danach die übrigen Bausteine der Seite neu, also
  Skript-Ausgaben und Diagramme. Bausteine mit Eingabefeldern lässt er aus. Die Beispiel-App
  zeigt das aktuelle Szenario zusätzlich als Diagramm.
- Beispiel-App „Qualitäts- & Modell-Cockpit“: Die Filterleiste zeigte nur den Hinweis
  „Wähle mindestens ein Feld …“, weil `beispiel_datascience` die Felder falsch übergab.
- Sicherheit: Der CSV-Export gespeicherter Abfragen (`/a/<app>/q/<abfrage>/export.csv`) war ohne
  Anmeldung erreichbar; er verlangt jetzt eine Anmeldung und nimmt nur Parameter aus dem SQL an.
- Abfrage-Export schrieb in jede Zeile die Spaltennamen statt der Werte.
- Data-Science-Bausteine mit Datenbank-Abfrage als Quelle stürzten ab (`KeyError`); sie lesen die
  Zeilen jetzt richtig und laden wie der Abfrage-Baustein nach, statt die Seite aufzuhalten.
  Startseiten-Widgets fragen bei „wird geladen“ selbst nach.
- Formeln mit unendlichem Ergebnis (z. B. sehr großen Werten) brachen das Speichern ab; Formeln
  dürfen jetzt auch weiter hinten stehende Formelfelder nutzen.
- CSV-Import: berechnet Formelfelder und verändert nicht mehr das globale CSV-Format des Prozesses.
- Unterliste: zeigte bei Tabellen mit mehr als 500 Einträgen nicht alle Untereinträge.
- Alarme: derselbe Fehler höchstens einmal je `ALERT_REPEAT_MINUTES` (Standard 60).
- Klick-Filter in Diagramm und Kreisdiagramm filterten nach dem angezeigten Text statt nach dem
  gespeicherten Wert: „Ja“ zeigte die Nein-Einträge, Verweise, Kommazahlen und übersetzte
  Auswahlwerte filterten gar nicht.
- Abfragen mit Parametern und `%` in Zeichenketten (`LIKE 'A%'`) scheiterten auf PostgreSQL und MySQL.
- Sicherheit: Die Nur-Lese-Prüfung von Abfragen ließ sich mit Backslash-maskierten Anführungszeichen
  (`'a\''`, MySQL bzw. PostgreSQL `E'…'`) umgehen.
- Formelfelder behielten den alten Wert, wenn ein Eingangsfeld geleert wurde oder durch 0 geteilt
  wurde; sie stehen nicht mehr als Eingabefeld im Formular. Der Designer prüft Formeln beim Speichern
  (unbekannte Felder, nicht erlaubte Zeichen, nur für Zahlenfelder).
- Spec-Chart: die Vega-Lite-Berechnungen `mean`, `average`, `median`, `min` und `max` wurden still
  als Summe gerechnet; unbekannte Berechnungen melden jetzt einen Fehler.
- Data-Science-Bausteine fassten den Wert 0 mit leeren Werten zu „Ohne“ bzw. „–“ zusammen.
- CSV-Export: negative Zahlen bekamen ein Apostroph vorangestellt.
- Im Designer neu angelegte Tabellen hatten „Anlegen/Bearbeiten/Löschen erlaubt“ ausgeschaltet,
  Nutzer konnten dort also nichts erfassen.
- Kommazahlen wurden auf zwei Stellen abgeschnitten statt gerundet (2,999 → 2,99; jetzt 3,00).
- Spec-Chart zeigt Werte wie in Listen („Ja/Nein“ statt „True/False“, Namen statt Nummern).
- CSV-Import bietet Formelfelder nicht mehr als Ziel an (ihr Wert wird ohnehin berechnet).
- Konsole: abgebrochene Seitenübergänge erzeugten „Uncaught (in promise)“-Fehler.

- Status-Leiste (`stepper`): `field_label` wird auch dann bereitgestellt, wenn noch kein Eintrag über `?id=…` gewählt ist.
- Altlasten-Ordner `_to_delete/` entfernt.
