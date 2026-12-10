"""Nur-lesen-Modus (Wartung): ansehen ja, speichern nein.

Für die seltenen Fälle, in denen ein Update nicht unterbrechungsfrei geht (Major-Update mit großer
Datenumstellung, Datenbank-Umzug, Rücksicherung). Normale Updates brauchen ihn nicht: Alte und
neue Pods laufen beim Ausrollen kurz nebeneinander.

Eingeschaltet über /admin/ → Einstellungen („Nur lesen“) oder die Umgebung (READ_ONLY=1). Dann:
- jede ändernde Anfrage (POST, PUT, PATCH, DELETE) bekommt 503, außer An-/Abmelden, Sprache und
  Superuser (die den Modus ja auch wieder ausschalten müssen);
- API und MCP antworten mit JSON und Retry-After;
- geplante Skripte, Abgleiche und Automatisierungen starten nicht neu (builder/scripting/worker.py);
- alle sehen ein Wartungs-Band (builder/laufzeit/meldungen.py).
"""
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.translation import gettext as _

from . import platform

SAFE = {"GET", "HEAD", "OPTIONS", "TRACE"}
ERLAUBT = ("/login/", "/logout/", "/i18n/", "/oidc/", "/healthz", "/readyz", "/metrics")
RETRY_AFTER = "300"


def gesperrt(request):
    """True, wenn diese Anfrage gerade wegen Wartung abgewiesen wird."""
    if request.method in SAFE or request.path.startswith(ERLAUBT):
        return False
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and user.is_superuser:
        return False
    return platform.read_only()


class NurLesenMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not gesperrt(request):
            return self.get_response(request)
        text = platform.value("read_only_text") or ""
        if request.path.startswith(("/api/", "/mcp/")) or "application/json" in request.headers.get("Accept", ""):
            response = JsonResponse({"error": _("Der Baukasten wird gerade gewartet: Ansehen geht, Speichern nicht."),
                                     "detail": text, "read_only": True}, status=503)
        else:
            response = render(request, "nur_lesen.html", {"wartung_text": text}, status=503)
        response["Retry-After"] = RETRY_AFTER
        return response
