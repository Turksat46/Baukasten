"""Scannen: Code mit dem Handscanner (arbeitet wie eine Tastatur) oder der Handy-Kamera erfassen.

Für den Shopfloor: Das Eingabefeld hat den Fokus, der Scanner schickt den Code mit Enter ab. Der
Baukasten sucht den Eintrag mit diesem Code und öffnet ihn (Zielseite mit ?id=…&code=… oder das
Formular), oder er öffnet ein neues Formular, in dem der Code schon steht (Modus „Neu anlegen“).
Die eigentliche Arbeit macht die Ansicht laufzeit.views.scan; Rechte prüft sie wie jedes Formular.
"""
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from builder.bausteine.blocks import _entity, nur_eigene, register
from builder.kern import app_i18n
from builder.kern.page_path import page_url
from builder.models import Field

# Felder, in denen ein gescannter Code stehen kann
CODE_TYPES = (Field.TEXT, Field.NUMBER, Field.REFERENCE, Field.CHOICE)
OPEN, NEW = "open", "new"


def prep_scan(request, app, block):
    props = block["props"]
    entity = _entity(app, props.get("entity"))
    if not entity:
        return {"error": gettext("Für „Scannen“ ist keine Tabelle ausgewählt.")}
    field = next((f for f in entity.fields.all() if f.key == props.get("field") and f.type in CODE_TYPES), None)
    if not field:
        return {"error": gettext("„Scannen“ braucht ein Feld für den Code (Text, Zahl, Auswahl oder Verweis).")}
    mode = NEW if props.get("mode") == NEW else OPEN
    if mode == NEW and nur_eigene(entity):
        return {"error": nur_eigene(entity)}
    return {
        "entity": entity,
        "action_url": reverse("scan", args=[app.slug, entity.adresse]),
        "field": field,
        "field_label": app_i18n.t(field.label),
        "mode": mode,
        "next": page_url(request),
        "placeholder": props.get("placeholder") or gettext("Code scannen oder eintippen"),
    }


register(
    "scan", _("Scannen"), "📷",
    [
        {"key": "title", "label": _("Titel (optional)"), "type": "text", "default": _("Scannen")},
        {"key": "entity", "label": _("Tabelle"), "type": "entity"},
        {"key": "field", "label": _("Feld mit dem Code"), "type": "field",
         "help": _("Text, Zahl, Auswahl oder Verweis. Bei einem Verweis wird der Code mit dem Namen "
                   "(erstes Feld) der verknüpften Tabelle verglichen, z. B. die Fahrzeugnummer.")},
        {"key": "mode", "label": _("Nach dem Scannen"), "type": "select", "default": OPEN,
         "options": [[OPEN, _("Eintrag öffnen")], [NEW, _("Neuen Eintrag anlegen, Code vorbelegt")]]},
        {"key": "create_unknown", "label": _("Unbekannten Code neu anlegen (nur „Eintrag öffnen“)"),
         "type": "checkbox", "default": False},
        {"key": "prefill", "label": _("Weitere Vorbelegung beim Anlegen (optional)"), "type": "text", "default": "",
         "help": _("Kurzname=Wert, mehrere mit Semikolon, z. B. datum=heute; schicht=aktuelle-schicht; linie=meine-linie")},
        {"key": "target_page", "label": _("Zielseite mit ?id= (leer: Formular des Eintrags)"), "type": "page",
         "help": _("Die Seite bekommt auch den gescannten Code als ?code=…, z. B. für die Bedingung „Teil = {code}“.")},
        {"key": "open_unknown", "label": _("Zielseite auch öffnen, wenn nichts gefunden wurde (nur mit ?code=)"),
         "type": "checkbox", "default": False},
        {"key": "placeholder", "label": _("Platzhaltertext"), "type": "text", "default": ""},
    ],
    prep_scan,
    category="Daten",
    hint=_("Code per Handscanner oder Kamera erfassen und den Eintrag öffnen oder anlegen"),
    template="scan/baustein.html",
    svg="M4 7V4h3M17 4h3v3M20 17v3h-3M7 20H4v-3M7 8v8M10 8v8M13 8v8M16 8v8",
)
