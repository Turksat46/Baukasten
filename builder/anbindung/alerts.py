"""Alarmierung bei Fehlern im Hintergrunddienst (Teams, E-Mail, API-Call oder ein Plugin-Kanal).

Die Kanäle selbst sind Plugins (builder/sdk/builtin.py, weitere über builder.sdk.NotificationChannel).
Konfigurierbar ohne Neustart über PlatformSettings (/admin/) oder über die Umgebung:
  ALERT_CHANNEL=off | teams | email | api | <Kanal eines Plugins>
  ALERT_TARGET=<Teams-Webhook-URL, E-Mail-Adresse oder API-Endpunkt>
  ALERT_AUTH_HEADER=<optionaler Authorization-Header für API-Call>
  ALERT_REPEAT_MINUTES=<derselbe Fehler höchstens einmal in dieser Zeit, Standard 60, 0 = immer>
"""
import hashlib
import logging

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from ..kern import platform

log = logging.getLogger(__name__)


def notify_failure(source, title, details, app=None):
    """Sendet eine Fehlermeldung an den eingestellten Kanal. Darf den Aufrufer nie zum Absturz bringen."""
    try:
        channel = str(platform.value("alert_channel") or "off").strip().lower()
        target = str(platform.value("alert_target") or "").strip()
        auth_header = str(platform.value("alert_auth_header") or "").strip()
    except Exception:  # noqa: BLE001
        return False

    if channel in ("", "off") or not target:
        return False

    app_name = app.name if app else ""
    app_slug = app.slug if app else ""

    # Derselbe Fehler (Quelle, Titel, App) nur einmal je Zeitraum: Ein minütlich laufendes Skript,
    # das dauerhaft scheitert, würde sonst jede Minute eine Nachricht schicken.
    repeat = int(getattr(settings, "BAUKASTEN_ALERT_REPEAT_MINUTES", 60) or 0)
    if repeat > 0:
        digest = hashlib.sha256(f"{source}|{title}|{app_slug}".encode()).hexdigest()[:32]
        if not cache.add(f"baukasten-alarm-{digest}", 1, timeout=repeat * 60):
            return False
    from . import plugins
    from ..sdk import Alert

    handler = plugins.CHANNELS.get(channel)
    if handler is None:
        log.warning("Alarmierung: Kanal „%s“ ist unbekannt (Plugin nicht geladen?)", channel)
        return False
    alert = Alert(source=source, title=title, details=str(details or ""), app_slug=app_slug, app_name=app_name,
                  timestamp=timezone.localtime().strftime("%Y-%m-%d %H:%M:%S"))
    try:
        handler.send(alert, target, auth_header)
        return True
    except Exception as exc:  # noqa: BLE001
        log.warning("Alarmierung (%s -> %s) fehlgeschlagen: %s", channel, target, exc)
    return False
