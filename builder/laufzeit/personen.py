"""Personensuche für Felder vom Typ „Person“ in Formularen einer App.

Antworten bekommt nur, wer die App benutzen darf. Geliefert werden Name und Benutzername, keine
E-Mail-Adressen; kürzere Eingaben als zwei Zeichen liefern nichts (kein Durchblättern aller Konten).
"""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from ..kern import personen
from ..kern.policy import BENUTZEN, pruefe
from ..models import App


@login_required
@require_GET
def personen_suche(request, app):
    """GET ?q=… → {"results": [{"username", "name"}]}"""
    app = get_object_or_404(App, slug=app)
    pruefe(request.user, BENUTZEN, app)
    results = [{"username": p.get_username(), "name": p.get_full_name()}
               for p in personen.suche(request.GET.get("q", "")[:100])]
    response = JsonResponse({"results": results})
    response["Cache-Control"] = "no-store"
    return response
