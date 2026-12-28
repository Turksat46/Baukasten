"""Tafel: gekoppelter Bildschirm in der Halle zeigt freigegebene Seiten reihum (ADR 0019).

Alle Adressen unter /tafel/ und nur sie lesen das Geräte-Cookie (builder/kern/geraete.py). Die Hülle
(/tafel/) lädt die Seiten einzeln nach (static/builder/tafel.js); fällt das Netz aus, bleibt so die
letzte Anzeige stehen. Welche Seite als nächste kommt, entscheidet der Server bei jedem Wechsel neu:
Geänderte Freigaben gelten ohne Neuladen des Bildschirms.

Nur lesend: Die Rechte entscheidet policy.py über GeraeteNutzer. Zusätzlich fallen Bausteine zum Bedienen
weg, JavaScript-Skripte werden nicht ausgeliefert, Python-Skripte laufen ohne Schreibzugriff
(scripting/triggers.run_page), und Parameter der Adresse zählen nicht: Zu sehen ist nur, was die Seite
ohne Zutun zeigt.
"""
import hashlib
import re

from django.conf import settings
from django.http import HttpResponse, JsonResponse, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from ..bausteine.blocks import all_types, render_block, render_layout
from ..kern import app_i18n, freigaben, geraete
from ..kern.page_path import set_page_path
from ..kern.policy import NUR_BEDIENUNG, SEHEN, darf, darf_lesen_in, geraete_seiten, sichtbare_seiten
from ..kern.security import content_security_policy
from ..models import App, Attachment, Page
from ..scripting.triggers import run_page

BILD = re.compile(r"""(?P<vor>\b(?:src|href)=(?P<q>["']))/a/(?P<app>[-a-zA-Z0-9_]+)/bild/"""
                  r"""(?P<name>[0-9a-f]{64}\.(?:png|jpg|gif|webp))(?P=q)""")


def _geraet(request):
    """Aktives Gerät zu dieser Anfrage (danach gilt request.user = GeraeteNutzer) oder None."""
    device = geraete.finde(request)
    if device is None or not device.active:
        return None
    geraete.verwende(request, device)
    return device


def _kein_zugang():
    return HttpResponse(status=401)  # tafel.js lädt dann /tafel/ neu und landet bei der Kopplung


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def tafel(request):
    """Hülle der Tafel oder, ohne Kopplung, die Eingabe des Codes."""
    if request.method == "POST":
        return _koppeln(request)
    device = geraete.finde(request)
    if device is None:
        response = render(request, "builder/tafel_koppeln.html", {"entzogen": geraete.COOKIE in request.COOKIES})
        if geraete.COOKIE in request.COOKIES:
            geraete.loesche_cookie(response)
        return response
    geraete.verwende(request, device)
    if not device.active:
        return render(request, "builder/tafel_koppeln.html", {"pausiert": True, "device": device})
    geraete.gesehen(device)
    response = render(request, "builder/tafel.html", {"device": device, "zeitzone": settings.TIME_ZONE,
                                                      "version": _version(device)})
    geraete.verlaengere_cookie(response, request, device)
    return response


def _koppeln(request):
    minuten = geraete.gesperrt(request)
    if minuten:
        fehler = _("Zu viele falsche Codes. Bitte in %(minutes)s Minuten erneut versuchen.") % {"minutes": minuten}
        return render(request, "builder/tafel_koppeln.html", {"fehler": fehler}, status=429)
    device, token = geraete.koppeln(request.POST.get("code"), request)
    if device is None:
        geraete.fehlversuch(request)
        fehler = _("Der Code stimmt nicht oder ist abgelaufen. Einen neuen gibt es im Baukasten unter „Geräte“.")
        return render(request, "builder/tafel_koppeln.html", {"fehler": fehler}, status=400)
    response = redirect("tafel")
    geraete.setze_cookie(response, token)
    return response


def _version(device):
    """Ändert sich das, lädt sich die Hülle neu: neue Version des Baukastens, anderes Erscheinungsbild oder andere
    Content-Security-Policy. Die gilt im Browser so, wie sie beim Laden der Hülle war: Ein danach freigegebener
    Host (EMBED_HOSTS) bliebe sonst ein blockierter Rahmen ohne Grund."""
    policy = hashlib.sha256(f"{settings.BAUKASTEN_CSP}\n{content_security_policy('')}".encode()).hexdigest()[:12]
    return f"{settings.BAUKASTEN_VERSION}/{device.theme}/{policy}"


@never_cache
@require_GET
def puls(request):
    """Lebenszeichen, etwa alle 20 Sekunden: 204, oder 401, sobald der Zugang entzogen ist."""
    device = _geraet(request)
    if device is None:
        return _kein_zugang()
    geraete.gesehen(device)
    return HttpResponse(status=204)


def _naechste_seite(device, nach):
    pages = list(geraete_seiten(device))
    index = next((i for i, p in enumerate(pages) if str(p.pk) == nach), -1)
    position = (index + 1) % len(pages) if pages else 0
    return (pages[position] if pages else None), position + 1, len(pages)


def _vorbereiten(request, page):
    app_i18n.activate(page.app)
    set_page_path(request, reverse("tafel"))
    request.GET = QueryDict()  # keine Filter, kein ?id=…: nur, was die Seite von sich aus zeigt


def _bilder(request, app, html):
    """Bilder der App und der fremden Tabellen, die sie auf dieser Tafel zeigt (ADR 0018), über /tafel/bild/
    holen: Das Geräte-Cookie gilt unter /a/… nicht."""
    device = request.geraet
    quellen = {app.slug}
    if any(match["app"] != app.slug for match in BILD.finditer(html)):
        quellen |= {e.app.slug for e in freigaben.fremde(app).values() if darf_lesen_in(request.user, app, e)}

    def ersetzen(match):
        if match["app"] not in quellen:
            return match[0]
        url = reverse("tafel_bild", args=[match["app"], match["name"]])
        return f"{match['vor']}{url}?s={geraete.bild_signatur(device, match['app'], match['name'])}{match['q']}"

    return BILD.sub(ersetzen, html)


@never_cache
@require_GET
def naechste(request):
    """Die nächste Seite nach ?nach=<Nummer> als JSON mit fertigem HTML."""
    device = _geraet(request)
    if device is None:
        return _kein_zugang()
    geraete.gesehen(device)
    page, position, count = _naechste_seite(device, request.GET.get("nach") or "")
    data = {"version": _version(device), "jetzt": int(timezone.now().timestamp() * 1000), "geraet": device.name,
            "dauer": device.rotation_seconds, "position": position, "anzahl": count, "seite": None, "titel": "", "app": "", "html": ""}
    if page is not None:
        _vorbereiten(request, page)
        layout = [b for b in page.layout or [] if b.get("type") not in NUR_BEDIENUNG]
        overrides, notes, errors = run_page(request, page.app, page)
        html = render_to_string("builder/tafel_seite.html", {
            "blocks": render_layout(request, page.app, page, layout=layout, overrides=overrides,
                                    lazy=settings.BAUKASTEN_LAZY_QUERIES),
            "notes": notes, "script_failed": bool(errors)}, request=request)
        data.update(seite=page.pk, titel=app_i18n.t(page.title), app=app_i18n.t(page.app.name),
                    html=_bilder(request, page.app, html))
    response = JsonResponse(data)
    geraete.verlaengere_cookie(response, request, device)  # auch wenn die Tafel monatelang durchläuft
    return response


@never_cache
@require_GET
def baustein(request, seite, block):
    """Ein Baustein der angezeigten Seite (automatische Aktualisierung, nachladende Abfragen)."""
    device = _geraet(request)
    if device is None:
        return _kein_zugang()
    page = Page.objects.select_related("app").filter(pk=seite).first()
    if page is None or not darf(request.user, SEHEN, page):
        return HttpResponse(status=404)
    found = next((b for b in page.layout or [] if b.get("id") == block), None)
    if found is None or found.get("type") in NUR_BEDIENUNG:
        return HttpResponse(status=404)
    _vorbereiten(request, page)
    overrides = run_page(request, page.app, page)[0] if found.get("name") else {}
    html = render_block(request, page.app, found, all_types(), overrides) or ""
    return HttpResponse(_bilder(request, page.app, html))


@require_GET
def bild(request, app, name):
    """Foto oder Bild aus formatiertem Text, dessen Adresse der Server diesem Gerät gezeigt hat. Aus einer App
    ohne eigene Seite auf der Tafel nur, wenn es in einer Tabelle steht, die eine freigegebene Seite zeigt."""
    from .views import attachment_response, shared_image

    device = _geraet(request)
    if device is None:
        return _kein_zugang()
    target = App.objects.filter(slug=app, kind=App.APP).first()
    if (target is None or not geraete.bild_erlaubt(device, app, name, request.GET.get("s"))
            or not (sichtbare_seiten(request.user, target).exists()
                    or shared_image(request.user, target, name.split(".", 1)[0]))):
        return HttpResponse(status=404)
    response = attachment_response(get_object_or_404(Attachment, app=target, sha256=name.split(".", 1)[0]))
    response["Cache-Control"] = "private, max-age=3600"
    return response
