"""Lässt sich eine fremde Webseite einbetten? Fragt die Seite selbst nach ihren Antwort-Headern.

Der Browser verrät nicht, warum ein iframe leer bleibt. Viele Seiten verbieten das Einbetten mit
X-Frame-Options oder Content-Security-Policy (frame-ancestors); der Baukasten umgeht das nicht, er sagt es nur.
Abgefragt werden nur Adressen, die der Anbieter erlaubt (EMBED_HOSTS), auch bei jeder Weiterleitung.
Ist die Seite vom Server aus nicht erreichbar, ist das Ergebnis offen (None): Der Bildschirm steht
oft in einem anderen Netz und lädt sie trotzdem.
"""
import hashlib
import time
from urllib.parse import urljoin, urlparse

import requests
from django.core.cache import cache

from .services import _is_forbidden_host

VERBOTEN, WEITERLEITUNG = "verboten", "weiterleitung"
FRIST = 3  # Sekunden je Anfrage; ist die Zeit um, folgt keine weitere Weiterleitung
WEITERLEITUNGEN = 5
MERKEN = 600


def sperre(url, erlaubt, seite):
    """(Grund, Host), wenn der Browser die Adresse nicht im iframe von seite (https://host) zeigen wird, sonst None.
    erlaubt(url): darf diese Adresse eingebettet werden? Das Ergebnis gilt zehn Minuten."""
    key = "einbettung:" + hashlib.sha256(f"{seite}\n{url}".encode()).hexdigest()
    found = cache.get(key)
    if found is None:
        found = _frage(url, erlaubt, seite) or ()
        cache.set(key, found, MERKEN)
    return tuple(found) or None


def _frage(url, erlaubt, seite):
    ende = time.monotonic() + FRIST
    for _sprung in range(WEITERLEITUNGEN + 1):
        host = urlparse(url).hostname or ""
        if not erlaubt(url):
            return WEITERLEITUNG, host
        if _is_forbidden_host(host) or time.monotonic() > ende:
            return None
        try:
            # stream: nur die Header, der Inhalt wird nicht geladen
            with requests.get(url, timeout=FRIST, allow_redirects=False, stream=True) as response:
                status, headers = response.status_code, response.headers
        except (requests.RequestException, ValueError):
            return None
        if status in (301, 302, 303, 307, 308) and headers.get("Location"):
            url = urljoin(url, headers["Location"])
            continue
        # Fehlerseiten (z. B. eine Bot-Abwehr) sagen nichts über die Seite, die der Bildschirm bekommt
        if status < 400 and not einbettbar(headers, url, seite):
            return VERBOTEN, host
        return None
    return None


def einbettbar(headers, url, seite):
    """Erlauben X-Frame-Options und frame-ancestors, dass seite die Adresse url einbettet?"""
    listen = []
    for policy in (headers.get("Content-Security-Policy") or "").split(","):
        for directive in policy.split(";"):
            name, *quellen = directive.split() or [""]
            if name.lower() == "frame-ancestors":
                listen.append(quellen)
                break
    if listen:  # dann zählt X-Frame-Options nicht mehr
        return all(any(_passt(q.lower(), url, seite) for q in quellen) for quellen in listen)
    werte = {w.strip().upper() for w in (headers.get("X-Frame-Options") or "").split(",")}
    return "DENY" not in werte and ("SAMEORIGIN" not in werte or _ursprung(url) == _ursprung(seite))


def _ursprung(url):
    parsed = urlparse(url)
    return parsed.scheme, parsed.hostname, parsed.port or {"http": 80, "https": 443}.get(parsed.scheme)


def _passt(quelle, url, seite):
    """Trifft ein Eintrag von frame-ancestors auf seite zu?"""
    scheme, host, port = _ursprung(seite)
    if quelle == "'self'":
        return _ursprung(url) == (scheme, host, port)
    if quelle == "*":
        return True
    if quelle.startswith("'"):  # 'none'
        return False
    if quelle.endswith(":") and "/" not in quelle:  # nur ein Schema
        return quelle in (f"{scheme}:", "http:")
    vorne, trenner, rest = quelle.partition("://")
    if not trenner:
        vorne, rest = urlparse(url).scheme, quelle
    if vorne != scheme and not (vorne == "http" and scheme == "https"):
        return False
    name, _doppelpunkt, nummer = rest.split("/")[0].partition(":")
    if nummer not in ("", "*", str(port)) or (not nummer and port not in (80, 443)):
        return False
    return host.endswith(name[1:]) if name.startswith("*.") else host == name
