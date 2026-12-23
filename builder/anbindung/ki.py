"""KI-Modelle (Sprachmodelle) über eine OpenAI-kompatible Schnittstelle, z. B. LiteLLM oder eine Model Farm.

Zwei Wege, ein Modell einzurichten:
- Je App (Designer → App → „KI-Modelle“): Verwalter der App wählen einen Anbieter, den der Betrieb
  vorgibt (BAUKASTEN_KI_ANBIETER: LiteLLM, Model Farm), geben ihren API-Schlüssel ein und wählen
  Modelle aus der Liste des Anbieters (/v1/models) oder tippen sie ein. Adresse und höchste
  Schutzklasse kommen vom Betrieb; der Schlüssel liegt verschlüsselt in der Datenbank (geheim.py).
- Für alle Apps wie jede Verbindung unter /admin/ (Art „KI-Modell“, Typ „openai“): Basis-URL,
  Modellname, Schlüssel als {secret:NAME} und die höchste Schutzklasse, deren Daten an dieses
  Modell gehen dürfen.
Modelle der App haben Vorrang vor denen aus /admin/. Fest verdrahtet ist kein Anbieter: Alles, was /chat/completions im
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
from django.utils.translation import gettext as _, gettext_lazy

from .. import models as _models
from . import connections, geheim
from .services import HttpNotAllowed, http_request

log = logging.getLogger(__name__)

TYPE = "openai"
# SCHUTZKLASSEN und rang() kommen aus builder/models.py (gemeinsam mit Apps und Datenquellen);
# die Namen hier bleiben für bestehende Aufrufer und Plugins.
SCHUTZKLASSEN = _models.SCHUTZKLASSEN
SETTINGS_SCHEMA = {
    "base_url": {"type": "string", "title": gettext_lazy("Basis-URL"), "required": True,
                 "help": gettext_lazy("Adresse der OpenAI-kompatiblen Schnittstelle bis /v1, z. B. https://litellm.example.com/v1. "
                                      "Der Host muss in HTTP_ALLOWED_HOSTS stehen.")},
    "model": {"type": "string", "title": gettext_lazy("Modell"), "required": True,
              "help": gettext_lazy("Name des Modells, wie ihn die Schnittstelle erwartet, z. B. gpt-4o oder "
                                   "claude-sonnet")},
    "api_key": {"type": "string", "title": gettext_lazy("Schlüssel"),
                "help": gettext_lazy("Nur als {secret:NAME}, z. B. {secret:LITELLM}. Leer lassen, wenn keiner nötig ist.")},
    "max_schutzklasse": {"type": "string", "title": gettext_lazy("Höchste Schutzklasse"), "required": True,
                         "help": gettext_lazy("SC1, SC2 oder SC3: Daten bis zu dieser Schutzklasse dürfen an dieses "
                                              "Modell gehen.")},
    "tools": {"type": "boolean", "title": gettext_lazy("Kann Werkzeuge aufrufen"),
              "help": gettext_lazy("Das Modell unterstützt „tools“ (function calling). Nur dann kann der Chat selbst in "
                                   "Tabellen nachsehen.")},
}


class KiError(Exception):
    """Fehler, den die Person sehen darf (ohne Zugangsdaten)."""


class HostNichtFreigegeben(KiError):
    pass


class SchluesselAbgelehnt(KiError):
    pass


class KeineAntwort(KiError):
    """Zeitüberschreitung oder nicht erreichbar."""


rang = _models.schutzklasse_rang  # SC1 → 1 … SC3 → 3, Unbekanntes → 0


def anbieter():
    """{key: {"name", "base_url", "max_schutzklasse", "tools"}} aus den Einstellungen des Betriebs."""
    return getattr(settings, "BAUKASTEN_KI_ANBIETER", None) or {}


class AppModell:
    """Ein Modell aus dem KI-Zugang einer App. Für chat() und health() wie eine Verbindung."""

    def __init__(self, zugang, model):
        cfg = anbieter().get(zugang.anbieter) or {}
        self.zugang = zugang
        self.name = model
        self.anbieter_name = cfg.get("name") or zugang.anbieter
        self.description = f"{model} ({self.anbieter_name})"
        self.settings = {"base_url": zugang.base_url or cfg.get("base_url") or "", "model": model,
                         "max_schutzklasse": cfg.get("max_schutzklasse") or "", "tools": bool(cfg.get("tools"))}


def app_modelle(app):
    """Modelle aus den KI-Zugängen der App, in der gespeicherten Reihenfolge."""
    if app is None or not getattr(app, "pk", None):
        return []
    result = []
    for zugang in app.ki_zugaenge.all():
        if zugang.anbieter not in anbieter():
            continue  # Anbieter hat der Betrieb entfernt
        result += [AppModell(zugang, m) for m in zugang.modelle or [] if str(m).strip()]
    return result


def modelle(app):
    """KI-Modelle, die diese App nutzen darf: zuerst die eigenen der App, dann die aus /admin/."""
    from ..models import Connection

    return app_modelle(app) + [
        c for c in Connection.objects.filter(kind=Connection.KI, active=True).prefetch_related("apps")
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
        raise KiError(_("Für diese App ist kein KI-Modell eingerichtet. Verwalter der App richten es im "
                        "Designer unter „KI-Modelle“ ein (Anbieter, API-Schlüssel, Modell)."))
    passend = [c for c in kandidaten if rang((c.settings or {}).get("max_schutzklasse")) >= noetig]
    if not passend:
        raise KiError(_("Kein freigegebenes KI-Modell darf Daten der Schutzklasse %(sc)s verarbeiten.")
                      % {"sc": str(schutzklasse).upper()})
    return passend[0]


def _config(connection):
    if isinstance(connection, AppModell):
        values = dict(connection.settings)
        if connection.zugang.api_key:
            values["api_key"] = geheim.entschluesseln(connection.zugang.api_key)
            if values["api_key"] is None:
                raise KiError(_("Der API-Schlüssel für %(anbieter)s lässt sich nicht mehr lesen. Bitte im Designer "
                                "unter „KI-Modelle“ neu eingeben.") % {"anbieter": connection.anbieter_name})
        base = str(values.get("base_url") or "").rstrip("/")
        if not base:
            raise KiError(_("Für %(anbieter)s fehlt die Adresse. Der Betrieb trägt sie ein (KI_…_URL), oder "
                            "Verwalter der App geben eine eigene an.") % {"anbieter": connection.anbieter_name})
        return base, values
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
    return _anfrage(base, values.get("api_key"), connection.name, path, body, timeout)


def _anfrage(base, api_key, name, path, body, timeout):
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        response = http_request("POST" if body is not None else "GET", base + path, headers=headers,
                                data=json.dumps(body) if body is not None else None, timeout=timeout)
    except HttpNotAllowed as exc:
        raise HostNichtFreigegeben(str(exc)) from exc
    except requests.Timeout as exc:
        raise KeineAntwort(_("Das KI-Modell hat nicht rechtzeitig geantwortet.")) from exc
    except requests.RequestException as exc:
        log.warning("KI-Modell %s nicht erreichbar: %s", name, type(exc).__name__)
        raise KeineAntwort(_("Das KI-Modell ist gerade nicht erreichbar.")) from exc
    if response.status_code >= 400:
        log.warning("KI-Modell %s antwortet mit HTTP %s", name, response.status_code)
        if response.status_code in (401, 403):
            raise SchluesselAbgelehnt(_("Das KI-Modell lehnt den Schlüssel ab (HTTP %(code)s).") % {"code": response.status_code})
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


def adresse(key, eigene=""):
    """Basis-URL für einen Anbieter: eigene Adresse der App oder die des Betriebs."""
    return (str(eigene or "").strip() or (anbieter().get(key) or {}).get("base_url") or "").rstrip("/")


def modelle_laden(key, api_key, eigene_adresse="", timeout=10):
    """Namen der Modelle, die der Anbieter mit diesem Schlüssel anbietet (GET /models, OpenAI-Format).

    Die Adresse ist die gespeicherte der App oder die des Betriebs, nie eine aus der Anfrage."""
    base = adresse(key, eigene_adresse)
    data = _anfrage(base, api_key, key, "/models", None, timeout)
    items = data.get("data") if isinstance(data, dict) else data
    namen = {str(item.get("id") if isinstance(item, dict) else item).strip() for item in items or []}
    return sorted(n for n in namen if n and n != "None")[:500]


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
