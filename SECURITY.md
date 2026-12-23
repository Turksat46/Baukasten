# Sicherheit (Security Policy)

## Sicherheitslücken melden

Bitte melde Sicherheitslücken **nicht** über öffentliche GitHub-Issues, sondern vertraulich an das Entwickler-/Betriebsteam (bzw. über GitHub Private Vulnerability Reporting).

## Sicherheitsgrenzen (Trust Boundaries)

1. **Skripte normaler Apps (`builder/scripting/python.py`, `child.py`):**
   - Laufen in einem kurzlebigen Kindprozess mit leerer Umgebung (keine Secrets, keine DB-Verbindung) unter `RestrictedPython`.
   - Unter Linux gelten `RLIMIT_CPU`, `RLIMIT_AS`, `RLIMIT_FSIZE`, `RLIMIT_NOFILE` und eine eigene Prozessgruppe (`os.setsid()`).
   - Web-Requests laufen ausschließlich über den Elternprozess und nur an Hosts aus `HTTP_ALLOWED_HOSTS` (Loopback- und Link-Local-/Metadaten-IPs werden blockiert, `allow_redirects=False`).

2. **Automatisierungen (`builder/scripting/automation.py`, `worker.py`):**
   - Laufen nur im Hintergrunddienst (`baukasten-worker`) und dürfen nur von Mitgliedern der Gruppe **Automatisierer** (`automate_apps`) bearbeitet werden.
   - Sie führen echtes Python in einer eigenen Prozessgruppe (`os.setsid()` / `os.killpg`) aus.
   - Unter Linux setzt der Worker `prctl(PR_SET_DUMPABLE, 0)`, damit Kindprozesse derselben UID nicht `/proc/<ppid>/environ` oder `/proc/<ppid>/mem` auslesen können. Im Kubernetes-Deployment ist `automountServiceAccountToken: false` empfohlen.

3. **Externe Datenquellen (`builder/anbindung/datasources.py`):**
   - Richtet nur der Betrieb ein: über Umgebungsvariablen (`DATASOURCE_<NAME>`) oder als Verbindung unter `/admin/` (nur Superuser, Zugangsdaten aus `CONNECTION_SECRET_<NAME>`, auf Apps beschränkbar).
   - Abfragen werden vorab geprüft (`SELECT` / `WITH`), auf Treiber-/Session-Ebene read-only geöffnet (`conn.read_only = True`, `mode=ro`, `SET SESSION TRANSACTION READ ONLY`), zeitlich begrenzt (`statement_timeout`) und per `fetchmany(limit + 1)` geladen. Die interne SQLite-Datenbank des Baukastens wird als Datenquelle blockiert.

4. **HTML-Bereinigung & MCP (`builder/kern/sanitize.py`, `builder/schnittstellen/mcp.py`, `builder/schnittstellen/mcp_designer.py`):**
   - Eigene HTML-Bausteine und Markdown-Release-Notes werden über einen Whitelist-HTML-Parser (`sanitize_html`) bereinigt.
   - MCP-Endpunkte prüfen den `Origin`-Header gegen DNS-Rebinding, verlangen `Authorization: Bearer`-Tokens aktiver Nutzer und unterliegen für Schreibzugriffe im Designer-MCP einem Rate-Limit (`AI_WRITES`).

5. **Tafeln (`/tafel/`, `/geraete/`):**
   - Ein Gerät meldet sich ohne Person an und sieht nur die freigegebenen Seiten, es ändert nichts. Das Cookie gilt nur unter `/tafel/`; Code und Token liegen nur als Hash in der Datenbank.

6. **KI-Modelle und KI-Chat (`builder/anbindung/ki.py`, `builder/bausteine/chat/`):**
   - Der Chat sieht nur, was die fragende Person sehen darf, und speichert erst nach ihrer Bestätigung. Modelle bekommen nur Daten bis zu ihrer höchsten Schutzklasse.
   - Aufrufe macht nur der Server, nur an freigegebene Hosts. API-Schlüssel der Apps sind verschlüsselt gespeichert (`KI_SCHLUESSEL_KEY`, sonst aus `SECRET_KEY` abgeleitet).

7. **Hochgeladene Bilder (`builder/kern/rich.py`):**
   - Nur PNG, JPEG, GIF und WebP, erkannt am Inhalt. Ausgeliefert mit `nosniff` und einer sperrenden Content-Security-Policy.

8. **Webhooks (`builder/anbindung/events.py`):**
   - Gehen nur an Hosts aus `HTTP_ALLOWED_HOSTS` und sind signiert (HMAC). Das Geheimnis steht im Klartext in der Datenbank.

9. **Maschinendaten-Gateway (`plugins/maschinendaten`):**
   - Öffnet keinen Port, liest die Maschinen nur und schreibt mit einem API-Schlüssel über HTTPS in den Baukasten.
