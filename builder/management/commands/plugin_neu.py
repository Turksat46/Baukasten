"""Legt ein neues Plugin an, das sofort lädt und seinen Konformitätstest besteht.

    python manage.py plugin_neu sap --beschreibung "Materialstamm aus SAP"

Erzeugt plugins/<name>/ mit pyproject.toml (Entry Point), dem Paket baukasten_<name>
(Plugin, ein Baustein, eine Aktion, eine Skript-Funktion), Tests und README. Danach:

    pip install -e plugins/<name>
    python manage.py test baukasten_<name>

Anleitung: docs/PLUGINS.md.
"""
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

NAME = re.compile(r"^[a-z][a-z0-9_]{1,30}$")

PYPROJECT = '''[build-system]
requires = ["setuptools>=69"]
build-backend = "setuptools.build_meta"

[project]
name = "baukasten-{dash}"
version = "0.1.0"
description = "{beschreibung}"
requires-python = ">=3.11"

# So findet der Baukasten das Plugin beim Start (builder/anbindung/plugins.py).
[project.entry-points."baukasten.plugins"]
{name} = "{paket}:plugin"

[tool.setuptools]
packages = ["{paket}"]
'''

INIT = '''"""{titel}: {beschreibung}

Erzeugt mit „python manage.py plugin_neu“. Anleitung: docs/PLUGINS.md im Baukasten.
Nur aus builder.sdk importieren; alles andere im Baukasten ist intern und kann sich ändern.
"""
from django.utils.html import format_html

from builder.sdk import Plugin, ScriptFunction, action, block


@block("{name}_hallo", label="{titel}: Hallo", icon="🧩",
       fields=[{{"key": "name", "label": "Name", "type": "text", "default": "Welt"}}])
def hallo(request, app, props):
    """Baustein im Seiten-Designer. props = Einstellungen aus dem Designer. Immer format_html nutzen."""
    return format_html("<p>Hallo {{}} aus dem Plugin „{titel}“!</p>", props.get("name") or "Welt")


@action("{name}_pruefen", label="{titel}: prüfen")
def pruefen(request, app):
    """Aktion für den Button „Python-Aktion ausführen“. Gibt eine Meldung zurück."""
    return f"Das Plugin „{titel}“ läuft in der App „{{app.name}}“."


def version(app):
    """Für Skripte: plugin("{name}_version") → Versionsnummer dieses Plugins."""
    return plugin.version


plugin = Plugin(
    name="{name}",
    version="0.1.0",
    sdk=">=1.0,<2",
    description="{beschreibung}",
    script_functions=[ScriptFunction("{name}_version", version, "Version des Plugins „{titel}“")],
    # hosts=["api.example.com"],  # Hosts, die das Plugin selbst erreichen muss
)
'''

TESTS = '''"""Tests des Plugins. Laufen im Baukasten: python manage.py test {paket}"""
from django.test import RequestFactory, SimpleTestCase

from builder.sdk import testing

import {paket}


class Konform(testing.PluginContract):
    """Prüft, ob das Plugin die Schnittstellen des SDK einhält."""

    plugin = {paket}.plugin


class EigeneTests(SimpleTestCase):
    def test_baustein(self):
        class App:
            name = "Test"

        html = {paket}.hallo(RequestFactory().get("/"), App(), {{"name": "Kerem"}})
        self.assertIn("Hallo Kerem", html)
'''

README = '''# {titel}

{beschreibung}

Erzeugt mit `python manage.py plugin_neu {name}`. Anleitung: `docs/PLUGINS.md` im Baukasten.

```
pip install -e plugins/{name}          # im selben Python wie der Baukasten
python manage.py test {paket}    # Konformitätstest und eigene Tests
```

Danach neu starten; unter `/verwaltung/plugins/` steht, was das Plugin beisteuert. Fürs Image:
Paket in die interne Paketablage legen und in `requirements-plugins.in` eintragen.
'''


class Command(BaseCommand):
    help = "Legt ein neues Plugin unter plugins/<name>/ an (Paket, Entry Point, Beispiele, Tests)."

    def add_arguments(self, parser):
        parser.add_argument("name", help="Kurzname: Kleinbuchstaben, Ziffern, _ (z. B. sap)")
        parser.add_argument("--titel", default="", help="Anzeigename (Standard: Name mit großem Anfang)")
        parser.add_argument("--beschreibung", default="", help="Ein Satz: was das Plugin kann")
        parser.add_argument("--ordner", default="", help="Zielordner (Standard: plugins/ im Baukasten)")

    def handle(self, *args, **options):
        name = options["name"]
        if not NAME.match(name):
            raise CommandError("Name: 2 bis 31 Zeichen, Kleinbuchstaben, Ziffern und _, Anfang ein Buchstabe.")
        titel = (options["titel"] or name.replace("_", " ").title()).replace('"', "'")
        beschreibung = (options["beschreibung"] or f"Plugin {titel} für den Baukasten").replace('"', "'")
        paket = f"baukasten_{name}"
        base = Path(options["ordner"]) if options["ordner"] else Path(settings.BASE_DIR) / "plugins"
        target = base / name
        if target.exists():
            raise CommandError(f"{target} gibt es schon.")
        values = {"name": name, "dash": name.replace("_", "-"), "paket": paket, "titel": titel,
                  "beschreibung": beschreibung}
        (target / paket).mkdir(parents=True)
        (target / "pyproject.toml").write_text(PYPROJECT.format(**values), encoding="utf-8")
        (target / "README.md").write_text(README.format(**values), encoding="utf-8")
        (target / paket / "__init__.py").write_text(INIT.format(**values), encoding="utf-8")
        (target / paket / "tests.py").write_text(TESTS.format(**values), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Plugin „{titel}“ angelegt: {target}"))
        self.stdout.write(f"""
Weiter:
  1. pip install -e {target}
  2. python manage.py test {paket}
  3. Baukasten neu starten, /verwaltung/plugins/ zeigt das Plugin;
     im Designer gibt es den Baustein „{titel}: Hallo“.
Anleitung: docs/PLUGINS.md""")
