"""Simulator: eine Linie mit Takt, Ausschuss, Störungen und Pausen. Gleicher Seed, gleiche Werte.

Zum Vorführen und für Tests. Läuft ab ``start`` im Zeitraffer (``tempo`` 0 = so schnell es geht) bis
zur Gegenwart oder ``ende`` und danach in Echtzeit weiter."""
import random
import re
from datetime import datetime, timedelta

from . import Quelle, jetzt, lies_zeit

CODES = ("E101 Teil klemmt", "E204 Schrauber n.i.O.", "E310 Material fehlt", "E402 Sensor", "E550 Not-Halt")
SCHRITT = 10  # Sekunden zwischen zwei Abtastungen


def _pausen(texte, a):
    ergebnis = []
    for text in texte:
        treffer = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)", text)
        if not treffer:
            raise a.fehler(f"Pause „{text}“: erwartet wird z. B. \"09:00-09:15\".")
        h1, m1, h2, m2 = map(int, treffer.groups())
        ergebnis.append((h1 * 60 + m1, h2 * 60 + m2))
    return ergebnis


def linie(anlage, start, e, pause):
    """Endlose Folge (zeit, {groesse: wert}) einer Anlage, nur abhängig von Seed, Start und Einstellungen."""
    zufall = random.Random(f"{e['seed']}|{anlage}")
    gut = schlecht = 0
    gesamt = zufall.randrange(100_000, 900_000)
    code, stoerung_bis, rest, zeit = "", 0, 0.0, start
    while True:
        yield zeit, {"gutteile": gut, "schlechtteile": schlecht, "zaehler": gesamt,
                     "stoercode": code, "betrieb": int(not code and not pause(zeit))}
        zeit += SCHRITT
        if code and zeit >= stoerung_bis:
            code = ""
        if pause(zeit) or code:
            continue
        if e["stoerung_alle_min"] and zufall.random() < SCHRITT / (e["stoerung_alle_min"] * 60):
            code = zufall.choice(CODES)
            stoerung_bis = zeit + max(SCHRITT, zufall.expovariate(1 / (e["stoerung_dauer_min"] * 60)))
            continue
        rest += SCHRITT / e["takt_s"] * zufall.uniform(0.9, 1.1)
        while rest >= 1:
            rest -= 1
            gesamt += 1
            if zufall.random() * 100 < e["ausschuss_prozent"]:
                schlecht += 1
            else:
                gut += 1


class Simulator(Quelle):
    erzeugt_signale = True
    kann_einmal = True

    def einstellen(self, a):
        a.liste("anlagen")
        self.anlagen = list(dict.fromkeys(s.anlage for s in self.signale))
        self.e = {"seed": a.zahl("seed", 1), "takt_s": a.zahl("takt_s", 20, 0.5, 86400),
                  "ausschuss_prozent": a.zahl("ausschuss_prozent", 2, 0, 100),
                  "stoerung_alle_min": a.zahl("stoerung_alle_min", 90, 0),
                  "stoerung_dauer_min": a.zahl("stoerung_dauer_min", 6, 0.1)}
        pausen = _pausen(a.liste("pausen"), a)

        def pause(zeit):
            if not pausen:
                return False
            ortszeit = datetime.fromtimestamp(zeit, self.zone)
            minute = ortszeit.hour * 60 + ortszeit.minute
            return any(von <= minute < bis if von < bis else minute >= von or minute < bis for von, bis in pausen)

        self.pause = pause
        self.tempo = a.zahl("tempo", 0, 0, 100_000)
        zeiten = {}
        for name in ("start", "ende"):
            try:
                zeiten[name] = lies_zeit(a.text(name), self.zone) if a.text(name) else None
            except ValueError as exc:
                raise a.fehler(f"{name}: {exc}") from None
        self.ende = zeiten["ende"]
        tagesbeginn = datetime.now(self.zone).replace(hour=0, minute=0, second=0, microsecond=0)
        # Ohne „start“ beginnt der Simulator gestern um 0 Uhr und merkt sich das für den Neustart.
        self.start = zeiten["start"] or (self.position or {}).get("start") or (tagesbeginn - timedelta(days=1)).timestamp()

    def laufen(self):
        gelesen = (self.position or {}).get("bis", 0)
        linien = {anlage: linie(anlage, self.start, self.e, self.pause) for anlage in self.anlagen}
        namen = {(s.anlage, s.groesse): s for s in self.signale}
        werte = []
        while not self.halt.is_set():
            punkte = {anlage: next(folge) for anlage, folge in linien.items()}
            zeit = next(iter(punkte.values()))[0]
            fertig = (self.ende is not None and zeit > self.ende) or (self.einmal and zeit > jetzt())
            warten = max(zeit - jetzt(), SCHRITT / self.tempo if self.tempo and zeit > gelesen else 0)
            if werte and (fertig or warten > 0 or len(werte) >= 5000):
                self.liefern(werte, stand=gelesen, position={"start": self.start, "bis": gelesen})
                werte = []
            if fertig:
                return
            if warten > 0 and self.halt.wait(warten):
                return
            if zeit > gelesen:  # nach einem Neustart bis zur letzten Position vorspulen
                werte += [self.messwert(namen[anlage, g], zeit, w) for anlage, (_z, je) in punkte.items() for g, w in je.items()]
                gelesen = zeit
