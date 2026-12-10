"""Lädt die Bausteine, die je in einem eigenen Ordner liegen.

Aufbau eines Bausteins (Vorlage erzeugt ``python manage.py baustein_neu <name>``)::

    builder/bausteine/<name>/
        __init__.py        register(...): Name, Einstellungen, prepare-Funktion, Symbol
        baustein.html      Anzeige; bekommt p (Einstellungen) und alles, was prepare liefert
        test_<name>.py     Tests, laufen mit „python manage.py test builder“

Gegenüber dem älteren Weg (register in blocks.py, Zweig in templates/builder/block.html,
Symbol in static/builder/designer.js) liegt hier alles an einer Stelle.
Neue Bausteine bitte so anlegen; ältere ziehen nach und nach um.
"""
import importlib
import pkgutil

from . import __path__ as _pfad


def laden():
    """Importiert jeden Unterordner von builder/bausteine/ (ruft blocks.py nach den eingebauten Bausteinen auf)."""
    for module in sorted(pkgutil.iter_modules(_pfad), key=lambda m: m.name):
        if module.ispkg:
            importlib.import_module(f"builder.bausteine.{module.name}")
