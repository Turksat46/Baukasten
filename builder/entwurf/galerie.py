"""Baustein-Galerie (/designer/bausteine/galerie/): jeder Baustein mit Beispieldaten.

Für Entwickler und Designer: Wie sieht ein Baustein aus, welche Einstellungen hat er, rendert
er fehlerfrei? Die Beispieldaten entstehen in einer Transaktion, die am Ende zurückgerollt
wird; die Galerie hinterlässt nichts in der Datenbank.
"""
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from ..bausteine.blocks import CATEGORIES, all_types, make_block, render_block
from ..models import App, Field

log = logging.getLogger(__name__)

DEMO_FIELDS = [
    ("Name", Field.TEXT, ""), ("Kategorie", Field.CHOICE, "IT\nMesstechnik\nWerkstatt"),
    ("Status", Field.CHOICE, "Offen\nIn Arbeit\nErledigt"), ("Preis", Field.DECIMAL, ""),
    ("Menge", Field.NUMBER, ""), ("Start", Field.DATE, ""), ("Ende", Field.DATE, ""),
    ("Erledigt", Field.BOOL, ""), ("Notiz", Field.LONGTEXT, ""),
]
# Welche Felder ein Baustein für eine Feld-Einstellung bekommt, nach Teilen des Schlüssels
FIELD_HINTS = [
    (("end",), "ende"), (("start", "date", "datum"), "start"), (("bool", "done", "hide"), "erledigt"),
    (("value", "x_field", "y_field", "size", "capacity", "number", "progress"), "preis"),
    (("label", "title", "name"), "name"), (("color", "group", "status", "field2"), "status"),
]


# Bausteine, die in der Galerie die ganze Zeile bekommen: Tabellen, Planungs- und Matrixansichten
# brauchen Breite, sonst wirkt die Vorschau gequetscht.
WIDE = {"table", "cards", "assign", "weekplan", "kanban", "calendar", "gantt", "pivot", "heatmap",
        "tableau", "embed", "report_feed"}


class _Rollback(Exception):
    pass


def _demo_app(user):
    app = App.objects.create(name="Galerie", published=True)
    entity = app.entities.create(name="Geräte")
    for order, (label, kind, choices) in enumerate(DEMO_FIELDS, start=1):
        entity.fields.create(label=label, type=kind, choices=choices, order=order)
    today = timezone.localdate()
    names = ["Laptop", "Oszilloskop", "Drehbank", "Monitor", "Messschieber", "Akkuschrauber",
             "Drucker", "Multimeter", "Fräse", "Beamer", "Waage", "Lötstation"]
    for i, name in enumerate(names):
        entity.records.create(created_by=user, data={
            "name": name, "kategorie": ["IT", "Messtechnik", "Werkstatt"][i % 3],
            "status": ["Offen", "In Arbeit", "Erledigt"][i % 3], "preis": round(120 + i * 87.5, 2),
            "menge": (i * 7) % 11 + 1, "start": (today + timedelta(days=i - 6)).isoformat(),
            "ende": (today + timedelta(days=i - 2)).isoformat(), "erledigt": i % 2 == 0, "notiz": f"Hinweis {i}",
        })
    return app, entity


def _field_for(spec_key, keys):
    for parts, key in FIELD_HINTS:
        if any(part in spec_key for part in parts) and key in keys:
            return key
    return "kategorie"


def _demo_props(block_type, entity):
    keys = [f.key for f in entity.fields.all()]
    props = {}
    for spec in block_type.fields:
        if spec["type"] == "entity":
            props[spec["key"]] = entity.slug
        elif spec["type"] == "field" and not spec.get("of"):
            props[spec["key"]] = _field_for(spec["key"], keys)
    return props


def gallery(request):
    """Liste von Gruppen mit gerenderten Bausteinen: [{label, blocks: [{key, label, hint, html, error}]}]."""
    groups = {key: {"key": key, "label": label, "blocks": []} for key, label in CATEGORIES}
    try:
        with transaction.atomic():
            app, entity = _demo_app(request.user)
            for key, block_type in all_types().items():
                block = make_block(key, **_demo_props(block_type, entity))
                entry = {"key": key, "label": block_type.label, "hint": block_type.hint,
                         "icon": block_type.icon, "settings": [s["key"] for s in block_type.fields],
                         "folder": bool(block_type.template), "wide": key in WIDE, "html": "", "error": ""}
                try:
                    entry["html"] = render_block(request, app, block) or ""
                except Exception as exc:  # die Galerie zeigt Fehler, statt abzubrechen
                    log.exception("Galerie: Baustein %s", key)
                    entry["error"] = f"{type(exc).__name__}: {exc}"
                groups.setdefault(block_type.category, {"key": block_type.category, "label": block_type.category,
                                                        "blocks": []})["blocks"].append(entry)
            result = [g for g in groups.values() if g["blocks"]]
            raise _Rollback
    except _Rollback:
        pass
    return result
