"""KI-Modelle (Sprachmodelle) über eine OpenAI-kompatible Schnittstelle, z. B. LiteLLM oder eine Model Farm.

Eingerichtet wird ein Modell wie jede Verbindung unter /admin/ (Art „KI-Modell“, Typ „openai“):
Basis-URL, Modellname, Schlüssel als {secret:NAME} und die höchste Schutzklasse, deren Daten an
dieses Modell gehen dürfen. Fest verdrahtet ist kein Anbieter: Alles, was /chat/completions im
OpenAI-Format spricht, funktioniert (LiteLLM, Azure OpenAI über LiteLLM, vLLM, Ollama …).

Schutz:
- Aufrufe nur vom Server und nur an Hosts aus HTTP_ALLOWED_HOSTS (services.http_request).
- Ein Baustein nennt die Schutzklasse seiner Daten; Modelle mit niedrigerer Grenze lehnt er ab.
- Freigabe je App wie bei Datenquellen („Nur für diese Apps“).
- Anfragen je Person und Tag begrenzt (KI_ANFRAGEN_PRO_TAG). Gezählt wird nur kurz im Cache für
  diese Grenze; dauerhaft bleiben nur Summen je App (Anfragen, Tokens) für die Kosten, nie je Person.
- Verläufe speichert der Baukasten nicht: Der Browser hält sie, bis der Tab geschlossen wird.
"""
import json
import logging
import time
from datetime import date
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils.translation import gettext as _

from . import connections
from .services import HttpNotAllowed, http_request

log = logging.getLogger(__name__)

TYPE = "openai"
SCHUTZKLASSEN = ("SC1", "SC2", "SC3")
SETTINGS_SCHEMA = {
    "base_url": {"type": "string", "title": "Basis-URL", "required": True,
                 "help": "Adresse der OpenAI-kompatiblen Schnittstelle bis /v1, z. B. https://litellm.example.com/v1. "
                         "Der Host muss in HTTP_ALLOWED_HOSTS stehen."},
    "model": {"type": "string", "title": "Modell", "required": True,
              "help": "Name des Modells, wie ihn die Schnittstelle erwartet, z. B. gpt-4o oder claude-sonnet"},
    "api_key": {"type": "string", "title": "Schlüssel",
                "help": "Nur als {secret:NAME}, z. B. {secret:LITELLM}. Leer lassen, wenn keiner nötig ist."},
    "max_schutzklasse": {"type": "string", "title": "Höchste Schutzklasse", "required": True,
                         "help": "SC1, SC2 oder SC3: Daten bis zu dieser Schutzklasse dürfen an dieses Modell gehen."},
    "tools": {"type": "boolean", "title": "Kann Werkzeuge aufrufen",
              "help": "Das Modell unterstützt „tools“ (function calling). Nur dann kann der Chat selbst in "
                      "Tabellen nachsehen."},
}


class KiError(Exception):
    """Fehler, den die Person sehen darf (ohne Zugangsdaten)."""


def rang(schutzklasse):
    """SC1 → 1 … SC3 → 3, Unbekanntes → 0."""
    text = str(schutzklasse or "").strip().upper()
    return SCHUTZKLASSEN.index(text) + 1 if text in SCHUTZKLASSEN else 0


def modelle(app):
    """Aktive KI-Modelle, die diese App nutzen darf."""
    from ..models import Connection

    return [c for c in Connection.objects.filter(kind=Connection.KI, active=True).prefetch_related("apps")
            if connections.allowed(c, app)]


def waehlen(app, name, schutzklasse):
    """Das Modell für einen Baustein: nach Name oder (leer) das einzige bzw. erste passende.

    Wirft KiError mit einer verständlichen Meldung, wenn keins passt."""
    noetig = rang(schutzklasse)
    if not noetig:
        raise KiError(_("Bitte im Designer die Schutzklasse der Daten wählen (SC1, SC2 oder SC3)."))
    kandidaten = modelle(app)
    if name:
        kandidaten = [c for c in kandidaten if c.name == name]
        if not kandidaten:
            raise KiError(_("Das KI-Modell „%(name)s“ ist nicht eingerichtet oder für diese App nicht freigegeben.")
                          % {"name": name})
    if not kandidaten:
        raise KiError(_("Für diese App ist kein KI-Modell eingerichtet. Der Betrieb richtet es unter "
                        "/admin/ → Verbindungen ein (Art „KI-Modell“)."))
    passend = [c for c in kandidaten if rang((c.settings or {}).get("max_schutzklasse")) >= noetig]
    if not passend:
        raise KiError(_("Kein freigegebenes KI-Modell darf Daten der Schutzklasse %(sc)s verarbeiten.")
                      % {"sc": str(schutzklasse).upper()})
    return passend[0]


def _config(connection):
    try:
        values = connections.resolve(connection.settings or {})
    except connections.ConnectionError as exc:
        raise KiError(str(exc)) from exc
    base = str(values.get("base_url") or "").rstrip("/")
    if not base or not values.get("model"):
        raise KiError(_("Beim KI-Modell „%(name)s“ fehlen Basis-URL oder Modell.") % {"name": connection.name})
    return base, values


def kann_werkzeuge(connection):
    return bool((connection.settings or {}).get("tools"))


def hosts(connection):
    host = urlparse(str((connection.settings or {}).get("base_url") or "")).hostname
    return [host] if host else []


def _post(connection, path, body, timeout):
    base, values = _config(connection)
    headers = {"Content-Type": "application/json"}
    if values.get("api_key"):
        headers["Authorization"] = f"Bearer {values['api_key']}"
    try:
        response = http_request("POST" if body is not None else "GET", base + path, headers=headers,
                                data=json.dumps(body) if body is not None else None, timeout=timeout)
    except HttpNotAllowed as exc:
        raise KiError(str(exc)) from exc
    except requests.Timeout as exc:
        raise KiError(_("Das KI-Modell hat nicht rechtzeitig geantwortet.")) from exc
    except requests.RequestException as exc:
        log.warning("KI-Modell %s nicht erreichbar: %s", connection.name, type(exc).__name__)
        raise KiError(_("Das KI-Modell ist gerade nicht erreichbar.")) from exc
    if response.status_code >= 400:
        log.warning("KI-Modell %s antwortet mit HTTP %s", connection.name, response.status_code)
        if response.status_code in (401, 403):
            raise KiError(_("Das KI-Modell lehnt den Schlüssel ab (HTTP %(code)s).") % {"code": response.status_code})
        if response.status_code == 429:
            raise KiError(_("Das KI-Modell ist gerade ausgelastet. Bitte gleich noch einmal versuchen."))
        raise KiError(_("Das KI-Modell meldet einen Fehler (HTTP %(code)s).") % {"code": response.status_code})
    try:
        return response.json()
    except ValueError as exc:
        raise KiError(_("Das KI-Modell hat keine gültige Antwort geschickt.")) from exc


def chat(connection, messages, tools=None, timeout=None):
    """Ein Aufruf von /chat/completions. Gibt (message, usage) zurück."""
    _base, values = _config(connection)
    body = {"model": values["model"], "messages": messages}
    if tools:
        body["tools"] = tools
    data = _post(connection, "/chat/completions", body, timeout or settings.BAUKASTEN_KI_TIMEOUT)
    try:
        message = data["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise KiError(_("Das KI-Modell hat keine gültige Antwort geschickt.")) from exc
    return message, data.get("usage") or {}


def health(connection, timeout=5):
    """Prüfung für /admin/ und den Hintergrunddienst: GET /models der Schnittstelle."""
    _post(connection, "/models", None, timeout)


# ---------- Grenzen und Zahlen ----------

def anfrage_zaehlen(user):
    """Zählt eine Anfrage der Person für heute. Wirft KiError, wenn die Grenze erreicht ist."""
    limit = settings.BAUKASTEN_KI_ANFRAGEN_PRO_TAG
    if not limit:
        return
    key = f"ki:anfragen:{user.pk}:{date.today().isoformat()}"
    cache.add(key, 0, 60 * 60 * 26)
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, 60 * 60 * 26)
        count = 1
    if count > limit:
        raise KiError(_("Du hast heute schon %(limit)s Fragen gestellt. Morgen geht es weiter.") % {"limit": limit})


def verbrauch_merken(app, usage):
    """Summen je App (Anfragen und Tokens) für /metrics. Keine Angaben zur Person."""
    for name, value in (("anfragen", 1), ("tokens", int((usage or {}).get("total_tokens") or 0))):
        key = f"ki:summe:{name}:{app.slug}"
        cache.add(key, 0, None)
        try:
            cache.incr(key, value)
        except ValueError:
            cache.set(key, value, None)
    apps = set(cache.get("ki:summe:apps") or ())
    if app.slug not in apps:
        cache.set("ki:summe:apps", sorted(apps | {app.slug}), None)


def verbrauch():
    """{app: {"anfragen": n, "tokens": n}} seit dem letzten Neustart des Caches."""
    return {slug: {name: cache.get(f"ki:summe:{name}:{slug}") or 0 for name in ("anfragen", "tokens")}
            for slug in cache.get("ki:summe:apps") or ()}


class Frist:
    """Gesamtzeit für eine Unterhaltungsrunde mit mehreren Modell-Aufrufen."""

    def __init__(self, seconds):
        self.ende = time.monotonic() + seconds

    def rest(self):
        rest = self.ende - time.monotonic()
        if rest <= 1:
            raise KiError(_("Das KI-Modell hat nicht rechtzeitig geantwortet."))
        return rest
