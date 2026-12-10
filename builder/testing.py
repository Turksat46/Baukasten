"""Hilfen für Tests eigener Bausteine (auch für Bausteine in Erweiterungen).

    from builder.testing import render_baustein

    html = render_baustein(app, "kpi_ampel", user=nutzer, entity="gerate", grenze=10)
    self.assertIn("rot", html)

render_baustein baut einen Baustein mit den Standard-Einstellungen plus den übergebenen,
rendert ihn wie auf einer echten Seite (mit Rechten und Bedingungen) und gibt das HTML zurück.
"""
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.base import SessionBase
from django.test import RequestFactory

from .bausteine.blocks import make_block, render_block


def request_for(user=None, path="/", params=None):
    request = RequestFactory().get(path, params or {})
    request.user = user or AnonymousUser()
    request.session = SessionBase()
    request._messages = FallbackStorage(request)
    return request


def render_baustein(app, type_key, user=None, params=None, **props):
    """HTML des Bausteins ``type_key`` in ``app`` (None, wenn ein Skript ihn verbirgt)."""
    block = make_block(type_key, **props)
    return render_block(request_for(user, f"/a/{app.slug}/", params), app, block)
