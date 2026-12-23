"""Treiber „mesdemo“: erfundene, reproduzierbare MES-Daten als Live-Datenquelle zum Vorführen.

    DATASOURCE_MES=mesdemo://?teile=500&seed=1&stand=2026-12-01

Drei Tabellen für die Rückverfolgbarkeit: ``teile``, ``prozesse`` (Verschraubung, Endprüfung) und
``chargen`` (welche Charge steckt in welchem Teil). Eine Schrauben-Charge fällt auf: Mit ihr sind mehr
Verschraubungen n.i.O. Gleiche Adresse, gleiche Daten; nichts davon ist echt."""
import random
import sqlite3
import time
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlencode, urlsplit

from builder.sdk import DataSourceDriver

SCHEMA = """
CREATE TABLE teile (teil_id TEXT PRIMARY KEY, sachnummer TEXT, linie TEXT, gefertigt_am TEXT, ergebnis TEXT);
CREATE TABLE prozesse (teil_id TEXT, schritt TEXT, station TEXT, zeit TEXT, messgroesse TEXT, wert REAL,
                       einheit TEXT, untergrenze REAL, obergrenze REAL, ergebnis TEXT);
CREATE TABLE chargen (teil_id TEXT, komponente TEXT, charge TEXT, lieferant TEXT);
CREATE INDEX prozesse_teil ON prozesse (teil_id);
CREATE INDEX chargen_charge ON chargen (charge);
CREATE INDEX chargen_teil ON chargen (teil_id);
"""
KOMPONENTEN = (("Gehäuse", "GH", "Lieferant A", 120), ("Schraubensatz", "SR", "Lieferant B", 80),
               ("Dichtring", "DR", "Lieferant C", 200))
MAX_TEILE = 5000
STANDARD = {"teile": 500, "seed": 1, "stand": "2026-12-01"}


def erzeuge(conn, teile, seed, stand):
    """``teile`` Teile im Abstand von 45 s; das letzte entsteht kurz vor ``stand`` 14 Uhr."""
    zufall = random.Random(f"mesdemo|{seed}")
    beginn = stand + timedelta(hours=14) - timedelta(seconds=45 * teile)
    auffaellig = max(teile // KOMPONENTEN[1][3] // 2, 0)  # Nummer der auffälligen Schrauben-Charge
    alle_teile, prozesse, chargen = [], [], []
    for i in range(teile):
        teil, zeit = f"LG{stand:%y%m%d}-{i + 1:05d}", beginn + timedelta(seconds=45 * i)
        moment = zufall.gauss(48, 0.8) - (2.6 if i // KOMPONENTEN[1][3] == auffaellig else 0)
        reibung = zufall.gauss(1.8, 0.12)
        ergebnisse = []
        for schritt, station, versatz, groesse, wert, einheit, unten, oben in (
                ("Verschraubung", "ST30", 0, "Drehmoment", moment, "Nm", 45.0, 51.0),
                ("Endprüfung", "ST90", 180, "Reibmoment", reibung, "Nm", 1.4, 2.2)):
            ok = "i.O." if unten <= round(wert, 2) <= oben else "n.i.O."
            ergebnisse.append(ok)
            prozesse.append((teil, schritt, station, f"{zeit + timedelta(seconds=versatz):%Y-%m-%d %H:%M:%S}", groesse,
                             round(wert, 2), einheit, unten, oben, ok))
        alle_teile.append((teil, f"4711.{100 + i % 2}", f"L{1 + i % 2}", f"{zeit:%Y-%m-%d %H:%M:%S}",
                           "n.i.O." if "n.i.O." in ergebnisse else "i.O."))
        chargen += [(teil, name, f"{kurz}-{seed:02d}{i // je + 1:04d}", lieferant)
                    for name, kurz, lieferant, je in KOMPONENTEN]
    conn.executescript(SCHEMA)
    conn.executemany("INSERT INTO teile VALUES (?, ?, ?, ?, ?)", alle_teile)
    conn.executemany("INSERT INTO prozesse VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", prozesse)
    conn.executemany("INSERT INTO chargen VALUES (?, ?, ?, ?)", chargen)
    conn.commit()


class MesDemoDriver(DataSourceDriver):
    schemes = ("mesdemo",)
    label = "MES-Demo (erfundene Daten)"
    paramstyle = "qmark"
    settings_schema = {
        "teile": {"type": "integer", "title": "Anzahl Teile", "help": f"Standard 500, höchstens {MAX_TEILE}"},
        "seed": {"type": "integer", "title": "Startwert", "help": "Gleiche Zahl, gleiche Daten (Standard 1)"},
        "stand": {"type": "string", "title": "Letzter Fertigungstag", "help": "JJJJ-MM-TT, Standard 2026-12-01"},
    }

    def build_url(self, settings):
        werte = {k: settings[k] for k in self.settings_schema if settings.get(k) not in (None, "")}
        return "mesdemo://?" + urlencode(werte)

    def connect(self, url, timeout):
        werte = {**STANDARD, **{k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}}
        try:
            teile, seed = int(werte["teile"]), int(werte["seed"])
            stand = datetime.strptime(str(werte["stand"]), "%Y-%m-%d")
        except ValueError:
            raise ValueError("mesdemo: teile und seed sind ganze Zahlen, stand ist JJJJ-MM-TT") from None
        if not 1 <= teile <= MAX_TEILE:
            raise ValueError(f"mesdemo: teile muss zwischen 1 und {MAX_TEILE} liegen")
        conn = sqlite3.connect(":memory:")
        erzeuge(conn, teile, seed, stand)
        conn.execute("PRAGMA query_only = ON")
        deadline = time.monotonic() + timeout
        conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
        return conn

    def hosts(self, url):
        return []
