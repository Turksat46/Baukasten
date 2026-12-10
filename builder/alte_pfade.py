"""Alte Importpfade bleiben gültig: ``builder.blocks`` ist dasselbe Modul wie ``builder.bausteine.blocks``.

Bis Dezember 2026 lagen alle Module flach in builder/. Seitdem sind sie nach Bereichen sortiert
(docs/MODULKARTE.md). Damit Plugins, Erweiterungen in extensions/, offene Branches und alte
Einträge im Cache weiter funktionieren, leitet ein Import über den alten Namen auf das Modul am
neuen Ort um. Es entsteht kein zweites Modul: ``mock.patch("builder.blocks.x")`` und
``import builder.blocks`` treffen dasselbe Objekt wie der neue Pfad.

Neuer Code importiert über den neuen Pfad; tools/architektur_pruefen.py achtet darauf.
"""
import importlib
import importlib.abc
import importlib.util
import sys

# Bereich -> Module, die bis 12/2026 direkt in builder/ lagen
BEREICHE = {
    "kern": ("accounts", "app_i18n", "audit", "auth", "forms", "page_path", "platform", "policy", "rich", "sanitize", "security"),
    "laufzeit": ("about", "context", "csv_import", "help", "profile", "pwa", "views"),
    "entwurf": ("designer", "galerie", "tours", "tutorial"),
    "schnittstellen": ("api", "mcp", "mcp_designer", "openapi"),
    "bausteine": ("blocks", "conditions", "datascience", "embeds", "planning", "reports", "tableau", "widgets"),
    "appformat": ("ai_designer", "versions"),
    "anbindung": ("alerts", "connections", "datasources", "events", "plugins", "services"),
}

UMZUG = {f"builder.{m}": f"builder.{bereich}.{m}" for bereich, module in BEREICHE.items() for m in module}


class _Umleitung(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in UMZUG:
            return importlib.util.spec_from_loader(fullname, self)
        return None

    def create_module(self, spec):
        return None  # vorläufiges leeres Modul; exec_module ersetzt es

    def exec_module(self, module):
        # Das Importsystem holt das Modul nach exec_module erneut aus sys.modules: dort steht
        # dann das echte Modul vom neuen Ort, unter beiden Namen.
        sys.modules[module.__name__] = importlib.import_module(UMZUG[module.__name__])


def einrichten():
    if not any(isinstance(f, _Umleitung) for f in sys.meta_path):
        sys.meta_path.append(_Umleitung())
