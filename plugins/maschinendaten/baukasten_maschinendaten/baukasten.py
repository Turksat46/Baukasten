"""Schreibt Stundenwerte über die REST-API in den Baukasten.

Die API kennt kein „anlegen oder ändern“ (Upsert), und Tabellen kennen keine eindeutigen Felder.
Darum: Ist die Zeilennummer bekannt, wird geändert (PATCH); sonst zuerst nach dem Schlüssel gesucht.
Auch nach einer abgebrochenen Anfrage wird neu gesucht, so entsteht keine zweite Zeile. Das gilt,
solange je Anlage genau ein Gateway schreibt.

Eigener kleiner Client statt clients/python: Das Gateway soll sich ohne weitere eigene Pakete
installieren lassen, keiner Umleitung folgen (der Schlüssel ginge mit) und Retry-After beachten.
"""
import http.client
import json
import logging
import random
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener

log = logging.getLogger("maschinendaten.baukasten")

FELDER = {"schluessel": ("text",), "anlage": ("text",), "datum": ("date",), "stunde": ("text",),
          "gutteile": ("number",), "schlechtteile": ("number",), "zaehler": ("number",),
          "stillstand_min": ("decimal",), "stoercode": ("text",), "stoerungen": ("number",)}
MAX_ANTWORT = 5 * 1024 * 1024
MAX_WARTEN = 300


class ApiFehler(Exception):
    """status 0: keine Verbindung. warten: Wunsch des Servers in Sekunden (Retry-After)."""

    def __init__(self, text, status=0, warten=None):
        super().__init__(text)
        self.status, self.warten = status, warten

    @property
    def nur_diese_zeile(self):
        return self.status in (400, 422)


class _KeineUmleitung(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Tabelle:
    def __init__(self, url, app, tabelle, schluessel, ca_datei=None, zeitlimit=15):
        self.app_url = f"{url}/api/v1/{quote(app, safe='')}/"
        self.url = f"{self.app_url}{quote(tabelle, safe='')}/"
        self.tabelle, self.zeitlimit, self._schluessel = tabelle, zeitlimit, schluessel
        # Prüft Zertifikat und Hostnamen immer; ca_datei ergänzt die eigene Zertifizierungsstelle.
        kontext = ssl.create_default_context()
        if ca_datei:
            kontext.load_verify_locations(cafile=str(ca_datei))
        handler = [_KeineUmleitung(), HTTPSHandler(context=kontext)]
        if url.startswith("http://"):
            handler.append(ProxyHandler({}))  # localhost nie über einen Proxy
        self._oeffner = build_opener(*handler)

    def _anfrage(self, methode, url, daten=None):
        kopf = {"Authorization": f"Bearer {self._schluessel}", "Accept": "application/json",
                "User-Agent": "baukasten-gateway"}
        if daten is not None:
            kopf["Content-Type"] = "application/json"
            daten = json.dumps(daten).encode()
        try:
            with self._oeffner.open(Request(url, data=daten, method=methode, headers=kopf), timeout=self.zeitlimit) as antwort:
                inhalt = antwort.read(MAX_ANTWORT)
        except HTTPError as exc:
            raise self._http_fehler(exc) from None
        except (OSError, http.client.HTTPException) as exc:  # URLError, Zeitlimit, abgerissene Verbindung, TLS
            raise ApiFehler(f"Keine Verbindung zum Baukasten: {getattr(exc, 'reason', None) or exc or type(exc).__name__}") from None
        try:
            ergebnis = json.loads(inhalt)
        except ValueError:
            ergebnis = None
        if not isinstance(ergebnis, dict):
            raise ApiFehler("Die Antwort ist kein JSON. Stimmt die Adresse (url) des Baukastens?", 404)
        return ergebnis

    @staticmethod
    def _http_fehler(exc):
        with exc:
            try:
                inhalt = json.loads(exc.read(65536) or b"{}")
            except (ValueError, OSError):
                inhalt = {}
        inhalt = inhalt if isinstance(inhalt, dict) else {}
        text = inhalt.get("error") or str(exc.reason)
        if 300 <= exc.code < 400:
            text = "Der Server leitet um. Bitte in url die endgültige Adresse eintragen (https://…)"
        if inhalt.get("fields"):
            text += " " + json.dumps(inhalt["fields"], ensure_ascii=False)
        try:
            warten = float(exc.headers.get("Retry-After"))
        except (TypeError, ValueError):
            warten = None
        return ApiFehler(f"{text} (HTTP {exc.code})", exc.code, warten)

    def pruefen(self):
        """Prüft Schlüssel, Tabelle und Felder. Gibt eine Liste von Problemen zurück (leer = gut)."""
        app = self._anfrage("GET", self.app_url)
        probleme = [] if app.get("write") else ["Der API-Schlüssel darf nur lesen („Darf schreiben“ fehlt)."]
        tabelle = next((t for t in app.get("tables", []) if t.get("slug") == self.tabelle), None)
        if tabelle is None:
            return [*probleme, f"Die Tabelle „{self.tabelle}“ gibt es nicht oder sie ist nicht für die API freigeschaltet."]
        vorhanden = {f["key"]: f["type"] for f in tabelle.get("fields", [])}
        for feld, typen in FELDER.items():
            if feld not in vorhanden:
                probleme.append(f"Das Feld „{feld}“ ({typen[0]}) fehlt in der Tabelle.")
            elif vorhanden[feld] not in typen:
                probleme.append(f"Das Feld „{feld}“ hat den Typ {vorhanden[feld]}, gebraucht wird {typen[0]}.")
        return probleme

    def suchen(self, schluessel):
        """Zeile mit diesem Schlüssel oder None."""
        antwort = self._anfrage("GET", self.url + "?" + urlencode({"schluessel": schluessel, "page_size": 5}))
        treffer = antwort.get("results") or []
        # Filter auf unbekannte Felder ignoriert die API und liefert dann irgendwelche Zeilen.
        if any(t.get("schluessel") != schluessel for t in treffer):
            raise ApiFehler("Die Tabelle hat kein Feld „schluessel“; Zeilen lassen sich nicht zuordnen.", 404)
        if len(treffer) > 1:
            log.warning("Schlüssel %s steht %d-mal in der Tabelle; geändert wird der älteste Eintrag. "
                        "Schreiben zwei Gateways dieselbe Anlage?", schluessel, len(treffer))
        return treffer[0] if treffer else None

    def anlegen(self, inhalt):
        return self._anfrage("POST", self.url, inhalt)["id"]

    def aendern(self, satz_id, inhalt):
        return self._anfrage("PATCH", f"{self.url}{int(satz_id)}/", inhalt)["id"]


class Sender:
    """Bringt offene Stunden in den Baukasten; bei Fehlern wächst die Pause bis auf fünf Minuten."""

    def __init__(self, puffer, tabelle, uhr=time.time, zufall=random.random):
        self.puffer, self.tabelle, self.uhr, self.zufall = puffer, tabelle, uhr, zufall
        self.fehlversuche, self.naechster, self.fehler, self.zuletzt = 0, 0.0, "", None
        self.geprueft = self.gedrosselt = False

    def _pause(self, exc):
        self.fehlversuche += 1
        self.fehler, self.gedrosselt = str(exc), exc.status == 429
        pause = min(5 * 2 ** min(self.fehlversuche - 1, 10), MAX_WARTEN) * (0.8 + 0.4 * self.zufall())
        if exc.warten:
            pause = max(pause, min(exc.warten, 3600))
        self.naechster = self.uhr() + pause
        # Netz weg ist erwartbar (Puffer), falsche Einrichtung braucht einen Menschen.
        stufe = logging.ERROR if exc.status in (401, 403, 404) or 300 <= exc.status < 400 else logging.WARNING
        log.log(stufe, "%s. %d Stunden warten im Puffer, nächster Versuch in %d s.", exc,
                self.puffer.anzahl_offen(), pause)

    def senden(self, sofort=False, hoechstens=50):
        """Sendet bis zu ``hoechstens`` offene Stunden, damit ein großer Rückstand das Gateway nicht
        aufhält. True: es geht gleich weiter; False: nichts mehr offen oder Pause. Wirft nicht."""
        if not sofort and self.uhr() < self.naechster:
            return False
        self.gedrosselt = False
        offene = self.puffer.offene(self.uhr(), hoechstens)
        try:
            if offene and not self.geprueft:
                if probleme := self.tabelle.pruefen():
                    raise ApiFehler(" ".join(probleme).rstrip("."), 404)
                self.geprueft = True
            for zeile in offene:
                self._sende_zeile(zeile)
        except ApiFehler as exc:
            self._pause(exc)
            return False
        return len(offene) == hoechstens

    def _sende_zeile(self, zeile):
        try:
            self._zeile(zeile)
        except ApiFehler as exc:
            if not exc.nur_diese_zeile:
                self.geprueft = self.geprueft and exc.status != 404
                raise
            log.error("Der Baukasten lehnt %s ab: %s. Neuer Versuch in einer Stunde.", zeile.schluessel, exc)
            self.puffer.abgelehnt(zeile, exc, self.uhr() + 3600)
            self.fehler = str(exc)
        else:
            if self.fehlversuche:
                log.info("Der Baukasten ist wieder erreichbar.")
            self.fehlversuche, self.naechster, self.fehler, self.zuletzt = 0, 0.0, "", self.uhr()

    def _zeile(self, zeile):
        if zeile.satz_id is not None:
            try:
                self.puffer.gesendet(zeile, self.tabelle.aendern(zeile.satz_id, zeile.inhalt))
                return
            except ApiFehler as exc:
                if exc.status != 404:
                    raise
            self.puffer.vergiss_satz(zeile)  # im Baukasten gelöscht: unten neu suchen oder anlegen
        vorhanden = self.tabelle.suchen(zeile.schluessel)
        if vorhanden is None:
            satz_id = self.tabelle.anlegen(zeile.inhalt)
        else:
            if zeile.teilweise and zeile.boden is None:
                zeile = self.puffer.uebernimm_boden(zeile, vorhanden)
            satz_id = self.tabelle.aendern(vorhanden["id"], zeile.inhalt)
        self.puffer.gesendet(zeile, satz_id)
