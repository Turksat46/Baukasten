"""Schutz an der Anwendungsgrenze: Anmelde-Drosselung, Content-Security-Policy, API-Begrenzung.

Alles lässt sich über Umgebungsvariablen einstellen (Handbuch „Sicherheit“):

- LOGIN_MAX_FAILURES / LOGIN_LOCK_MINUTES: nach so vielen Fehlversuchen je Konto oder je
  Adresse ist die Anmeldung so lange gesperrt (gilt für /login/ und /admin/login/).
- PROXY_HOPS: so viele Proxys (Ingress, Load Balancer) stehen vor der App; die Adresse der
  Person kommt dann aus X-Forwarded-For statt aus REMOTE_ADDR (siehe client_ip).
- CSP: ``on`` (Standard), ``report-only`` oder ``off``.
- API_RATE: Anfragen je API-Schlüssel und Minute (0 = keine Grenze).
"""
import secrets
import time
from urllib.parse import urlparse

from django import forms
from django.conf import settings
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.signals import user_login_failed
from django.core.cache import cache
from django.dispatch import receiver
from django.utils.translation import gettext as _

# ---------------------------------------------------------------- Anmelde-Drosselung


def client_ip(request):
    """Adresse der Person, die die Anfrage stellt.

    Hinter einem Ingress ist REMOTE_ADDR immer die Adresse des Ingress-Controllers, alle Personen
    hätten also dieselbe Adresse. Mit PROXY_HOPS=n zählt die n-te Adresse von rechts in
    X-Forwarded-For: Jeder Proxy hängt die Adresse an, von der er die Anfrage bekommen hat. Was
    weiter links steht, kann die Person selbst mitschicken und wird deshalb nicht beachtet.
    Fehlt der Header oder hat er zu wenige Einträge, gilt REMOTE_ADDR."""
    if request is None:
        return ""
    remote = request.META.get("REMOTE_ADDR") or ""
    hops = getattr(settings, "BAUKASTEN_PROXY_HOPS", 0)
    if hops <= 0:
        return remote
    forwarded = [part.strip() for part in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")]
    forwarded = [part for part in forwarded if part]
    if len(forwarded) < hops:
        return remote
    return forwarded[-hops][:64] or remote


def _keys(username, request):
    keys = []
    if username:
        keys.append("anmeldung:konto:" + str(username).strip().casefold()[:150])
    ip = client_ip(request)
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


# ---------------------------------------------------------------- Content-Security-Policy


def _origin(url):
    parsed = urlparse(str(url or ""))
    return f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme in ("http", "https") and parsed.netloc else ""


def _embed_hosts():
    """Hosts für den Baustein „Einbettung“ (EMBED_HOSTS und Einbettungs-Plugins), falls vorhanden."""
    hosts = set(getattr(settings, "BAUKASTEN_EMBED_HOSTS", []) or [])
    try:
        from ..anbindung import plugins

        for provider in getattr(plugins, "EMBEDS", {}).values():
            hosts.update(provider.hosts())
    except Exception:  # noqa: BLE001 - ohne Plugins: nur EMBED_HOSTS
        pass
    return sorted(h for h in hosts if h)


def content_security_policy(nonce):
    tableau = " ".join(f"https://{h}" for h in settings.BAUKASTEN_TABLEAU_HOSTS)
    embeds = " ".join(f"https://{h}" for h in _embed_hosts())
    form_targets = " ".join(filter(None, [_origin(getattr(settings, "OIDC_ISSUER", ""))]))
    parts = [
        "default-src 'self'",
        f"script-src 'self' 'nonce-{nonce}' {tableau}".strip(),
        "style-src 'self' 'unsafe-inline'",  # style-Attribute in Vorlagen und Diagrammen
        "img-src 'self' data: blob: https:",  # Baustein „Bild“ darf Bilder von https-Adressen zeigen
        "font-src 'self' data:",
        f"connect-src 'self' {tableau}".strip(),
        f"frame-src 'self' {tableau} {embeds}".strip(),
        "worker-src 'self' blob:",
        "manifest-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        f"form-action 'self' {form_targets}".strip(),
        "frame-ancestors 'self'",
    ]
    return "; ".join(parts)


class SecurityHeadersMiddleware:
    """Setzt je Antwort eine Content-Security-Policy mit Nonce für die wenigen Inline-Skripte.

    Antworten mit eigener Policy (z. B. die JavaScript-Sandbox) bleiben unverändert."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        nonce = secrets.token_urlsafe(16)
        request.csp_nonce = nonce
        response = self.get_response(request)
        mode = settings.BAUKASTEN_CSP
        if mode == "off" or "Content-Security-Policy" in response:
            return response
        header = "Content-Security-Policy-Report-Only" if mode == "report-only" else "Content-Security-Policy"
        response.setdefault(header, content_security_policy(nonce))
        # camera=(self): Der Baustein „Scannen“ liest Codes mit der Handy-Kamera (shopfloor.js, getUserMedia).
        response.setdefault("Permissions-Policy", "camera=(self), microphone=(), geolocation=(), payment=(), usb=()")
        return response


# ---------------------------------------------------------------- API-Begrenzung


def api_allowed(key_id, anzahl=1):
    """Höchstens API_RATE Anfragen je Schlüssel und Minute, API und MCP zusammen (über alle Pods, über den Cache)."""
    limit = settings.BAUKASTEN_API_RATE
    if not limit:
        return True
    bucket = f"api:{key_id}:{int(time.time() // 60)}"
    cache.add(bucket, 0, 90)
    try:
        return cache.incr(bucket, anzahl) <= limit
    except ValueError:
        cache.set(bucket, anzahl, 90)
        return True
