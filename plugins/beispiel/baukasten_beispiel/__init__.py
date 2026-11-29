"""Beispiel-Plugin für den Baukasten. Vorlage für eigene Plugins.

Beiträge:
- Alarm-Kanal „protokoll“: schreibt Alarme ins Log des Hintergrunddienstes (ALERT_CHANNEL=protokoll).
"""
import logging

from builder.sdk import NotificationChannel, Plugin

log = logging.getLogger("baukasten.beispiel")


class LogChannel(NotificationChannel):
    key = "protokoll"
    label = "Protokoll (Beispiel-Plugin)"
    target_hint = "beliebiger Text, z. B. „log“"

    def send(self, alert, target, auth_header=""):
        log.warning("ALARM %s | %s | %s", alert.source, alert.full_title, alert.details[:500])


plugin = Plugin(
    name="beispiel",
    version="1.0.0",
    sdk=">=1.0,<2",
    description="Beispiel für alle Schnittstellen des SDK",
    channels=[LogChannel()],
)
