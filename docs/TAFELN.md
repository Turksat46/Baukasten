# Tafeln: Bildschirme in der Halle

[English version](TAFELN.en.md)

<img src="../builder/static/builder/logo.svg" alt="Baukasten-Logo" width="56">

Diese Seite erklärt das Prinzip der Tafeln von Anfang bis Ende: was eine Tafel ist, wie ein Bildschirm zu seinen
Seiten kommt, was er darf und was bei Störungen passiert. Die Kurzfassung für den Alltag steht im
[Handbuch](HANDBUCH.md#tafeln-bildschirme-in-der-halle), die Begründung der Entscheidungen in
[ADR 0019](adr/0019-geraete-zugang-fuer-tafeln.md).

> **Stand:** geprüft im Browser am PC (1920 × 1080 und 1280 × 720). An einem echten Fernseher in der Halle lief der
> Tafel-Modus noch nicht. Vor dem ersten Einsatz gilt deshalb die [Prüfliste](#prüfliste-vor-dem-ersten-einsatz).

![Tafel „Linien-TV“: Kennzahlen und Störungen der Linie, unten Baukasten-Logo, Seitentitel, Seitenzahl und Uhr](bilder/tafel-linien-tv.png)

## Das Prinzip

Eine **Tafel** ist ein Bildschirm, der ausgewählte Seiten des Baukastens reihum im Vollbild zeigt, ohne dass sich
jemand anmeldet. Sie zeigt nur an, bedienen lässt sich dort nichts.

Der Gedanke dahinter: **Der Bildschirm meldet sich als Gerät an, nicht als Person.** Ein Mensch gibt einmal Seiten für
genau dieses Gerät frei. Danach darf das Gerät diese Seiten lesen und sonst nichts.

| Baustein der Systematik | Was es ist | Wer es festlegt |
|---|---|---|
| **Seite** | eine normale Seite einer App, für die Entfernung gebaut | wer die App bearbeitet |
| **Gerät** | der Eintrag für einen Bildschirm: Name, Linie, Station, Seitenwechsel, hell oder dunkel | Designer, unter „Geräte“ |
| **Freigabe** | „Diese Seite darf auf diesem Gerät stehen“, mit Reihenfolge | wer die App der Seite bearbeiten darf |
| **Kopplung** | verbindet den echten Bildschirm über einen Einmal-Code mit dem Gerät | wer das Gerät verwaltet |
| **Platz** | Linie und Station des Geräts; Seiten können sich danach richten | beim Gerät eingetragen |

```mermaid
flowchart LR
    A[App mit Seiten] -->|Freigabe mit Reihenfolge| G[Gerät<br>Name, Linie, Station]
    G -->|Einmal-Code, 15 Minuten| B[Bildschirm<br>öffnet /tafel/]
    B -->|holt die nächste Seite| G
```

### Eine Seite für alle Linien

Seiten müssen nicht je Linie kopiert werden. Steht in einem Baustein die Bedingung `Linie = meine-linie`, setzt der
Baukasten die Linie des Geräts ein. Zehn Bildschirme können also dieselbe Seite zeigen, jeder mit den Zahlen seiner
Linie. In Python-Skripten der Seite steht der Platz als `platz["linie"]` und `platz["station"]` bereit. Mehr dazu:
[Schicht und Arbeitsplatz](HANDBUCH.md#schicht-und-arbeitsplatz).

Wichtig: Die Linie beim Gerät muss genauso geschrieben sein wie in den Daten. Sonst bleiben die Listen leer.

### Drei Wege, eine Seite groß zu zeigen

| | Tafel (gekoppeltes Gerät) | Tafel-Modus | Öffentliche Seite |
|---|---|---|---|
| Adresse | `/tafel/` | Seite mit `?ansicht=tafel` | Seite der App |
| Anmeldung | keine, Gerät ist gekoppelt | Person ist angemeldet | keine |
| Wer sieht die Daten | wer vor dem Bildschirm steht | wer vor dem Bildschirm steht | jeder, der die Adresse kennt und den Baukasten erreicht |
| Bedienbar | nein | ja, mit den Rechten der Person | was die Seite für Gäste erlaubt |
| Seitenwechsel | automatisch | nein | nein |
| Gedacht für | dauerhafte Bildschirme an der Linie | Besprechung, Beamer, kurz mal groß zeigen | bewusst Öffentliches |

**Für Linien-Bildschirme immer die Tafel nehmen.** Eine öffentliche Seite legt Produktionsdaten offen, und ein dauerhaft
angemeldetes Konto lässt jeden an der Tastatur im Namen dieser Person handeln.

## Einen Bildschirm einrichten

1. **Gerät anlegen:** Designer → **Geräte** → „Neues Gerät“. Name (z. B. „Tafel Montage 3“), Linie und Station eintragen.
2. **Seiten freigeben:** Seiten anhaken, die Zahl daneben bestimmt die Reihenfolge. Unter jeder Seite steht, was auf der
   Tafel anders ist, zum Beispiel eine gesperrte Tabelle.
3. **Einstellungen:** „Seitenwechsel alle … Sekunden“ (5 bis 3600, sonst 30) und das Erscheinungsbild. „Speichern“.
4. **Code erzeugen:** „Neuen Code erzeugen“. Er wird nur einmal angezeigt und gilt 15 Minuten.
5. **Koppeln:** Am Bildschirm `https://<euer-baukasten>/tafel/` öffnen und den Code eintippen. Groß- und Kleinschreibung
   und der Bindestrich sind egal.
6. **Vollbild:** einmal irgendwo auf die Seite klicken, oder den Browser gleich im Vollbild oder Kiosk-Modus starten.

![Kopplung am Bildschirm: Baukasten-Logo, Eingabefeld für den Code](bilder/tafel-koppeln.png)

**Zum Ausprobieren** mit erfundenen Daten:

```powershell
python manage.py beispiel_werk --neu --tafel "EPS-3 Servoeinheit"
```

Der Befehl ersetzt vorhandene Werks-Apps durch frische, legt einen Bildschirm für diese Linie an und gibt den Code aus.
Die Beispieldaten hängen an der laufenden Schicht, also erst kurz vor einer Vorführung starten.

## Was auf dem Bildschirm zu sehen ist

- **Seite:** so groß wie möglich. Passt sie nicht in lesbarer Größe auf den Schirm, blättert die Tafel sie in Abschnitten durch.
- **Fußzeile:** links das Baukasten-Logo, daneben App und Seite, rechts die Seitenzahl („2 / 4“) und die Uhr. Die Uhr geht
  nach dem Server, auch wenn die Uhr des Fernsehers falsch steht.
- **Restzeit:** der schmale Balken über der Fußzeile füllt sich bis zum nächsten Seitenwechsel. Zeigt die Tafel nur eine Seite
  oder fehlt die Verbindung, gibt es ihn nicht.
- **Roter Balken oben:** nur ohne Verbindung, siehe [Störungen](#wenn-etwas-nicht-stimmt).

Bei jedem Seitenwechsel holt die Tafel die Seite frisch vom Server. Bausteine mit automatischer Aktualisierung laden dazwischen
nach. Geänderte Freigaben, Reihenfolgen und Einstellungen gelten ab dem nächsten Wechsel, ohne dass jemand zum Bildschirm muss.
Auch nach einem Update des Baukastens oder einem neuen Host in `EMBED_HOSTS` lädt sich die Tafel selbst neu.

![Dieselbe Tafel im dunklen Erscheinungsbild](bilder/tafel-dunkel.png)

## Gute Tafel-Seiten bauen

- **Eine Frage je Seite.** „Läuft die Linie?“, „Wie steht die Schicht?“, „Was ist gesperrt?“
- **Wenig:** eine Handvoll Kennzahlen und eine Liste mit höchstens vier bis fünf Zeilen. Dann muss nichts geblättert werden.
- **Ampelfarben** über die Schwellwerte der Kennzahl, damit Auffälliges von Weitem zu sehen ist.
- **Bedingungen fest in den Baustein**, z. B. `Linie = meine-linie`, `Schicht = aktuelle-schicht`, `Status != Behoben`.
  Filter, die jemand anklicken müsste, gibt es auf der Tafel nicht.
- **Darstellung „Shopfloor“** im Seiten-Designer passt zu Tafeln und zu Linien-PCs.
- **Bedienseiten getrennt halten:** Melden und Bearbeiten auf eigenen Seiten für den Linien-PC, Anzeigen auf der Tafel-Seite.
- **Vorher ansehen:** „Tafel-Modus“ unter der Seite zeigt sie im Vollbild, aber mit deinen eigenen Rechten. Was dem Gerät
  fehlt, steht bei der Freigabe unter der Seite.

**Beispiele zum Abschauen** (`beispiel_werk`): „Linien-TV“ mit vier Seiten im Wechsel, „Stunden-Tafel“ (Soll und Ist je Stunde),
„Andon & Störungsmeldung“ (Seite „Andon-Tafel“) und „Shopfloor-Management (SQDCP)“ (Seite „Tafel“).

## Externe Webseiten zeigen

Eine Tafel kann auch eine fremde Webseite zeigen, zum Beispiel ein Dashboard oder eine Wetterkarte, im Wechsel mit
den eigenen Seiten und nur zum Ansehen:

1. **Host freigeben:** Der Betrieb trägt den Host in `EMBED_HOSTS` ein, z. B. `wetter.example.com` (nur https, mehrere mit
   Komma), und startet den Baukasten neu. Leitet die Webseite weiter, etwa von `example.com` auf `www.example.com`, braucht
   es beide.
2. **Seite anlegen:** In einer App eine neue Seite mit dem Baustein „Einbettung“ anlegen und die Adresse eintragen. Steht
   sonst nichts auf der Seite, füllt die Webseite den ganzen Bildschirm über der Fußzeile. Die Einstellung
   „Höhe in Pixeln“ wird dann ignoriert; sie gilt neben anderen Bausteinen, in der App und im Tafel-Modus.
3. **Freigeben:** beim Gerät anhaken wie jede andere Seite. Nach dem Speichern steht dort eine Warnung, wenn sich die
   Webseite nicht einbetten lässt.

Das ist zu beachten:

- **Keine Eingabe:** Klicks und Tasten erreichen die Webseite nicht, Formulare und neue Fenster sind gesperrt. Auch ein
  Cookie-Hinweis lässt sich deshalb nicht wegklicken, und gescrollt wird nicht: Zu sehen ist der obere Teil.
- **Viele Webseiten verbieten das Einbetten**, vor allem Suchmaschinen, soziale Netze und Seiten mit Anmeldung. Das legt der
  Betreiber der Webseite fest, der Baukasten umgeht es nicht. Auf der Tafel steht dann der Grund statt einer leeren Fläche.
  Bei eigenen Systemen kann deren Betrieb es erlauben (`Content-Security-Policy: frame-ancestors https://<euer-baukasten>`).
- **Keine Anmeldung:** Seiten, die ein Konto verlangen, funktionieren nicht. Manche Systeme bieten dafür öffentliche oder
  geteilte Links an. Ein solcher Link steht dann lesbar in der App.
- **Der Bildschirm lädt die Webseite selbst.** Er muss sie über sein Netz erreichen, und ihr Betreiber sieht den Abruf.
- **Größe:** Die Tafel vergrößert fremde Webseiten nur neben anderen Bausteinen. Ist die Schrift allein zu klein, hilft der
  Zoom des Browsers am Bildschirm.
- **Fällt nur die fremde Webseite aus**, erscheint kein roter Balken: Der meldet die Verbindung zum Baukasten.

## Was eine Tafel darf

| Darf | Darf nicht |
|---|---|
| freigegebene Seiten veröffentlichter Apps zeigen | andere Seiten, auch nicht über ihre Adresse |
| Tabellen lesen, die ein Baustein dieser Seiten zeigt | Tabellen, die nur bestimmte Gruppen lesen dürfen |
| Tabellen anderer Apps, wenn sie für die App [freigegeben](HANDBUCH.md#stammdaten-für-mehrere-apps) sind | Seiten „Nur Eigentümer der App“ |
| Python-Skripte der Seite nur lesend ausführen | etwas anlegen, ändern oder löschen; JavaScript-Skripte |

Was nur zum Bedienen da ist, fehlt auf der Tafel: Buttons, Eingabefelder, Formulare, Filter, Suche, Scannen, CSV-Export und
-Import, Seitenkacheln und KI-Chat. Ein Formular auf der Seite öffnet dem Gerät auch nicht die Tabelle dahinter.

**Leistung einzelner Personen gehört nie auf eine Tafel**, auch nicht über Namen in einer Liste. In der Halle lesen alle mit, auch
Besucher und Fremdfirmen. Der Baukasten kann das nicht automatisch erkennen: Verantwortlich ist, wer die Seite freigibt.

### Wer verwaltet was

| Aufgabe | Wer |
|---|---|
| Gerät anlegen | Designer |
| Gerät ändern, Code erzeugen, Zugang entziehen, löschen | wer es angelegt hat, und Verwalter |
| eine Seite freigeben | wer ihre App bearbeiten darf |
| die Freigabe zurücknehmen | wer das Gerät verwaltet oder die App bearbeiten darf, auch bei Geräten anderer |

Kopplung und Entzug stehen im Änderungsprotokoll des Geräts, Freigaben in dem der App.

### Abschalten

- **Pausieren** („Aktiv“ aus): Der Bildschirm zeigt nichts mehr, bleibt aber gekoppelt. Wieder eingeschaltet, geht es
  innerhalb einer Minute von selbst weiter.
- **Zugang entziehen:** Der Bildschirm muss neu gekoppelt werden. Das Richtige bei Verlust, Diebstahl oder Umzug.

Beides wirkt auf dem Server sofort. Der Bildschirm merkt es in der Regel nach höchstens 20 Sekunden. Ist er gerade ohne Netz,
bleibt das letzte Bild stehen, bis er wieder Verbindung hat oder ausgeschaltet wird.

## Wenn etwas nicht stimmt

![Tafel ohne Verbindung: roter Balken über dem letzten Stand](bilder/tafel-offline.png)

| Zu sehen | Ursache | Was tun |
|---|---|---|
| „Keine Verbindung seit … Uhr“ | Netz oder Server weg; darunter der letzte Stand | Netz prüfen; danach geht es von selbst weiter |
| Browser-Fehlerseite nach dem Einschalten | Bildschirm startete ohne Netz; das letzte Bild gibt es nur, solange die Tafel läuft | Netz prüfen, Seite neu laden |
| „Tafel koppeln“ statt der Seiten | Zugang entzogen, Browser-Cookies gelöscht oder über ein Jahr aus | neuen Code erzeugen und eintippen |
| nach jedem Neustart wieder „Tafel koppeln“ | Browser läuft im privaten Modus oder löscht Cookies beim Beenden | Browser mit normalem, bleibendem Profil starten |
| Fehlerseite 403 nach dem Eintippen des Codes | Baukasten über `http://` statt `https://` geöffnet; die Cookies brauchen HTTPS | Adresse mit `https://` öffnen |
| „Der Code stimmt nicht oder ist abgelaufen“ | vertippt, älter als 15 Minuten oder schon benutzt | neuen Code erzeugen |
| „Zu viele falsche Codes“ | Schutz gegen Raten | die angezeigte Zeit warten; Anmeldungen sind nicht betroffen |
| „Für diese Tafel ist keine Seite freigegeben“ | nichts angehakt, oder die App ist nicht veröffentlicht | Seiten freigeben oder App veröffentlichen |
| „Diese Tafel ist gerade pausiert“ | „Aktiv“ ist aus | beim Gerät einschalten |
| Listen leer, Kennzahlen 0 | Linie beim Gerät fehlt oder ist anders geschrieben als in den Daten | Schreibweise angleichen |
| ein Baustein ist gesperrt | Tabelle nur für Gruppen lesbar oder nicht für die App freigegeben | Hinweis bei der Freigabe lesen |
| „… verbietet, in anderen Seiten angezeigt zu werden“ | Betreiber der Webseite sperrt das Einbetten | andere Adresse nehmen, bei eigenen Systemen dort erlauben |
| „… leitet auf … weiter“ | Ziel der Weiterleitung nicht freigegeben, oft eine Anmeldung | Host in `EMBED_HOSTS` ergänzen; mit Anmeldung geht es nicht |
| externe Webseite leer, ohne Hinweis | der Baukasten erreicht sie nicht und kennt den Grund nicht | Adresse am Bildschirm direkt öffnen; lädt sie dort, ist wahrscheinlich das Einbetten verboten |
| Schrift klein, Seite blättert | zu viel auf der Seite | Seite aufteilen oder Listen kürzen |

In der Geräteliste steht zu jedem Bildschirm der Status: *Verbunden* (in den letzten drei Minuten gemeldet), *Keine Verbindung*,
*Pausiert*, *Wartet auf Kopplung* oder *Nicht gekoppelt*.

## Prüfliste vor dem ersten Einsatz

An einem echten Bildschirm ist das noch offen. Einmal an einem Gerät durchgehen, dann erst weitere aufhängen:

- [ ] Der Browser des Bildschirms ist aktuell. Bei einem Smart-TV im Zweifel einen kleinen PC anschließen.
- [ ] `/tafel/` ist aus dem Netz der Halle über HTTPS erreichbar, ohne Zertifikatswarnung.
- [ ] Nach Aus- und Einschalten startet der Browser von selbst mit `/tafel/`, und die Kopplung ist noch da.
- [ ] Energiesparen und Bildschirmschoner sind aus. Die Tafel bittet den Browser, wach zu bleiben, aber nicht jeder tut das.
- [ ] Aus drei bis fünf Metern ist alles lesbar.
- [ ] Netzwerkkabel ziehen: Der rote Balken erscheint, und nach dem Einstecken geht es weiter.
- [ ] „Zugang entziehen“ leert den Bildschirm.
- [ ] Keine Namen und keine Leistung einzelner Personen auf den Seiten.

## Technik für Entwickler

```mermaid
sequenceDiagram
    participant B as Bildschirm
    participant S as Baukasten
    B->>S: POST /tafel/ mit Code
    S-->>B: Cookie mit Token (nur für /tafel/)
    loop jeder Seitenwechsel
        B->>S: GET /tafel/naechste/?nach=Seite
        S-->>B: fertiges HTML, Dauer, Position
    end
    loop alle 20 Sekunden
        B->>S: GET /tafel/puls/
        S-->>B: 204, oder 401 ohne Zugang
    end
```

- **Identität:** Unter `/tafel/` ist `request.user` ein `GeraeteNutzer`, der als nicht angemeldet gilt. Das Cookie wird auf keiner
  anderen Adresse gelesen. Wer im selben Browser angemeldet ist, behält seine Rechte, und die Tafel bekommt keine davon.
- **Geheimnisse:** Code und Token liegen nur als Hash in der Datenbank. Ein neuer Code lässt den alten Bildschirm laufen, bis
  er benutzt wird.
- **Rechte** stehen allein in `builder/kern/policy.py`. Was dort für Geräte nicht genannt ist, ist verboten.
- **Externe Webseiten:** Das iframe läuft auf der Tafel in einer Sandbox ohne Formulare, Fenster und Navigation der Tafel. Die Fläche ist
  `inert` und ohne Zeigerereignisse; holt sich die Webseite den Fokus, nimmt `tafel.js` ihn zurück. Ob sie sich einbetten
  lässt, fragt `builder/anbindung/einbettung.py` bei ihr ab (nur Hosts aus `EMBED_HOSTS`, auch bei Weiterleitungen, höchstens alle zehn Minuten).
- **Netzausfall:** Nach einem Fehler beim Seitenwechsel folgt alle 8 Sekunden ein neuer Versuch. Antwortet der Server
  nicht, bricht eine Anfrage nach 20 Sekunden ab.

| Teil | Ort |
|---|---|
| Koppeln, Cookie, `GeraeteNutzer` | `builder/kern/geraete.py` |
| Rechte der Geräte | `builder/kern/policy.py`, Abschnitt „Geräte (Tafeln)“ |
| Adressen unter `/tafel/` | `builder/laufzeit/tafel.py` |
| Verwaltung unter `/geraete/` | `builder/entwurf/geraete.py` |
| Anzeige im Browser | `builder/static/builder/tafel.js`, `tafel.css`; Tafel-Modus: `tafel_ansicht.js` |
| Logo und Fußzeile | `builder/templates/builder/tafel.html`, `tafel_koppeln.html` |
| Modelle | `Device`, `DevicePage` in `builder/models.py` |
| Tests | `builder/tests/test_geraete.py` |

**Neuer Baustein?** Er darf sich nicht darauf verlassen, dass `request.user` einen Namen hat. Nennt er eine Tabelle in einer anderen
Einstellung als `entity`, braucht er einen Eintrag in `policy.TABELLEN_EINSTELLUNGEN`. Dient er nur zum Bedienen, gehört er in
`policy.NUR_BEDIENUNG`.

**Rückweg auf eine ältere Version:** siehe [RELEASES.md](RELEASES.md#9-rückweg-rollback).
