"""Arbeitsplatz: an welcher Linie und Station steht dieser Browser?

Zeigt „Dieser Platz: Linie … · Station …“ und lässt beides auswählen. Gemerkt wird es je Browser
(kern/kontext.py), nicht je Person: Am Linien-PC stimmt der Platz für jede Schicht. Damit arbeiten die
Vorbelegung ``meine-linie`` und die Bedingung „Linie = meine-linie“. Gekoppelte Geräte bringen ihren
Platz mit; dort zeigt der Baustein ihn nur an. Gespeichert wird über laufzeit/arbeitsplatz.py.
"""
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from builder.bausteine.blocks import _entity, register
from builder.kern import app_i18n, freigaben, kontext, policy
from builder.kern.page_path import page_url
from builder.models import Field

TYPEN = (Field.CHOICE, Field.REFERENCE)
MAX_WERTE = 500


def _feld(entity, key):
    return next((f for f in entity.fields.all() if f.key == key and f.type in TYPEN), None) if key else None


def _werte(user, field):
    """Auswählbare Werte [(Wert, Anzeige)]. Namen einer verknüpften Tabelle nur, wer sie lesen darf."""
    if field is None:
        return []
    if field.type == Field.CHOICE:
        return [(c, app_i18n.t(c)) for c in field.choice_list()]
    ziel = field.reference
    if ziel is None or not policy.darf_lesen_in(user, freigaben.nutzende_app(field.entity), ziel):
        return []
    key = ziel.label_key()
    namen = {str(data.get(key) or "").strip() for data in ziel.records.values_list("data", flat=True)[:MAX_WERTE]} if key else set()
    return [(name, name) for name in sorted(namen - {""}, key=str.casefold)]


def auswahl(user, app, props):
    """(Linien, Stationen) des Bausteins für diese Person, je [(Wert, Anzeige)]; None ohne passendes Feld."""
    entity = _entity(app, props.get("entity"))
    if entity is None or not policy.darf_lesen_in(user, app, entity):
        return None, None
    linie, station = _feld(entity, props.get("line_field")), _feld(entity, props.get("station_field"))
    return (_werte(user, linie) if linie else None), (_werte(user, station) if station else None)


def _mit_jetzigem(werte, jetzt):
    """Der eingestellte Wert bleibt wählbar, auch wenn ihn dieses Feld nicht (mehr) kennt."""
    return werte if not jetzt or any(w == jetzt for w, _anzeige in werte) else [(jetzt, jetzt), *werte]


def _benannt(art, name):
    """„Linie L3“, aber nicht „Linie Linie 3“."""
    name = app_i18n.t(name)
    return name if not name or name.casefold().startswith(art.casefold()) else f"{art} {name}"


def prep_arbeitsplatz(request, app, block):
    props = block["props"]
    platz = kontext.arbeitsplatz(request)
    ctx = {"platz": platz, "linie_anzeige": _benannt(gettext("Linie"), platz["linie"]),
           "station_anzeige": _benannt(gettext("Station"), platz["station"]),
           "aenderbar": False}
    if getattr(request, "geraet", None) is not None:
        return {**ctx, "geraet": True}
    entity = _entity(app, props.get("entity"))
    if not entity:
        return {"error": gettext("Für „Arbeitsplatz“ ist keine Tabelle ausgewählt.")}
    if not _feld(entity, props.get("line_field")):
        return {"error": gettext("„Arbeitsplatz“ braucht ein Feld mit den Linien (Auswahl oder Verweis).")}
    if not request.user.is_authenticated:
        return ctx  # Gäste sehen den Platz, stellen ihn aber nicht ein
    linien, stationen = auswahl(request.user, app, props)
    return {**ctx, "aenderbar": True, "linien": _mit_jetzigem(linien or [], platz["linie"]),
            "stationen": None if stationen is None else _mit_jetzigem(stationen, platz["station"]),
            "action_url": reverse("workplace_set", args=[app.slug, block["id"]]), "next": page_url(request)}


register(
    "arbeitsplatz", _("Arbeitsplatz"), "📍",
    [
        {"key": "title", "label": _("Titel (optional)"), "type": "text", "default": ""},
        {"key": "entity", "label": _("Tabelle"), "type": "entity"},
        {"key": "line_field", "label": _("Feld mit den Linien"), "type": "field",
         "help": _("Auswahlfeld oder Verweis; seine Werte stehen zur Wahl. Bei einem Verweis zählt der Name (erstes Feld).")},
        {"key": "station_field", "label": _("Feld mit den Stationen (optional)"), "type": "field",
         "help": _("Auswahlfeld oder Verweis derselben Tabelle.")},
    ],
    prep_arbeitsplatz,
    category="Daten",
    hint=_("Linie und Station dieses Geräts anzeigen und einstellen, für „meine-linie“ in Formularen und Bedingungen"),
    template="arbeitsplatz/baustein.html",
    svg="M12 21s-7-6.2-7-11a7 7 0 0114 0c0 4.8-7 11-7 11zM12 12.5a2.5 2.5 0 100-5 2.5 2.5 0 000 5z",
)
