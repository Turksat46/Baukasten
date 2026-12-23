# Maschinendaten übernehmen

**Wofür:** Gutteile, Ausschuss, Stillstand und Störcodes einer Linie stehen je Stunde in einer Tabelle,
ohne dass jemand sie einträgt. Quelle kann eine Steuerung (OPC UA), ein MQTT-Broker, eine MES-Datenbank
oder eine CSV-Datei sein.

**So hängt es zusammen:** Ein kleines Programm, das **Gateway**, läuft auf einem Rechner nahe an der
Linie. Es liest die Werte, rechnet Stundenwerte und schickt sie an die API des Baukastens. Es liest nur und
ändert nie etwas an der Maschine. Fällt das Netz aus, sammelt es und holt später nach.

**Was du brauchst**

- eine App, in der du Tabellen anlegen darfst,
- einen Rechner mit Python 3.11 oder neuer, der den Baukasten erreicht; zum Ausprobieren reicht dein PC,
- später für echte Daten: Adresse und **Lese**-Benutzer der Quelle und die Freigabe eures
  Automatisierungs- bzw. OT-Teams.

Fang mit dem **Simulator** an. Damit prüfst du alles außer der Maschine selbst.

## Schritte

1. **Tabelle anlegen:** `Maschinenstunden` (Kurzname `maschinenstunden`) mit diesen Feldern. Die Bezeichnung
   genau so eintippen, dann stimmt auch der Schlüssel des Feldes.

   | Feld | Typ |
   |---|---|
   | `schluessel`, `anlage`, `stunde`, `stoercode` | Text |
   | `datum` | Datum |
   | `gutteile`, `schlechtteile`, `zaehler`, `stoerungen` | Ganze Zahl |
   | `stillstand_min` | Kommazahl |

   Keine Pflichtfelder: Was die Anlage nicht misst, bleibt leer.
2. **API einschalten:** Tabelle „Über die API erreichbar“ und einen API-Schlüssel mit **„Darf schreiben“**
   ausstellen. Der Schlüssel erscheint nur einmal; gleich sicher ablegen.
3. **Gateway installieren**, im Ordner des Baukasten-Repositorys, in eine **eigene** Umgebung:
   ```powershell
   python -m venv ..\gateway                          # Linux: python3 -m venv ../gateway
   ..\gateway\Scripts\activate                        # Linux: source ../gateway/bin/activate
   pip install ".\plugins\maschinendaten[mqtt,opcua]"
   copy plugins\maschinendaten\gateway.beispiel.toml ..\gateway\gateway.toml
   ```
4. **Adresse eintragen:** In `gateway.toml` unter `[baukasten]` `url` und `app` (Kurzname der App) anpassen.
   Der Simulator ist schon eingetragen. Der Schlüssel kommt **nicht** in die Datei:
   ```powershell
   $env:BAUKASTEN_API_KEY = "bk_…"                    # Linux: export BAUKASTEN_API_KEY=bk_…
   ```
5. **Prüfen**, schreibt noch nichts:
   ```powershell
   baukasten-gateway --config ..\gateway\gateway.toml --pruefen
   ```
   Erwartet: `Baukasten erreichbar, Tabelle „maschinenstunden“ in der App „…“ passt.`
6. **Starten:** derselbe Befehl ohne `--pruefen`. Der Simulator füllt gestern und heute auf und läuft dann in
   Echtzeit weiter. Beenden mit Strg+C.
7. **Echte Quelle eintragen:** In `gateway.toml` den Simulator-Abschnitt löschen und den passenden
   auskommentierten Abschnitt füllen. Jedes `[[quelle.signal]]` ordnet ein Signal einer Anlage und einer Größe
   zu. Oft reichen Gesamtzähler und Ausschuss; die Gutteile rechnet das Gateway aus. Nimm für Anlagen dieselben
   Kurznamen wie in den Stammdaten. Danach wieder Schritt 5.
8. **Dauerhaft betreiben:** Dienst unter Linux, geplante Aufgabe unter Windows oder Container, siehe
   „Dauerbetrieb“ in `plugins/maschinendaten/README.md`. Dort steht auch, welche Wege die Firewall braucht.

Simulator-Zeilen vor dem Echtbetrieb löschen („Daten ansehen“ im Designer) oder gleich eine Test-App nehmen.

## Prüfen, ob es geklappt hat

- In der Tabelle steht je Anlage und Stunde **eine** Zeile; die der laufenden Stunde wächst jede Minute.
- Gateway beenden und neu starten: Es kommen keine doppelten Zeilen dazu.
- Baukasten kurz stoppen: Das Gateway meldet „… Stunden warten im Puffer“ und holt danach nach.
- Mit echten Daten: Zähler an der Maschine zu Schichtbeginn und Schichtende ablesen und mit der Summe der
  Stunden vergleichen. Erst danach Kennzahlen darauf bauen.

## Typische Fehler

| Was du siehst | Ursache | Lösung |
|---|---|---|
| „die Umgebungsvariable BAUKASTEN_API_KEY ist nicht gesetzt“ | gilt nur im aktuellen Fenster | in diesem Fenster setzen, im Dauerbetrieb `schluessel_datei` |
| „Das Feld „…“ fehlt in der Tabelle“ | anders benannt | Feld mit genau dieser Bezeichnung neu anlegen; Umbenennen ändert den Schlüssel des Feldes nicht |
| „Der API-Schlüssel darf nur lesen“ | Haken fehlte | neuen Schlüssel mit „Darf schreiben“ ausstellen |
| „url muss https:// sein“ | `http://` eingetragen | die `https`-Adresse nehmen; `http` geht nur für localhost |
| „certificate verify failed“ | interne Zertifizierungsstelle unbekannt | `ca_datei` auf die PEM-Datei der Firma setzen |
| „fehlt das Paket …“ | Extra nicht installiert | den angezeigten `pip install`-Befehl ausführen |
| „Der Puffer … ist in Benutzung“ | Gateway läuft schon | nur eines je Puffer und je Anlage betreiben |
| Erste Stunde ist zu klein | der erste Zählerwert ist nur der Startwert | normal, ab der nächsten Stunde stimmt es |
| Nach einer Lücke eine sehr große Stunde | Zuwachs während der Lücke steht in der ersten Stunde danach | normal; die Summe stimmt |
| „kommt zu spät und wird verworfen“ | Wert älter als `nachlauf_h` | `nachlauf_h` erhöhen (bis 168) oder Uhr der Quelle prüfen |
| Zwei Zeilen „02:00“ an einem Tag im Oktober | Zeitumstellung: 02 Uhr gibt es zweimal | richtig so, die zweite hat `02B` im Schlüssel |

**Betriebsrat und Datenschutz:** Gespeichert werden Werte der Anlage, keine Personen. Zusammen mit einem
Schichtplan ließen sie sich trotzdem auf Einzelne beziehen; Auswertungen je Person deshalb nicht bauen.
