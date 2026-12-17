"""Bereich Kern: was alle anderen Bereiche brauchen und selbst fast nichts importiert.

Rechte (policy), Schutz an der Anwendungsgrenze (security, sanitize), Änderungsprotokoll (audit),
fachliche Einstellungen (platform), Anmeldung (auth, accounts), Formulare aus Feldern (forms),
Übersetzung von App-Inhalten (app_i18n), formatierter Text (rich) und Seitenadressen (page_path).
Das Datenmodell selbst bleibt wegen der Migrationen in builder/models.py.

Überblick über alle Bereiche: docs/MODULKARTE.md.
"""
