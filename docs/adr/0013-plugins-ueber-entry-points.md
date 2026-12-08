# 0013: Plugins über Entry Points und ein versioniertes SDK

Status: angenommen · Datum: 2026-11-29

## Kontext

Jede Anbindung eines weiteren Werkzeugs (Datenbanktreiber, Alarm-Kanal, Einbettung von
Dashboards, Anmeldung) war eine if-Kette im Kern (`datasources._connect`, `alerts.py`,
`tableau.py`, `settings.py`). Jede neue Anbindung bedeutete eine Änderung am Kern und damit
Arbeit für die wenigen Personen, die ihn kennen. Der Ordner `extensions/` hilft nur für
Bausteine, Aktionen, Hooks und API-Endpunkte und muss ins Image kopiert werden.

## Entscheidung

- **Plugins sind Python-Pakete** mit einem Entry Point in der Gruppe `baukasten.plugins`, der auf
  ein `builder.sdk.Plugin` zeigt. `builder/plugins.py` lädt sie beim Start; ein kaputtes oder
  unpassendes Plugin wird übersprungen und unter `/verwaltung/plugins/` mit Grund angezeigt.
- **Plugins importieren nur aus `builder.sdk`.** Das SDK hat eine eigene Version (`SDK_VERSION`,
  Semantic Versioning); jedes Plugin nennt, welche es braucht (`sdk=">=1.0,<2"`).
- **Schnittstellen statt if-Ketten:** Was fest verdrahtet war, wird ein Register. Die eingebauten
  Anbindungen sind selbst ein Plugin (`builder/sdk/builtin.py`) und nutzen dieselben Schnittstellen.
- **Plugins sind vertrauenswürdiger Code** mit allen Rechten der Anwendung: nur aus der internen
  Paketablage, mit Review, über die Lockdatei (Prüfsummen) ins Image.
- **Grenze:** Der Baukasten wird kein Integrations-Bus. Abläufe zwischen Systemen gehören in die
  Integrationsplattform; der Baukasten bietet dafür Standard-Schnittstellen (API, MCP, eingehende
  und ausgehende Webhooks). Ein Plugin lohnt sich, wenn Nutzer die Anbindung im Designer bedienen.

## Folgen

- Neue Anbindungen entstehen außerhalb des Kerns, mit eigener Versionierung und Verantwortung.
- Der Kern muss die SDK-Schnittstellen stabil halten; Brüche erhöhen die Major-Version des SDK.
- Mehr bewegliche Teile im Image: `/verwaltung/plugins/` und die SBOM zeigen, was installiert ist.
- `extensions/` bleibt als einfacher Einstieg erhalten.
