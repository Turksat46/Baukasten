"""Lokaler Puffer (SQLite): Messpunkte der letzten Stunden, Stundenwerte und was davon gesendet ist.

Warum das ohne Doppelzählung neu startet: Gespeichert werden Punkte (Schlüssel: Signal und Zeit),
nicht Summen. Stundenwerte werden daraus jedes Mal neu gerechnet; dieselbe Nachricht zweimal
ändert nichts. Punkte und Leseposition der Quelle landen in derselben Transaktion.

Die Punkte bleiben nur lokal und nur für ``nachlauf_h`` Stunden (für verspätete Werte). In den
Baukasten gehen ausschließlich die Stundenwerte.
"""
import json
import logging
import sqlite3
import time
from dataclasses import dataclass, field

from .verdichten import (MENGE, STUNDE, ZAEHLER, ZUSTAND, Signal, differenz, stundenbeginn, verdichte,
                         zaehlstunde)

log = logging.getLogger("maschinendaten.puffer")

SCHEMA = """
CREATE TABLE IF NOT EXISTS punkte (
    signal TEXT NOT NULL, zeit REAL NOT NULL, kennung TEXT NOT NULL DEFAULT '', wert,
    PRIMARY KEY (signal, zeit, kennung)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS signale (signal TEXT PRIMARY KEY, erster REAL, stand REAL NOT NULL);
CREATE TABLE IF NOT EXISTS anlagen (anlage TEXT PRIMARY KEY, grenze REAL, neu_ab REAL);
CREATE TABLE IF NOT EXISTS stunden (
    schluessel TEXT PRIMARY KEY, anlage TEXT NOT NULL, beginn REAL NOT NULL, inhalt TEXT NOT NULL,
    gesendet TEXT, satz_id INTEGER, teilweise INTEGER NOT NULL DEFAULT 0, boden TEXT,
    fehler TEXT, gesperrt_bis REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS positionen (quelle TEXT PRIMARY KEY, wert TEXT NOT NULL);
"""
MAX_VORAUS = 300          # Sekunden, die eine Maschinenuhr vorgehen darf
AUFBEWAHREN = 7 * 86400   # gesendete Stunden so lange merken (Zeilennummer im Baukasten)
MENGENFELDER = ("gutteile", "schlechtteile", "stillstand_min", "stoerungen")


class PufferFehler(Exception):
    pass


@dataclass(frozen=True)
class Messwert:
    """Ein Punkt eines Signals. ``wert`` ist eine Zahl, bei ``stoercode`` ein Text; None = unbekannt."""

    signal: str
    zeit: float
    wert: object
    kennung: str = ""  # nur für Mengen: unterscheidet Buchungen mit derselben Zeit


@dataclass
class Paket:
    """Was eine Quelle auf einmal liefert; wird ganz oder gar nicht gespeichert."""

    quelle: str
    werte: list = field(default_factory=list)
    stand: float | None = None        # Lebenszeichen: bis hierhin war die Quelle verbunden
    position: object = None           # Leseposition (JSON-fähig), wo die Quelle weiterliest
    unterbrochen: bool = False        # neu verbunden: Zustände seit dem letzten Stand sind unbekannt


@dataclass
class Zeile:
    schluessel: str
    inhalt: dict
    satz_id: int | None
    teilweise: bool
    boden: dict | None


class Puffer:
    """``signale``: {signal: Einstellungen} aus der Konfiguration (Objekte mit anlage, groesse, art …)."""

    def __init__(self, pfad, signale, zone, nachlauf_h=24):
        self.signale, self.zone, self.nachlauf = signale, zone, nachlauf_h * STUNDE
        self.verworfen = 0
        self.db = None
        try:
            self.db = sqlite3.connect(str(pfad), timeout=1, isolation_level=None)
            # Exklusiv: Zwei Gateways auf demselben Puffer würden sich gegenseitig Werte wegnehmen.
            self.db.execute("PRAGMA locking_mode=EXCLUSIVE")
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=NORMAL")
            self.db.executescript("BEGIN IMMEDIATE;" + SCHEMA + "COMMIT;")
        except sqlite3.OperationalError as exc:
            self.schliessen()
            if "locked" in str(exc):
                raise PufferFehler(f"Der Puffer {pfad} ist in Benutzung: Läuft schon ein Gateway damit?") from None
            raise PufferFehler(f"Der Puffer {pfad} lässt sich nicht öffnen: {exc}") from None
        except sqlite3.DatabaseError as exc:
            self.schliessen()
            raise PufferFehler(f"Der Puffer {pfad} ist beschädigt ({exc}). Datei umbenennen und neu starten; "
                               "schon gesendete Stunden bleiben im Baukasten erhalten.") from None

    def schliessen(self):
        if self.db is not None:
            self.db.close()
            self.db = None

    # ------------------------------------------------------------ aufnehmen

    def position(self, quelle):
        zeile = self.db.execute("SELECT wert FROM positionen WHERE quelle = ?", (quelle,)).fetchone()
        return json.loads(zeile[0]) if zeile else None

    def aufnehmen(self, pakete, jetzt=None):
        """Speichert Pakete in einer Transaktion."""
        jetzt = time.time() if jetzt is None else jetzt
        self.db.execute("BEGIN IMMEDIATE")
        try:
            grenzen = dict(self.db.execute("SELECT anlage, grenze FROM anlagen"))
            for paket in pakete:
                self._paket(paket, grenzen, jetzt)
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def _paket(self, paket, grenzen, jetzt):
        eigene = [s for s in self.signale.values() if s.quelle == paket.quelle]
        if paket.unterbrochen:
            self._unterbrochen([s for s in eigene if s.art == ZUSTAND])
        neu_ab = {}
        for wert in paket.werte:
            signal = self.signale.get(wert.signal)
            if signal is None:
                continue
            if wert.zeit > jetzt + MAX_VORAUS or wert.zeit < (grenzen.get(signal.anlage) or 0):
                self._verwerfe(wert, "liegt in der Zukunft" if wert.zeit > jetzt else "kommt zu spät")
                continue
            self._punkt(signal, wert)
            stunde = zaehlstunde(wert.zeit, self.zone) if signal.art == ZAEHLER else stundenbeginn(wert.zeit, self.zone)
            neu_ab[signal.anlage] = min(stunde, neu_ab.get(signal.anlage, stunde))
        if paket.stand is not None and paket.stand <= jetzt + MAX_VORAUS:
            for signal in eigene:
                self._stand(signal, paket.stand, neu_ab)
        for anlage, ab in neu_ab.items():
            self.db.execute(
                "INSERT INTO anlagen (anlage, neu_ab) VALUES (?, ?) ON CONFLICT (anlage) DO UPDATE SET "
                "neu_ab = min(coalesce(neu_ab, excluded.neu_ab), excluded.neu_ab)", (anlage, ab))
        if paket.position is not None:
            self.db.execute("INSERT OR REPLACE INTO positionen VALUES (?, ?)", (paket.quelle, json.dumps(paket.position)))

    def _verwerfe(self, wert, grund):
        self.verworfen += 1
        if self.verworfen <= 10 or self.verworfen % 1000 == 0:
            log.warning("Messwert von %s %s und wird verworfen (bisher %d).", wert.signal, grund, self.verworfen)

    def _letzte(self, signal, anzahl=2):
        return self.db.execute("SELECT zeit, wert FROM punkte WHERE signal = ? ORDER BY zeit DESC LIMIT ?",
                               (signal, anzahl)).fetchall()

    def _punkt(self, signal, wert):
        """Speichert einen Punkt. Zwischenpunkte derselben Minute, die nichts am Ergebnis ändern, fallen
        weg: So bleiben auch bei zehn Werten je Sekunde nur etwa zwei Punkte je Minute und Signal."""
        if signal.art != MENGE:
            letzte = self._letzte(signal.name)
            if letzte and wert.zeit > letzte[0][0]:
                self._melde_ruecksprung(signal, letzte[0][1], wert)
                if len(letzte) == 2 and self._entbehrlich(signal, letzte[1], letzte[0], wert):
                    self.db.execute("DELETE FROM punkte WHERE signal = ? AND zeit = ?", (signal.name, letzte[0][0]))
        # Gleiche Zeit noch einmal: dieselbe Nachricht (MQTT stellt mehrfach zu, SQL liest erneut).
        self.db.execute("INSERT OR REPLACE INTO punkte VALUES (?, ?, ?, ?)",
                        (signal.name, wert.zeit, wert.kennung if signal.art == MENGE else "", wert.wert))
        self.db.execute(
            "INSERT INTO signale VALUES (?, ?, ?) ON CONFLICT (signal) DO UPDATE SET "
            "erster = min(coalesce(erster, excluded.erster), excluded.erster), stand = max(stand, excluded.stand)",
            (signal.name, wert.zeit, wert.zeit))

    @staticmethod
    def _entbehrlich(signal, vorletzter, letzter, wert):
        minute = (wert.zeit - 0.001) // 60
        if (vorletzter[0] - 0.001) // 60 != minute or (letzter[0] - 0.001) // 60 != minute:
            return False
        if signal.art == ZUSTAND:
            return vorletzter[1] == letzter[1] == wert.wert
        return vorletzter[1] <= letzter[1] <= wert.wert

    @staticmethod
    def _melde_ruecksprung(signal, alt, wert):
        if signal.art != ZAEHLER:
            return
        _zuwachs, art = differenz(alt, wert.wert, signal.ueberlauf)
        if art != "normal":
            log.info("Zähler %s springt von %g auf %g: gewertet als %s.", signal.name, alt, wert.wert,
                     {"ueberlauf": "Überlauf", "ruecksetzung": "Rücksetzung auf 0", "korrektur": "Korrektur"}[art])

    def _stand(self, signal, stand, neu_ab):
        zeile = self.db.execute("SELECT stand FROM signale WHERE signal = ?", (signal.name,)).fetchone()
        if zeile is None or stand <= zeile[0]:
            return
        self.db.execute("UPDATE signale SET stand = ? WHERE signal = ?", (stand, signal.name))
        if signal.art == ZUSTAND:  # der Zustand gilt jetzt länger: ab dem alten Stand neu rechnen
            stunde = stundenbeginn(zeile[0], self.zone)
            neu_ab[signal.anlage] = min(stunde, neu_ab.get(signal.anlage, stunde))

    def _unterbrochen(self, signale):
        """Nach Neustart oder Verbindungsabbruch: ab dem letzten Lebenszeichen ist der Zustand unbekannt."""
        for signal in signale:
            letzte = self._letzte(signal.name, 1)
            zeile = self.db.execute("SELECT stand FROM signale WHERE signal = ?", (signal.name,)).fetchone()
            if letzte and letzte[0][1] is not None:
                zeit = max(zeile[0], letzte[0][0]) + 0.001
                self.db.execute("INSERT OR REPLACE INTO punkte VALUES (?, ?, '', NULL)", (signal.name, zeit))

    # ------------------------------------------------------------ rechnen

    def rechnen(self):
        """Rechnet alle betroffenen Stunden neu und merkt geänderte zum Senden vor. Gibt ihre Anzahl zurück."""
        geaendert = 0
        offen = self.db.execute("SELECT anlage, grenze, neu_ab FROM anlagen WHERE neu_ab IS NOT NULL").fetchall()
        for anlage, grenze, neu_ab in offen:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                geaendert += self._rechne_anlage(anlage, grenze, max(neu_ab, grenze or 0))
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
        return geaendert

    def _lade(self, einstellung, ab):
        """Punkte ab ``ab`` und zwei davor: Startwert für Zähler, laufender Zustand für Störungen."""
        davor = self.db.execute("SELECT zeit, wert FROM punkte WHERE signal = ? AND zeit < ? ORDER BY zeit DESC LIMIT 2",
                                (einstellung.name, ab)).fetchall() if einstellung.art != MENGE else []
        punkte = davor[::-1] + self.db.execute(
            "SELECT zeit, wert FROM punkte WHERE signal = ? AND zeit >= ? ORDER BY zeit", (einstellung.name, ab)).fetchall()
        stand = self.db.execute("SELECT stand FROM signale WHERE signal = ?", (einstellung.name,)).fetchone()
        return Signal(einstellung.groesse, einstellung.art, punkte, stand[0] if stand else 0,
                      einstellung.ueberlauf, einstellung.gueltig)

    def _rechne_anlage(self, anlage, grenze, ab):
        eigene = [s for s in self.signale.values() if s.anlage == anlage]
        zeilen = verdichte(anlage, [self._lade(s, ab) for s in eigene], ab, self.zone)
        platz = ",".join("?" * len(eigene))
        namen = [s.name for s in eigene]
        erste = [z for (z,) in self.db.execute(f"SELECT erster FROM signale WHERE signal IN ({platz})", namen)]
        geaendert = 0
        for beginn, zeile in zeilen.items():
            teilweise = any(beginn < z < beginn + STUNDE for z in erste if z is not None)
            geaendert += self._stunde(anlage, beginn, zeile, teilweise)
        # Was älter ist als der Nachlauf, ist abgeschlossen: Punkte löschen, die letzten zwei als Anker behalten.
        stand = self.db.execute(f"SELECT max(stand) FROM signale WHERE signal IN ({platz})", namen).fetchone()[0]
        neu = max(stundenbeginn(stand, self.zone) - self.nachlauf, grenze or 0) if stand is not None else grenze
        self.db.execute("UPDATE anlagen SET neu_ab = NULL, grenze = ? WHERE anlage = ?", (neu, anlage))
        for name in namen:
            self.db.execute("DELETE FROM punkte WHERE signal = ? AND zeit < ? AND zeit NOT IN "
                            "(SELECT zeit FROM punkte WHERE signal = ? AND zeit < ? ORDER BY zeit DESC LIMIT 2)",
                            (name, neu, name, neu))
        self.db.execute("DELETE FROM stunden WHERE anlage = ? AND beginn < ? AND gesendet = inhalt",
                        (anlage, neu - AUFBEWAHREN))
        return geaendert

    def _stunde(self, anlage, beginn, zeile, teilweise):
        alt = self.db.execute("SELECT inhalt, boden FROM stunden WHERE schluessel = ?", (zeile["schluessel"],)).fetchone()
        if alt and alt[1]:
            zeile = mit_boden(zeile, json.loads(alt[1]))
        inhalt = json.dumps(zeile, ensure_ascii=False, sort_keys=True)
        if alt and alt[0] == inhalt:
            return 0
        self.db.execute(
            "INSERT INTO stunden (schluessel, anlage, beginn, inhalt, teilweise) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT (schluessel) DO UPDATE SET inhalt = excluded.inhalt, gesperrt_bis = 0",
            (zeile["schluessel"], anlage, beginn, inhalt, int(teilweise)))
        return 1

    # ------------------------------------------------------------ senden

    def offene(self, jetzt=None, grenze=100):
        """Stunden, deren neuester Stand noch nicht im Baukasten ist, älteste zuerst."""
        jetzt = time.time() if jetzt is None else jetzt
        return [Zeile(k, json.loads(i), s, bool(t), json.loads(b) if b else None) for k, i, s, t, b in self.db.execute(
            "SELECT schluessel, inhalt, satz_id, teilweise, boden FROM stunden "
            "WHERE gesendet IS NOT inhalt AND gesperrt_bis <= ? ORDER BY beginn, schluessel LIMIT ?", (jetzt, grenze))]

    def anzahl_offen(self):
        return self.db.execute("SELECT count(*) FROM stunden WHERE gesendet IS NOT inhalt").fetchone()[0]

    def uebernimm_boden(self, zeile, vorhanden):
        """Der Baukasten kennt diese Stunde schon, der Puffer aber nur einen Teil davon (Puffer verloren):
        Die gemeldeten Werte sind die Untergrenze, damit ein Neuanfang nichts kleiner macht."""
        boden = {k: vorhanden.get(k) for k in (*MENGENFELDER, "stoercode")}
        inhalt = mit_boden(zeile.inhalt, boden)
        self.db.execute("UPDATE stunden SET boden = ?, inhalt = ? WHERE schluessel = ?",
                        (json.dumps(boden), json.dumps(inhalt, ensure_ascii=False, sort_keys=True), zeile.schluessel))
        return Zeile(zeile.schluessel, inhalt, zeile.satz_id, zeile.teilweise, boden)

    def gesendet(self, zeile, satz_id):
        self.db.execute("UPDATE stunden SET gesendet = ?, satz_id = ?, fehler = NULL WHERE schluessel = ?",
                        (json.dumps(zeile.inhalt, ensure_ascii=False, sort_keys=True), satz_id, zeile.schluessel))

    def vergiss_satz(self, zeile):
        self.db.execute("UPDATE stunden SET satz_id = NULL WHERE schluessel = ?", (zeile.schluessel,))

    def abgelehnt(self, zeile, fehler, bis):
        """Der Baukasten lehnt genau diese Zeile ab: später erneut, ohne die anderen aufzuhalten."""
        self.db.execute("UPDATE stunden SET fehler = ?, gesperrt_bis = ? WHERE schluessel = ?",
                        (str(fehler)[:500], bis, zeile.schluessel))


def mit_boden(zeile, boden):
    """Größerer Wert je Menge; der Störcode kommt von der Seite mit dem längeren Stillstand."""
    neu = dict(zeile)
    for feld in MENGENFELDER:
        werte = [w for w in (zeile.get(feld), boden.get(feld)) if w is not None]
        neu[feld] = max(werte) if werte else None
    if (boden.get("stillstand_min") or 0) > (zeile.get("stillstand_min") or 0) and boden.get("stoercode"):
        neu["stoercode"] = boden["stoercode"]
    return neu
