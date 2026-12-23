"""SQL-Abfrage und CSV-Datei: die einfachsten MES-Quellen. Jede Zeile hat eine Zeit und Werte in Spalten.

SQL liest nur (SELECT, Nur-Lese-Verbindung) und merkt sich, bis wohin gelesen ist."""
import csv
import hashlib
import json
import re
import sqlite3
import time
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from ..konfig import GEHEIMNISSE
from ..verdichten import MENGE
from . import Quelle, lies_zeit, paket_fehlt

BLOCK = 2000
GLEICHE_ZEILEN = 20_000   # so viele verschiedene Zeilen je Datei merken, um gleiche zu nummerieren
GLEICHE_DATEIEN = 4       # für so viele Dateien im Speicher; andere werden bei Bedarf neu durchgezählt


class Zeilenquelle(Quelle):
    signal_felder = {"spalte": True, "wo_wert": False}
    kann_einmal = True
    geordnet = True  # Zeilen kommen in der Reihenfolge, in der sie entstanden sind

    def einstellen(self, a):
        self.spalte_zeit = a.text("spalte_zeit", "zeit")
        self.spalte_anlage = a.text("spalte_anlage")
        self.alle = a.zahl("alle_s", 60, 1, 86400)
        for signal in self.signale:
            if signal.wo["wo_wert"] and not self.spalte_anlage:
                raise a.fehler("wo_wert braucht spalte_anlage (Spalte, in der der Name der Anlage steht).")
        self.letzte_zeit = None
        start = a.text("start")
        try:
            # Ohne „start“ höchstens einen Tag zurück; der Startpunkt bleibt nach einem Neustart gleich.
            self.start = lies_zeit(start, self.zone) if start else (self.position or {}).get("start") or time.time() - 86400
        except ValueError as exc:
            raise a.fehler(f"start: {exc}") from None

    def zeit(self, roh):
        """Zeit einer Zeile. In der doppelten Stunde im Herbst ist eine Ortszeit ohne Zone zweideutig:
        Geht die Uhr in der Lesereihenfolge zurück, ist es die zweite. Ohne sichere Reihenfolge None."""
        erste = lies_zeit(roh, self.zone)
        if isinstance(roh, str) and not re.fullmatch(r"[\d.]+", roh.strip()):
            roh = datetime.fromisoformat(roh.strip())
        if not isinstance(roh, datetime) or roh.tzinfo:
            return erste
        zweite = roh.replace(tzinfo=self.zone, fold=1).timestamp()
        if zweite <= erste:  # eindeutig (oder die im Frühjahr ausgelassene Stunde)
            return erste
        if not self.geordnet:
            return None
        zeit = zweite if self.letzte_zeit is not None and erste < self.letzte_zeit else erste
        self.letzte_zeit = zeit
        return zeit

    def werte_der_zeile(self, zeile, kennung):
        try:
            zeit = self.zeit(zeile.get(self.spalte_zeit))
        except ValueError as exc:
            self.log.warning("Zeile übersprungen: %s", exc)
            return []
        if zeit is None or zeit < self.start:
            return []
        anlage = str(zeile.get(self.spalte_anlage) or "").strip() if self.spalte_anlage else ""
        werte = []
        for signal in self.signale:
            if self.spalte_anlage and anlage != (signal.wo["wo_wert"] or signal.anlage):
                continue
            if signal.wo["spalte"] not in zeile:
                self.log.warning("Spalte „%s“ fehlt in der Quelle.", signal.wo["spalte"])
                continue
            roh = zeile[signal.wo["spalte"]]
            if signal.art in ("zaehler", MENGE) and (roh is None or roh == ""):
                continue  # nicht gemeldet
            werte.append(self.messwert(signal, zeit, float(roh) if isinstance(roh, Decimal) else roh, kennung))
        return [w for w in werte if w]

    def laufen(self):
        while not self.halt.is_set():
            self.lesen()
            if self.einmal or self.halt.wait(self.alle):
                return

    def lesen(self):
        raise NotImplementedError


class CsvQuelle(Zeilenquelle):
    """Eine wachsende Datei oder mehrere (Muster mit *). Gelesen werden nur vollständige Zeilen."""

    def einstellen(self, a):
        super().einstellen(a)
        self.datei = a.pfad("datei", pflicht=True)
        self.trennzeichen = a.text("trennzeichen", ";")
        self.zeichensatz = a.text("zeichensatz", "utf-8-sig")
        if len(self.trennzeichen) != 1:
            raise a.fehler("trennzeichen ist genau ein Zeichen, z. B. \";\".")
        try:
            "".encode(self.zeichensatz)
        except LookupError:
            raise a.fehler(f"zeichensatz „{self.zeichensatz}“ gibt es nicht.") from None
        self.dateien = dict((self.position or {}).get("dateien", {}))
        self.gleiche = {}  # Datei -> {Kennung der Zeile: wie oft bisher}
        self.nummeriert = any(s.art == MENGE for s in self.signale)

    def lesen(self):
        dateien = sorted(self.datei.parent.glob(self.datei.name))
        if not dateien:
            self.log.warning("Keine Datei gefunden: %s", self.datei)
        for datei in dateien:
            self._datei(datei)

    def _kennung(self, datei, zeile):
        """Kennung aus Inhalt und laufender Nummer unter gleichen Zeilen der Datei: Zwei gleiche Buchungen in
        derselben Minute zählen beide, und wird die Datei erneut gelesen, zählt keine doppelt. Die Nummer hängt
        nur an den Zeilen davor; so ergibt sie sich nach einem Neustart genauso."""
        inhalt = hashlib.sha256(zeile.strip()).hexdigest()[:16]
        if not self.nummeriert:
            return inhalt
        gezaehlt = self.gleiche[datei.name]
        nummer = gezaehlt[inhalt] = gezaehlt.pop(inhalt, 0) + 1
        if len(gezaehlt) > GLEICHE_ZEILEN:
            del gezaehlt[next(iter(gezaehlt))]  # die am längsten nicht mehr gesehene
        return inhalt if nummer == 1 else f"{inhalt}-{nummer}"

    def _zaehle_bis(self, datei, anfang, stand):
        """Nach einem Neustart: die schon gelesenen Zeilen durchzählen, ohne sie zu liefern."""
        self.gleiche[datei.name] = {}
        with open(datei, "rb") as f:
            f.seek(anfang)
            while f.tell() < stand and (zeile := f.readline()):
                self._kennung(datei, zeile)
        while len(self.gleiche) > GLEICHE_DATEIEN:
            del self.gleiche[next(iter(self.gleiche))]

    def _datei(self, datei):
        stand = self.dateien.get(datei.name, 0)
        with open(datei, "rb") as f:
            kopf = f.readline()
            if not kopf.endswith(b"\n"):
                return
            if datei.stat().st_size < stand:
                self.log.info("%s ist kürzer als zuvor und wird neu gelesen.", datei.name)
                stand = 0
                self.gleiche.pop(datei.name, None)
            anfang = f.tell()
            spalten = [s.strip() for s in next(csv.reader([kopf.decode(self.zeichensatz)], delimiter=self.trennzeichen), [])]
            stand = max(stand, f.tell())
            f.seek(stand)
            while not self.halt.is_set():
                roh = []
                while len(roh) < BLOCK and (zeile := f.readline()).endswith(b"\n"):
                    roh.append(zeile)
                if not roh:
                    return
                if self.nummeriert and datei.name not in self.gleiche:
                    self._zaehle_bis(datei, anfang, stand)
                werte = []
                for zeile in roh:
                    kennung = self._kennung(datei, zeile)
                    felder = next(csv.reader([zeile.decode(self.zeichensatz, errors="replace")], delimiter=self.trennzeichen), [])
                    if any(felder):
                        werte += self.werte_der_zeile(dict(zip(spalten, felder)), kennung)
                stand += sum(map(len, roh))
                self.dateien[datei.name] = stand
                self.liefern(werte, stand=max((w.zeit for w in werte), default=None),
                             position={"start": self.start, "dateien": dict(self.dateien)})


class SqlQuelle(Zeilenquelle):
    """``abfrage`` mit ``:seit``, aufsteigend sortiert nach ``spalte_id`` oder ``spalte_zeit``."""

    def einstellen(self, a):
        super().einstellen(a)
        self.url = a.geheimnis("url") if "url" not in a.werte else a.text("url")
        if not self.url:
            raise a.fehler("url_env, url_datei oder (ohne Passwort) url fehlt.")
        teile = urlsplit(self.url)
        if "url" in a.werte and teile.password:
            raise a.fehler("„url“ enthält ein Passwort. Nimm url_env oder url_datei.")
        if teile.password:
            GEHEIMNISSE.update({teile.password, unquote(teile.password)})
        if teile.scheme not in VERBINDER:
            raise a.fehler(f"url muss mit {', '.join(f'{s}://' for s in VERBINDER)} beginnen.")
        self.verbinder = VERBINDER[teile.scheme]
        self.verbinder(self.url, nur_pruefen=True, ordner=a.ordner)
        self.ordner = a.ordner
        self.abfrage = a.text("abfrage", pflicht=True).strip().rstrip(";")
        if not re.match(r"(?is)^(select|with)\b", self.abfrage) or ";" in self.abfrage:
            raise a.fehler("abfrage muss eine einzelne lesende Abfrage sein (SELECT oder WITH).")
        if self.abfrage.count(":seit") != 1:
            raise a.fehler("abfrage braucht genau einmal „:seit“, z. B. WHERE id > :seit ORDER BY id.")
        self.spalte_id = a.text("spalte_id")
        self.geordnet = bool(self.spalte_id)
        if not self.spalte_id and any(s.art == MENGE for s in self.signale):
            raise a.fehler("Mengen brauchen spalte_id (fortlaufende Nummer): Zwei Buchungen zur selben Zeit "
                           "wären sonst nicht zu unterscheiden.")
        self.seit = (self.position or {}).get("seit")

    def _seit(self):
        if self.seit is None:
            if self.spalte_id:
                return 0
            # eine Sekunde davor, weil die Abfrage „größer als“ fragt
            return (datetime.fromtimestamp(self.start, self.zone) - timedelta(seconds=1)).strftime("%Y-%m-%d %H:%M:%S")
        art, wert = self.seit
        return datetime.fromisoformat(wert) if art == "zeit" else wert

    def lesen(self):
        verbindung, platzhalter = self.verbinder(self.url, ordner=self.ordner)
        try:
            abfrage = self.abfrage.replace("%", "%%") if platzhalter == "%s" else self.abfrage
            abfrage = abfrage.replace(":seit", platzhalter)
            while not self.halt.is_set():
                cursor = verbindung.cursor()
                cursor.execute(abfrage, (self._seit(),))
                spalten = [d[0] for d in cursor.description]
                zeilen = cursor.fetchmany(BLOCK)
                cursor.close()
                marke = self.spalte_id or self.spalte_zeit
                if marke not in spalten:
                    raise ValueError(f"Die Abfrage liefert keine Spalte „{marke}“.")
                if not zeilen:
                    return
                vorher = self.seit
                self._liefere([dict(zip(spalten, z)) for z in zeilen], marke, voll=len(zeilen) == BLOCK)
                if self.seit == vorher:  # die Abfrage beachtet :seit nicht richtig, z. B. >= statt >
                    self.log.error("Die Abfrage liefert nach „:seit“ wieder dieselben Zeilen. Bitte „> :seit“ verwenden.")
                    return
        finally:
            verbindung.close()

    def _liefere(self, zeilen, marke, voll):
        if voll and not self.spalte_id:
            # Zeilen mit derselben Zeit nicht zwischen zwei Blöcken zerreißen, sonst fehlt der zweite Teil.
            ohne_letzte = [z for z in zeilen if z[marke] != zeilen[-1][marke]]
            zeilen = ohne_letzte or zeilen
        werte = []
        for zeile in zeilen:
            werte += self.werte_der_zeile(zeile, str(zeile.get(self.spalte_id, "")))
        letzte = zeilen[-1][marke]
        if isinstance(letzte, datetime):
            self.seit = ["zeit", letzte.isoformat()]
        else:
            json.dumps(letzte)  # nur einfache Werte taugen als Leseposition
            self.seit = ["wert", letzte]
        self.liefern(werte, stand=max((w.zeit for w in werte), default=None),
                     position={"start": self.start, "seit": self.seit})


def _sqlite(url, nur_pruefen=False, ordner=Path(".")):
    if nur_pruefen:
        return None
    pfad = unquote(url.split("sqlite:///", 1)[1]) if "sqlite:///" in url else ""
    pfad = (Path(ordner) / pfad).resolve()
    return sqlite3.connect(f"{pfad.as_uri()}?mode=ro", uri=True, timeout=10), "?"


def _postgres(url, nur_pruefen=False, ordner=None):
    try:
        import psycopg
    except ImportError:
        raise paket_fehlt("psycopg", "postgres", "sql (PostgreSQL)") from None
    if nur_pruefen:
        return None
    verbindung = psycopg.connect(url, connect_timeout=10, options="-c statement_timeout=60000")
    verbindung.read_only = True
    return verbindung, "%s"


def _sqlserver(url, nur_pruefen=False, ordner=None):
    try:
        import pyodbc
    except ImportError:
        raise paket_fehlt("pyodbc", "sqlserver", "sql (SQL Server)") from None
    if nur_pruefen:
        return None
    teile = urlsplit(url)
    treiber = parse_qs(teile.query).get("driver", ["ODBC Driver 18 for SQL Server"])[0]

    def sicher(wert):  # „}“ verdoppeln: sonst ließen sich weitere Angaben einschleusen
        return "{" + unquote(wert or "").replace("}", "}}") + "}"

    verbindung = pyodbc.connect(
        f"DRIVER={sicher(treiber)};SERVER={teile.hostname},{teile.port or 1433};DATABASE={sicher(teile.path.lstrip('/'))};"
        f"UID={sicher(teile.username)};PWD={sicher(teile.password)};Encrypt=yes;TrustServerCertificate=no;"
        "ApplicationIntent=ReadOnly", timeout=10, readonly=True)
    verbindung.timeout = 60
    return verbindung, "?"


VERBINDER = {"sqlite": _sqlite, "postgresql": _postgres, "mssql": _sqlserver}
