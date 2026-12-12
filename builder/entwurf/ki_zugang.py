"""KI-Modelle einer App: Anbieter wählen, API-Schlüssel hinterlegen, Modelle laden oder eintippen.

Nur Verwalter der App (Eigentümerin, Admins) dürfen ändern und Modelle beim Anbieter abfragen; wer
die App nur bearbeitet, sieht Anbieter und Modelle, aber keinen Schlüssel. Der Schlüssel wird
verschlüsselt gespeichert (builder/anbindung/geheim.py) und nie wieder an den Browser geschickt:
Die Oberfläche zeigt nur „hinterlegt (…abcd)“. Ein leeres Feld beim Speichern behält ihn.
"""
import json
import re
from urllib.parse import urlparse

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from ..anbindung import geheim, ki
from ..anbindung.services import _is_forbidden_host
from ..kern import audit, policy
from ..models import App, AppKiZugang
from .designer import designer_required

MAX_MODELLE = 30
MODELLNAME = re.compile(r"^[\w.:/@+-]{1,120}$")


class Ungueltig(Exception):
    pass


def modelle_aus(post):
    """Gewählte Modelle (Häkchen) und eingetippte (Komma, Zeilen) zu einer Liste ohne Doppelte."""
    namen = list(post.getlist("modell"))
    namen += re.split(r"[,;\n]", post.get("modelle_frei", ""))
    result = []
    for name in (n.strip() for n in namen):
        if not name or name in result:
            continue
        if not MODELLNAME.match(name):
            raise Ungueltig(_("„%(name)s“ ist kein gültiger Modellname.") % {"name": name[:60]})
        result.append(name)
    if len(result) > MAX_MODELLE:
        raise Ungueltig(_("Höchstens %(n)s Modelle je Anbieter.") % {"n": MAX_MODELLE})
    return result


def eigene_adresse(text):
    """Leer oder eine https/http-Adresse, deren Host freigegeben ist (HTTP_ALLOWED_HOSTS)."""
    text = str(text or "").strip().rstrip("/")
    if not text:
        return ""
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or len(text) > 300:
        raise Ungueltig(_("Die Adresse muss mit https:// beginnen, z. B. https://litellm.example.com/v1."))
    if _is_forbidden_host(parsed.hostname) or parsed.hostname not in settings.BAUKASTEN_HTTP_ALLOWED_HOSTS:
        raise Ungueltig(_("Der Host „%(host)s“ ist nicht freigegeben. Der Betrieb trägt ihn in "
                          "HTTP_ALLOWED_HOSTS ein.") % {"host": parsed.hostname})
    return text


def speichern(request, app):
    """POST kind=ki aus der App-Übersicht. Wirft PermissionDenied ohne Verwalter-Recht."""
    policy.pruefe(request.user, policy.VERWALTEN, app)
    key = request.POST.get("anbieter", "")
    if key not in ki.anbieter():
        messages.error(request, _("Bitte einen Anbieter wählen."))
        return
    zugang = AppKiZugang.objects.filter(app=app, anbieter=key).first()
    name = ki.anbieter()[key]["name"]
    if request.POST.get("action") == "delete":
        if zugang:
            zugang.delete()
            audit.log("delete", "ki", app=app, target_id=key, label=name, note="KI-Zugang entfernt")
            messages.success(request, _("KI-Zugang zu %(name)s entfernt.") % {"name": name})
        return
    try:
        modelle = modelle_aus(request.POST)
        adresse = eigene_adresse(request.POST.get("base_url"))
    except Ungueltig as exc:
        messages.error(request, str(exc))
        return
    neu = zugang is None
    zugang = zugang or AppKiZugang(app=app, anbieter=key)
    vorher = {"modelle": list(zugang.modelle or []), "adresse": zugang.base_url}
    api_key = request.POST.get("api_key", "").strip()
    schluessel_neu = bool(api_key)
    if api_key:
        zugang.api_key = geheim.verschluesseln(api_key)
        zugang.api_key_ende = api_key[-4:] if len(api_key) >= 12 else ""
    elif request.POST.get("ohne_schluessel"):
        zugang.api_key, zugang.api_key_ende = "", ""
        schluessel_neu = not neu
    if not modelle:
        messages.error(request, _("Bitte mindestens ein Modell wählen oder eintippen."))
        return
    zugang.modelle, zugang.base_url, zugang.updated_by = modelle, adresse, request.user
    zugang.save()
    changes = {k: [vorher[k], v] for k, v in (("modelle", modelle), ("adresse", adresse)) if vorher[k] != v}
    if schluessel_neu:
        changes["api_key"] = ["***", "***"]  # nur dass, nie was
    audit.log("create" if neu else "update", "ki", app=app, target_id=key, label=name, changes=changes or None,
              note="KI-Zugang eingerichtet" if neu else "KI-Zugang geändert")
    messages.success(request, _("KI-Zugang zu %(name)s gespeichert.") % {"name": name})


def karte(app, user):
    """Daten für designer/_ki.html."""
    zugaenge = {z.anbieter: z for z in app.ki_zugaenge.all()}
    rows = []
    for key, cfg in ki.anbieter().items():
        zugang = zugaenge.get(key)
        rows.append({
            "key": key, "name": cfg["name"], "base_url": cfg["base_url"], "schutzklasse": cfg["max_schutzklasse"],
            "tools": cfg["tools"], "zugang": zugang,
            "schluessel_lesbar": bool(zugang and zugang.api_key and geheim.entschluesseln(zugang.api_key) is not None),
        })
    daten = {r["key"]: {"modelle": list(r["zugang"].modelle or []) if r["zugang"] else [],
                        "hinterlegt": bool(r["zugang"] and r["zugang"].api_key),
                        "base_url": r["zugang"].base_url if r["zugang"] else ""} for r in rows}
    return {"ki_anbieter": rows, "ki_eingerichtet": [r for r in rows if r["zugang"]], "ki_daten": daten,
            "ki_verwalten": policy.darf(user, policy.VERWALTEN, app)}


@designer_required
@require_POST
def modelle_abfragen(request, app):
    """Modelle beim Anbieter abfragen (GET /models) – mit dem eingetippten oder dem gespeicherten Schlüssel."""
    app = get_object_or_404(App, slug=app)
    policy.pruefe(request.user, policy.VERWALTEN, app)
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        data = {}
    key = str(data.get("anbieter") or "")
    if key not in ki.anbieter():
        return _fehler(_("Diesen Anbieter gibt es nicht."))
    zugang = AppKiZugang.objects.filter(app=app, anbieter=key).first()
    # Adresse nur gespeichert oder vom Betrieb: Eine Adresse aus der Anfrage wird nie aufgerufen.
    adresse = zugang.base_url if zugang else ""
    if not ki.adresse(key, adresse):
        return _fehler(_("Für diesen Anbieter ist keine Adresse eingetragen. Eine eigene Adresse bitte "
                         "zuerst speichern."))
    api_key = str(data.get("api_key") or "").strip()
    if not api_key and zugang:
        api_key = geheim.entschluesseln(zugang.api_key)
    try:
        namen = ki.modelle_laden(key, api_key, adresse)
    except ki.SchluesselAbgelehnt:
        return _fehler(_("Der Anbieter lehnt den API-Schlüssel ab."))
    except ki.HostNichtFreigegeben:
        return _fehler(_("Der Host des Anbieters ist nicht freigegeben (HTTP_ALLOWED_HOSTS)."))
    except ki.KeineAntwort:
        return _fehler(_("Der Anbieter ist gerade nicht erreichbar."))
    except ki.KiError:
        return _fehler(_("Der Anbieter hat keine Modellliste geliefert. Bitte die Modelle eintippen."))
    return JsonResponse({"models": namen})


def _fehler(text):
    return JsonResponse({"error": text}, status=400)
