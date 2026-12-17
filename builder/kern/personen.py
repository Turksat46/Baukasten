"""Feldtyp „Person“: Im Eintrag steht der Benutzername, angezeigt wird der volle Name.

Mit Keycloak/OIDC gibt es ein Konto erst nach der ersten Anmeldung im Baukasten; wer sich nie
angemeldet hat, lässt sich noch nicht auswählen.
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Q

MIN_ZEICHEN = 2
MAX_TREFFER = 10


def finde(text):
    """Aktives Konto zu Benutzername oder E-Mail (Groß-/Kleinschreibung egal), sonst None."""
    text = (text or "").strip()
    if not text:
        return None
    users = get_user_model().objects.filter(is_active=True)
    user = users.filter(username__iexact=text).first()
    if user is None and "@" in text:
        user = users.filter(email__iexact=text).first()
    return user


def anzeigename(username):
    """Voller Name zum Benutzernamen (5 Minuten im Cache), sonst der Benutzername selbst."""
    if not username:
        return ""
    key = f"baukasten-person:{username}"
    name = cache.get(key)
    if name is None:
        user = get_user_model().objects.filter(username=username).only("first_name", "last_name", "username").first()
        name = (user.get_full_name() if user else "") or str(username)
        cache.set(key, name, 300)
    return name


def suche(text):
    """Bis zu MAX_TREFFER aktive Konten, auf die jedes Wort passt (Benutzername, Vor-, Nachname, E-Mail)."""
    woerter = (text or "").split()
    if len((text or "").strip()) < MIN_ZEICHEN or not woerter:
        return []
    leute = get_user_model().objects.filter(is_active=True)
    for wort in woerter[:5]:
        leute = leute.filter(Q(username__icontains=wort) | Q(first_name__icontains=wort)
                             | Q(last_name__icontains=wort) | Q(email__icontains=wort))
    return list(leute.order_by("last_name", "first_name", "username")[:MAX_TREFFER])
