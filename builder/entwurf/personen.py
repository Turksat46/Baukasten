"""Personensuche für „Mitbearbeiter einladen“: Auswahlliste statt Benutzernamen raten.

Die Suche läuft auf dem Server, damit auch bei vielen Konten nur wenige Treffer an den Browser
gehen. Antworten bekommt nur, wer die Mitbearbeiter dieser App verwalten darf (Eigentümerin,
Admins); alle anderen sehen keine Namensliste. Vorgeschlagen werden nur Konten, die sich
tatsächlich einladen lassen: aktiv, mit Designer-Recht (bei Automatisierungen zusätzlich
Automatisierer) und noch nicht Eigentümerin oder Mitbearbeiter.

Mit Keycloak/OIDC gibt es ein Konto erst nach der ersten Anmeldung im Baukasten; wer sich nie
angemeldet hat, taucht hier nicht auf.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Permission
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from ..kern import policy
from ..models import App

MIN_ZEICHEN = 2   # kürzere Eingaben liefern nichts: kein Durchblättern aller Konten
MAX_TREFFER = 10


def _mit_recht(codename):
    """Bedingung „hat das Recht builder.<codename>“ (direkt, über eine Gruppe oder als Superuser)."""
    perm = Permission.objects.filter(content_type__app_label="builder", codename=codename).first()
    bedingung = Q(is_superuser=True)
    if perm is not None:
        bedingung |= Q(user_permissions=perm) | Q(groups__permissions=perm)
    return bedingung


def einladbar(app):
    """Konten, die man zur App einladen könnte (gleiche Regeln wie beim Einladen in designer._share)."""
    leute = get_user_model().objects.filter(is_active=True).filter(Q(is_staff=True) | _mit_recht("design_apps"))
    if app.is_automation:
        leute = leute.filter(_mit_recht("automate_apps"))
    if app.created_by_id:
        leute = leute.exclude(pk=app.created_by_id)
    return leute.exclude(pk__in=app.editors.values("pk"))


def suche(app, text):
    """Bis zu MAX_TREFFER Konten, auf die jedes Wort der Eingabe passt (Benutzername, Vor-,
    Nachname oder E-Mail). „anna mül“ findet also Anna Müller."""
    woerter = text.split()
    if len(text.strip()) < MIN_ZEICHEN or not woerter:
        return []
    leute = einladbar(app)
    for wort in woerter[:5]:
        leute = leute.filter(Q(username__icontains=wort) | Q(first_name__icontains=wort)
                             | Q(last_name__icontains=wort) | Q(email__icontains=wort))
    # Distinct über die Primärschlüssel, weil die Rechte-Bedingung über Gruppen Zeilen verdoppeln kann
    pks = list(leute.values_list("pk", flat=True).distinct()[:200])
    treffer = get_user_model().objects.filter(pk__in=pks).order_by("last_name", "first_name", "username")
    return list(treffer[:MAX_TREFFER])


@login_required
@require_GET
def mitbearbeiter_suche(request, app):
    """GET ?q=… → {"results": [{"username", "name", "email"}]} für das Feld „Einladen“."""
    policy.pruefe(request.user, policy.DESIGNEN)
    app = get_object_or_404(App, slug=app)
    policy.pruefe(request.user, policy.VERWALTEN, app)
    ergebnis = [{"username": person.get_username(), "name": person.get_full_name(), "email": person.email}
                for person in suche(app, request.GET.get("q", "")[:100])]
    response = JsonResponse({"results": ergebnis})
    response["Cache-Control"] = "no-store"
    return response
