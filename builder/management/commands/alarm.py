"""Alarm von außen auslösen, über denselben Kanal wie der Hintergrunddienst (builder/anbindung/alerts.py).

Für Skripte außerhalb des Baukastens, z. B. ein Update-Skript, das bei einem Fehler Bescheid geben soll:
    python manage.py alarm --titel "Update fehlgeschlagen" --text "git pull: Konflikt"
    journalctl -u baukasten -n 50 | python manage.py alarm --titel "Dienst startet nicht" --text -

Ohne eingerichteten Kanal (ALERT_CHANNEL=off oder kein ALERT_TARGET) passiert nichts, Exit-Code 0.
Wiederholungsschutz wie bei allen Alarmen (ALERT_REPEAT_MINUTES): derselbe Alarm (Quelle und Titel,
oder --schluessel) höchstens einmal in dieser Zeit. Der Befehl endet immer mit Exit-Code 0, damit
ein aufrufendes Skript nicht am Alarm scheitert.
"""
import sys

from django.core.management.base import BaseCommand

from builder.anbindung import alerts
from builder.kern import platform


class Command(BaseCommand):
    help = "Alarm über den eingestellten Kanal (ALERT_CHANNEL) senden, z. B. aus einem Update-Skript."

    def add_arguments(self, parser):
        parser.add_argument("--titel", required=True, help="Kurzer Titel, z. B. „Update fehlgeschlagen“")
        parser.add_argument("--text", default="", help="Einzelheiten; „-“ liest den Text von der Standardeingabe")
        parser.add_argument("--quelle", default="befehl", help="Quelle im Alarm (Standard: befehl)")
        parser.add_argument("--schluessel", default="",
                            help="Eigener Schlüssel für den Wiederholungsschutz, z. B. „update-pi“: "
                                 "derselbe Schlüssel höchstens einmal je ALERT_REPEAT_MINUTES, auch bei anderem Titel")

    def handle(self, *args, **options):
        # Exit-Code immer 0, auch wenn Datenbank, Cache oder Standardeingabe gerade nicht wollen:
        # Der Befehl läuft oft genau dann, wenn schon etwas kaputt ist (z. B. nach einem
        # fehlgeschlagenen Update), und darf das aufrufende Skript nicht zusätzlich abbrechen.
        try:
            self._alarm(options)
        except Exception as exc:  # noqa: BLE001
            self.stdout.write(f"Alarm nicht gesendet: {type(exc).__name__}: {exc}")

    def _alarm(self, options):
        text = options["text"]
        if text == "-":
            text = sys.stdin.read()
        channel = str(platform.value("alert_channel") or "off").strip().lower()
        target = str(platform.value("alert_target") or "").strip()
        if channel in ("", "off") or not target:
            self.stdout.write("Kein Alarm-Kanal eingerichtet (ALERT_CHANNEL/ALERT_TARGET), nichts gesendet.")
            return
        sent = alerts.notify_failure(options["quelle"], options["titel"], text, key=options["schluessel"] or None)
        if sent:
            self.stdout.write(f"Alarm über „{channel}“ gesendet.")
        else:
            self.stdout.write("Alarm nicht gesendet: kürzlich schon gemeldet (ALERT_REPEAT_MINUTES) "
                              "oder Kanal nicht erreichbar (siehe Log).")
