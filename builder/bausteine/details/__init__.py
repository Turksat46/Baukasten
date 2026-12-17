"""Aufklappbereich: Überschrift, die beim Klick einen Text aufklappt (z. B. Fragen und Antworten).

Referenz für Bausteine im eigenen Ordner: kein prepare nötig, die Anzeige kommt nur aus den
Einstellungen (p.title, p.text, p.open).
"""
from django.utils.translation import gettext_lazy as _

from builder.bausteine.blocks import register

register(
    "details", _("Aufklappbereich"), "🔽",
    [
        {"key": "title", "label": _("Überschrift (immer sichtbar)"), "type": "text", "default": _("Mehr erfahren")},
        {"key": "text", "label": _("Text (aufgeklappt)"), "type": "textarea", "default": _("Text")},
        {"key": "open", "label": _("Anfangs aufgeklappt"), "type": "checkbox", "default": False},
    ],
    category="Inhalt",
    hint=_("Text zum Auf- und Zuklappen, z. B. für Fragen und Antworten"),
    template="details/baustein.html",
    svg="M4 5h16v5H4zM9 7.5l1.5 1 1.5-1M4 13h16M4 17h11",
)
