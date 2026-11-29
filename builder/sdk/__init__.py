"""Öffentliche Schnittstelle für Plugins (SDK). Plugins importieren nur von hier.

Ein Plugin ist ein eigenes Python-Paket, das sich über einen Entry Point anmeldet::

    # pyproject.toml des Plugins
    [project.entry-points."baukasten.plugins"]
    sap = "baukasten_sap:plugin"

    # baukasten_sap/__init__.py
    from builder.sdk import Plugin, NotificationChannel

    class Webex(NotificationChannel):
        key = "webex"
        label = "Webex"
        def send(self, alert, target, auth_header=""):
            ...

    plugin = Plugin(name="sap", version="1.0.0", sdk=">=1.0,<2", channels=[Webex()])

Was nicht in diesem Modul steht, ist intern und darf sich ohne Ankündigung ändern. Das SDK
folgt Semantic Versioning (SDK_VERSION): neue Schnittstellen erhöhen die Minor-Version,
Änderungen, die Plugins brechen, die Major-Version. Siehe docs/adr/0013.
"""
from dataclasses import dataclass, field

SDK_VERSION = "1.0"


@dataclass(frozen=True)
class Alert:
    """Eine Fehlermeldung aus dem Hintergrunddienst (Automatisierung, Zeitplan, Abgleich)."""

    source: str
    title: str
    details: str
    app_slug: str = ""
    app_name: str = ""
    timestamp: str = ""  # ISO 8601

    @property
    def full_title(self):
        return f"[{self.app_name}] {self.title}" if self.app_name else self.title


class NotificationChannel:
    """Alarm-Kanal: wohin Fehler aus dem Hintergrunddienst gemeldet werden (ALERT_CHANNEL).

    key: kurzer Name (ALERT_CHANNEL=<key>), label: Anzeige unter /admin/ → Einstellungen,
    target_hint: was in ALERT_TARGET gehört. send() wirft bei Fehlern eine Ausnahme."""

    key = ""
    label = ""
    target_hint = ""

    def send(self, alert, target, auth_header=""):
        raise NotImplementedError

    def hosts(self, target):
        """Hosts, die der Kanal erreichen muss (für Kommunikationsmatrix und NetworkPolicy)."""
        return []


class DataSourceDriver:
    """Datenbank-Treiber für Datenquellen (DATASOURCE_<NAME>=<schema>://…).

    schemes: Arten von Adressen, die der Treiber öffnet (z. B. ("snowflake",)).
    paramstyle: DB-API-Stil der Parameter (qmark, pyformat, named, …).
    connect() gibt eine DB-API-Verbindung zurück, **nur lesend** und mit Zeitlimit timeout
    (Sekunden). Der Baukasten lässt ohnehin nur SELECT/WITH zu; der Treiber sichert zusätzlich
    auf Datenbankebene ab (Nur-Lese-Sitzung, Nur-Lese-Benutzer)."""

    schemes = ()
    label = ""
    paramstyle = "qmark"
    # Einstellungen einer Verbindung im Admin (Formular entsteht daraus). Werte dürfen
    # Platzhalter {secret:NAME} enthalten; eingesetzt wird CONNECTION_SECRET_NAME aus der Umgebung.
    settings_schema = {
        "url": {"type": "string", "title": "Adresse", "required": True,
                "help": "z. B. postgresql://leser:{secret:LAGER}@db.example.com:5432/lager"},
    }

    def connect(self, url, timeout):
        raise NotImplementedError

    def build_url(self, settings):
        """Adresse aus den Einstellungen einer Verbindung (Platzhalter sind schon ersetzt)."""
        return str(settings.get("url") or "")

    def health(self, url, timeout=5):
        """Kurzer Verbindungstest; wirft bei Fehlern. Standard: SELECT 1."""
        conn = self.connect(url, timeout)
        try:
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.fetchall()
        finally:
            conn.close()

    def hosts(self, url):
        from urllib.parse import urlparse

        host = urlparse(url).hostname
        return [host] if host else []


class EventSink:
    """Empfänger für Ereignisse des Baukastens (z. B. Kafka, MQTT, ein Data Lake).

    handle() bekommt jedes Ereignis als Dictionary ({"id", "event", "time", "app", ...}) im
    Hintergrunddienst, mit Wiederholung bei Fehlern (wirft eine Ausnahme = später erneut)."""

    key = ""
    label = ""
    events = ()  # leer = alle Arten

    def handle(self, event):
        raise NotImplementedError


class EmbedProvider:
    """Einbettung fremder Dashboards und Seiten im Baustein „Einbettung“ (Power BI, Grafana, …).

    allowed(url): darf diese Adresse eingebettet werden? Standard: https und Host in hosts().
    render(url, props, request): {"embed_src": url} für ein iframe in einer Sandbox, oder
    {"embed_html": <mit format_html erzeugtes HTML>} für eigene Einbettungen (z. B. mit Token)."""

    key = ""
    label = ""

    def hosts(self):
        return []

    def allowed(self, url):
        from urllib.parse import urlparse

        parsed = urlparse(str(url or ""))
        return parsed.scheme == "https" and parsed.hostname in set(self.hosts())

    def render(self, url, props, request):
        return {"embed_src": url}


@dataclass
class ScriptFunction:
    """Funktion für Python-Skripte und Automatisierungen: plugin("name", …) im Skript.

    Läuft im Baukasten (Elternprozess), nicht in der Sandbox; bekommt die App des Skripts als
    ersten Wert: fn(app, *args, **kwargs). Ergebnis muss JSON-fähig sein. automations_only=True:
    nur in Automatisierungen (Hintergrunddienst), z. B. wenn die Funktion Geheimnisse nutzt.
    Die Funktion entscheidet selbst, was sie für welche App erlaubt."""

    name: str
    fn: object
    description: str = ""
    automations_only: bool = False


@dataclass
class Plugin:
    """Was ein Plugin beisteuert. Alle Listen sind optional."""

    name: str
    version: str = "0"
    sdk: str = ">=1.0,<2"
    description: str = ""
    channels: list = field(default_factory=list)
    drivers: list = field(default_factory=list)
    sinks: list = field(default_factory=list)
    embeds: list = field(default_factory=list)
    script_functions: list = field(default_factory=list)
    # Hosts, die das Plugin selbst erreichen muss (zusätzlich zu denen seiner Verbindungen)
    hosts: list = field(default_factory=list)
    # Läuft das Plugin nur im Hintergrunddienst (Worker), nicht in den Web-Pods?
    worker_only: bool = False


# Bausteine, Aktionen, Hooks und API-Endpunkte (wie im Ordner extensions/), hier für Plugins:
#   @action("inventur", label="Inventur abschließen")      -> Button „Python-Aktion ausführen“
#   @block("sap_bestand", label="SAP-Bestand", fields=[…])  -> Baustein im Designer
#   @on_save(entity="gerate")                              -> nach jedem Speichern
#   @api("statistik")                                      -> /api/v1/<app>/x/statistik/
from builder.hooks import action, api, block, on_save  # noqa: E402

__all__ = ["SDK_VERSION", "Alert", "DataSourceDriver", "EmbedProvider", "EventSink", "NotificationChannel", "Plugin",
           "ScriptFunction", "action", "api", "block", "on_save"]
