"""Das Gateway: Quellen lesen → verdichten → in den Baukasten schreiben. Läuft ohne Django.

    python -m baukasten_maschinendaten --config gateway.toml            # Dauerbetrieb
    python -m baukasten_maschinendaten --config gateway.toml --pruefen  # Einrichtung prüfen
    python -m baukasten_maschinendaten --config gateway.toml --einmal   # Vorhandenes übertragen, Ende
    python -m baukasten_maschinendaten --config gateway.toml --status   # Zustand des laufenden Gateways

Nur der Hauptthread fasst Puffer und Netz zum Baukasten an; jede Quelle hat einen eigenen Thread und
übergibt Pakete über eine begrenzte Warteschlange.
"""
import argparse
import json
import logging
import os
import queue
import signal
import sys
import threading
import time

from . import __version__
from .baukasten import ApiFehler, Sender, Tabelle
from .konfig import KonfigFehler, lade, lade_status
from .protokoll import einrichten
from .puffer import Puffer, PufferFehler
from .quellen import klasse

log = logging.getLogger("maschinendaten")
STATUS_ALT = 180       # Sekunden ohne Lebenszeichen, ab denen --status einen Fehler meldet
ABSCHIED = 10          # höchstens so lange beim Beenden noch senden


class Gateway:
    def __init__(self, konfig, einmal=False, uhr=time.monotonic):
        self.k, self.einmal, self.uhr = konfig, einmal, uhr
        self.halt = threading.Event()          # Gateway beenden
        self.quellen_halt = threading.Event()  # Quellen beenden
        self.schlange = queue.Queue(maxsize=200)
        self.gescheitert = set()
        self.puffer = Puffer(konfig.puffer, konfig.signale, konfig.zone, konfig.nachlauf_h)
        try:
            self.sender = Sender(self.puffer, tabelle(konfig))
            if einmal and (endlos := [q.name for q in konfig.quellen if not klasse(q.art).kann_einmal]):
                raise KonfigFehler(f"--einmal geht nicht mit {', '.join(endlos)}: MQTT und OPC UA haben kein Ende.")
            self.quellen = [klasse(q.art)(q, self.puffer.position(q.name)) for q in konfig.quellen]
        except BaseException:
            self.puffer.schliessen()
            raise
        for quelle in self.quellen:
            quelle.halt, quelle.ausgabe, quelle.einmal = self.quellen_halt, self._annehmen, einmal

    def _annehmen(self, paket):
        while not self.quellen_halt.is_set():
            try:
                self.schlange.put(paket, timeout=0.5)
                return
            except queue.Full:
                continue

    def _quelle(self, quelle):
        """Thread einer Quelle: startet sie nach Fehlern neu, 5 s bis 5 min Pause."""
        fehler = 0
        while not self.quellen_halt.is_set():
            beginn = time.monotonic()
            try:
                quelle.laufen()
                return
            except Exception as exc:  # noqa: BLE001 - eine kaputte Quelle darf die anderen nicht aufhalten
                fehler = 1 if time.monotonic() - beginn > 600 else fehler + 1
                pause = min(5 * 2 ** min(fehler - 1, 10), 300)
                log.warning("Quelle %s: %s: %s. Neuer Versuch in %d s.", quelle.name, type(exc).__name__, exc, pause)
                log.debug("Einzelheiten", exc_info=True)
                if self.einmal:
                    self.gescheitert.add(quelle.name)
                    return
                self.quellen_halt.wait(pause)

    def beenden(self, *_):
        self.halt.set()

    def laufen(self):
        """Hauptschleife bis beenden() oder, mit einmal=True, bis alles übertragen ist. Rückgabe: Exit-Code."""
        log.info("Gateway %s startet: %d Quellen, %d Signale, Ziel %s, %d Stunden im Puffer.", __version__,
                 len(self.quellen), len(self.k.signale), self.sender.tabelle.url, self.puffer.anzahl_offen())
        threads = [threading.Thread(target=self._quelle, args=(q,), name=q.name, daemon=True) for q in self.quellen]
        for thread in threads:
            thread.start()
        try:
            naechste = self.uhr()
            while not self.halt.is_set():
                self._aufnehmen(warten=0.5)
                if self.einmal and not any(t.is_alive() for t in threads) and self.schlange.empty():
                    break
                if self.uhr() >= naechste:
                    naechste = self.uhr() + (0 if self._runde() else self.k.senden_alle)
            return self._abschied(threads)
        finally:
            self.quellen_halt.set()
            self.puffer.schliessen()

    def _aufnehmen(self, warten=0.0):
        """Holt bis zu 100 Pakete ab und speichert sie zusammen."""
        pakete = []
        try:
            pakete.append(self.schlange.get(timeout=warten) if warten else self.schlange.get_nowait())
            while len(pakete) < 100:
                pakete.append(self.schlange.get_nowait())
        except queue.Empty:
            pass
        if pakete:
            self.puffer.aufnehmen(pakete)
        return bool(pakete)

    def _runde(self):
        self.puffer.rechnen()
        weiter = self.sender.senden()
        self._status()
        return weiter

    def _abschied(self, threads):
        """Quellen anhalten, Rest aufnehmen, rechnen und noch einmal kurz zu senden versuchen."""
        if self.halt.is_set():
            log.info("Gateway wird beendet.")
        self.quellen_halt.set()
        for thread in threads:
            thread.join(timeout=5)
        while self._aufnehmen():
            pass
        self.puffer.rechnen()
        ende = self.uhr() + ABSCHIED
        while True:
            if self.sender.senden(sofort=True):
                if self.halt.is_set() and self.uhr() > ende:
                    break
            elif not (self.einmal and self.sender.gedrosselt
                      and not self.halt.wait(max(self.sender.naechster - time.time(), 0))):
                break  # fertig, oder Fehler; nur auf „zu viele Anfragen“ lohnt es sich zu warten
        offen = self.puffer.anzahl_offen()
        self._status(beendet=True)
        log.info("Beendet. %s", f"{offen} Stunden bleiben im Puffer und gehen beim nächsten Start raus."
                 if offen else "Alles übertragen.")
        return 1 if self.einmal and (offen or self.gescheitert) else 0

    def _status(self, beendet=False):
        """Kleine JSON-Datei für --status, Healthcheck und Überwachung. Ohne Geheimnisse."""
        status = {"version": __version__, "zeit": time.time(), "beendet": beendet, "offen": self.puffer.anzahl_offen(),
                  "verworfen": self.puffer.verworfen, "zuletzt_gesendet": self.sender.zuletzt, "fehler": self.sender.fehler}
        neu = self.k.status.with_name(self.k.status.name + ".neu")
        try:
            neu.write_text(json.dumps(status, ensure_ascii=False), encoding="utf-8")
            os.replace(neu, self.k.status)
        except OSError as exc:
            log.warning("Statusdatei %s nicht schreibbar: %s", self.k.status, exc.strerror)


def tabelle(k):
    try:
        return Tabelle(k.url, k.app, k.tabelle, k.schluessel, k.ca_datei, k.zeitlimit)
    except OSError as exc:  # ssl.SSLError ist ein OSError
        raise KonfigFehler(f"[baukasten]: ca_datei {k.ca_datei} ist keine gültige PEM-Datei ({exc}).") from None


def pruefen(k):
    """Konfiguration, Zusatzpakete und Zieltabelle prüfen, ohne etwas zu schreiben."""
    for q in k.quellen:
        klasse(q.art)(q)
        print(f"Quelle „{q.name}“ ({q.art}): {len(q.signale)} Signale")
    probleme = tabelle(k).pruefen()
    for problem in probleme:
        print(f"FEHLER: {problem}")
    if not probleme:
        print(f"Baukasten erreichbar, Tabelle „{k.tabelle}“ in der App „{k.app}“ passt.")
    return 1 if probleme else 0


def zeige_status(datei, senden_alle):
    """0: läuft (auch mit vollem Puffer), 1: kein Lebenszeichen."""
    try:
        status = json.loads(datei.read_text(encoding="utf-8"))
        alter = time.time() - status["zeit"]
    except (OSError, ValueError, KeyError):
        print(f"Kein Status gefunden ({datei}). Läuft das Gateway?")
        return 1
    print(json.dumps({**status, "alter_s": round(alter)}, ensure_ascii=False, indent=2))
    return 0 if alter < max(STATUS_ALT, 3 * senden_alle) and not status["beendet"] else 1


def main(argumente=None):
    p = argparse.ArgumentParser(prog="baukasten-gateway", description="Maschinendaten je Stunde verdichten und in den Baukasten schreiben.")
    p.add_argument("--config", default="gateway.toml", help="Konfigurationsdatei (Standard: gateway.toml)")
    p.add_argument("--version", action="version", version=__version__)
    wahl = p.add_mutually_exclusive_group()
    wahl.add_argument("--pruefen", action="store_true", help="Einrichtung prüfen, nichts schreiben")
    wahl.add_argument("--einmal", action="store_true", help="vorhandene Werte übertragen und beenden")
    wahl.add_argument("--status", action="store_true", help="Zustand des laufenden Gateways (Exit-Code 0 = läuft)")
    a = p.parse_args(argumente)
    for strom in (sys.stdout, sys.stderr):  # Windows-Konsolen mit altem Zeichensatz
        if hasattr(strom, "reconfigure"):
            strom.reconfigure(errors="replace")
    try:
        if a.status:
            return zeige_status(*lade_status(a.config))
        k = lade(a.config)
        einrichten(k.protokoll)
        if a.pruefen:
            return pruefen(k)
        gateway = Gateway(k, einmal=a.einmal)
    except (KonfigFehler, PufferFehler) as exc:
        print(f"FEHLER: {exc}", file=sys.stderr)
        return 2
    except ApiFehler as exc:
        print(f"FEHLER: {exc}", file=sys.stderr)
        return 1
    for name in ("SIGTERM", "SIGINT", "SIGBREAK"):  # SIGBREAK: Strg+Pause und Dienste unter Windows
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), gateway.beenden)
    return gateway.laufen()
