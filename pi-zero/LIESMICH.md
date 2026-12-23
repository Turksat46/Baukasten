# Baukasten auf dem Raspberry Pi Zero (1. Generation)

Für den ersten Pi Zero / Zero W (ARMv6, 512 MB) gibt es kein Kubernetes. Diese Variante läuft deshalb
ohne Container: Python direkt auf dem Pi, SQLite als Datenbank, zwei systemd-Dienste.
Ab einem Pi Zero 2 W lieber die Kubernetes-Variante nehmen: [k8s/pi/LIESMICH.md](../k8s/pi/LIESMICH.md).

```
git push ──► GitHub: Tests (tests.yml) ──grün──┐
                                               ▼
Pi: systemd-Timer alle 3 min ──► aktualisieren.sh ──► neuer Commit + Tests grün?
      ──► neue Version in eigenem Ordner vorbereiten (alte läuft weiter)
      ──► Migration ──► Umschalten ohne Unterbrechung
      ──► startet nicht? ──► alte Version + alte Datenbank zurück
```

Am Router muss nichts freigegeben werden: Der Pi fragt selbst bei GitHub nach.

## Was du erwarten kannst

- Die erste Installation dauert 20–40 Minuten, jedes Update ein paar Minuten. Die App bleibt dabei
  erreichbar (siehe [Updates ohne Unterbrechung](#updates-ohne-unterbrechung)).
- Seiten brauchen oft ein bis mehrere Sekunden. Für dich und ein, zwei weitere Personen im Heimnetz reicht das.
- **Nicht dabei:** Databricks als Datenquelle (braucht pandas/numpy, die es für ARMv6 nicht fertig gibt)
  und PostgreSQL-Datenquellen. Alles andere – Apps bauen, Tabellen, Seiten, Skripte, Automatisierungen – ist dabei.

## Einmal einrichten

1. Mit dem **Raspberry Pi Imager** „Raspberry Pi OS Lite (32-bit)“ auf die SD-Karte schreiben. Es muss
   die aktuelle Version auf Basis von **Debian 13 „Trixie“** sein (Python 3.13), die ältere „Bookworm“ ist zu alt.
   Im Imager Hostname `hellgir`, Benutzer `okumus`, WLAN und SSH einstellen.
2. Auf dem Pi (`ssh okumus@hellgir.local`):

```bash
sudo apt-get install -y git
```

```bash
sudo git clone https://github.com/Turksat46/Baukasten /opt/baukasten/app
```

```bash
sudo /opt/baukasten/app/pi-zero/einrichten.sh
```

Am Ende stehen Adresse und Verwalter-Passwort auf dem Bildschirm (auch in `/etc/baukasten/baukasten.env`).
Die Installation läuft danach im Hintergrund weiter; zuschauen mit `journalctl -fu baukasten-aktualisieren`.
Fertig ist sie, wenn dort „Fertig: … läuft unter http://hellgir.local/“ steht.

Ist das Repository privat: beim `git clone` ein Token in die Adresse schreiben
(`https://<token>@github.com/…`) und dasselbe Token in `/etc/baukasten/pi.env` als `GITHUB_TOKEN` eintragen
(fine-grained, Lesezugriff auf „Contents“ und „Actions“).

## Im Alltag

| Was | Befehl auf dem Pi |
|---|---|
| Zuschauen, was beim Ausrollen passiert | `journalctl -fu baukasten-aktualisieren` |
| Sofort prüfen statt nach 3 Minuten | `sudo systemctl start baukasten-aktualisieren` |
| Übersprungenen/fehlgeschlagenen Stand trotzdem installieren | `sudo ERZWINGEN=1 /opt/baukasten/aktuell/pi-zero/aktualisieren.sh` |
| Logs der App | `journalctl -u baukasten-web -u baukasten-worker -f` |
| Neu starten | `sudo systemctl restart baukasten-web baukasten-worker` |
| Sicherung jetzt | `sudo systemctl start baukasten-sichern` (täglich 3:30, in `/var/backups/baukasten`) |
| Befehle von `manage.py` ausführen | `sudo /opt/baukasten/aktuell/pi-zero/manage.sh <befehl>` |

## Beispiel-Apps

**Ohne SSH:** Die Zahl in `pi-zero/beispiele.stand` erhöhen und auf den Pi-Branch pushen. Nach dem Ausrollen
installiert der nächste Lauf von `aktualisieren.sh` alle Beispiel-Apps unten (vorhandene bleiben). Stehen unter
der Zahl Befehle aus der Tabelle (je Zeile einer, auch mit `--neu --nur …`), laufen nur diese. Vorher sichert das
Skript die Datenbank nach `/var/lib/baukasten/vor-beispielen.sqlite3`.
Zuschauen: `journalctl -fu baukasten-aktualisieren`.

Jede Beispiel-App ist ein eigener Befehl und darf mehrmals laufen (vorhandene bleibt, `--neu` ersetzt sie):

| App | Befehl |
|---|---|
| Inventar (mit Beispiel-Datenquelle) | `sudo /opt/baukasten/aktuell/pi-zero/manage.sh demo` |
| Aufnahme-Einwilligung | `sudo /opt/baukasten/aktuell/pi-zero/manage.sh beispiel_einwilligung` |
| Personaleinsatz (Planung, Kanban) | `sudo /opt/baukasten/aktuell/pi-zero/manage.sh beispiel_einsatzplanung` |
| Agenten-Berichte | `sudo /opt/baukasten/aktuell/pi-zero/manage.sh beispiel_berichte` |
| Data Science & Model Monitoring | `sudo /opt/baukasten/aktuell/pi-zero/manage.sh beispiel_datascience` |
| Werks-Apps (31 Stück, auf dem Pi Zero langsam) | `sudo /opt/baukasten/aktuell/pi-zero/manage.sh beispiel_werk` |

Sind die Werks-Apps schon aus einem Stand vor Welle 2/3 da, bricht `beispiel_werk` bei „Linien-TV“ ab: Die alte
Stunden-Tafel hat das Feld „fehlmenge“ noch nicht. Dann zuerst nur diese App ersetzen (**ihre Einträge gehen
dabei verloren**), danach `beispiel_werk` wie oben:

```bash
sudo /opt/baukasten/aktuell/pi-zero/manage.sh beispiel_werk --neu --nur gmd-stundentafel
```

Die Inventar-Demo braucht in `/etc/baukasten/baukasten.env` diese zwei Zeilen (bei neuen Installationen
schon drin), danach `sudo systemctl restart baukasten-web baukasten-worker`:

```
DEMO_DATASOURCE_FILE=/var/lib/baukasten/demo-datenquelle.sqlite3
DATASOURCE_DEMO=sqlite:////var/lib/baukasten/demo-datenquelle.sqlite3
```

## HTTPS und Zugriff aus dem Internet

Mit einem öffentlichen Namen in `DOMAIN` setzt `einrichten.sh` **Caddy** vor den Baukasten. Caddy holt ein
kostenloses Zertifikat von Let's Encrypt, erneuert es selbst und leitet `http://` auf `https://` um. Die App
verlangt dann ebenfalls HTTPS (sichere Cookies, Umleitung, HSTS für 30 Tage). gunicorn lauscht nur noch intern.

1. **Name, der auf deinen Anschluss zeigt** (deine IP ändert sich, daher DynDNS), z. B.
   - FRITZ!Box: *Internet → MyFRITZ!-Konto* → Adresse wie `abc123.myfritz.net`, oder
   - kostenlos bei DuckDNS: `meinname.duckdns.org` (Router bzw. Pi aktualisiert die IP).
   Mit DuckDNS hält der Pi den Namen selbst aktuell (IPv4 und IPv6): Token von duckdns.org als
   `DUCKDNS_TOKEN=…` in `/etc/baukasten/pi.env` eintragen (siehe `pi-zero/dyndns.sh`).
2. **Portfreigabe im Router:** TCP **80** und **443** auf den Pi (`hellgir`). Port 80 braucht Let's Encrypt
   zum Prüfen und für die Umleitung. SSH (22) nicht freigeben.
3. **Auf dem Pi** den Namen in `/etc/baukasten/pi.env` eintragen (`DOMAIN=meinname.duckdns.org`) und
   `sudo /opt/baukasten/app/pi-zero/einrichten.sh` noch einmal ausführen. Danach
   `sudo systemctl start baukasten-aktualisieren` (übernimmt den Namen in `ALLOWED_HOSTS`).

**Speedport (Telekom):** `http://speedport.ip` → *Internet → Portfreigaben*. Dort für IPv4 unter
„Port-Umleitungen und Port-Weiterleitungen“ TCP 80 und 443 auf `hellgir` umleiten (dem Pi vorher unter
*Heimnetzwerk* immer dieselbe IPv4 geben) und unter „IPv6-Portfreigaben“ dieselben Ports für `hellgir`
freigeben. Die Menünamen können je nach Firmware leicht abweichen.

Prüfen: `journalctl -u caddy -n 30` sollte „certificate obtained successfully“ zeigen.
Im Heimnetz leitet `http://hellgir.local/` auf die HTTPS-Adresse um (der Router muss Aufrufe der eigenen
öffentlichen Adresse von innen zulassen, die FRITZ!Box kann das).

**Wartungsseite:** Antwortet die App länger als eine Minute nicht, zeigt Caddy statt „Internal Server Error“
oder einer leeren Seite die Seite `pi-zero/wartung.html` („Gleich wieder da“, Status 503). Kürzere Pausen
(Neustart des Webservers) überbrückt Caddy, indem er die Anfrage festhält. Sie prüft alle 15 Sekunden und
lädt die eigentliche Seite, sobald die App wieder da ist. `aktualisieren.sh` schaltet sie nur noch ein, wenn
eine Migration nicht zur laufenden Version passt oder ein Update zurückgerollt wird, und bringt bei jedem Lauf
auch das Caddyfile auf den neuesten Stand (`pi-zero/caddy.sh`).
Von Hand: `sudo touch /var/lib/baukasten-www/wartung.aktiv` (an), `sudo rm /var/lib/baukasten-www/wartung.aktiv` (aus).

Geht es nicht: Viele Kabel- und Glasfaseranschlüsse haben **DS-Lite** (keine eigene öffentliche IPv4-Adresse).
Dann lassen sich Ports nicht von außen über IPv4 erreichen; Abhilfe sind IPv6 oder ein Tunnel wie Cloudflare Tunnel.

Wieder ausschalten: `DOMAIN=` leeren und `einrichten.sh` erneut ausführen.

## Updates ohne Unterbrechung

`aktualisieren.sh` baut jede neue Version in einem eigenen Ordner auf, während die alte weiterläuft:

| Ordner | Inhalt |
|---|---|
| `/opt/baukasten/app` | Git-Klon, holt neue Stände (läuft nicht selbst) |
| `/opt/baukasten/versionen/<zeit>-<commit>` | je Version ein Ordner; die laufende und die vorherige bleiben |
| `/opt/baukasten/aktuell` | Verweis auf die laufende Version, aus ihm starten alle Dienste |
| `/opt/baukasten/venvs/<stand>` | Python-Umgebung je Stand der `requirements`-Dateien |

1. **Vorbereiten:** Code auspacken, Python-Pakete (nur wenn sich die `requirements`-Dateien geändert haben, dann
   in einer Kopie der Umgebung), statische Dateien. Schlägt etwas fehl, merkt die laufende Version nichts davon.
2. **Migration**, während die alte Version weiterläuft. Entfernt oder benennt eine Migration Spalten oder
   Tabellen um (`Remove field`, `Delete model`, `Rename …`, `RunSQL`), fände die alte Version sie nicht mehr:
   Dann zeigt Caddy bis zum Umschalten die Wartungsseite. Migrationen deshalb möglichst rückwärtskompatibel
   halten (erst hinzufügen, entfernen in einem späteren Update).
3. **Umschalten:** `aktuell` zeigt auf den neuen Ordner. gunicorn startet zusätzlich einen Worker, der die neue
   Version lädt (Signal `TTIN`), und beendet den alten erst, wenn der neue bereit ist (`TTOU`). Anfragen laufen
   dabei ohne Pause weiter. Bereit meldet sich ein Worker mit einer Datei in `/run/baukasten-web`
   (`post_worker_init` in `gunicorn.conf.py`).
   Haben sich Python-Pakete oder Dienst-Einstellungen geändert, startet der Webserver stattdessen neu; Caddy
   hält Anfragen dann bis zu einer Minute fest.
4. **Kommt die neue Version nicht hoch:** `aktuell` wieder auf die alte Version, Datenbank auf den Stand vor
   der Migration (Änderungen aus den Minuten dazwischen gehen dabei verloren), Commit überspringen.

Von Hand auf die vorherige Version zurück (Ordner mit `ls /opt/baukasten/versionen` nachsehen):

```bash
sudo ln -sfn /opt/baukasten/versionen/<ordner> /opt/baukasten/aktuell
```

```bash
sudo systemctl restart baukasten-web baukasten-worker
```

**Updates pausiert:** Starten die Dienste nach einer Änderung ihrer Einstellungen (`pi-zero/dienste.sh`) nicht,
stellt `aktualisieren.sh` die alten wieder her, die bisherige Version läuft weiter, und Updates pausieren
(`journalctl -u baukasten-aktualisieren` zeigt den Grund). Nach dem Beheben:
`sudo rm /var/lib/baukasten/umstellung-fehlgeschlagen`.

**Bescheid bei einem Fehlschlag:** Schlägt ein Update fehl (Vorbereitung, Start, Migration, Rückfall auf die
vorherige Version) oder pausieren Updates, meldet `aktualisieren.sh` das einmal je Commit über die Alarmierung
des Baukastens (`python manage.py alarm`). Dafür in `/etc/baukasten/baukasten.env` einen Kanal eintragen,
z. B. `ALERT_CHANNEL=teams` und `ALERT_TARGET=<Webhook-Adresse>`, oder unter `/admin/` → Einstellungen. Ohne
Kanal passiert nichts. Rote Tests auf GitHub meldet der Pi nicht, die stehen dort schon.

## Einstellungen

- `/etc/baukasten/pi.env` – Repository, Zweig (`BRANCH`), `TESTS_ABWARTEN`, `GITHUB_TOKEN`, `EXTRA_HOSTS`
- `/etc/baukasten/baukasten.env` – Umgebung der App: `SECRET_KEY`, Verwalter, gunicorn, Zeitlimits, eigene
  Werte (z. B. `OIDC_ISSUER=…`). Ohne Leerzeichen und Anführungszeichen. Danach Dienste neu starten.
- Daten: `/var/lib/baukasten/baukasten.sqlite3`
- Dienste (systemd) schreibt `pi-zero/dienste.sh`, bei jedem Update; eigene Änderungen an
  `/etc/systemd/system/baukasten-*.service` überschreibt es.

Die Adresse (`ALLOWED_HOSTS`) setzt `aktualisieren.sh` selbst aus Hostname und IP, auch wenn sich die IP ändert.

## Entfernen

```bash
sudo systemctl disable --now baukasten-web baukasten-worker baukasten-aktualisieren.timer baukasten-sichern.timer
```

```bash
sudo rm -rf /opt/baukasten /etc/baukasten /var/lib/baukasten /etc/systemd/system/baukasten-*
```
