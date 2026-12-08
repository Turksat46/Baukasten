"""Beispiel-Plugin für den Baukasten. Vorlage für eigene Plugins.

Beiträge:
- Alarm-Kanal „protokoll“: schreibt Alarme ins Log des Hintergrunddienstes (ALERT_CHANNEL=protokoll).
- Datenbank-Treiber „csv“: ein Ordner mit CSV-Dateien als Datenquelle, jede Datei eine Tabelle
  (DATASOURCE_LISTEN=csv:///daten/listen). Nur lesend: Die Dateien werden in eine Datenbank im
  Arbeitsspeicher geladen.
- EventSink „protokoll“: schreibt jedes Ereignis (Eintrag angelegt, App veröffentlicht …) ins Log;
  Vorlage für Kafka, MQTT oder einen Data Lake.
- Skript-Funktion „kalenderwoche“: plugin("kalenderwoche", "2026-11-29") → 48 in Skripten.
- Baustein „Hallo aus dem Plugin“ und Aktion „Einträge zählen“ über die Dekoratoren des SDK.
"""
import csv
import datetime
import logging
import re
import sqlite3
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

from django.utils.html import format_html

from builder.sdk import (DataSourceDriver, EventSink, NotificationChannel, Plugin, ScriptFunction, action,
                         block)

log = logging.getLogger("baukasten.beispiel")


class LogChannel(NotificationChannel):
    key = "protokoll"
    label = "Protokoll (Beispiel-Plugin)"
    target_hint = "beliebiger Text, z. B. „log“"

    def send(self, alert, target, auth_header=""):
        log.warning("ALARM %s | %s | %s", alert.source, alert.full_title, alert.details[:500])


class CsvDriver(DataSourceDriver):
    schemes = ("csv",)
    label = "CSV-Ordner (Beispiel-Plugin)"
    paramstyle = "qmark"
    # Formular unter /admin/ → Verbindungen
    settings_schema = {
        "ordner": {"type": "string", "title": "Ordner mit CSV-Dateien", "required": True,
                   "help": "Pfad im Container, z. B. /daten/listen"},
    }

    def build_url(self, settings):
        # as_posix: Ein Windows-Pfad (C:\daten) würde mit „\“ nicht als URL-Pfad erkannt.
        folder = str(settings.get("ordner") or "")
        return "csv://" + (Path(folder).as_posix() if "\\" in folder else folder)

    @staticmethod
    def folder_of(url):
        """Ordner aus csv:///daten/listen bzw. unter Windows csv://C:/daten/listen."""
        parsed = urlparse(url)
        path = unquote(parsed.path)
        if re.fullmatch(r"[A-Za-z]:", parsed.netloc):  # Laufwerksbuchstabe landet im netloc
            path = parsed.netloc + path
        return Path(path)

    def connect(self, url, timeout):
        folder = self.folder_of(url)
        if not folder.is_dir():
            raise FileNotFoundError(f"Ordner {folder} fehlt")
        conn = sqlite3.connect(":memory:")
        for path in sorted(folder.glob("*.csv")):
            text = path.read_text(encoding="utf-8-sig")
            try:
                dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            rows = list(csv.reader(text.splitlines(), dialect))
            if not rows:
                continue
            header, data = rows[0], rows[1:]
            columns = ", ".join(f'"{name.strip()}"' for name in header)
            conn.execute(f'CREATE TABLE "{path.stem}" ({columns})')
            conn.executemany(f'INSERT INTO "{path.stem}" VALUES ({", ".join("?" * len(header))})', data)
        deadline = time.monotonic() + timeout
        conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
        return conn

    def hosts(self, url):
        return []


class LogSink(EventSink):
    key = "protokoll"
    label = "Protokoll (Beispiel-Plugin)"
    events = ()  # alle

    def handle(self, event):
        log.info("EREIGNIS %s %s/%s %s", event["event"], event.get("app"), event.get("table"), event["id"])


def kalenderwoche(app, datum):
    """ISO-Kalenderwoche eines Datums (JJJJ-MM-TT)."""
    return datetime.date.fromisoformat(str(datum)[:10]).isocalendar()[1]


@block("beispiel_hallo", label="Hallo aus dem Plugin", icon="👋",
       fields=[{"key": "name", "label": "Name", "type": "text", "default": "Welt"}])
def hallo(request, app, props):
    return format_html("<h3>Hallo {}!</h3><p>Dieser Baustein kommt aus dem Beispiel-Plugin.</p>",
                       props.get("name") or "Welt")


@action("beispiel_zaehlen", label="Einträge zählen (Beispiel-Plugin)")
def zaehlen(request, app):
    from builder.models import Record

    return f"{Record.objects.filter(entity__app=app).count()} Einträge in „{app.name}“."


plugin = Plugin(
    name="beispiel",
    version="1.0.0",
    sdk=">=1.0,<2",
    description="Beispiel für alle Schnittstellen des SDK",
    channels=[LogChannel()],
    drivers=[CsvDriver()],
    sinks=[LogSink()],
    script_functions=[ScriptFunction("kalenderwoche", kalenderwoche, "ISO-Kalenderwoche eines Datums")],
)
