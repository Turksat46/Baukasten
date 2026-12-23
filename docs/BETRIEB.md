# Baukasten – Betriebshandbuch

> Für alle, die den Baukasten betreiben oder übernehmen: wer wofür zuständig ist, was
> regelmäßig zu tun ist, wie man sichert und wiederherstellt und was bei Störungen hilft.
> Wie der Baukasten aufgebaut ist, steht in [TECHNISCHE_DOKUMENTATION.md](TECHNISCHE_DOKUMENTATION.md),
> warum er so gebaut ist in [adr/](adr/README.md).

Alle Befehle gehen davon aus, dass der Namespace `baukasten` heißt. Lokal mit Docker
Desktop ist das so; in der Produktion ggf. anpassen.

## Inhalt

1. [Zuständigkeiten](#1-zuständigkeiten)
2. [Regelmäßige Aufgaben](#2-regelmäßige-aufgaben)
3. [Neue Version einspielen](#3-neue-version-einspielen)
4. [Sicherung und Wiederherstellung](#4-sicherung-und-wiederherstellung)
5. [Überwachung und Alarme](#5-überwachung-und-alarme)
6. [Störfälle](#6-störfälle)
7. [Erste Diagnose in fünf Befehlen](#7-erste-diagnose-in-fünf-befehlen)

---

## 1. Zuständigkeiten

| Ebene | Was | Wer | Vertretung |
|---|---|---|---|
| Betrieb | Kubernetes, PostgreSQL, Sicherungen, Zertifikate, Überwachung | _Team eintragen_ | _eintragen_ |
| Plattform-Code | Fehler, Sicherheitsupdates, neue Funktionen, Pull Requests von Dependabot | _Person eintragen_ | _zweite Person eintragen_ |
| Apps | Inhalt, Rechte und Skripte der einzelnen Apps | Eigentümer/in der App (steht im Designer) | Mitbearbeiter der App |
| Automatisierungen | Skripte mit echtem Python, Geheimnisse dafür | Gruppe „Automatisierer“ | – |

Fällt der Plattform-Code für eine Weile aus, laufen alle Apps weiter. Es kommt nur nichts
Neues dazu. Kritisch sind allein Betrieb und Sicherungen.

## 2. Regelmäßige Aufgaben

| Wann | Aufgabe | Wie |
|---|---|---|
| bei jedem Pull Request | Tests müssen grün sein | GitHub → Actions; nichts mergen, was rot ist |
| wöchentlich | Pull Requests von Dependabot prüfen und mergen | Sicherheitsupdates sofort, andere gebündelt; danach neue Version einspielen (Abschnitt 3) |
| täglich, automatisch | Sicherung der Datenbank | Abschnitt 4; prüfen, dass sie wirklich entsteht |
| monatlich | Image neu bauen, auch ohne Codeänderung | holt Sicherheitsupdates des Basis-Images `python:3.13-slim` |
| vierteljährlich | Wiederherstellung üben | Abschnitt 4.3, Ergebnis kurz notieren |
| monatlich | Rotation | Dependabot, Releases und Rechte-Review wechseln zwischen den beiden Zuständigen ([EINARBEITUNG.md](EINARBEITUNG.md)) |
| halbjährlich | Urlaubstest | die Vertretung macht ein Release und eine Wiederherstellung allein; Lücken in EINARBEITUNG.md nachtragen |
| vierteljährlich | Rechte prüfen | Wer ist Superuser, Designer, Automatisierer? `/admin/` → Gruppen; alte KI-Zugänge und API-Schlüssel löschen; unter `/geraete/` Tafeln entziehen, die es nicht mehr gibt |
| monatlich | Abgelaufene Sitzungen löschen | `kubectl -n baukasten exec deploy/baukasten -- python manage.py clearsessions`; das macht kein Hintergrunddienst |
| alle zwei Jahre | Django-Hauptversion | Django-LTS-Plan beachten (5.2 bis April 2028); Versionshinweise lesen, Tests, einspielen |

## 3. Neue Version einspielen

Rhythmus, Rollen, Freigabe und Checklisten: [`RELEASES.md`](RELEASES.md). Hier nur die Technik.

**Vorher ankündigen:** Unter `/admin/` → **Systemmeldungen** eine Meldung anlegen (Art
„Information“ oder „Wartung“, Zeitfenster „Anzeigen ab/bis“). Sie erscheint als Band unter der
Kopfzeile auf jeder Seite, auf Wunsch auch auf der Anmeldeseite. Normale Updates laufen ohne
Unterbrechung; die Meldung ist dann nur ein Hinweis.

**Nur bei großen Umstellungen:** Für ein Major-Update mit Datenumstellung, einen Datenbank-Umzug
oder eine Rücksicherung vorher unter `/admin/` → Einstellungen **„Nur lesen (Wartung)“**
einschalten (oder `READ_ONLY=1` setzen, Text über `READ_ONLY_TEXT`). Dann kann niemand speichern,
API und MCP antworten mit 503 und `Retry-After`, der Hintergrunddienst startet nichts Neues,
laufende Läufe enden normal. Superuser dürfen weiter ändern, damit sie den Schalter danach
wieder ausschalten können. Für normale Updates nicht nötig.

1. Tests auf `main` sind grün (GitHub Actions).
2. In `CHANGELOG.md` aus „## Unveröffentlicht“ die Version machen (`## 1.1.0 – JJJJ-MM-TT`,
   mit „**Kurz gesagt:** …“ und „### Für Nutzer“), darüber ein neues leeres „## Unveröffentlicht“
   anlegen und `BAUKASTEN_VERSION` in `config/settings.py` sowie die Image-Tags in `k8s/*.yaml`
   gleich setzen. Ein Test prüft, dass CHANGELOG und Version zusammenpassen
   (`python manage.py release_notes pruefen`). Tag setzen: `git tag v1.1.0 && git push origin v1.1.0`.
   Die Release Notes unter `/ueber/` entstehen beim Migrieren (Schritt 4) von selbst und sind
   veröffentlicht, sobald die neue Version läuft; nichts mehr unter `/admin/` von Hand pflegen.
3. Der Workflow „Release“ prüft Tag, Version, CHANGELOG und Image-Tags, baut das Image, legt es als
   `ghcr.io/turksat46/baukasten:1.1.0` ab und erzeugt das GitHub-Release mit dem Image-Digest und
   der Stückliste. Gebaut wird nur dort; Test und Produktion bekommen dasselbe Image. Mit eigener
   Registry: das Image von dort spiegeln (`docker pull` / `docker tag` / `docker push`) und den
   Namen in `k8s/*.yaml` ersetzen. Ist das Paket auf GitHub privat, braucht der Cluster einen
   `imagePullSecret`.
4. **Erst migrieren, dann ausrollen:**
   ```
   kubectl -n baukasten delete job baukasten-migrate --ignore-not-found
   kubectl -n baukasten apply -f k8s/migrate-job.yaml     (Image-Tag vorher anpassen)
   kubectl -n baukasten wait --for=condition=complete job/baukasten-migrate --timeout=300s
   kubectl -n baukasten set image deploy/baukasten web=ghcr.io/turksat46/baukasten:1.1.0
   kubectl -n baukasten set image deploy/baukasten-worker worker=ghcr.io/turksat46/baukasten:1.1.0
   kubectl -n baukasten rollout status deploy/baukasten
   ```
5. Prüfen: Startseite lädt, `/metrics` zeigt die neue Version und `baukasten_worker_up 1`.

Lokal erledigt das alles `k8s\lokal\deploy.ps1 -OhneBeispiele`. In der lokalen Produktiv-Umgebung
mit Argo CD (`k8s/lokal/plattform/`) rollt `k8s\lokal\plattform\ausrollen.ps1` den Stand per
GitOps aus `k8s/gitops-lokal` aus (Einzelheiten: `k8s/lokal/plattform/README.md`).

**Lokal ohne Unterbrechung, mit Sicherung vorher:**

- `deploy.ps1` startet die Datenbank nicht mehr neu, sondern wartet nur, bis sie bereit ist. Apps
  bleiben während des Updates erreichbar; Web und Hintergrunddienst werden wie bisher nacheinander
  getauscht.
- Vor „Datenbank migrieren“ fragt `deploy.ps1` im neuen Image `manage.py migrate --plan` (Job
  `baukasten-migrate-plan`). Stehen Migrationen an, sichert es zuerst mit
  `sicherung.ps1 -Ziel baukasten -OhneProbe` und schreibt den Dateinamen ins Protokoll
  (`k8s\lokal\letzter-lauf.log`). Lässt sich der Plan nicht ermitteln, sichert es vorsichtshalber.
  Schlägt die Sicherung fehl, bricht es ab, **ohne** zu migrieren. Beim ersten Lauf (noch keine
  Datenbank) entfällt die Sicherung.
- `ausrollen.ps1` sichert die Datenbank des GitOps-Baukastens (`-Ziel gitops`), bevor es Argo CD
  das neue Image gibt, und zwar immer, wenn sich das Image ändert: Ob Migrationen anstehen, weiß
  erst der Sync-Hook von Argo CD. Schlägt die Sicherung fehl, bleibt alles beim alten Stand.

**Zugangsdaten der lokalen Datenbank:** `k8s\lokal\geheim.env` entsteht nur beim allerersten Lauf.
Fehlt die Datei, die Datenbank (PVC `baukasten-db`) gibt es aber schon, bricht `deploy.ps1` mit
einem Hinweis ab, statt neue Zufallswerte anzulegen: PostgreSQL übernimmt `POSTGRES_PASSWORD` nur
beim ersten Start auf leerem Volume, neue Werte würden die App aussperren. Dann die Datei aus einer
Kopie zurücklegen oder aus dem Secret im Cluster neu schreiben (enthält Passwörter, nicht ins Repository):

```powershell
$s = (kubectl -n baukasten get secret baukasten-secret -o json | Out-String) | ConvertFrom-Json
$zeilen = $s.data.PSObject.Properties | ForEach-Object { "$($_.Name)=" + [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($_.Value)) }
# Voller Pfad: .NET schreibt relative Pfade nicht in den aktuellen PowerShell-Ordner.
[IO.File]::WriteAllText((Join-Path (Get-Location) "k8s\lokal\geheim.env"), (($zeilen -join "`n") + "`n"))
```

**Datenbank-Passwort bewusst wechseln** (lokal; in der Produktion über die Secret-Verwaltung):
erst in der Datenbank, dann im Secret, dann ausrollen.

1. Neues Passwort in der Datenbank setzen:
   `kubectl -n baukasten exec deploy/baukasten-db -- psql -U baukasten -d baukasten -c "ALTER USER baukasten PASSWORD 'neu'"`
2. In `k8s\lokal\geheim.env` `POSTGRES_PASSWORD` **und** das Passwort in `DATABASE_URL` ändern.
3. `deploy.ps1 -OhneBeispiele` laufen lassen: Es spielt das Secret ein und tauscht Web und
   Hintergrunddienst. Bis dahin melden die alten Pods Datenbankfehler, deshalb Schritte 1–3 direkt
   hintereinander. Die Datenbank selbst muss nicht neu starten.

Im GitOps-Baukasten (`baukasten-gitops`) und bei Keycloak (`keycloak-db`, Benutzer `keycloak`) geht
es genauso, nur kommt das Secret aus `k8s\lokal\plattform\zugaenge.env`: nach `ALTER USER` dort
`BAUKASTEN_GITOPS_DB_PASSWORD` bzw. `KEYCLOAK_DB_PASSWORD` ändern und `plattform.ps1` laufen lassen,
das spielt `baukasten-secret` bzw. `keycloak-geheim` neu ein. Danach Web und Hintergrunddienst bzw.
`deploy/keycloak` mit `kubectl rollout restart` neu starten.

**Zurück auf die alte Version:** `kubectl -n baukasten rollout undo deploy/baukasten` und
dasselbe für `deploy/baukasten-worker`. Hat die neue Version Migrationen mitgebracht,
die Daten verändern, vorher die Sicherung von vor dem Einspielen bereithalten
(Abschnitt 4.2).

**Wer gerade eine Seite bearbeitet,** verliert beim Ausrollen nichts. Der Designer speichert
weiter, bittet danach ums Neuladen und hält ungespeicherte Änderungen als Entwurf im Browser.
Seiten mit Bausteinen, die die laufende Version nicht kennt (auch nach einem Zurückrollen),
behalten diese Bausteine. Regeln für Entwickler: TECHNISCHE_DOKUMENTATION.md,
„Rückwärtskompatibilität bei Updates“.

## 4. Sicherung und Wiederherstellung

Regelmäßig gesichert werden muss **die Datenbank**. Sie enthält Apps, Einträge, Fotos, Nutzer,
Versionen und Skripte. Das Image lässt sich jederzeit neu bauen (auch Logo und Erweiterungen stecken darin).

Dazu einmal, und nach jeder Änderung wieder, was **nicht** in der Datenbank steht:

| Was | Ohne es nach dem Zurückspielen |
|---|---|
| `KI_SCHLUESSEL_KEY`, sonst `SECRET_KEY` | die API-Schlüssel der KI-Modelle sind unlesbar (Störfall 6.17) |
| `DATASOURCE_*`, `CONNECTION_SECRET_*`, `SCRIPT_SECRET_*`, `OIDC_CLIENT_SECRET` | Datenquellen, Automatisierungen oder Anmeldung gehen nicht, bis die Werte neu beschafft sind |
| `gateway.toml` und Schlüsseldatei auf dem Rechner des Maschinendaten-Gateways | das Gateway muss neu eingerichtet werden |

Den Puffer des Gateways (`puffer.sqlite3`) nicht aus einer alten Sicherung zurückholen. Fehlt er, legt das
Gateway einen neuen an; nur die Teile zwischen Verlust und Neustart fehlen.

### 4.1 Sichern

**Produktion** (betriebene PostgreSQL, z. B. täglich per CronJob der Datenbank-Plattform):

```
pg_dump --format=custom --file=baukasten-$(date +%F).dump "$DATABASE_URL"
```

Aufbewahren: mindestens 14 tägliche und 3 monatliche Sicherungen, außerhalb des Clusters.
Die Dateien enthalten personenbezogene Daten, Geheimnisse der Webhooks und ggf. den Header der
Alarmierung im Klartext: verschlüsselt und mit beschränktem Zugriff
ablegen.

**Lokal** (Docker Desktop):

```
powershell -ExecutionPolicy Bypass -File k8s\lokal\sicherung.ps1
```

Das Skript legt die Sicherung unter `k8s\lokal\sicherungen\` ab und macht sofort eine
Probe (siehe 4.3). Es arbeitet immer gegen den Kontext `docker-desktop`.

| Schalter | Wirkung |
|---|---|
| `-Ziel baukasten` (Standard) | Baukasten von `deploy.ps1`, Namespace `baukasten`, Dateien `baukasten-<zeit>.dump` |
| `-Ziel gitops` | GitOps-Baukasten von Argo CD, Namespace `baukasten-gitops`, Dateien `gitops-<zeit>.dump` |
| `-Ziel keycloak` | Keycloak der Plattform, Namespace `keycloak` (Pod `keycloak-db`), Dateien `keycloak-<zeit>.dump` |
| `-Ziel alle` | alle drei; was nicht eingerichtet ist, wird übersprungen |
| `-OhneProbe` | nur sichern, ohne Probe-Wiederherstellung |
| `-Behalten 20` | so viele Sicherungen bleiben je Ziel liegen; ältere Dateien desselben Ziels löscht das Skript (andere Dateien im Ordner nie) |

Die Probe vergleicht beim Baukasten die wichtigsten Tabellen (`builder_app`, `builder_record`,
`auth_user` …), bei Keycloak `realm` und `user_entity`. `deploy.ps1` und `ausrollen.ps1` sichern
vor Migrationen von selbst (Abschnitt 3); eine regelmäßige Sicherung ersetzt das nicht.

### 4.2 Zurückspielen (überschreibt die Datenbank)

Vorher eine Systemmeldung „Wartung“ anlegen (Abschnitt 3), damit alle Bescheid wissen.

1. Alles anhalten, damit niemand schreibt:
   ```
   kubectl -n baukasten scale deploy/baukasten deploy/baukasten-worker --replicas=0
   ```
2. Sicherung einspielen:
   ```
   pg_restore --clean --if-exists --no-owner --dbname="$DATABASE_URL" baukasten-2026-11-17.dump
   ```
   Lokal liegt die Datenbank im Pod: Datei mit `kubectl cp` nach `/tmp/` im Pod
   `baukasten-db-…` kopieren und dort `pg_restore -U baukasten -d baukasten --clean --if-exists --no-owner /tmp/…dump`.
3. Migrationen nachziehen (falls die Sicherung älter als die Version ist):
   `kubectl -n baukasten apply -f k8s/migrate-job.yaml` (vorher alten Job löschen).
4. Wieder starten:
   ```
   kubectl -n baukasten scale deploy/baukasten --replicas=2
   kubectl -n baukasten scale deploy/baukasten-worker --replicas=1
   ```

**Keycloak zurückspielen** (lokal): Keycloak vorher anhalten, sonst schreibt es während des
Einspielens weiter und hält Verbindungen offen.

```
kubectl -n keycloak scale deploy/keycloak --replicas=0
kubectl -n keycloak cp k8s/lokal/sicherungen/keycloak-….dump keycloak-db-…:/tmp/keycloak.dump
kubectl -n keycloak exec deploy/keycloak-db -- pg_restore -U keycloak -d keycloak --clean --if-exists --no-owner /tmp/keycloak.dump
kubectl -n keycloak scale deploy/keycloak --replicas=1
```

Danach melden sich alle über Keycloak neu an (Argo CD, Rancher, GitOps-Baukasten). Den
GitOps-Baukasten (`-Ziel gitops`) wie oben zurückspielen, nur mit Namespace `baukasten-gitops`;
vorher in Argo CD die automatische Synchronisation pausieren, sonst skaliert Argo CD die Pods
gleich wieder hoch.

**Nur eine App ist kaputt** (z. B. Seiten versehentlich gelöscht)? Dafür braucht es
keine Sicherung: Im Designer unter „Versionen“ den alten Stand wiederherstellen. Versionen
enthalten aber **keine Einträge**. Gelöschte Einträge kommen nur aus der Sicherung zurück:
Sicherung in eine Test-Datenbank einspielen (4.3) und die Einträge von dort über die API
oder `/admin/` zurückholen.

### 4.3 Wiederherstellung üben

`k8s\lokal\sicherung.ps1` spielt jede Sicherung in eine Test-Datenbank `baukasten_probe`
ein, vergleicht die Zeilen der wichtigsten Tabellen mit dem Original und löscht die
Test-Datenbank wieder. Das Original wird nur gelesen. Ausgabe bei Erfolg:

```
builder_app: Original 4, wiederhergestellt 4
…
Probe bestanden: Die Sicherung lässt sich vollständig wiederherstellen.
```

In der Produktion dasselbe vierteljährlich gegen eine Kopie: Sicherung in eine leere
Datenbank einspielen, Zeilen von `builder_app`, `builder_record` und `auth_user`
vergleichen, einmal einen Baukasten dagegen starten und anmelden.

_Zuletzt geübt: 2026-11-17, lokal, bestanden._

## 5. Überwachung und Alarme

**Health- & Readiness-Check:** `/healthz` antwortet `ok`, solange der Web-Prozess läuft;
`/readyz` prüft zusätzlich die Datenbankverbindung (Probes in `k8s/app.yaml`). Der Worker
hat eine eigene `livenessProbe` über eine Lebenszeichen-Datei.

**Direkte Fehler-Alarmierung (Teams, E-Mail oder API-Call):** Schlägt im Hintergrunddienst
(`baukasten-worker`) eine Automatisierung, ein zeitgesteuertes Skript, ein
Datenquellen-Abgleich, die Prüfung einer Verbindung oder die Zustellung eines Webhooks (nach dem achten
Versuch) fehl, kann der Baukasten sofort selbst alarmieren (`builder/anbindung/alerts.py`).
Einrichtbar ohne Neustart unter `/admin/` → **Einstellungen** oder über Umgebungsvariablen:

| Einstellung / Variable | Werte |
|---|---|
| `ALERT_CHANNEL` | `off` (Standard), `teams` (Microsoft-Teams-MessageCard-Webhook), `email` (komma-/semikolongetrennte Empfänger) oder `api` (HTTP-POST mit JSON-Payload `event: "baukasten.failure"`); Plugins können weitere Kanäle mitbringen |
| `ALERT_TARGET` | Teams-Webhook-URL, E-Mail-Adresse(n) oder API-Endpunkt-URL |
| `ALERT_AUTH_HEADER` | optionaler `Authorization`-Header für `ALERT_CHANNEL=api` (z. B. `Bearer <Token>`) |
| `ALERT_REPEAT_MINUTES` | derselbe Fehler (Quelle, Titel, App) höchstens einmal in dieser Zeit; Standard `60`, `0` = jedes Mal |

**Alarm von außen auslösen:** Skripte außerhalb des Baukastens (z. B. ein Update-Skript) melden
sich über denselben Kanal mit

```
python manage.py alarm --titel "Update fehlgeschlagen" --text "git pull: Konflikt" --schluessel update
journalctl -u baukasten -n 50 | python manage.py alarm --titel "Dienst startet nicht" --text -
```

`--text -` liest den Text von der Standardeingabe, `--quelle` setzt die Quelle (Standard `befehl`).
Der Wiederholungsschutz gilt wie oben für Quelle und Titel; mit `--schluessel` zählt nur der
Schlüssel, derselbe Fehler meldet sich dann auch mit wechselndem Titel höchstens einmal je
`ALERT_REPEAT_MINUTES`. Der Schutz merkt sich gesendete Alarme im gemeinsamen Zwischenspeicher
(Datenbank oder Redis); mit `CACHE_BACKEND=memory` vergisst jeder Aufruf ihn wieder, dann meldet
der Befehl jedes Mal. Ohne eingerichteten Kanal schreibt der Befehl nur einen Hinweis. Er endet
immer mit Exit-Code 0, auch wenn die Datenbank nicht erreichbar ist, damit das aufrufende Skript
nicht am Alarm scheitert.

**Fehler 500 im Web-Teil** gehen über denselben Kanal (Quelle `web`, Titel „Fehler 500 auf
<Pfad>“, derselbe Pfad höchstens einmal je `ALERT_REPEAT_MINUTES`). Die Fehlerseite zeigt eine
**Fehlerkennung** (8 Zeichen) mit Uhrzeit; dieselbe Kennung steht im Alarm und im Log
(`Fehlerkennung <Kennung>: GET /pfad`, direkt vor dem Python-Fehler). Nennt jemand die Kennung,
findet `kubectl -n baukasten logs deploy/baukasten | grep -A40 <Kennung>` den passenden Fehler.

**Problem melden:** Mit `PROBLEM_MELDEN_URL` erscheint in der Fußzeile und auf der Fehlerseite
ein Link „Problem melden“. Er füllt Version, Seite und ggf. Fehlerkennung schon aus:

| `PROBLEM_MELDEN_URL` | Ergebnis |
|---|---|
| `https://github.com/<besitzer>/<repo>/issues/new?template=fehler.yml` | GitHub-Issue mit der Vorlage aus `.github/ISSUE_TEMPLATE/` (braucht ein GitHub-Konto) |
| `mailto:it@firma.de` | E-Mail mit Betreff und vorausgefülltem Text |
| leer (Standard) | kein Link |

**Kennzahlen:** `METRICS_TOKEN` im Secret setzen, dann liefert `/metrics` Werte im Format
von Prometheus (Abruf mit `Authorization: Bearer <METRICS_TOKEN>`; ohne `METRICS_TOKEN` antwortet die Adresse 404,
mit falschem Schlüssel 401):

| Kennzahl | Bedeutung |
|---|---|
| `baukasten_info{version}` | eingespielte Version |
| `baukasten_cache_up` | 1, wenn der Cache (Redis) antwortet; bei 0 siehe Störfall 6.13 |
| `baukasten_worker_up` | 1, wenn der Hintergrunddienst in den letzten 120 s lebte |
| `baukasten_worker_heartbeat_age_seconds` | Sekunden seit dem letzten Lebenszeichen, -1 = keins |
| `baukasten_automation_running` | laufende Skripte von Automatisierungen |
| `baukasten_automation_stale_locks` | Läufe ohne Lebenszeichen |
| `baukasten_automation_waiting_requests` | angeforderte Starts, die seit über 60 s warten |
| `baukasten_automation_continuous_failing` | Dauerläufer, die nach Fehlern auf den Neustart warten |
| `baukasten_script_runs_failed_24h{kind}` | fehlgeschlagene Skriptläufe der letzten 24 Stunden |
| `baukasten_connection_up{name}` | Verbindung unter /admin/ zuletzt erreichbar (1), nicht (0), noch nicht geprüft (-1) |
| `baukasten_datasource_sync_failed` | Abfragen, deren letzter Abgleich fehlschlug |
| `baukasten_ki_anfragen{app}` | beantwortete Fragen an KI-Modelle je App (Summe seit dem letzten Leeren des Caches, nie je Person) |
| `baukasten_ki_tokens{app}` | verbrauchte Tokens der KI-Modelle je App, für die Kostenverteilung |
| `baukasten_apps{kind}`, `baukasten_records` | Umfang |

`baukasten_worker_up` braucht einen gemeinsamen Cache (Redis oder Datenbank, Standard in
der Produktion). Mit `CACHE_BACKEND=memory` bleibt der Wert 0, ebenso während `baukasten_cache_up` 0 ist.
Im Nur-lesen-Modus prüft der Dienst keine Verbindungen; `baukasten_connection_up` zeigt dann den letzten Stand.
Für Tafeln und Fehler des KI-Chats gibt es keine Kennzahl.

**Empfohlene Alarme** (Prometheus-Regeln, Schwellen nach Erfahrung anpassen):

```yaml
groups:
  - name: baukasten
    rules:
      - alert: BaukastenWorkerAusgefallen
        expr: max(baukasten_worker_up) == 0
        for: 5m
        annotations: {summary: "Hintergrunddienst ohne Lebenszeichen – Störfall 6.4"}
      - alert: BaukastenCacheAusgefallen
        expr: min(baukasten_cache_up) == 0
        for: 5m
        annotations: {summary: "Redis nicht erreichbar – Anmeldesperre und API-Begrenzung zählen nicht, Störfall 6.13"}
      - alert: BaukastenAutomatisierungenStauen
        expr: max(baukasten_automation_waiting_requests) > 0
        for: 10m
        annotations: {summary: "Starts warten seit über 10 Minuten – Störfall 6.4"}
      - alert: BaukastenVieleSkriptfehler
        expr: max(baukasten_script_runs_failed_24h) > 20
        annotations: {summary: "Viele fehlgeschlagene Skriptläufe – Störfall 6.5"}
      - alert: BaukastenAbgleichFehlgeschlagen
        expr: max(baukasten_datasource_sync_failed) > 0
        for: 30m
        annotations: {summary: "Abgleich mit einer Datenquelle schlägt fehl – Störfall 6.7"}
      - alert: BaukastenVerbindungAusgefallen
        expr: min by (name) (baukasten_connection_up) == 0
        for: 30m
        annotations: {summary: "Datenquelle oder KI-Modell nicht erreichbar – Störfall 6.7 bzw. 6.14"}
      - alert: BaukastenDauerlaeuferScheitert
        expr: max(baukasten_automation_continuous_failing) > 0
        for: 30m
        annotations: {summary: "Dauerläufer startet nach Fehlern immer wieder – Störfall 6.5"}
      - alert: BaukastenNichtErreichbar
        expr: probe_success{job="baukasten-healthz"} == 0   # Blackbox-Exporter auf /healthz
        for: 3m
```

Ohne Prometheus genügt für den Anfang ein externer Uptime-Check auf `/healthz` und ein Blick
auf die Profilseite (fehlgeschlagene Skripte der eigenen Apps).

## 6. Störfälle

Jeder Störfall: woran man ihn erkennt, wie man die Ursache findet, was hilft.

### 6.1 Die Seite zeigt „Fehler 500“

- **Ursache finden:** `kubectl -n baukasten logs deploy/baukasten --tail=100` zeigt den
  Python-Fehler mit Datei und Zeile.
  Mit Fehlerkennung von der Fehlerseite: `… logs deploy/baukasten | grep -A40 <Kennung>`.
- **Häufig:** Migration fehlt nach einem Update (`relation … does not exist`) →
  Migrations-Job laufen lassen (Abschnitt 3). Ein Baustein oder eine Erweiterung wirft einen
  Fehler → betroffene Seite im Designer prüfen bzw. die Erweiterung in `extensions/`.
- **Nur eine App betroffen:** Im Designer eine ältere Version wiederherstellen.

### 6.2 Pods starten nicht (CrashLoopBackOff, Pending)

- `kubectl -n baukasten get pods` und `kubectl -n baukasten describe pod <name>`, Abschnitt „Events“.
- `CreateContainerConfigError` → ein Secret oder Schlüssel fehlt (`baukasten-secret`).
- `ImagePullBackOff` → Image-Tag oder Registry-Zugang falsch.
- `Pending` → zu wenig CPU oder Speicher im Cluster (`kubectl describe` nennt den Grund).
- Startet und stirbt sofort → `kubectl logs <pod> --previous`; meist fehlt `SECRET_KEY`
  oder die Datenbank ist nicht erreichbar (6.3).

### 6.3 Datenbank nicht erreichbar oder voll

- Erkennbar an `OperationalError` / `could not connect` in den Logs aller Pods.
- Datenbank-Betrieb prüfen; lokal: `kubectl -n baukasten get pods -l app=baukasten-db`
  und `kubectl -n baukasten logs deploy/baukasten-db`.
- **Zu viele Verbindungen** (`too many clients`): Pods × `GUNICORN_WORKERS` ×
  `GUNICORN_THREADS` übersteigt `max_connections`. Workers/Threads senken oder
  `max_connections` erhöhen (Handbuch, „Skalierung und Last“).
- **Platte voll:** Speicher der Datenbank erweitern. Die Skriptläufe wachsen nicht
  unbegrenzt (je Skript bleiben die letzten 20 bzw. 30); Platz brauchen eher viele Einträge
  oder alte Sitzungen: `python manage.py clearsessions` im Web-Pod.

### 6.4 Automatisierungen starten nicht („startet gleich“ bleibt stehen)

- Läuft der Worker? `kubectl -n baukasten get pods -l app=baukasten-worker`
- Was macht er? `kubectl -n baukasten logs deploy/baukasten-worker --tail=50`;
  normal sind Zeilen „Start: …“ und „Ende: …“.
- Worker läuft, aber nichts startet: Alle Plätze belegt (`AUTOMATION_PARALLEL`, Standard 4)
  durch lange Läufe. Im Designer die Übersicht der Automatisierung ansehen, ggf. einen
  Lauf stoppen oder `AUTOMATION_PARALLEL` erhöhen (mehr Speicher einplanen).
- Worker neu starten ist gefahrlos: `kubectl -n baukasten rollout restart deploy/baukasten-worker`.
  Laufende Skripte werden als „abgebrochen“ vermerkt, Dauerläufer starten von selbst wieder.

### 6.5 Eine Automatisierung hängt oder scheitert immer wieder

- Im Designer das Skript öffnen: Live-Protokoll und „Letzte Läufe“ zeigen Ausgabe und Fehler
  mit Zeile.
- „Zeitlimit überschritten“ → Zeitlimit des Skripts erhöhen (höchstens
  `AUTOMATION_MAX_TIMEOUT_MINUTES`) oder die Arbeit aufteilen.
- „abgebrochen (… Speichergrenze …)“ → `AUTOMATION_MEMORY_MB` erhöhen oder weniger Daten auf
  einmal laden.
- „Das Geheimnis … ist nicht eingerichtet“ → Eintrag `SCRIPT_SECRET_<NAME>` im Secret
  `baukasten-skript-geheimnisse` ergänzen, Worker neu starten.
- „Stoppen“ hilft nicht: Der Worker beendet den Prozess spätestens nach 10 Sekunden hart.
  Bleibt der Zustand „läuft“, gibt der Worker die Sperre nach 90 Sekunden ohne Lebenszeichen
  frei; notfalls Worker neu starten (6.4).
- Dauerläufer startet ständig neu → nach Fehlern wartet er 10 s bis 10 min. Im Designer
  ausschalten, Fehler beheben, wieder einschalten.

### 6.6 Worker wird beendet (OOMKilled)

- `kubectl -n baukasten describe pod -l app=baukasten-worker` zeigt `OOMKilled`.
- Die Läufe brauchen zusammen mehr als das Limit des Pods (4 GiB). Rechnung:
  `AUTOMATION_PARALLEL` × `AUTOMATION_MEMORY_MB` + Dauerläufer + ca. 300 MB.
  Limit in `k8s/worker.yaml` erhöhen oder `AUTOMATION_PARALLEL` senken.

### 6.7 Abfragen sind langsam oder melden „ausgelastet“

- „ausgelastet“ heißt: Mehr als `QUERY_PARALLEL` Abfragen an dieselbe Quelle gleichzeitig.
  Das schützt die Datenquelle. Abhilfe: `cache_seconds` der Abfrage erhöhen, Daten
  spiegeln statt live abfragen, oder für diese Quelle `QUERY_PARALLEL_<NAME>` erhöhen.
- Abgleich schlägt fehl: Im Designer unter „Datenquellen“ steht die Meldung beim letzten
  Abgleich. Häufig: Passwort der Quelle abgelaufen (`DATASOURCE_<NAME>` im Secret erneuern,
  Pods neu starten) oder Databricks-Warehouse schläft (wacht nach der ersten Abfrage auf).

### 6.8 Anmeldung über Keycloak geht nicht

- Fehler nach der Rückkehr von Keycloak: `OIDC_CLIENT_SECRET` falsch oder die
  Weiterleitungs-Adresse `https://<host>/oidc/callback/` fehlt im Keycloak-Client.
- Angemeldet, aber kein Designer: Die Rolle `OIDC_DESIGNER_ROLE` (Standard
  `baukasten-designer`) fehlt der Person in Keycloak. Gruppen werden bei jeder Anmeldung
  abgeglichen.
- Keycloak ganz weg: Verwalter melden sich lokal an, sofern `OIDC_ONLY` nicht gesetzt ist.

### 6.9 Verwalter-Passwort vergessen, niemand kommt mehr hinein

```
kubectl -n baukasten exec -it deploy/baukasten -- python manage.py changepassword admin
kubectl -n baukasten exec -it deploy/baukasten -- python manage.py createsuperuser
```

### 6.10 Ein Skript oder eine KI hat Daten kaputt gemacht

- Was genau passiert ist, wer und womit: Designer der App → „Änderungsprotokoll“, mit dem
  alten Wert jedes geänderten Feldes. Gelöschte Einträge stehen dort mit ihren Werten und
  lassen sich daraus von Hand wiederherstellen.
- Aufbau der App (Tabellen, Seiten, Skripte): im Designer unter „Versionen“ zurück. Jede
  Änderung über einen KI-Zugang hat vorher automatisch eine Version angelegt.
- Einträge: nur aus der Sicherung (4.2, Abschnitt „Nur eine App ist kaputt“).
- Ursache abstellen: Skript ausschalten bzw. den KI-Zugang auf der Profilseite löschen.
  Ein verdächtiger API-Schlüssel wird im Designer der App gelöscht.

### 6.11 Verdacht auf Missbrauch (Sicherheitsvorfall)

1. Betroffene Zugänge sofort löschen: API-Schlüssel (Designer der App), KI-Zugänge
   (Profilseite oder `/admin/` → KI-Zugänge zum Designer), Konten deaktivieren, Tafeln
   unter `/geraete/` mit „Zugang entziehen“ sperren. Schlüssel der KI-Modelle beim Anbieter sperren, Webhooks
   mit unbekanntem Ziel im Designer löschen.
2. Bei Automatisierungen: Skripte ausschalten, Geheimnisse im Secret
   `baukasten-skript-geheimnisse` an der Quelle (ERP, SFTP …) erneuern.
3. `SECRET_KEY` erneuern meldet alle Personen ab. API-Schlüssel, KI-Zugänge und gekoppelte Tafeln gelten
   weiter, die einzeln entziehen. Folgen für KI-Modelle: 6.17.
4. Spuren sichern: `/admin/` → Änderungsprotokoll (filtern nach Weg „API“, „KI-Zugang“ bzw.
   nach dem Schlüssel), als CSV aus dem Designer herunterladen; dazu `kubectl logs` aller Pods,
   „Letzte Läufe“ der betroffenen Skripte, Versionen der betroffenen Apps. Bei Bedarf
   `AUDIT_RETENTION_DAYS` vorübergehend hochsetzen, damit nichts automatisch gelöscht wird.

### 6.12 Lokal: Docker Desktop startet ständig neu

Meist ist der WSL-VM der Speicher zu knapp oder zu großzügig bemessen. In
`%USERPROFILE%\.wslconfig` `memory=` so wählen, dass Windows genug übrig bleibt
(z. B. 6 GB bei 16 GB RAM), danach `wsl --shutdown` und Docker Desktop neu starten.

### 6.13 Redis (Cache) ist ausgefallen

- **Erkennen:** `baukasten_cache_up 0`, im Log „Cache (Redis) nicht erreichbar“, Seiten
  werden langsamer. Anmelden und Arbeiten gehen weiter: Sitzungen liegen in der Datenbank, der
  Cache gilt dann als leer (`builder/kern/cache.py`).
- **Folgen, solange er fehlt:** Anmeldesperre und API-Begrenzung zählen nicht; `baukasten_worker_up`
  zeigt 0, obwohl der Hintergrunddienst laufen kann. Alarme, Live-Abfragen, Verbindungsprüfung und KI-Chat
  laufen weiter. „Nur einmal“ gilt dann je Prozess statt für alle gemeinsam: Derselbe Alarm kann mehrfach
  kommen, und die Obergrenze gleichzeitiger Live-Abfragen gilt je Prozess, externe Datenbanken bekommen
  also mehr Last. Deshalb `baukasten_cache_up` von außen überwachen.
- **Dauert es länger:** `CACHE_BACKEND=database` setzen und Web und Hintergrunddienst neu starten. Dann liegt
  der Cache in PostgreSQL; die Tabelle dafür hat der Migrations-Job angelegt.
- **Hilft:** `kubectl -n baukasten rollout restart deploy/baukasten-redis` bzw. die Redis-Instanz
  wiederherstellen. Nach der Rückkehr nutzt jeder Pod den Cache nach spätestens 10 Sekunden wieder.

### 6.14 Der KI-Chat antwortet nicht

Die Meldung im Chat nennt die Ursache, im Log des Web-Pods steht „KI-Modell … antwortet mit HTTP …“.

| Meldung | Ursache und Abhilfe |
|---|---|
| „… ist gerade nicht erreichbar“ | Anbieter weg, Proxy oder Firewall, Host fehlt in `HTTP_ALLOWED_HOSTS`. Unter `/admin/` → Verbindungen „Jetzt prüfen“ |
| „… hat nicht rechtzeitig geantwortet“ | `KI_TIMEOUT` erhöhen, aber unter `GUNICORN_TIMEOUT` bleiben, oder ein schnelleres Modell wählen |
| „… lehnt den Schlüssel ab“ | Schlüssel abgelaufen: im Designer der App unter „KI-Modelle“ bzw. in `CONNECTION_SECRET_<NAME>` erneuern |
| „… gerade ausgelastet“ | Grenze des Anbieters (HTTP 429); warten oder Kontingent erhöhen |
| „Kein freigegebenes KI-Modell darf Daten der Schutzklasse …“ | gewollt; die Schutzklasse des Modells nur nach Freigabe erhöhen |
| „… lässt sich nicht mehr lesen“ | Schlüssel zum Entschlüsseln geändert, siehe 6.17 |
| „Du hast heute schon … Fragen gestellt“ | `KI_ANFRAGEN_PRO_TAG` |

### 6.15 Eine Tafel zeigt nichts oder „Tafel koppeln“

- Was auf dem Bildschirm steht und was dann hilft: [TAFELN.md](TAFELN.md#wenn-etwas-nicht-stimmt).
- `/geraete/` zeigt den Status jeder Tafel. Sind **alle** ohne Verbindung, liegt es am Netz, am Ingress oder am
  Nur-lesen-Modus (dann zeigen sie trotzdem weiter ihre Seiten).
- 403 beim Koppeln: Die Adresse fehlt in `CSRF_TRUSTED_ORIGINS`, oder die Tafel nutzt `http://` statt `https://`.

### 6.16 Das Maschinendaten-Gateway liefert nicht

- Auf dem Rechner des Gateways `baukasten-gateway --config gateway.toml --status` aufrufen und das Protokoll
  ansehen (`journalctl -u baukasten-gateway`). `puffer.status.json` zeigt `offen`, `zuletzt_gesendet` und `fehler`.
- **`offen` wächst:** Der Baukasten ist nicht erreichbar, im Nur-lesen-Modus (503) oder der API-Schlüssel ist
  gelöscht. Nach der Behebung holt das Gateway alles nach, von Hand ist nichts nachzutragen.
- **`offen` ist 0, aber es kommen keine neuen Stunden:** Es liegt an der Quelle (Broker, OPC-UA-Server, Datenbank).
  `--pruefen` testet die Einrichtung.
- Meldungen im Einzelnen: [Maschinendaten übernehmen](anleitungen/maschinendaten.md#typische-fehler).

### 6.17 `SECRET_KEY` oder `KI_SCHLUESSEL_KEY` verloren oder geändert

- **`SECRET_KEY` neu:** Alle melden sich neu an, offene Kopplungscodes und gemerkte Arbeitsplätze
  verfallen. Passwörter, API-Schlüssel, KI-Zugänge und gekoppelte Tafeln gelten weiter.
- **API-Schlüssel der KI-Modelle** sind mit `KI_SCHLUESSEL_KEY` verschlüsselt, ohne ihn mit dem `SECRET_KEY`. Ist der
  alte Wert bekannt, ihn als `KI_SCHLUESSEL_KEY` eintragen und die Pods neu starten, dann sind sie wieder lesbar.
- Ist er verloren: Im Designer jeder betroffenen App unter „KI-Modelle“ den API-Schlüssel neu eingeben. Anderes
  geht nicht verloren.

### 6.18 Niemand kann speichern („Gerade nur ansehen, nicht speichern“)

Der Nur-lesen-Modus ist noch an. Ein Superuser schaltet ihn unter `/admin/` → Einstellungen aus; steht dort nichts,
kommt er aus `READ_ONLY` in der Umgebung. Danach laufen Skripte, Abgleiche und Webhooks von selbst weiter.

### 6.19 Webhooks kommen nicht an

- Der Host muss in `HTTP_ALLOWED_HOSTS` stehen, und der Hintergrunddienst muss laufen (6.4). Im Log steht
  „Ereignisse: … zugestellt, … fehlgeschlagen“. Den genauen Fehler nennt erst der Alarm, der Designer zeigt ihn nicht.
- Fehlgeschlagene Zustellungen wiederholt er bis zu acht Mal, mit wachsendem Abstand bis zwölf Stunden. Danach
  gibt er auf und alarmiert.

## 7. Erste Diagnose in fünf Befehlen

```
kubectl -n baukasten get pods                                   # läuft alles? Neustarts?
kubectl -n baukasten get events --sort-by=.lastTimestamp | tail -20
kubectl -n baukasten logs deploy/baukasten --tail=50            # Web
kubectl -n baukasten logs deploy/baukasten-worker --tail=50     # Hintergrunddienst
kubectl -n baukasten top pods                                   # CPU und Speicher (mit metrics-server)
```

Notfallkontakte und Zugänge (Registry, Datenbank, Keycloak, Secret-Verwaltung) gehören
nicht in dieses Repository, sondern in die Dokumentation des Betriebsteams. Dort auf
dieses Handbuch verweisen.
