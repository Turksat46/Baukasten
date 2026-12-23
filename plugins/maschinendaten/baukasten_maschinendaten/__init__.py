"""Maschinendaten für den Baukasten: Edge-Gateway und Plugin.

- ``python -m baukasten_maschinendaten --config gateway.toml``: das Gateway. Braucht kein Django.
- ``baukasten_maschinendaten.plugin``: der Teil, den der Baukasten lädt (Entry Point).

Dieses Modul importiert bewusst nichts, damit das Gateway ohne Django startet.
"""

__version__ = "0.1.0"
