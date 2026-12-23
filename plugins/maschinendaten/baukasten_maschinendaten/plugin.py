"""Der Teil für den Baukasten (Entry Point „baukasten.plugins“): Treiber „mesdemo“ zum Vorführen.

Eine Skript-Funktion für Schichtsummen gibt es bewusst nicht: Sie bräuchte interne Importe
(builder.models). Skripte lesen die Stunden einfach mit app.table("maschinenstunden").filter(...)."""
from builder.sdk import Plugin

from . import __version__
from .mesdemo import MesDemoDriver

plugin = Plugin(
    name="maschinendaten",
    version=__version__,
    sdk=">=1.0,<2",
    description="Edge-Gateway für Maschinendaten; Datenquelle „mesdemo“ mit erfundenen MES-Daten zum Vorführen",
    drivers=[MesDemoDriver()],
)
