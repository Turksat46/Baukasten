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


@dataclass
class Plugin:
    """Was ein Plugin beisteuert. Alle Listen sind optional."""

    name: str
    version: str = "0"
    sdk: str = ">=1.0,<2"
    description: str = ""
    channels: list = field(default_factory=list)
    # Hosts, die das Plugin selbst erreichen muss (zusätzlich zu denen seiner Verbindungen)
    hosts: list = field(default_factory=list)
    # Läuft das Plugin nur im Hintergrunddienst (Worker), nicht in den Web-Pods?
    worker_only: bool = False


__all__ = ["SDK_VERSION", "Alert", "NotificationChannel", "Plugin"]
