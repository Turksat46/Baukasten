"""Die eingebauten Fähigkeiten des Baukastens, als Plugin über dieselben Schnittstellen.

So prüft der Kern das SDK an sich selbst: Teams, E-Mail und API sind Alarm-Kanäle wie jeder
andere; ein Plugin kann weitere dazugeben (z. B. Webex, ServiceNow, SMS).
"""
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.core.mail import send_mail
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from . import EmbedProvider, NotificationChannel, Plugin


def _host(url):
    return [urlparse(url).hostname] if urlparse(url).hostname else []


class TeamsChannel(NotificationChannel):
    key = "teams"
    label = gettext_lazy("Microsoft Teams (Webhook)")
    target_hint = gettext_lazy("Teams-Webhook-URL")

    def send(self, alert, target, auth_header=""):
        payload = {
            "@type": "MessageCard",
            "@context": "http://schema.org/extensions",
            "themeColor": "D9480F",
            "summary": alert.full_title,
            "title": _("Baukasten-Alarm: %(title)s") % {"title": alert.full_title},
            "sections": [{
                "facts": [
                    {"name": _("Quelle"), "value": alert.source},
                    *([{"name": _("App"), "value": f"{alert.app_name} ({alert.app_slug})"}] if alert.app_slug else []),
                    {"name": _("Zeitpunkt"), "value": alert.timestamp},
                ],
                "text": alert.details[:4000],
            }],
        }
        requests.post(target, json=payload, timeout=5).raise_for_status()

    def hosts(self, target):
        return _host(target)


class EmailChannel(NotificationChannel):
    key = "email"
    label = gettext_lazy("E-Mail")
    target_hint = gettext_lazy("E-Mail-Adressen, durch Komma getrennt")

    def send(self, alert, target, auth_header=""):
        recipients = [addr.strip() for addr in target.replace(";", ",").split(",") if addr.strip()]
        if not recipients:
            raise ValueError("keine Empfänger")
        body = (f"{alert.full_title}\n{_('Quelle')}: {alert.source}\n{_('Zeitpunkt')}: {alert.timestamp}\n\n"
                f"{alert.details[:10000]}")
        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "baukasten@localhost")
        send_mail(f"[Baukasten] {alert.full_title}", body, from_email, recipients, fail_silently=False)

    def hosts(self, target):
        return [getattr(settings, "EMAIL_HOST", "localhost")]


class ApiChannel(NotificationChannel):
    key = "api"
    label = gettext_lazy("API-Call (HTTP POST)")
    target_hint = gettext_lazy("Adresse, an die ein JSON-POST geht")

    def send(self, alert, target, auth_header=""):
        headers = {"Content-Type": "application/json"}
        if auth_header:
            headers["Authorization"] = auth_header
        payload = {
            "event": "baukasten.failure", "source": alert.source, "app": alert.app_slug or None,
            "app_name": alert.app_name or None, "title": alert.title, "details": alert.details[:10000],
            "timestamp": alert.timestamp,
        }
        requests.post(target, json=payload, headers=headers, timeout=5).raise_for_status()

    def hosts(self, target):
        return _host(target)


class IframeEmbed(EmbedProvider):
    """Webseiten und Dashboards per iframe in einer Sandbox, nur von Hosts aus EMBED_HOSTS."""

    key = "iframe"
    label = gettext_lazy("Webseite oder Dashboard (iframe)")

    def hosts(self):
        return list(getattr(settings, "BAUKASTEN_EMBED_HOSTS", []))


def _drivers():
    from ..anbindung.datasources import BUILTIN_DRIVERS

    return list(BUILTIN_DRIVERS)


plugin = Plugin(
    name="baukasten", version=gettext_lazy("eingebaut"), sdk=">=1.0,<2",
    description=gettext_lazy("Eingebaute Fähigkeiten des Baukastens"),
    channels=[TeamsChannel(), EmailChannel(), ApiChannel()],
    drivers=_drivers(),
    embeds=[IframeEmbed()],
)
