"""Quellen: kleine Adapter, die Messwerte liefern. Alle lesen nur; keine schreibt je zur Maschine.

Eine eigene Quelle ist eine Unterklasse von ``Quelle`` mit ``laufen()`` und ein Eintrag in ARTEN.
``laufen()`` läuft in einem eigenen Thread, liefert mit ``self.liefern(...)`` und endet, sobald
``self.halt`` gesetzt ist. Wirft es, startet das Gateway die Quelle mit wachsendem Abstand neu.
"""
import json
import logging
import math
import time
from datetime import UTC, datetime
from importlib import import_module

from ..konfig import KonfigFehler
from ..puffer import Messwert, Paket
from ..verdichten import ZUSTAND

ARTEN = {"simulator": "simulator:Simulator", "mqtt": "mqtt:MqttQuelle", "opcua": "opcua:OpcUaQuelle",
         "sql": "zeilen:SqlQuelle", "csv": "zeilen:CsvQuelle"}
AUS = {"false", "aus", "nein", "off", "no", "0", "0.0", ""}


def klasse(art):
    modul, name = ARTEN[art].split(":")
    return getattr(import_module(f"{__name__}.{modul}"), name)


class Quelle:
    signal_felder = {}        # Angaben je [[quelle.signal]]: {name: Pflicht?}
    erzeugt_signale = False   # True: Signale entstehen aus „anlagen“ (Simulator)
    kann_einmal = False       # True: laufen() endet mit einmal=True, sobald alles Vorhandene gelesen ist

    def __init__(self, konfig, position=None):
        self.name, self.signale, self.zone = konfig.name, konfig.signale, konfig.zone
        self.position = position
        self.einstellen(konfig.abschnitt)
        konfig.abschnitt.fertig()
        self.log = logging.getLogger(f"maschinendaten.{self.name}")

    # --- von der Unterklasse
    def einstellen(self, a):
        """Liest die Einstellungen; prüft auch, ob ein Zusatzpaket da ist."""

    def laufen(self):
        raise NotImplementedError

    # --- vom Gateway gesetzt
    halt = None           # threading.Event
    ausgabe = None        # Funktion, die ein Paket annimmt (blockiert, wenn das Gateway nicht nachkommt)
    einmal = False        # nach dem letzten vorhandenen Wert aufhören

    def liefern(self, werte=(), stand=None, position=None, unterbrochen=False):
        self.ausgabe(Paket(self.name, list(werte), stand, position, unterbrochen))

    def messwert(self, signal, zeit, roh, kennung=""):
        """Messwert aus einem Rohwert oder None, wenn er unbrauchbar ist (wird gemeldet)."""
        try:
            wert = lies_zustand(roh, signal) if signal.art == ZUSTAND else lies_zahl(roh)
        except ValueError as exc:
            self.log.warning("%s: %s", signal.name, exc)
            return None
        return Messwert(signal.name, zeit, wert, kennung)


def paket_fehlt(paket, extra, art):
    return KonfigFehler(f"Für Quellen der Art „{art}“ fehlt das Paket „{paket}“. Installieren: "
                        f'pip install "baukasten-maschinendaten[{extra}]" (im Baukasten-Ordner: '
                        f'pip install "./plugins/maschinendaten[{extra}]").')


def lies_zahl(roh):
    """Zählerstand oder Menge: endlich, nicht negativ; auch als Text, mit Dezimalkomma."""
    if isinstance(roh, bool) or roh is None:
        raise ValueError(f"{roh!r} ist keine Zahl")
    if isinstance(roh, str):
        roh = roh.strip().replace(",", ".") if roh.count(",") == 1 and "." not in roh else roh.strip()
    try:
        wert = float(roh)
    except (TypeError, ValueError):
        raise ValueError(f"{str(roh)[:50]!r} ist keine Zahl") from None
    if not math.isfinite(wert) or wert < 0:
        raise ValueError(f"{wert} ist kein gültiger Zählerstand")
    return wert


def lies_zustand(roh, signal):
    """Störcode als Text („“ = keine Störung) oder Betrieb als 1/0."""
    if isinstance(roh, bool):
        roh = int(roh)
    if isinstance(roh, float) and roh.is_integer():
        roh = int(roh)
    text = "" if roh is None else str(roh).strip()
    if signal.groesse == "betrieb":
        return 0 if text.lower() in AUS else 1
    return "" if text in signal.kein_fehler else text[:200]


def lies_zeit(roh, zone):
    """Zeitstempel → Sekunden seit 1970. Zahl (s oder ms), ISO-Text oder datetime; ohne Zeitzone
    gilt ``zone``. ValueError, wenn es keiner ist."""
    if isinstance(roh, bool) or roh is None:
        raise ValueError("Zeitstempel fehlt")
    if isinstance(roh, str):
        text = roh.strip()
        try:
            roh = float(text) if text.replace(".", "", 1).isdigit() else datetime.fromisoformat(text)
        except ValueError:
            raise ValueError(f"{text[:50]!r} ist kein Zeitstempel (erwartet z. B. 2026-12-01T06:00:00)") from None
    if isinstance(roh, (int, float)):
        if not math.isfinite(roh):
            raise ValueError("Zeitstempel ist keine Zahl")
        return float(roh) / 1000 if abs(roh) > 1e11 else float(roh)
    if not isinstance(roh, datetime):
        raise ValueError(f"{type(roh).__name__} ist kein Zeitstempel")
    return (roh if roh.tzinfo else roh.replace(tzinfo=zone)).timestamp()


def aus_json(inhalt, pfad):
    """Wert unter „a.b.0“ in einem JSON-Text; ohne Pfad der ganze Text."""
    text = inhalt.decode("utf-8", errors="replace") if isinstance(inhalt, (bytes, bytearray)) else str(inhalt)
    if not pfad:
        return text.strip().strip('"')
    try:
        wert = json.loads(text)
        for teil in pfad.split("."):
            wert = wert[int(teil)] if isinstance(wert, list) else wert[teil]
    except (ValueError, KeyError, IndexError, TypeError):
        raise ValueError(f"„{pfad}“ fehlt in der Nachricht") from None
    return wert


def jetzt():
    return time.time()


def als_utc(zeit):
    """OPC UA liefert UTC, je nach Version ohne Zeitzonenangabe."""
    return (zeit if zeit.tzinfo else zeit.replace(tzinfo=UTC)).timestamp()
