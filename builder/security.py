"""Schutz an der Anwendungsgrenze: Anmelde-Drosselung, Content-Security-Policy, API-Begrenzung.

Alles lässt sich über Umgebungsvariablen einstellen (Handbuch „Sicherheit“):

- LOGIN_MAX_FAILURES / LOGIN_LOCK_MINUTES: nach so vielen Fehlversuchen je Konto oder je
  Adresse ist die Anmeldung so lange gesperrt (gilt für /login/ und /admin/login/).
- CSP: ``on`` (Standard), ``report-only`` oder ``off``.
- API_RATE: Anfragen je API-Schlüssel und Minute (0 = keine Grenze).
"""
import time

from django import forms
from django.conf import settings
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.signals import user_login_failed
from django.core.cache import cache
from django.dispatch import receiver
from django.utils.translation import gettext as _

# ---------------------------------------------------------------- Anmelde-Drosselung


def _client_ip(request):
    return (request.META.get("REMOTE_ADDR") or "") if request is not None else ""


def _keys(username, request):
    keys = []
    if username:
        keys.append("anmeldung:konto:" + str(username).strip().casefold()[:150])
    ip = _client_ip(request)
    if ip:
        keys.append("anmeldung:adresse:" + ip)
    return keys


def _ip_limit():
    # Hinter einem Ingress teilen sich viele Personen eine Adresse: dort großzügiger zählen.
    return settings.BAUKASTEN_LOGIN_MAX_FAILURES * 5


def login_locked(username, request):
    """Wie viele Minuten die Anmeldung noch gesperrt ist (0 = nicht gesperrt)."""
    limit = settings.BAUKASTEN_LOGIN_MAX_FAILURES
    if not limit:
        return 0
    for key in _keys(username, request):
        entry = cache.get(key)
        if not entry:
            continue
        count, until = entry
        allowed = _ip_limit() if key.startswith("anmeldung:adresse:") else limit
        if count >= allowed and until > time.time():
            return max(1, int((until - time.time() + 59) // 60))
    return 0


def register_failure(username, request):
    if not settings.BAUKASTEN_LOGIN_MAX_FAILURES:
        return
    lock_seconds = settings.BAUKASTEN_LOGIN_LOCK_MINUTES * 60
    for key in _keys(username, request):
        count, _until = cache.get(key) or (0, 0)
        cache.set(key, (count + 1, time.time() + lock_seconds), lock_seconds)


def reset_failures(username, request):
    for key in _keys(username, request):
        if key.startswith("anmeldung:konto:"):
            cache.delete(key)


@receiver(user_login_failed)
def _count_failure(sender, credentials, request=None, **kwargs):
    register_failure((credentials or {}).get("username"), request)


class _ThrottleMixin:
    throttled = False

    def clean(self):
        username = self.data.get("username")
        minutes = login_locked(username, self.request)
        if minutes:
            self.throttled = True
            raise forms.ValidationError(
                _("Zu viele fehlgeschlagene Anmeldungen. Bitte in %(minutes)s Minuten erneut versuchen.")
                % {"minutes": minutes},
                code="throttled",
            )
        cleaned = super().clean()
        reset_failures(username, self.request)
        return cleaned


class ThrottledAuthenticationForm(_ThrottleMixin, AuthenticationForm):
    pass


class ThrottledAdminAuthenticationForm(_ThrottleMixin, AdminAuthenticationForm):
    pass
