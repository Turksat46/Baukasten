"""Ort und Zeit einer Anfrage: Linie und Station dieses Geräts, Vorbelegung neuer Formulare.

**Arbeitsplatz.** ``arbeitsplatz(request)`` liefert {"linie": …, "station": …}. Ein gekoppeltes Gerät
(``request.geraet``) bringt beides mit und geht vor; sonst gilt, was im Browser eingestellt ist (Baustein
„Arbeitsplatz“). Gespeichert wird je Browser in einem signierten Cookie, nie je Person.

**Vorbelegung.** ``vorbelegung(request, entity)`` füllt neue Formulare aus ``Field.default`` und der Adresse
(?feld=wert). Sie ist nur ein Vorschlag im Formular: API, Skripte und CSV-Import kennen sie nicht.
"""
import math
import re
from datetime import date

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.core import signing
from django.db.models import Q, TextField
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, Lower
from django.utils import timezone
from django.utils.translation import gettext as _

from . import freigaben, schicht
from ..models import Field

COOKIE = "baukasten_platz"
_SALT = "builder.kontext.arbeitsplatz"
COOKIE_SEKUNDEN = 400 * 24 * 3600  # länger merken sich Browser Cookies nicht; jedes Speichern verlängert
MAX_TEXT = 200

HEUTE, SCHICHTTAG, STUNDE, SCHICHT = "heute", "schichttag", "aktuelle-stunde", "aktuelle-schicht"
LINIE, STATION, ICH = "meine-linie", "meine-station", "ich"
_TEXTTYPEN = (Field.TEXT, Field.LONGTEXT, Field.CHOICE, Field.REFERENCE)
# Wort -> Feldtypen, in denen es gilt. In anderen Typen ist es ein gewöhnlicher Text.
WOERTER = {HEUTE: (Field.DATE,), SCHICHTTAG: (Field.DATE,), STUNDE: _TEXTTYPEN, SCHICHT: _TEXTTYPEN,
           LINIE: _TEXTTYPEN, STATION: _TEXTTYPEN, ICH: (Field.PERSON,)}
OHNE_VORBELEGUNG = (Field.PHOTO, "checklist")


# ---------- Arbeitsplatz ----------

def _text(value):
    return str(value or "").strip()[:MAX_TEXT] if isinstance(value, (str, int)) else ""


def arbeitsplatz(request):
    """{"linie": str, "station": str}; leere Texte, wenn nichts eingestellt ist."""
    geraet = getattr(request, "geraet", None)
    if geraet is not None:
        return {"linie": _text(getattr(geraet, "linie", "")), "station": _text(getattr(geraet, "station", ""))}
    raw = getattr(request, "COOKIES", {}).get(COOKIE)
    daten = {}
    if raw:
        try:
            daten = signing.loads(raw, salt=_SALT)
        except signing.BadSignature:  # verändert oder mit altem SECRET_KEY signiert: gilt als nicht eingestellt
            daten = {}
    if not isinstance(daten, dict):
        daten = {}
    return {"linie": _text(daten.get("linie")), "station": _text(daten.get("station"))}


def merke_arbeitsplatz(response, linie, station):
    """Linie und Station in diesem Browser merken (leer: vergessen)."""
    linie, station = _text(linie), _text(station)
    if not linie and not station:
        response.delete_cookie(COOKIE, samesite="Lax")
        return
    response.set_cookie(COOKIE, signing.dumps({"linie": linie, "station": station}, salt=_SALT),
                        max_age=COOKIE_SEKUNDEN, httponly=True, samesite="Lax",
                        secure=bool(settings.SESSION_COOKIE_SECURE))


# ---------- Verweise über den Namen ----------

def eintraege_mit_namen(entity, name, enthaelt=False):
    """Einträge einer Tabelle, deren Name (erstes Feld) so heißt; Groß-/Kleinschreibung zählt nicht."""
    key = entity.label_key() if entity is not None else None
    name = str(name).replace("\x00", "").strip()  # PostgreSQL nimmt keine Nullzeichen
    if not key or not name:
        return None
    records = entity.records.annotate(_name=Cast(KeyTextTransform(key, "data"), TextField()))
    if enthaelt:
        return records.filter(_name__icontains=name)
    # Auch exakt vergleichen: LOWER kennt in SQLite keine Umlaute
    return records.annotate(_klein=Lower("_name")).filter(Q(_name=name) | Q(_klein=name.lower()))


def verweis_nach_name(field, name, person):
    """Nummer des einen Eintrags der Zieltabelle mit diesem Namen, sonst None (keiner oder mehrere).
    Auch None, wenn person die Namen der Zieltabelle hier nicht sehen darf (Tabelle einer anderen App)."""
    records = eintraege_mit_namen(freigaben.verweisziel(field, person), name)
    found = list(records.values_list("pk", flat=True)[:2]) if records is not None else []
    return found[0] if len(found) == 1 else None


# ---------- Vorbelegung ----------

def wort(text, request, jetzt=None):
    """Wert eines Kontextworts als Text; "" wenn er gerade fehlt (keine Schicht, kein Platz, nicht angemeldet)."""
    if text == HEUTE:
        return timezone.localdate(jetzt).isoformat()
    if text == SCHICHTTAG:
        return schicht.schichttag(jetzt).isoformat()
    if text == STUNDE:
        return f"{timezone.localtime(jetzt).hour:02d}:00"
    if text == SCHICHT:
        laufend = schicht.aktuelle(jetzt)
        return laufend.name if laufend else ""
    if text in (LINIE, STATION):
        return arbeitsplatz(request)["linie" if text == LINIE else "station"]
    if text == ICH:
        user = getattr(request, "user", None)
        return user.get_username() if user is not None and user.is_authenticated else ""
    raise ValueError(text)


def _zahl(field, text):
    try:
        zahl = int(text) if field.type == Field.NUMBER else float(text.replace(",", "."))
    except ValueError:
        return None
    return zahl if math.isfinite(zahl) else None


def _datum(text):
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def _wert(field, raw, request, adresse=False):
    """Vorschlag für das Formular oder None. adresse: Der Wert stammt aus ?feld=wert; Verweise dürfen dort
    auch als Nummer stehen, und was nicht passt, zeigt das Formular so, wie es kam."""
    text = raw.strip()
    als_wort = field.type in WOERTER.get(text.lower(), ())
    if als_wort:
        text = wort(text.lower(), request)
    if not text or field.type in OHNE_VORBELEGUNG:
        return None
    if field.type == Field.CHOICE:
        return next((c for c in field.choice_list() if c.lower() == text.lower()), None)
    if field.type == Field.REFERENCE:
        person = getattr(request, "user", None) or AnonymousUser()
        ziel = freigaben.verweisziel(field, person)
        if adresse and not als_wort and text.isdecimal() and len(text) < 19 and ziel is not None:
            pk = int(text)
            if ziel.records.filter(pk=pk).exists():
                return pk
        return verweis_nach_name(field, text, person)
    if field.type == Field.BOOL:
        return text.lower() in ("1", "true", "ja", "yes", "wahr", "on", "x")
    if field.type in (Field.NUMBER, Field.DECIMAL):
        zahl = _zahl(field, text)
        return raw if zahl is None and adresse else zahl
    if field.type == Field.DATE:
        return _datum(text) or (raw if adresse else None)
    return text if als_wort or not adresse else raw


def vorbelegung(request, entity):
    """Startwerte für ein neues Formular: {Feld-Kurzname: Wert}.

    Reihenfolge: Steht das Feld in der Adresse (auch leer), gilt die Adresse, sonst Field.default."""
    adresse = getattr(request, "GET", None) or {}
    werte = {}
    for field in entity.fields.all():
        if not field.show_in_form or field.formula:
            continue
        if field.key in adresse:
            wert = _wert(field, str(adresse.get(field.key))[:500], request, adresse=True)
        elif field.default:
            wert = _wert(field, field.default, request)
        else:
            continue
        if wert is not None:
            werte[field.key] = wert
    return werte


def vorbelegung_problem(typ, text, choices=""):
    """Prüft Field.default beim Bearbeiten eines Felds. Gibt einen Fehlertext oder None zurück."""
    text = str(text or "").strip()
    if not text:
        return None
    if typ in OHNE_VORBELEGUNG:
        return _("Diesen Feldtyp kann man nicht vorbelegen.")
    typen = WOERTER.get(text.lower())
    if typen is not None:
        if typ in typen:
            return None
        namen = dict(Field.TYPES)
        return _("„%(word)s“ passt nicht zu diesem Feldtyp, nur zu: %(types)s.") % {
            "word": text, "types": ", ".join(str(namen[t]) for t in typen)}
    if typ == Field.CHOICE:
        erlaubt = [c.strip().lower() for c in re.split(r"[\r\n]+", str(choices or ""))]
        if text.lower() not in erlaubt:
            return _("„%(value)s“ steht nicht in den Auswahlwerten.") % {"value": text}
    if typ in (Field.NUMBER, Field.DECIMAL) and _zahl(Field(type=typ), text) is None:
        return _("Bitte eine Zahl eintragen.")
    if typ == Field.DATE and _datum(text) is None:
        return _("Bitte heute, schichttag oder ein Datum wie 2026-12-24 eintragen.")
    if typ == Field.BOOL and text.lower() not in ("ja", "nein", "yes", "no", "1", "0", "true", "false"):
        return _("Bitte ja oder nein eintragen.")
    return None
