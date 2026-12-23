# Maschinendaten

Zähler, Störcodes und Stückzahlen aus MQTT, OPC UA, einer MES-Datenbank oder CSV-Dateien, **je Stunde
verdichtet**, in der Tabelle `maschinenstunden` einer Baukasten-App. Zwei Teile in einem Paket:

- **Edge-Gateway:** eigenständiges Programm ohne Django. Läuft nahe an der Linie, liest nur und
  schreibt über die REST-API. Rohsignale verlassen den Rechner nicht.
- **Plugin für den Baukasten:** Datenquelle `mesdemo` mit erfundenen MES-Daten zum Vorführen.

Stand: gebaut und getestet gegen einen Simulator, einen MQTT-Broker (amqtt) und einen OPC-UA-Server
(asyncua) auf demselben Rechner. **Noch an keiner echten Maschine erprobt.**

Schritt für Schritt mit typischen Fehlern: `docs/anleitungen/maschinendaten.md` im Baukasten.

## Einrichten

**1. Tabelle im Baukasten.** App mit der Tabelle `maschinenstunden` (Kurzname) und diesen Feldern;
„Über die API erreichbar“, Anlegen und Bearbeiten an. Kein Feld als Pflichtfeld außer `schluessel`:
Was nicht gemessen wird, bleibt leer.

| Feld | Typ | Inhalt |
|---|---|---|
| `schluessel` | Text | `ANLAGE\|JJJJ-MM-TT\|HH`, eindeutig |
| `anlage` | Text | Kurzname der Anlage |
| `datum` | Datum | Ortszeit |
| `stunde` | Text | Beginn der Stunde, `06:00` |
| `gutteile`, `schlechtteile` | Ganze Zahl | in dieser Stunde |
| `zaehler` | Ganze Zahl | Gesamtzähler am Stundenende |
| `stillstand_min` | Kommazahl | Minuten Stillstand |
| `stoercode` | Text | Störcode mit der längsten Dauer |
| `stoerungen` | Ganze Zahl | in dieser Stunde begonnene Störungen |

Dann unter „Schnittstelle“ einen **API-Schlüssel mit „Darf schreiben“** nur für das Gateway ausstellen.

**2. Installieren** (Python 3.11 oder neuer), im Ordner des Baukasten-Repositorys:

```powershell
# Windows (PowerShell)
python -m venv C:\baukasten-gateway\venv
C:\baukasten-gateway\venv\Scripts\pip install ".\plugins\maschinendaten[mqtt,opcua]"
copy plugins\maschinendaten\gateway.beispiel.toml C:\baukasten-gateway\gateway.toml
```
```bash
# Linux
python3 -m venv /opt/baukasten-gateway/venv
/opt/baukasten-gateway/venv/bin/pip install "./plugins/maschinendaten[mqtt,opcua]"
cp plugins/maschinendaten/gateway.beispiel.toml gateway.toml
```

Extras: `mqtt`, `opcua`, `postgres`, `sqlserver` (zusätzlich ODBC-Treiber 18). Ohne Extra gehen
Simulator, CSV und SQLite.

**3. `gateway.toml` anpassen:** Adresse und App eintragen, erst einmal beim Simulator bleiben.

**4. Prüfen und starten:**

```powershell
$env:BAUKASTEN_API_KEY = "bk_…"      # Linux: export BAUKASTEN_API_KEY=bk_…
C:\baukasten-gateway\venv\Scripts\baukasten-gateway --config C:\baukasten-gateway\gateway.toml --pruefen
C:\baukasten-gateway\venv\Scripts\baukasten-gateway --config C:\baukasten-gateway\gateway.toml
```

| Aufruf | Zweck |
|---|---|
| `--pruefen` | Konfiguration, Zusatzpakete, Schlüssel, Tabelle und Felder prüfen; schreibt nichts |
| ohne | Dauerbetrieb, beenden mit Strg+C oder SIGTERM |
| `--einmal` | alles Vorhandene übertragen und enden (Simulator, SQL, CSV); Exit-Code 0 = alles übertragen |
| `--status` | Zustand des laufenden Gateways; Exit-Code 0 = läuft |

## Dauerbetrieb

- **Linux:** `betrieb/baukasten-gateway.service` nach `/etc/systemd/system/` kopieren, die Pfade am Anfang
  der Datei anlegen, dann `systemctl enable --now baukasten-gateway`; Protokoll: `journalctl -u baukasten-gateway`.
- **Container:** `Dockerfile` (nicht root), Beispiel für Kubernetes in `betrieb/kubernetes.yaml`.
- **Windows** (dieser Weg ist noch nicht auf Windows erprobt): als geplante Aufgabe beim Hochfahren,
  unter dem Konto „Lokaler Dienst“ (S-1-5-19). Python muss für alle Benutzer installiert sein. Der
  Schlüssel liegt in einer Datei, die nur dieses Konto und Administratoren (S-1-5-32-544) lesen
  (`schluessel_datei = 'C:\baukasten-gateway\api-key.txt'`):
  ```powershell
  icacls C:\baukasten-gateway\api-key.txt /inheritance:r /grant "*S-1-5-19:R" "*S-1-5-32-544:F"
  icacls C:\baukasten-gateway /grant "*S-1-5-19:(OI)(CI)M"
  $a = New-ScheduledTaskAction -Execute "C:\baukasten-gateway\venv\Scripts\baukasten-gateway.exe" -Argument "--config C:\baukasten-gateway\gateway.toml"
  $s = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
  $p = New-ScheduledTaskPrincipal -UserId "S-1-5-19" -LogonType ServiceAccount
  Register-ScheduledTask "Baukasten-Gateway" -Action $a -Settings $s -Principal $p -Trigger (New-ScheduledTaskTrigger -AtStartup)
  ```

**Überwachen:** Neben dem Puffer liegt `puffer.status.json` mit `offen` (Stunden im Puffer),
`zuletzt_gesendet`, `fehler` und `verworfen`. Ein voller Puffer ist kein Ausfall: `--status` bleibt 0.

### Maschinennetz (OT) und Büronetz (IT)

Das Gateway gehört zwischen die Netze (DMZ) oder an die Linie. Es öffnet **keinen Port**: Alle
Verbindungen gehen vom Gateway aus. In der Firewall reicht: Gateway → Broker/OPC-UA-Server/MES-Datenbank
und Gateway → Baukasten (HTTPS, 443). Der Baukasten selbst braucht keinen Weg ins Maschinennetz.

- Es liest nur: MQTT wird nur abonniert, OPC UA nur abonniert, SQL nur mit SELECT. Trotzdem auf der
  Gegenseite einen Benutzer **ohne Schreibrecht** einrichten.
- Zum Baukasten nur HTTPS; Zertifikat und Hostname werden immer geprüft, abschalten geht nicht. Eigene
  Zertifizierungsstelle: `ca_datei`. Umleitungen folgt es nicht.
- Schlüssel und Passwörter kommen aus Umgebungsvariable oder Datei, nie aus `gateway.toml`; im Protokoll
  werden sie durch `***` ersetzt.
- MQTT mit `tls = false` und OPC UA ohne `sicherheit` sind unverschlüsselt: nur im abgeschotteten Netz.

## So wird gerechnet

- **Zähler:** gezählt wird die Differenz zum vorigen Wert, in der Stunde des späteren Werts; ein Wert
  genau um 07:00:00 gehört noch zu 06 Uhr. Nach einer Lücke steht der Zuwachs darum in der ersten
  Stunde danach. Die Summe stimmt immer, die Verteilung über die Lücke ist unbekannt.
- **Erster Wert** eines Signals ist der Startwert; was vorher war, wird nicht gezählt.
- **Zähler fällt:** nahe `ueberlauf` auf nahe 0 → Überlauf; auf weniger als die Hälfte → Rücksetzung,
  gezählt wird ab 0; nur wenig kleiner → Korrektur, zählt 0. Alle drei stehen im Protokoll.
- **Verspätete Werte** ändern ihre Stunde bis `nachlauf_h` (24) Stunden zurück. Ältere werden verworfen
  und gezählt, ebenso Werte mehr als 5 Minuten in der Zukunft (falsche Maschinenuhr).
- **Stillstand:** Störcode aktiv oder `betrieb` = 0, Überschneidungen einmal. Pausen zählen nur mit, wenn
  `betrieb` zugeordnet ist. Eine Störung über die Stundengrenze wird aufgeteilt.
- **Verbindung zur Quelle weg:** Der Zustand gilt als unbekannt, nicht als Stillstand.
- **Nicht zugeordnete Größen** bleiben leer (nicht 0). Aus `zaehler` und einer der beiden Teilezahlen
  rechnet das Gateway die andere aus. Stunden ganz ohne Information haben keine Zeile.
- **Zeitumstellung:** Im Herbst gibt es 02 Uhr zweimal. Es entstehen zwei Zeilen, `…|02` und `…|02B`,
  beide mit `stunde` = `02:00`: Der Schlüssel bleibt eindeutig, Summen je Tag bleiben richtig. Im Frühjahr
  fehlt 02 Uhr. Ortszeiten ohne Zone aus SQL ohne `spalte_id` sind in dieser Stunde zweideutig und werden
  übersprungen (Zähler holen es danach auf). Am besten UTC liefern.
- **Laufende Stunde** wird alle `senden_alle_s` aktualisiert, nie doppelt angelegt.

**Ausfall und Neustart:** Die Punkte der letzten Stunden und die Stundenwerte liegen in einer SQLite-Datei.
Ist der Baukasten weg, wächst die Pause zwischen Versuchen bis 5 Minuten; danach wird alles nachgeholt. Weil
aus Punkten gerechnet wird, zählt ein Neustart nichts doppelt. Geht die Datei verloren, werden vorhandene
Zeilen nicht kleiner gemacht; die Teile zwischen Verlust und Neustart fehlen.

## Grenzen

- **Je Anlage genau ein Gateway.** Die API kennt kein „anlegen oder ändern“ und Tabellen keine
  eindeutigen Felder: Das Gateway sucht nach dem Schlüssel und ändert oder legt an. Zwei Gateways für
  dieselbe Anlage könnten gleichzeitig anlegen. Einen zweiten Start mit demselben Puffer weist es ab.
- Unsinnige Sprünge nach oben (Steuerung meldet kurz 2 000 000 000) erkennt es nicht.
- Ein Zählertausch mit höherem Startwert sieht wie Produktion aus. Beim Umstellen das Gateway beenden und
  die Pufferdatei umbenennen.
- OPC UA liefert den letzten Wert je `abtastung_ms`; kürzere Störungen können fehlen.
- **Mengen** (`art = "menge"`, jede Nachricht ist eine Buchung) sind heikler als ein fortlaufender Zähler: Was
  während einer Unterbrechung verloren geht, holt ein Zähler von selbst nach, eine Menge nicht.
  - MQTT: `zeit_feld` ist Pflicht. Aufbewahrte Nachrichten („retained“) zählen nicht, und zwei Nachrichten mit
    genau demselben Inhalt samt Zeit gelten als eine, die doppelt zugestellt wurde.
  - OPC UA: Der Server meldet nur Änderungen, zwei gleiche Mengen hintereinander kommen also einmal an. Liefert er
    keine Quellzeit (SourceTimestamp), zählt der erste Wert nach jedem Verbinden nicht: Er kann die letzte Buchung sein.
- MQTT ohne `zeit_feld` nimmt für Zähler und Zustände die Ankunftszeit.
- CSV: Genau gleiche Zeilen in einer Datei sind mehrere Buchungen (erkannt über 20 000 verschiedene Zeilen), dieselbe
  Zeile in einer zweiten Datei gilt als derselbe Export. Zeilen dürfen keine Zeilenumbrüche in Feldern haben. Wird eine Datei durch eine gleich lange oder
  längere mit demselben Namen ersetzt, fällt das nicht auf; besser je Tag eine neue Datei.

## Eigene Quelle

Unterklasse von `Quelle` in `baukasten_maschinendaten/quellen/`, Methode `laufen()`, Eintrag in `ARTEN`.
Vorbild: `quellen/mqtt.py`. Die Quelle liefert nur Punkte; rechnen, puffern und senden macht das Gateway.

## Plugin im Baukasten: Datenquelle „mesdemo“

Mit `pip install ./plugins/maschinendaten` im Python des Baukastens erscheint der Treiber `mesdemo`: SQLite
im Speicher mit reproduzierbaren, erfundenen Daten. Einrichten unter `/admin/` → Verbindungen oder mit
`DATASOURCE_MES="mesdemo://?teile=500&seed=1&stand=2026-12-01"`. Tabellen: `teile`, `prozesse`
(Verschraubung, Endprüfung), `chargen`. Welche Teile stecken in einer Charge?

```sql
SELECT t.teil_id, t.gefertigt_am, p.schritt, p.wert, p.einheit, p.ergebnis
FROM chargen c JOIN teile t ON t.teil_id = c.teil_id JOIN prozesse p ON p.teil_id = t.teil_id
WHERE c.charge = :charge ORDER BY t.teil_id, p.zeit
```

Eine Schrauben-Charge (`SR-010004` bei den Standardwerten) hat auffällig viele Verschraubungen n.i.O.

Eine Skript-Funktion für Schichtsummen gibt es nicht: Sie bräuchte interne Importe. Skripte lesen die Stunden
mit `app.table("maschinenstunden").filter(...)`.

## Tests

```
pip install -e "plugins/maschinendaten[mqtt,opcua]"
python manage.py test baukasten_maschinendaten                                       # alles, im Baukasten
python -m unittest discover -s plugins/maschinendaten -t plugins/maschinendaten      # nur das Gateway, ohne Django
                                                                                     # (test_plugin.py braucht den Baukasten und bricht hier ab)
```
