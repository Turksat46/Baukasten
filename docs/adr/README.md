# Entscheidungsprotokoll (Architecture Decision Records)

Warum der Baukasten so gebaut ist, wie er ist. Jede Entscheidung mit Kontext und Folgen,
damit Nachfolger gute Gründe nicht versehentlich zurückdrehen. Neue Entscheidungen als
nächste Nummer anlegen; überholte nicht löschen, sondern mit „Status: ersetzt durch …“ markieren.

| Nr. | Entscheidung | Status |
|---|---|---|
| 0001 | [Einträge als JSON in einer gemeinsamen Tabelle](0001-eintraege-als-json.md) | angenommen |
| 0002 | [Python-Skripte normaler Apps in einem eigenen Prozess mit RestrictedPython](0002-python-skripte-im-kindprozess.md) | angenommen |
| 0003 | [JavaScript-Skripte im Browser in einer iframe-Sandbox](0003-javascript-in-iframe-sandbox.md) | angenommen |
| 0004 | [Automatisierungen: echtes Python, nur im Worker, nur für Automatisierer](0004-automatisierungen-mit-echtem-python.md) | angenommen |
| 0005 | [Ein Worker-Pod mit Sperre in der Datenbank statt einer Warteschlange](0005-ein-worker-mit-datenbank-sperre.md) | angenommen |
| 0006 | [Datenquellen nur über Umgebungsvariablen und nur lesend](0006-datenquellen-nur-ueber-umgebung.md) | angenommen |
| 0007 | [KI über MCP statt eingebautem Assistenten](0007-ki-ueber-mcp-statt-eingebaut.md) | angenommen, ergänzt durch KI-Chat (#84), 0016 und 0021 |
| 0008 | [Oberfläche ohne Frontend-Framework und ohne Build-Schritt](0008-oberflaeche-ohne-framework.md) | angenommen |
| 0009 | [Versionen halten den Aufbau fest, nicht die Daten](0009-versionen-ohne-daten.md) | angenommen |
| 0010 | [Änderungsprotokoll über Signale mit Kontext je Eingang](0010-aenderungsprotokoll-ueber-signale.md) | angenommen |
| 0011 | [Lockdatei mit Prüfsummen für das Image, Versionsgrenzen in .in-Dateien](0011-lockdatei-fuer-das-image.md) | angenommen |
| 0012 | [Alle Rechte-Entscheidungen in einer Policy](0012-rechte-in-einer-policy.md) | angenommen |
| 0013 | [Plugins über Entry Points und ein versioniertes SDK](0013-plugins-ueber-entry-points.md) | angenommen |
| 0014 | [Textform für Apps als zweite Schreibweise des Versionsformats](0014-textform-fuer-apps.md) | angenommen |
| 0015 | [builder/ nach Bereichen in Schichten, alte Importpfade bleiben gültig](0015-bereiche-statt-flacher-module.md) | angenommen |
| 0016 | [Der KI-Chat schreibt nur nach Bestätigung durch die Person](0016-ki-chat-schreibt-nur-nach-bestaetigung.md) | angenommen |
| 0017 | [Teams sind Django-Gruppen mit Herkunft, die Anmeldung lässt sie stehen](0017-teams-als-gruppen-mit-herkunft.md) | angenommen |
| 0018 | [Gemeinsame Stammdaten: Tabellen anderer Apps nur lesen](0018-gemeinsame-stammdaten.md) | angenommen |
| 0019 | [Tafeln in der Halle melden sich als Gerät an, nicht als Person](0019-geraete-zugang-fuer-tafeln.md) | angenommen |
| 0020 | [Freigaben sind Regeln am Auswahlfeld, durchgesetzt beim Schreiben des Eintrags](0020-freigabe-mit-rolle.md) | angenommen |
| 0021 | [KI-Modelle über eine OpenAI-kompatible Schnittstelle, je App mit verschlüsseltem Schlüssel](0021-ki-modelle-je-app.md) | angenommen |
