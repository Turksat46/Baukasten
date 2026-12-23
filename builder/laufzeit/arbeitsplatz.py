"""Linie und Station dieses Browsers setzen (Baustein „Arbeitsplatz“, builder/bausteine/arbeitsplatz/)."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from ..bausteine.arbeitsplatz import auswahl
from ..kern import kontext
from ..kern.policy import sichtbare_seiten
from .views import get_app, safe_next


def _erlaubt(wert, werte, jetzt):
    return wert in ("", jetzt) or any(wert == w for w, _anzeige in werte)


@login_required
@require_POST
def setzen(request, app, block):
    """Nur Werte, die der Baustein dieser Person auf einer sichtbaren Seite anbietet, oder leer."""
    if getattr(request, "geraet", None) is not None:
        raise PermissionDenied  # gekoppelte Geräte bringen ihren Platz mit
    app = get_app(request, app)
    bausteine = [b for seite in sichtbare_seiten(request.user, app) for b in seite.layout or []
                 if isinstance(b, dict) and b.get("id") == block and b.get("type") == "arbeitsplatz"]
    if not bausteine:
        return HttpResponse(status=404)
    zurueck = redirect(safe_next(request, reverse("page", args=[app.slug])))
    jetzt = kontext.arbeitsplatz(request)
    linie = str(request.POST.get("linie") or "").strip()
    for baustein in bausteine:  # Kopien einer Seite können dieselbe Baustein-ID haben
        linien, stationen = auswahl(request.user, app, baustein.get("props") or {})
        if linien is None:
            continue
        if stationen is None:  # ohne Stationsfeld: Die Station bleibt nur, wenn die Linie bleibt
            station = jetzt["station"] if linie == jetzt["linie"] else ""
        else:
            station = str(request.POST.get("station") or "").strip()
        if _erlaubt(linie, linien, jetzt["linie"]) and _erlaubt(station, stationen or [], jetzt["station"]):
            kontext.merke_arbeitsplatz(zurueck, linie, station)
            messages.success(request, _("Der Platz ist in diesem Browser gemerkt.") if linie or station
                             else _("Für diesen Browser ist kein Platz mehr eingestellt."))
            return zurueck
    messages.error(request, _("Diese Linie oder Station steht hier nicht zur Wahl."))
    return zurueck
