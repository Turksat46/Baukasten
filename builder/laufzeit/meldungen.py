"""Systemmeldungen (Modell Announcement): das Band unter der Kopfzeile für alle Nutzer.

Alle aktiven Meldungen liegen 60 Sekunden im gemeinsamen Cache; ob eine gerade im Zeitfenster
liegt, wird bei jeder Anfrage geprüft. Ändert jemand eine Meldung unter /admin/, leert ein Signal
den Cache (siehe builder/apps.py), damit sie sofort auf allen Pods gilt.
"""
from django.core.cache import cache
from django.utils import timezone

CACHE_KEY = "baukasten:systemmeldungen"
# Wartung zuerst, dann Warnung, dann Information
_RANG = {"wartung": 0, "warnung": 1, "info": 2}


def _alle_aktiven():
    rows = cache.get(CACHE_KEY)
    if rows is None:
        from ..models import Announcement

        rows = [
            {"id": a.pk, "text": a.text, "kind": a.kind, "link": a.link, "dismissible": a.dismissible,
             "on_login": a.on_login, "starts_at": a.starts_at, "ends_at": a.ends_at,
             # Kennung für „weggeklickt“: ändert sich mit jeder Bearbeitung, dann erscheint sie wieder
             "key": f"{a.pk}-{int(a.updated_at.timestamp())}"}
            for a in Announcement.objects.filter(active=True)
        ]
        cache.set(CACHE_KEY, rows, 60)
    return rows


def sichtbare(anmeldeseite=False, now=None):
    """Meldungen, die jetzt angezeigt werden, die wichtigste zuerst."""
    from django.utils.translation import gettext as _

    from ..kern import platform

    now = now or timezone.now()
    wartung = []
    if platform.read_only():  # Nur-lesen-Modus: festes Band, nicht wegklickbar
        text = platform.value("read_only_text") or _("Wartung: Du kannst alles ansehen, aber gerade nichts speichern.")
        wartung = [{"id": 0, "text": text, "kind": "wartung", "link": "", "dismissible": False, "on_login": True,
                    "starts_at": None, "ends_at": None, "key": "nur-lesen"}]
    rows = wartung + [r for r in _alle_aktiven()
            if (r["starts_at"] is None or r["starts_at"] <= now) and (r["ends_at"] is None or now < r["ends_at"])
            and (r["on_login"] or not anmeldeseite)]
    return sorted(rows, key=lambda r: _RANG.get(r["kind"], 9))


def forget(**kwargs):
    cache.delete(CACHE_KEY)
