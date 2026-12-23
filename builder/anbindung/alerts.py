"""Alarmierung bei Fehlern im Hintergrunddienst (Teams, E-Mail, API-Call oder ein Plugin-Kanal).

Die Kanäle selbst sind Plugins (builder/sdk/builtin.py, weitere über builder.sdk.NotificationChannel).
Dazu Fehler 500 im Web-Teil (WebFehlerHandler, Fehlerseite mit Fehlerkennung) und der Link
„Problem melden“ (PROBLEM_MELDEN_URL).
Konfigurierbar ohne Neustart über PlatformSettings (/admin/) oder über die Umgebung:
  ALERT_CHANNEL=off | teams | email | api | <Kanal eines Plugins>
  ALERT_TARGET=<Teams-Webhook-URL, E-Mail-Adresse oder API-Endpunkt>
  ALERT_AUTH_HEADER=<optionaler Authorization-Header für API-Call>
  ALERT_REPEAT_MINUTES=<derselbe Fehler höchstens einmal in dieser Zeit, Standard 60, 0 = immer>
"""
import hashlib
import logging
import uuid
from urllib.parse import quote, urlencode

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponseServerError
from django.template import loader
from django.utils import timezone
from django.utils.translation import gettext as _

from ..kern import platform

log = logging.getLogger(__name__)


def notify_failure(source, title, details, app=None, key=None):
    """Sendet eine Fehlermeldung an den eingestellten Kanal. Darf den Aufrufer nie zum Absturz bringen.
    key: eigener Schlüssel für den Wiederholungsschutz statt Quelle, Titel und App (z. B. vom Befehl alarm)."""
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
        merkmal = f"schluessel|{key}" if key else f"{source}|{title}|{app_slug}"
        digest = hashlib.sha256(merkmal.encode()).hexdigest()[:32]
        try:
            neu = cache.add(f"baukasten-alarm-{digest}", 1, timeout=repeat * 60)
        except Exception as exc:  # noqa: BLE001 - Cache weg (z. B. Datenbank-Cache ohne Datenbank): lieber senden
            log.warning("Alarmierung: Wiederholungsschutz nicht prüfbar: %s", exc)
            neu = True
        if not neu:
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


def server_error(request):
    """Fehlerseite 500 mit Fehlerkennung. Die Kennung steht auch im Log und im Alarm,
    damit eine Meldung zum richtigen Fehler führt. Ohne Datenbank und ohne base.html,
    weil gerade etwas kaputt ist."""
    kennung = uuid.uuid4().hex[:8]
    request.fehler_kennung = kennung
    log.error("Fehlerkennung %s: %s %s", kennung, request.method, request.path)
    try:
        html = loader.get_template("500.html").render({
            "kennung": kennung,
            "zeit": timezone.localtime().strftime("%d.%m.%Y %H:%M"),
            "melden_url": melde_link(seite=request.path, kennung=kennung),
        })
    except Exception:  # noqa: BLE001 - die Fehlerseite selbst darf nie scheitern
        html = f"<h1>Fehler 500</h1><p>Fehlerkennung {kennung}</p>"
    return HttpResponseServerError(html)


class WebFehlerHandler(logging.Handler):
    """Hängt am Logger django.request (Stufe ERROR = Fehler 500) und alarmiert über denselben
    Kanal wie der Hintergrunddienst. Derselbe Pfad höchstens einmal je ALERT_REPEAT_MINUTES."""

    def emit(self, record):
        try:
            request = getattr(record, "request", None)
            path = getattr(request, "path", "") or "?"
            kennung = getattr(request, "fehler_kennung", "")
            details = (f"Fehlerkennung: {kennung}\n" if kennung else "") + self.format(record)
            notify_failure("web", f"Fehler 500 auf {path}", details)
        except Exception:  # noqa: BLE001
            self.handleError(record)


def melde_link(seite="", kennung=""):
    """Link „Problem melden“ mit Version, Seite und ggf. Fehlerkennung, leer ohne PROBLEM_MELDEN_URL.
    mailto: bekommt Betreff und Text, sonst Abfrageparameter (passen zu den Feldern der
    GitHub-Vorlage .github/ISSUE_TEMPLATE/fehler.yml)."""
    url = settings.BAUKASTEN_PROBLEM_MELDEN_URL
    if not url:
        return ""
    angaben = {"version": settings.BAUKASTEN_VERSION, "seite": seite, "kennung": kennung}
    angaben = {k: v for k, v in angaben.items() if v}
    if url.startswith("mailto:"):
        text = _("Was ist passiert?") + "\n\n\n" + "\n".join(f"{k}: {v}" for k, v in angaben.items())
        params = {"subject": _("Problem im Baukasten"), "body": text}
    else:
        params = angaben
    return url + ("&" if "?" in url else "?") + urlencode(params, quote_via=quote)
