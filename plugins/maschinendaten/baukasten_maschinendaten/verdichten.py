"""Verdichten: aus einzelnen Messpunkten Stundenwerte rechnen. Reine Funktionen ohne Ein-/Ausgabe.

Regeln (ausführlich in README.md, „So wird gerechnet“):

- **Zähler** sind monoton; gezählt wird die Differenz zum vorigen Punkt. Sie gehört in die Stunde
  des *späteren* Punktes, ein Punkt genau zur vollen Stunde noch in die Stunde davor. Dadurch
  geht über Lücken und Stundengrenzen kein Teil verloren und keines zählt doppelt.
- **Der erste Punkt** eines Zählers ist nur der Startwert: Was vorher war, ist unbekannt.
- **Zustände** (Störcode, Betrieb) gelten bis zum nächsten Punkt und werden an Stundengrenzen geteilt.
  ``None`` heißt „unbekannt“ (Verbindung war weg) und zählt nicht als Stillstand.
- **Doppelte Stunde im Herbst:** zwei Zeilen, Schlüssel ``…|02`` und ``…|02B``.
"""
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache

STUNDE = 3600
# Fällt ein Zähler auf mehr als diesen Anteil des alten Werts, ist es eine Korrektur, kein Neubeginn bei 0.
KORREKTUR_ANTEIL = 0.5
# Überlauf nur, wenn der alte Wert nahe am Höchstwert und der neue nahe an 0 liegt.
UEBERLAUF_RAND = 0.1

ZAEHLER, MENGE, ZUSTAND = "zaehler", "menge", "zustand"
GROESSEN = ("gutteile", "schlechtteile", "zaehler", "stoercode", "betrieb")
ZUSTAENDE = ("stoercode", "betrieb")


@lru_cache(maxsize=65536)
def _stundenbeginn(viertel, zone):
    ortszeit = datetime.fromtimestamp(viertel * 900, zone)
    return int(ortszeit.replace(minute=0, second=0, microsecond=0).timestamp())  # fold bleibt erhalten


def stundenbeginn(zeit, zone):
    """Beginn der Ortszeit-Stunde, in der ``zeit`` (Sekunden seit 1970, UTC) liegt."""
    return _stundenbeginn(int(zeit // 900), zone)


def zaehlstunde(zeit, zone):
    """Stunde, in die eine Zählerdifferenz bis ``zeit`` gehört: 07:00:00 zählt noch zu 06 Uhr."""
    beginn = stundenbeginn(zeit, zone)
    return stundenbeginn(zeit - 1, zone) if beginn == zeit else beginn


def zeitangaben(anlage, beginn, zone):
    """Schlüssel, Datum und Stunde einer Zeile. Die zweite 02-Uhr-Stunde im Herbst bekommt ein „B“."""
    ortszeit = datetime.fromtimestamp(beginn, zone)
    doppelt = "B" if ortszeit.fold else ""
    return {
        "schluessel": f"{anlage}|{ortszeit:%Y-%m-%d}|{ortszeit:%H}{doppelt}",
        "anlage": anlage, "datum": f"{ortszeit:%Y-%m-%d}", "stunde": f"{ortszeit:%H}:00",
    }


def differenz(alt, neu, ueberlauf=None):
    """Zuwachs eines Zählers und warum: (Anzahl, "normal" | "ueberlauf" | "ruecksetzung" | "korrektur")."""
    if neu >= alt:
        return neu - alt, "normal"
    if ueberlauf and alt >= ueberlauf * (1 - UEBERLAUF_RAND) and neu <= ueberlauf * UEBERLAUF_RAND:
        return ueberlauf - alt + neu + 1, "ueberlauf"  # höchster Wert, dann 0
    if neu > alt * KORREKTUR_ANTEIL:
        return 0, "korrektur"
    return neu, "ruecksetzung"


@dataclass
class Signal:
    """Punkte eines Signals, nach Zeit sortiert. Die ersten dürfen vor dem Rechenbereich liegen (Anker)."""

    groesse: str
    art: str = ZAEHLER
    punkte: list = field(default_factory=list)  # [(zeit, wert)]
    stand: float = 0          # bis hierhin war die Quelle nachweislich verbunden
    ueberlauf: int | None = None
    gueltig: float | None = None  # Zustände: höchstens so viele Sekunden ohne neuen Wert


def _mengen(signal, ab, zone):
    """(Summe je Stunde, letzter Zählerstand je Stunde, Stunde des ersten Punktes)."""
    summen, letzte = defaultdict(float), {}
    vorher = None
    for zeit, wert in signal.punkte:
        if signal.art == MENGE:
            stunde, zuwachs = stundenbeginn(zeit, zone), wert
        else:
            stunde = zaehlstunde(zeit, zone)
            letzte[stunde] = wert
            if vorher is None:  # Startwert: noch keine Differenz, aber ab hier ist die Anlage bekannt
                stunde, zuwachs = stundenbeginn(zeit, zone), 0
            else:
                zuwachs = differenz(vorher, wert, signal.ueberlauf)[0]
            vorher = wert
        if stunde >= ab:
            summen[stunde] += zuwachs
    return summen, letzte


def zustandsabschnitte(signal):
    """[(von, bis, wert)] ohne unbekannte Zeiten; gleiche Werte hintereinander sind ein Abschnitt."""
    abschnitte = []
    for i, (zeit, wert) in enumerate(signal.punkte):
        ende = signal.punkte[i + 1][0] if i + 1 < len(signal.punkte) else max(signal.stand, zeit)
        if signal.gueltig:
            ende = min(ende, zeit + signal.gueltig)
        if wert is None:
            continue
        if abschnitte and abschnitte[-1][2] == wert and abschnitte[-1][1] >= zeit:
            abschnitte[-1] = (abschnitte[-1][0], ende, wert)
        else:
            abschnitte.append((zeit, ende, wert))
    return abschnitte


def _teile_auf(von, bis, zone):
    """Zerlegt einen Zeitraum an den Stundengrenzen: (Stunde, von, bis)."""
    while von < bis:
        stunde = stundenbeginn(von, zone)
        ende = min(bis, stunde + STUNDE)
        yield stunde, von, ende
        von = ende


def _vereinigt(abschnitte):
    """Gesamtdauer ohne Überlappungen doppelt zu zählen (Störung und „steht“ laufen gleichzeitig)."""
    gesamt, ende = 0.0, float("-inf")
    for von, bis in sorted(abschnitte):
        if bis > ende:
            gesamt += bis - max(von, ende)
            ende = bis
    return gesamt


def _stoerungsbeginne(punkte, zone):
    """Neue Störungen je Stunde. Dieselbe Störung vor und nach einer Verbindungslücke zählt einmal."""
    beginne, vorher = defaultdict(int), ""
    for zeit, code in punkte:
        if code is None:
            continue
        if code and code != vorher:
            beginne[stundenbeginn(zeit, zone)] += 1
        vorher = code
    return beginne


def _stillstand(signale, zone):
    """Je Stunde: Stillstand in Sekunden, wichtigster Störcode, Anzahl Störungen; dazu bekannte Stunden."""
    steht, codes, bekannt = defaultdict(list), defaultdict(lambda: defaultdict(float)), set()
    for signal in signale:
        for von, bis, wert in zustandsabschnitte(signal):
            for stunde, a, b in _teile_auf(von, bis, zone):
                bekannt.add(stunde)
                if signal.groesse == "stoercode" and wert:
                    codes[stunde][wert] += b - a
                    steht[stunde].append((a, b))
                elif signal.groesse == "betrieb" and not wert:
                    steht[stunde].append((a, b))
    return steht, codes, bekannt


def _ganz(wert):
    return None if wert is None else int(round(wert))


def verdichte(anlage, signale, ab, zone):
    """Stundenzeilen einer Anlage ab der Stunde ``ab`` (Stundenbeginn). {beginn: Zeile}

    Eine Zeile gibt es für jede Stunde, über die etwas bekannt ist. Größen ohne Signal bleiben leer
    (None) statt 0: „nicht gemessen“ ist etwas anderes als „nichts produziert“."""
    je = {s.groesse: s for s in signale if s.punkte}
    mengen = {g: _mengen(s, ab, zone) for g, s in je.items() if s.art != ZUSTAND}
    reihen = {g: sorted(letzte) for g, (_summen, letzte) in mengen.items()}
    zustaende = [s for s in je.values() if s.art == ZUSTAND]
    steht, codes, bekannt = _stillstand(zustaende, zone)
    beginne = _stoerungsbeginne(je["stoercode"].punkte, zone) if "stoercode" in je else {}

    stunden = {h for h in bekannt if h >= ab}
    for summen, _letzte in mengen.values():
        stunden |= set(summen)

    def menge(groesse, stunde):
        if groesse not in mengen or je[groesse].punkte[0][0] > stunde + STUNDE:
            return None
        return mengen[groesse][0].get(stunde, 0)

    def stand(groesse, stunde):
        """Zählerstand am Ende der Stunde: letzter Punkt darin oder davor."""
        if groesse not in mengen:
            return None
        stelle = bisect_right(reihen[groesse], stunde)
        return mengen[groesse][1][reihen[groesse][stelle - 1]] if stelle else None

    zeilen = {}
    for stunde in sorted(stunden):
        gut, schlecht, gesamt = (menge(g, stunde) for g in ("gutteile", "schlechtteile", "zaehler"))
        # Viele Steuerungen melden nur Gesamt und Ausschuss (oder Gesamt und Gut): Rest ausrechnen.
        if "gutteile" not in je and gesamt is not None and "schlechtteile" in je:
            gut = max(gesamt - (schlecht or 0), 0)
        elif "schlechtteile" not in je and gesamt is not None and "gutteile" in je:
            schlecht = max(gesamt - (gut or 0), 0)
        zaehler = stand("zaehler", stunde)
        if "zaehler" not in je:
            teile = [stand(g, stunde) for g in ("gutteile", "schlechtteile")]
            zaehler = sum(t for t in teile if t is not None) if any(t is not None for t in teile) else None
        dauer = codes.get(stunde) or {}
        # längster Code; bei Gleichstand der alphabetisch erste, damit das Ergebnis immer gleich ist
        code = min(dauer, key=lambda c: (-round(dauer[c], 3), c)) if dauer else None
        zeilen[stunde] = {
            **zeitangaben(anlage, stunde, zone),
            "gutteile": _ganz(gut), "schlechtteile": _ganz(schlecht), "zaehler": _ganz(zaehler),
            "stillstand_min": round(_vereinigt(steht.get(stunde, [])) / 60, 2) if zustaende else None,
            "stoercode": code,
            "stoerungen": beginne.get(stunde, 0) if "stoercode" in je else None,
        }
    return zeilen
