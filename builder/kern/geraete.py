"""Geräte-Zugang: ein gekoppelter Bildschirm („Tafel“) zeigt Seiten ohne Personen-Anmeldung (ADR 0019).

- Koppeln: Im Baukasten entsteht ein kurzer Code (15 Minuten, einmal verwendbar). Am Bildschirm unter
  /tafel/ eingegeben, tauscht er sich gegen ein zufälliges, langlebiges Token im Cookie.
- Code und Token liegen in der Datenbank nur als Hash.
- Das Cookie hat den Pfad /tafel/ und wird nur dort gelesen (builder/laufzeit/tafel.py). Auf allen anderen
  Adressen bedeutet es nichts: Es meldet niemanden an und ändert keine Rechte einer angemeldeten Person.
- Was das Gerät sehen darf, entscheidet builder/kern/policy.py anhand von GeraeteNutzer.
"""
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.core import signing
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from ..models import Device
from . import audit, platform
from .security import client_ip, login_locked, register_failure

COOKIE = "baukasten_geraet"
COOKIE_TAGE = 400  # mehr lassen Browser nicht zu; /tafel/ verlängert bei jedem Öffnen
CODE_MINUTEN = 15
CODE_ZEICHEN = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # ohne 0/O und 1/I, die man auf Distanz verwechselt
CODE_LAENGE = 8
GESEHEN_SEKUNDEN = 55  # last_seen höchstens etwa einmal je Minute schreiben
ONLINE_SEKUNDEN = 180


class GeraeteNutzer(AnonymousUser):
    """request.user einer Anfrage von einem gekoppelten Gerät: nicht angemeldet, keine Gruppen, nur lesend."""

    first_name = last_name = email = ""

    def __init__(self, geraet):
        self.geraet = geraet

    def __str__(self):
        return f"Gerät {self.geraet.name}"

    # AnonymousUser setzt alle Anonymen gleich; Geräte sind nur sich selbst gleich.
    def __eq__(self, other):
        return isinstance(other, GeraeteNutzer) and other.geraet.pk == self.geraet.pk

    def __hash__(self):
        return hash(("geraet", self.geraet.pk))

    def get_full_name(self):
        return ""

    def get_short_name(self):
        return ""


# ---------- Koppeln ----------

def _code_hash(code):
    """Mit SECRET_KEY: Aus einer Kopie der Datenbank allein lässt sich der kurze Code nicht durchprobieren."""
    return salted_hmac("baukasten.geraet.code", code, algorithm="sha256").hexdigest()


def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def code_lesen(text):
    """Eingetippter Code ohne Trennzeichen und Leerzeichen, in Großbuchstaben."""
    return "".join(c for c in str(text or "").upper() if c.isalnum())


def neuer_code(device):
    """Erzeugt einen Kopplungscode. Der Klartext wird nur hier zurückgegeben (Form „ABCD-EFGH“).
    Ein schon gekoppelter Bildschirm läuft weiter, bis der Code benutzt wird."""
    code = "".join(secrets.choice(CODE_ZEICHEN) for _ in range(CODE_LAENGE))
    device.code_hash = _code_hash(code)
    device.code_expires = timezone.now() + timedelta(minutes=CODE_MINUTEN)
    device.save(update_fields=["code_hash", "code_expires"])
    audit.log("update", "device", target_id=device.pk, label=device.name, note="Kopplungscode erzeugt")
    return f"{code[:4]}-{code[4:]}"


def koppeln(text, request):
    """Tauscht einen gültigen Code gegen ein neues Token: (Gerät, Token) oder (None, "").

    Der Code verbraucht sich in einem Schritt mit der Prüfung (bedingtes UPDATE): Zwei Bildschirme mit
    demselben Code bekommen nie beide Zugang. Ein altes Token des Geräts gilt danach nicht mehr."""
    code = code_lesen(text)
    if len(code) != CODE_LAENGE:
        return None, ""
    now = timezone.now()
    offen = Device.objects.filter(code_hash=_code_hash(code), code_expires__gt=now, active=True)
    device = offen.first()
    if device is None:
        return None, ""
    token = "bkg_" + secrets.token_urlsafe(32)
    if offen.filter(pk=device.pk).update(token_hash=_token_hash(token), code_hash="", code_expires=None,
                                         paired_at=now, last_seen=now) != 1:
        return None, ""
    device.refresh_from_db()
    audit.log("pair", "device", target_id=device.pk, label=device.name, note=f"Adresse {client_ip(request)}",
              user=None, actor=f"Gerät {device.name}")
    return device, token


def entziehen(device):
    """Zugang sofort beenden: Token und offener Code gelten nicht mehr."""
    device.token_hash = device.code_hash = ""
    device.code_expires = device.paired_at = None
    device.save(update_fields=["token_hash", "code_hash", "code_expires", "paired_at"])
    audit.log("revoke", "device", target_id=device.pk, label=device.name)


def _sperrname(request):
    return f"tafel-kopplung:{client_ip(request)}"


def gesperrt(request):
    """Minuten, die das Koppeln von dieser Adresse noch gesperrt ist (Grenzen wie bei der Anmeldung,
    aber eigener Zähler: Vertippen am Bildschirm sperrt niemandem die Anmeldung)."""
    return login_locked(_sperrname(request), None)


def fehlversuch(request):
    register_failure(_sperrname(request), None)


# ---------- Anfragen des Geräts ----------

def finde(request):
    """Gerät zum Cookie dieser Anfrage (auch ein pausiertes) oder None."""
    token = request.COOKIES.get(COOKIE) or ""
    if not token.startswith("bkg_") or len(token) > 100:
        return None
    return Device.objects.filter(token_hash=_token_hash(token)).first()


def verwende(request, device):
    """Für diese eine Anfrage gilt das Gerät statt einer Person: Auch wer am selben Browser angemeldet ist,
    sieht unter /tafel/ nur, was das Gerät sehen darf. Die Sitzung der Person bleibt unberührt."""
    request.geraet = device
    request.user = GeraeteNutzer(device)


def gesehen(device):
    now = timezone.now()
    if device.last_seen and (now - device.last_seen).total_seconds() < GESEHEN_SEKUNDEN:
        return
    if platform.read_only():
        return
    Device.objects.filter(pk=device.pk).update(last_seen=now)


def setze_cookie(response, token):
    response.set_cookie(COOKIE, token, max_age=COOKIE_TAGE * 86400, path=reverse("tafel"), httponly=True,
                        secure=settings.SESSION_COOKIE_SECURE, samesite="Lax")


def verlaengere_cookie(response, request, device):
    """Laufzeit verlängern, wenn das Token noch gilt: Wurde inzwischen neu gekoppelt, überschriebe die
    langsame Antwort auf eine alte Anfrage sonst das neue Cookie, und der Bildschirm fragte wieder nach dem Code."""
    if Device.objects.filter(pk=device.pk, token_hash=_token_hash(request.COOKIES[COOKIE])).exists():
        setze_cookie(response, request.COOKIES[COOKIE])


def loesche_cookie(response):
    response.delete_cookie(COOKIE, path=reverse("tafel"), samesite="Lax")


# ---------- Bilder ----------

_signer = signing.Signer(salt="baukasten.geraet.bild")


def bild_signatur(device, app_slug, name):
    """Ein Gerät bekommt nur Bilder, deren Adresse der Server ihm selbst auf einer Seite gezeigt hat."""
    return _signer.signature(f"{device.pk}:{app_slug}:{name}")


def bild_erlaubt(device, app_slug, name, signatur):
    return constant_time_compare(bild_signatur(device, app_slug, name), signatur or "")
