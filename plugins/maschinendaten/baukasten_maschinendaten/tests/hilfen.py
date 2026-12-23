"""Gemeinsames für die Tests: kurze Zeitangaben, Konfiguration und eine Attrappe der Baukasten-API."""
import json
import tempfile
import threading
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit
from zoneinfo import ZoneInfo

from baukasten_maschinendaten.baukasten import FELDER
from baukasten_maschinendaten.konfig import SignalKonfig
from baukasten_maschinendaten.verdichten import ZAEHLER, ZUSTAENDE, ZUSTAND

BERLIN = ZoneInfo("Europe/Berlin")


def t(text, fold=0):
    """„2026-12-01 06:10“ (Ortszeit) → Sekunden seit 1970."""
    return datetime.fromisoformat(text).replace(tzinfo=BERLIN, fold=fold).timestamp()


def signal(groesse="gutteile", anlage="L1", quelle="q", art=None, ueberlauf=None, gueltig=None, **wo):
    art = art or (ZUSTAND if groesse in ZUSTAENDE else ZAEHLER)
    return SignalKonfig(f"{anlage}|{groesse}", quelle, anlage, groesse, art, ueberlauf, gueltig, ("", "0"), wo)


class OrdnerTest(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.ordner = Path(ordner.name)

    def schreibe(self, name, text):
        (self.ordner / name).write_text(text, encoding="utf-8")
        return self.ordner / name


class Attrappe(ThreadingHTTPServer):
    """Verhält sich wie builder/schnittstellen/api.py, soweit das Gateway es braucht."""

    daemon_threads = True

    def __init__(self, felder=None, port=0):
        super().__init__(("127.0.0.1", port), _Anfrage)
        self.zeilen, self.anfragen, self.stoerung, self.felder = {}, [], None, felder or {k: v[0] for k, v in FELDER.items()}
        self.schluessel, self.darf_schreiben = "bk_geheim", True
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_port}"

    def stoppen(self):
        self.shutdown()
        self.server_close()

    def nach_schluessel(self):
        return {z["schluessel"]: z for z in self.zeilen.values()}


class _Anfrage(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def antworte(self, status, inhalt, **kopf):
        roh = json.dumps(inhalt).encode()
        self.send_response(status)
        for name, wert in {"Content-Type": "application/json", "Content-Length": str(len(roh)), **kopf}.items():
            self.send_header(name.replace("_", "-"), wert)
        self.end_headers()
        self.wfile.write(roh)

    def do_GET(self):
        s, teile = self.server, urlsplit(self.path)
        daten = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        pfad = teile.path.removeprefix("/api/v1/werk/").strip("/").split("/")
        s.anfragen.append((self.command, teile.path))
        if s.stoerung and (antwort := s.stoerung(self.command, pfad, daten)):
            if antwort == "abbruch":  # verarbeitet, aber die Antwort kommt nie an
                self.verarbeite(s, pfad, daten, teile, stumm=True)
                self.close_connection = True
                return
            self.antworte(antwort[0], {"error": "Störung"}, **antwort[1])
            return
        self.verarbeite(s, pfad, daten, teile)

    do_POST = do_PATCH = do_GET

    def verarbeite(self, s, pfad, daten, teile, stumm=False):
        antworte = (lambda *a, **k: None) if stumm else self.antworte
        if self.headers.get("Authorization") != f"Bearer {s.schluessel}":
            return antworte(401, {"error": "Gültiger API-Schlüssel fehlt."})
        if pfad == [""]:
            return antworte(200, {"write": s.darf_schreiben, "tables": [
                {"slug": "maschinenstunden", "fields": [{"key": k, "type": v} for k, v in s.felder.items()]}]})
        if self.command == "GET":
            filter_ = {k: v for k, v in parse_qsl(teile.query) if k in s.felder}
            return antworte(200, {"results": [z for z in s.zeilen.values() if all(z.get(k) == v for k, v in filter_.items())]})
        if self.command == "POST":
            nummer = max(s.zeilen, default=0) + 1
            s.zeilen[nummer] = {**daten, "id": nummer}
            return antworte(201, s.zeilen[nummer])
        nummer = int(pfad[1])
        if nummer not in s.zeilen:
            return antworte(404, {"error": "Diesen Eintrag gibt es nicht."})
        s.zeilen[nummer].update(daten)
        return antworte(200, s.zeilen[nummer])
