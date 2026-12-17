"""Textform für Apps („Baukasten-Text“, Dateiendung .baukasten).

Eine zweite Schreibweise desselben Versionsstands wie die JSON-Datei (Format baukasten-app/2, ADR 0009),
keine neue Engine: parse() macht aus Text einen Stand, den versions.apply() / import_app() und
ai_designer.normalize() unverändert prüfen und einspielen; dump() schreibt einen Stand kanonisch als
Text. Entscheidungen und Grenzen: docs/adr/0014-textform-fuer-apps.md.

    format: baukasten-app/2

    app "Urlaub"
      symbol: 🏖️

    tabelle antraege "Anträge"
      name text "Name" pflicht
      art auswahl "Art" [Urlaub, Gleitzeit]
      tage zahl "Tage"

    seite start "Start"
      table 12
        entity: antraege
"""
import json

from . import syntax  # noqa: F401  (für dsl.syntax.FIELD_TYPES u. a.)
from .parser import FORMAT, DslError, parse
from .printer import dump

__all__ = ["FORMAT", "DslError", "dump", "load", "parse"]


def load(text):
    """Inhalt einer App-Datei lesen: JSON (beginnt mit „{“) oder Textform. Gibt den Stand als dict zurück.

    Wirft DslError (Textform) oder ValueError (JSON)."""
    if text.lstrip("﻿ \t\r\n").startswith("{"):
        return json.loads(text.lstrip("﻿"))
    return parse(text)
