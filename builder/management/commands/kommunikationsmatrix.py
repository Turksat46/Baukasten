"""Kommunikationsmatrix für Firewall- und Proxy-Anträge, aus der laufenden Konfiguration.

    python manage.py kommunikationsmatrix            # Markdown-Tabelle
    python manage.py kommunikationsmatrix --hosts    # nur die Ziel-Hosts, je Zeile einer

Quellen: Datenbank, Redis, Identity-Provider, Datenquellen aus der Umgebung und aus Verbindungen,
HTTP_ALLOWED_HOSTS, Tableau, Alarm-Ziel und die Hosts, die Plugins melden. Zugangsdaten
erscheinen nie, nur Hosts und Ports.
"""
from urllib.parse import urlparse

from django.conf import settings
from django.core.management.base import BaseCommand


def _host_port(url, default_port=""):
    parsed = urlparse(url)
    return parsed.hostname or "", str(parsed.port or default_port)


def rows():
    from builder.anbindung import connections, plugins
    from builder.kern import platform
    from builder.models import Connection

    out = []
    db = settings.DATABASES["default"]
    if db.get("HOST"):
        out.append(("web, worker", db["HOST"], str(db.get("PORT") or 5432), "Datenhaltung (PostgreSQL)"))
    if settings.REDIS_URL:
        out.append(("web, worker", *_host_port(settings.REDIS_URL, 6379), "Zwischenspeicher (Redis)"))
    if getattr(settings, "OIDC_ISSUER", ""):
        out.append(("web", *_host_port(settings.OIDC_ISSUER, 443), "Anmeldung (Identity-Provider)"))
    for name, url in sorted(settings.BAUKASTEN_DATASOURCES.items()):
        driver = plugins.DRIVERS.get(urlparse(url).scheme)
        for host in (driver.hosts(url) if driver else []):
            out.append(("web, worker", host, str(urlparse(url).port or ""), f"Datenquelle {name} (Umgebung)"))
    for conn in Connection.objects.filter(active=True):
        for host in connections.hosts(conn):
            out.append(("web, worker", host, "", f"Verbindung {conn.name} ({conn.type})"))
    for host in settings.BAUKASTEN_HTTP_ALLOWED_HOSTS:
        out.append(("web, worker", host, "443", "Web-Requests (HTTP_ALLOWED_HOSTS)"))
    for host in settings.BAUKASTEN_TABLEAU_HOSTS:
        out.append(("Browser, web", host, "443", "Tableau"))
    channel = plugins.CHANNELS.get(str(platform.value("alert_channel") or ""))
    if channel is not None:
        for host in channel.hosts(str(platform.value("alert_target") or "")):
            out.append(("worker", host, "", f"Alarmierung ({channel.key})"))
    for entry in plugins.LOADED:
        for host in entry.hosts:
            out.append(("worker" if entry.worker_only else "web, worker", host, "", f"Plugin {entry.name}"))
    return out


class Command(BaseCommand):
    help = "Gibt die Kommunikationsmatrix (ausgehende Verbindungen) für Firewall- und Proxy-Anträge aus."

    def add_arguments(self, parser):
        parser.add_argument("--hosts", action="store_true", help="nur die Ziel-Hosts")

    def handle(self, *args, **options):
        data = rows()
        if options["hosts"]:
            for host in sorted({row[1] for row in data if row[1]}):
                self.stdout.write(host)
            return
        self.stdout.write("| Von | Nach | Port | Wozu |\n|---|---|---|---|")
        for source, host, port, purpose in data:
            self.stdout.write(f"| {source} | {host} | {port or '–'} | {purpose} |")
