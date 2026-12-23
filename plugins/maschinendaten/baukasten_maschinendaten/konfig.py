"""gateway.toml lesen und prüfen. Fehler nennen Stelle und Lösung; unbekannte Angaben sind Fehler.

Geheimnisse stehen nie in der Datei, nur der Name der Umgebungsvariable oder der Pfad einer Datei."""
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from .verdichten import GROESSEN, MENGE, ZAEHLER, ZUSTAENDE, ZUSTAND

LOKAL = {"localhost", "127.0.0.1", "::1"}
LOGSTUFEN = ("DEBUG", "INFO", "WARNING", "ERROR")


class KonfigFehler(Exception):
    pass


class Abschnitt:
    """Liest Werte aus einem TOML-Abschnitt mit Typprüfung und meldet, was niemand gelesen hat."""

    def __init__(self, werte, ort, ordner="."):
        if not isinstance(werte, dict):
            raise KonfigFehler(f"{ort}: hier wird ein Abschnitt erwartet.")
        self.werte, self.ort, self.ordner, self.gelesen = werte, ort, Path(ordner), set()

    def fehler(self, text):
        return KonfigFehler(f"{self.ort}: {text}")

    def _wert(self, name, typen, standard, pflicht):
        self.gelesen.add(name)
        if name not in self.werte:
            if pflicht:
                raise self.fehler(f"„{name}“ fehlt.")
            return standard
        wert = self.werte[name]
        if not isinstance(wert, typen) or (isinstance(wert, bool) and bool not in typen):
            raise self.fehler(f"„{name}“ hat den falschen Typ ({type(wert).__name__}).")
        return wert

    def text(self, name, standard="", pflicht=False, auswahl=None):
        wert = self._wert(name, (str,), standard, pflicht)
        if pflicht and not wert.strip():
            raise self.fehler(f"„{name}“ ist leer.")
        if auswahl and wert not in auswahl:
            raise self.fehler(f"„{name}“ muss eines davon sein: {', '.join(auswahl)}.")
        return wert

    def zahl(self, name, standard=None, kleinstes=0, groesstes=None, pflicht=False):
        wert = self._wert(name, (int, float), standard, pflicht)
        if wert is not None and (wert < kleinstes or (groesstes is not None and wert > groesstes)):
            bis = "" if groesstes is None else f" und höchstens {groesstes}"
            raise self.fehler(f"„{name}“ muss mindestens {kleinstes}{bis} sein.")
        return wert

    def schalter(self, name, standard=False):
        return self._wert(name, (bool,), standard, False)

    def liste(self, name, standard=()):
        werte = self._wert(name, (list,), list(standard), False)
        if not all(isinstance(w, str) for w in werte):
            raise self.fehler(f"„{name}“ muss eine Liste von Texten sein.")
        return werte

    def pfad(self, name, standard="", pflicht=False):
        """Relative Pfade gelten ab dem Ordner der Konfigurationsdatei."""
        wert = self.text(name, standard, pflicht)
        return self.ordner / Path(wert).expanduser() if wert else None

    def geheimnis(self, name, pflicht=False):
        """Aus <name>_env (Umgebungsvariable) oder <name>_datei. Klartext in der Datei wird abgewiesen."""
        if name in self.werte:
            raise self.fehler(f"„{name}“ gehört nicht in die Konfiguration. Nimm {name}_env (Name einer "
                              f"Umgebungsvariable) oder {name}_datei (Pfad einer Datei).")
        variable, datei = self.text(f"{name}_env"), self.pfad(f"{name}_datei")
        if variable and datei:
            raise self.fehler(f"nur eines von {name}_env und {name}_datei angeben.")
        wert = ""
        if variable:
            wert = os.environ.get(variable, "").strip()
            if not wert:
                raise self.fehler(f"die Umgebungsvariable {variable} ist nicht gesetzt.")
        elif datei:
            try:
                wert = datei.read_text(encoding="utf-8-sig").strip()
            except OSError as exc:
                raise self.fehler(f"{name}_datei {datei} ist nicht lesbar ({exc.strerror}).") from None
            if not wert:
                raise self.fehler(f"{name}_datei {datei} ist leer.")
        elif pflicht:
            raise self.fehler(f"{name}_env oder {name}_datei fehlt.")
        if wert:
            GEHEIMNISSE.add(wert)
        return wert

    def fertig(self, erlaubt=()):
        rest = sorted(set(self.werte) - self.gelesen - set(erlaubt))
        if rest:
            raise self.fehler(f"unbekannte Angabe: {', '.join(rest)}.")


GEHEIMNISSE = set()  # alles, was protokoll.py unkenntlich macht


@dataclass(frozen=True)
class SignalKonfig:
    """Zuordnung Signal → Anlage und Größe. ``wo``: Angaben der Quelle (topic, node, spalte …)."""

    name: str
    quelle: str
    anlage: str
    groesse: str
    art: str
    ueberlauf: int | None
    gueltig: float | None
    kein_fehler: tuple
    wo: dict = field(hash=False, default_factory=dict)


@dataclass
class QuellenKonfig:
    name: str
    art: str
    abschnitt: Abschnitt
    signale: list
    zone: ZoneInfo


@dataclass
class Konfig:
    zone: ZoneInfo
    puffer: Path
    status: Path
    senden_alle: float
    nachlauf_h: float
    protokoll: str
    url: str
    app: str
    tabelle: str
    schluessel: str
    ca_datei: Path | None
    zeitlimit: float
    quellen: list

    @property
    def signale(self):
        return {s.name: s for q in self.quellen for s in q.signale}


def zeitzone(name, ort):
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError, OSError):
        raise KonfigFehler(f"{ort}: Zeitzone „{name}“ gibt es nicht (z. B. Europe/Berlin; unter Windows "
                           "braucht Python dafür das Paket tzdata).") from None


def anlagenname(name, ort):
    if not name.strip() or "|" in name or len(name) > 100:
        raise KonfigFehler(f"{ort}: „anlage“ braucht 1 bis 100 Zeichen ohne „|“ (Trennzeichen im Schlüssel).")
    return name.strip()


def _signal(werte, quelle, ort, wo_felder):
    a = Abschnitt(werte, ort)
    anlage = anlagenname(a.text("anlage", pflicht=True), ort)
    groesse = a.text("groesse", pflicht=True, auswahl=GROESSEN)
    if groesse in ZUSTAENDE:
        art = ZUSTAND
    else:
        art = a.text("art", ZAEHLER, auswahl=(ZAEHLER, MENGE))
        if art == MENGE and groesse == "zaehler":
            raise a.fehler("„zaehler“ ist der Gesamtzähler der Anlage und kann keine Menge sein.")
    ueberlauf = a.zahl("ueberlauf", kleinstes=1) if art == ZAEHLER else None
    gueltig = a.zahl("gueltig_min", kleinstes=2) if art == ZUSTAND else None
    kein_fehler = tuple(a.liste("kein_fehler", ("", "0"))) if groesse == "stoercode" else ()
    wo = {name: a.text(name, pflicht=pflicht) for name, pflicht in wo_felder.items()}
    a.fertig()
    return SignalKonfig(f"{anlage}|{groesse}", quelle, anlage, groesse, art, ueberlauf,
                        gueltig * 60 if gueltig else None, kein_fehler, wo)


def _quelle(werte, nr, ordner, zone):
    from .quellen import ARTEN, klasse

    a = Abschnitt(werte, f"[[quelle]] Nr. {nr}", ordner)
    name = a.text("name", pflicht=True)
    a.ort = f"[[quelle]] „{name}“"
    art = a.text("art", pflicht=True, auswahl=tuple(ARTEN))
    eigene_zone = zeitzone(a.text("zeitzone"), a.ort) if "zeitzone" in werte else zone
    typ = klasse(art)
    if typ.erzeugt_signale:  # der Simulator bringt alle Größen selbst mit
        signale = [_signal({"anlage": anlage, "groesse": g}, name, a.ort, {})
                   for anlage in a.liste("anlagen", ("L1",)) for g in GROESSEN]
    else:
        roh = a._wert("signal", (list,), [], True)
        signale = [_signal(s, name, f"{a.ort}, signal Nr. {i}", typ.signal_felder) for i, s in enumerate(roh, 1)]
    if not signale:
        raise a.fehler("mindestens ein [[quelle.signal]] wird gebraucht.")
    return QuellenKonfig(name, art, a, signale, eigene_zone)


def _baukasten(a):
    url = a.text("url", pflicht=True).rstrip("/")
    teile = urlsplit(url)
    if teile.scheme not in ("http", "https") or not teile.hostname:
        raise a.fehler("„url“ muss mit https:// beginnen, z. B. https://baukasten.example.com.")
    if teile.username or teile.password or teile.query:
        raise a.fehler("„url“ darf keine Zugangsdaten und keine Parameter enthalten.")
    if teile.scheme == "http" and teile.hostname not in LOKAL:
        raise a.fehler("„url“ muss https:// sein, sonst geht der API-Schlüssel offen durchs Netz "
                       "(http:// nur für localhost).")
    werte = {"url": url, "app": a.text("app", pflicht=True), "tabelle": a.text("tabelle", "maschinenstunden"),
             "schluessel": a.geheimnis("schluessel", pflicht=True), "ca_datei": a.pfad("ca_datei"),
             "zeitlimit": a.zahl("zeitlimit_s", 15, 1, 120)}
    if werte["ca_datei"] and not werte["ca_datei"].is_file():
        raise a.fehler(f"ca_datei {werte['ca_datei']} gibt es nicht.")
    a.fertig()
    return werte


def _lies(pfad):
    try:
        return tomllib.loads(pfad.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise KonfigFehler(f"{pfad} ist nicht lesbar: {exc.strerror}.") from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise KonfigFehler(f"{pfad} ist kein gültiges TOML: {exc}. Unter Windows Pfade in einfache "
                           "Anführungszeichen setzen: 'C:\\daten'.") from None


def _gateway(oben, ordner):
    g = Abschnitt(oben._wert("gateway", (dict,), {}, False), "[gateway]", ordner)
    zone = zeitzone(g.text("zeitzone", "Europe/Berlin"), g.ort)
    puffer = g.pfad("puffer", "puffer.sqlite3")
    allgemein = {"zone": zone, "puffer": puffer, "status": g.pfad("status") or puffer.with_suffix(".status.json"),
                 "senden_alle": g.zahl("senden_alle_s", 60, 1, 3600), "nachlauf_h": g.zahl("nachlauf_h", 24, 1, 168),
                 "protokoll": g.text("protokoll", "INFO", auswahl=LOGSTUFEN)}
    g.fertig()
    return allgemein


def lade_status(pfad):
    """(Statusdatei, Sendeabstand) für --status: braucht keine Geheimnisse."""
    pfad = Path(pfad)
    werte = _gateway(Abschnitt(_lies(pfad), pfad.name), pfad.parent)
    return werte["status"], werte["senden_alle"]


def lade(pfad):
    pfad = Path(pfad)
    oben = Abschnitt(_lies(pfad), pfad.name)
    allgemein = _gateway(oben, pfad.parent)
    zone = allgemein["zone"]
    ziel = _baukasten(Abschnitt(oben._wert("baukasten", (dict,), None, True), "[baukasten]", pfad.parent))
    quellen = [_quelle(q, i, pfad.parent, zone) for i, q in enumerate(oben._wert("quelle", (list,), None, True), 1)]
    oben.fertig()
    if not quellen:
        raise KonfigFehler("Mindestens eine [[quelle]] wird gebraucht.")
    for was, namen in (("Quelle", [q.name for q in quellen]), ("Signal", [s.name for q in quellen for s in q.signale])):
        doppelt = sorted({n for n in namen if namen.count(n) > 1})
        if doppelt:
            raise KonfigFehler(f"{was} doppelt: {', '.join(doppelt)}. Je Anlage und Größe gibt es genau ein Signal.")
    return Konfig(quellen=quellen, **allgemein, **ziel)
