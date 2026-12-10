"""Legt einen neuen Baustein als eigenen Ordner an (builder/bausteine/<name>/).

    python manage.py baustein_neu kpi_ampel --label "KPI-Ampel" --gruppe Auswertung \\
        --einstellungen entity,field,grenze:number,titel

Erzeugt __init__.py (register mit prepare-Funktion), baustein.html und test_<name>.py,
trägt den Baustein in builder/bausteine/bausteinvertrag.json ein und sagt, was als Nächstes zu tun ist.
Einstellungen: name oder name:typ mit typ aus text, textarea, number, checkbox, entity,
field, page, query, script. „entity“ und „field“ ohne Typ werden zu Tabelle und Feld.
"""
import keyword
import re
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from builder.bausteine.blocks import CATEGORIES, REGISTRY

TYPES = {"text", "textarea", "number", "checkbox", "entity", "field", "page", "query", "script"}
LABELS = {"entity": "Tabelle", "field": "Feld", "title": "Titel", "titel": "Titel"}
NAME = re.compile(r"^[a-z][a-z0-9_]{1,40}$")

INIT = '''"""{label}: {hint}

Erzeugt mit „python manage.py baustein_neu“. Aufbau: siehe builder/bausteine/__init__.py.
"""
{imports}


def prepare(request, app, block):
    """Daten für baustein.html. block["props"] enthält die Einstellungen aus dem Designer.

    Was hier zurückkommt, steht im Template direkt zur Verfügung (neben p = Einstellungen).
    Fehlt eine Einstellung, liefert {{"error": "…"}} einen gut sichtbaren Hinweis im Designer.
    """
{body}

register(
    "{key}", _("{label}"), "{emoji}",
    [
{fields}
    ],
    prepare,
    category="{category}",
    hint=_("{hint}"),
    template="{key}/baustein.html",
    svg="{svg}",
)
'''

BODY_ENTITY = '''    entity = _entity(app, block["props"].get("entity"))
    if not entity:
        return {"error": gettext("Bitte eine Tabelle wählen.")}
    records = filtered(request, entity)  # beachtet Filterleiste und Bedingungen der Seite
    return {"entity": entity, "count": records.count()}
'''
BODY_PLAIN = '''    return {}
'''

TEMPLATE = '''{{% load i18n %}}
<section class="card">
  <h3 data-slot="{title_key}">{{{{ p.{title_key}|default:"{label}" }}}}</h3>
{content}</section>
'''

TEST = '''from django.contrib.auth.models import User
from django.test import TestCase

from builder.bausteine.blocks import REGISTRY
from builder.models import App
from builder.testing import render_baustein


class {cls}Tests(TestCase):
    def setUp(self):
        self.app = App.objects.create(name="Test", published=True)
        self.user = User.objects.create_user("nutzer", password="x")
{setup}
    def test_registered(self):
        self.assertIn("{key}", REGISTRY)

    def test_renders(self):
        html = render_baustein(self.app, "{key}", user=self.user{kwargs})
        self.assertIn("card", html)
'''


class Command(BaseCommand):
    help = "Legt einen neuen Baustein in builder/bausteine/<name>/ an."

    def add_arguments(self, parser):
        parser.add_argument("name", help="Schlüssel, z. B. kpi_ampel (Kleinbuchstaben, Ziffern, _)")
        parser.add_argument("--label", help="Name im Designer, z. B. „KPI-Ampel“")
        parser.add_argument("--gruppe", default="Eigene", choices=[key for key, _ in CATEGORIES])
        parser.add_argument("--hinweis", default="", help="ein Satz unter dem Namen in der Bausteinliste")
        parser.add_argument("--einstellungen", default="", help="z. B. entity,field,grenze:number")
        parser.add_argument("--symbol", default="🧩", help="Emoji (Bausteinliste ohne SVG)")
        parser.add_argument("--ordner", default=None, help="Zielordner (Standard: builder/bausteine)")

    def handle(self, *args, **options):
        key = options["name"]
        if not NAME.match(key) or keyword.iskeyword(key):
            raise CommandError("Name: 2–41 Zeichen, Kleinbuchstaben, Ziffern und _, beginnt mit einem Buchstaben.")
        if key in REGISTRY:
            raise CommandError(f"Einen Baustein „{key}“ gibt es schon.")
        base = Path(options["ordner"]) if options["ordner"] else Path(__file__).resolve().parents[2] / "bausteine"
        target = base / key
        if target.exists():
            raise CommandError(f"{target} gibt es schon.")

        label = options["label"] or key.replace("_", " ").capitalize()
        hint = options["hinweis"] or f"Eigener Baustein „{label}“"
        specs = self._specs(options["einstellungen"])
        uses_entity = any(spec["type"] == "entity" for spec in specs)
        title_key = next((s["key"] for s in specs if s["key"] in ("title", "titel")), None)
        if not title_key:
            specs.insert(0, {"key": "title", "label": "Titel", "type": "text", "default": label})
            title_key = "title"

        fields = "\n".join(self._field_line(spec) for spec in specs)
        imports = ("from django.utils.translation import gettext\nfrom django.utils.translation import gettext_lazy as _\n\n"
                   "from builder.bausteine.blocks import _entity, filtered, register"
                   if uses_entity else
                   "from django.utils.translation import gettext_lazy as _\n\nfrom builder.bausteine.blocks import register")
        init = INIT.format(label=label, hint=hint, key=key, emoji=options["symbol"], category=options["gruppe"],
                           fields=fields, svg="M4 5h16v14H4zM8 10h8M8 14h5",
                           body=BODY_ENTITY if uses_entity else BODY_PLAIN, imports=imports)
        content = ('  <p class="stat-value">{{ count }}</p>\n  <p class="muted small">{{ entity.name }}</p>\n'
                   if uses_entity else '  <p class="muted">{% translate "Inhalt des Bausteins" %}</p>\n')
        template = TEMPLATE.format(title_key=title_key, label=label, content=content)
        setup = ('        self.entity = self.app.entities.create(name="Dinge")\n'
                 '        self.entity.fields.create(label="Name")\n\n') if uses_entity else "\n"
        test = TEST.format(cls="".join(part.capitalize() for part in key.split("_")), key=key, setup=setup,
                           kwargs=', entity=self.entity.slug' if uses_entity else "")

        target.mkdir(parents=True)
        (target / "__init__.py").write_text(init, encoding="utf-8")
        (target / "baustein.html").write_text(template, encoding="utf-8")
        (target / f"test_{key}.py").write_text(test, encoding="utf-8")
        self.stdout.write(f"Angelegt: {target}")

        if options["ordner"] is None:
            # Gleich laden, damit der Bausteinvertrag den neuen Baustein kennt.
            import importlib

            importlib.import_module(f"builder.bausteine.{key}")
            call_command("bausteinvertrag", stdout=self.stdout)
        self.stdout.write(
            "\nNächste Schritte:\n"
            f"  1. prepare() und baustein.html in {target} ausbauen\n"
            "  2. python manage.py uebersetzungen ergaenzen, englische Texte eintragen, … kompilieren\n"
            f"  3. python manage.py test builder.bausteine.{key}\n"
            "  4. Baustein im Handbuch (DE/EN) in die Tabelle „Bausteine“ eintragen und CHANGELOG ergänzen\n"
            "  5. Im Designer unter /designer/bausteine/galerie/ ansehen")

    def _specs(self, raw):
        specs = []
        for item in filter(None, (part.strip() for part in raw.split(","))):
            name, _sep, kind = item.partition(":")
            kind = kind or (name if name in ("entity", "field") else "text")
            if kind not in TYPES:
                raise CommandError(f"Unbekannter Typ „{kind}“. Möglich: {', '.join(sorted(TYPES))}")
            if not NAME.match(name):
                raise CommandError(f"Ungültiger Name einer Einstellung: „{name}“")
            specs.append({"key": name, "label": LABELS.get(name, name.replace("_", " ").capitalize()),
                          "type": kind, "default": False if kind == "checkbox" else ""})
        return specs

    def _field_line(self, spec):
        default = "False" if spec["type"] == "checkbox" else repr(spec["default"])
        return (f'        {{"key": "{spec["key"]}", "label": _("{spec["label"]}"), '
                f'"type": "{spec["type"]}", "default": {default}}},')
