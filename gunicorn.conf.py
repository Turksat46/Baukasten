"""Einstellungen für gunicorn im Container. Alle Werte lassen sich per Umgebungsvariable ändern.

Threads statt nur Prozesse: Wartet eine Anfrage auf eine langsame Datenquelle, bedienen
die anderen Threads desselben Prozesses weiter Seiten. Gleichzeitige Anfragen je Pod:
GUNICORN_WORKERS × GUNICORN_THREADS (Standard 3 × 4 = 12).

Jeder Thread hält eine eigene Datenbankverbindung (DB_CONN_MAX_AGE). Für PostgreSQL gilt also
grob: Pods × Workers × Threads + Hintergrund-Job < max_connections (Standard 100).
"""
import os

bind = "0.0.0.0:8000"
workers = int(os.environ.get("GUNICORN_WORKERS", "3"))
worker_class = "gthread"
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
# Muss über QUERY_TIMEOUT liegen, sonst bricht gunicorn wartende Abfragen vorher ab.
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "60"))
graceful_timeout = int(os.environ.get("GUNICORN_GRACEFUL_TIMEOUT", str(max(30, timeout))))
keepalive = 5
# Steuer-Socket (gunicornc, ab gunicorn 25.1) braucht ein beschreibbares Home-Verzeichnis, das
# der App-Nutzer im Image nicht hat; ohne diese Zeile meldet jeder Start „Control server error“.
control_socket_disable = True
worker_tmp_dir = "/dev/shm" if os.path.isdir("/dev/shm") else None
forwarded_allow_ips = os.environ.get("GUNICORN_FORWARDED_ALLOW_IPS", "127.0.0.1")
# Prozesse regelmäßig erneuern: hält den Speicherverbrauch über Wochen stabil.
max_requests = int(os.environ.get("GUNICORN_MAX_REQUESTS", "2000"))
max_requests_jitter = min(200, max(1, max_requests // 10))
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("LOG_LEVEL", "info").lower()

# Bereit-Meldung für den Versionswechsel ohne Unterbrechung (pi-zero/aktualisieren.sh): Ist
# GUNICORN_BEREIT_DIR gesetzt, legt jeder Worker dort nach dem Laden der App eine Datei mit seiner PID
# an und entfernt sie beim Beenden. Ohne die Variable (Container, Kubernetes) passiert nichts.
_BEREIT_DIR = os.environ.get("GUNICORN_BEREIT_DIR", "")


def post_worker_init(worker):
    if _BEREIT_DIR:
        try:
            open(os.path.join(_BEREIT_DIR, str(worker.pid)), "w").close()
        except OSError as exc:
            worker.log.warning("Bereit-Datei nicht geschrieben: %s", exc)


def worker_exit(server, worker):
    if _BEREIT_DIR:
        try:
            os.remove(os.path.join(_BEREIT_DIR, str(worker.pid)))
        except OSError:
            pass
