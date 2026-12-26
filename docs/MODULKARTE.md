# Modulkarte

Wo liegt was in `builder/`, und wohin gehört neuer Code? Eine Zeile je Modul. Die Karte ist
vollständig: `python tools/architektur_pruefen.py` (läuft in der CI) meldet jedes Modul, das hier
fehlt, und jeden Import gegen die Schichten unten.

## Schichten

```
Eingänge         entwurf/   laufzeit/   schnittstellen/     dürfen sich gegenseitig nutzen
                    │           │             │
Fachlogik        appformat/  →  bausteine/  →  scripting/
                    │           │             │
Anbindung              anbindung/
                    │
Kern             kern/   +   models.py, hooks.py (Grundlage)
```

Importe gehen nur nach unten: Ein Bereich nutzt Bereiche tiefer in der Liste, nie höher. Der Kern
kennt keinen anderen Bereich. Fünf ältere Ausnahmen (alle erst beim Aufruf einer Funktion) stehen
mit Grund in `tools/architektur_pruefen.py`; eine neue braucht einen guten Grund.

Bis Dezember 2026 lagen alle Module flach in `builder/`. Die alten Importpfade gelten weiter
(`builder.blocks` ist dasselbe Modul wie `builder.bausteine.blocks`, siehe `builder/alte_pfade.py`),
damit Plugins, Erweiterungen und offene Branches nicht brechen. Neuer Code nutzt die neuen Pfade.

## Wohin gehört neuer Code?

| Ich baue … | Bereich |
| --- | --- |
| eine Seite oder Aktion für Nutzer einer fertigen App | `laufzeit/` |
| etwas im Designer | `entwurf/` |
| einen Zugang von außen (REST, MCP) | `schnittstellen/` |
| einen neuen Baustein | eigener Ordner `bausteine/<name>/` (`python manage.py baustein_neu <name>`) |
| etwas am gespeicherten App-Stand (Version, Export, Import, KI-Definition) | `appformat/` |
| etwas an Skripten oder dem Hintergrunddienst | `scripting/` |
| eine Verbindung zu einem anderen System | `anbindung/`, oft besser gleich als Plugin: `python manage.py plugin_neu <name>`, [PLUGINS.md](PLUGINS.md) |
| etwas, das alle Bereiche brauchen (Rechte, Protokoll, Bereinigung) | `kern/` |

Erst fragen: Muss das in den Kern des Baukastens, oder ist es ein Plugin?

## Direkt in builder/

Django-Verdrahtung, die öffentliche Schnittstelle für Erweiterungen und Betrieb.

| Modul | Zweck |
| --- | --- |
| `builder/models.py` | Datenmodell (bleibt hier wegen der Migrationen) |
| `builder/hooks.py` | Erweiterungspunkte für `extensions/` und Plugins (öffentlich) |
| `builder/testing.py` | Hilfen für Tests eigener Bausteine (öffentlich) |
| `builder/sdk/__init__.py` | Schnittstelle für Plugins (öffentlich, ADR 0013) |
| `builder/sdk/builtin.py` | eingebaute Fähigkeiten als Plugin |
| `builder/sdk/testing.py` | Konformitätstests für Plugins |
| `builder/apps.py` | Start: Signale, Plugins, Erweiterungen, Prüfungen |
| `builder/urls.py` | alle Routen |
| `builder/middleware.py` | `/healthz`, Zurücksetzen der App-Übersetzungen |
| `builder/admin.py` | Verwaltung unter `/admin/` |
| `builder/metrics.py` | Kennzahlen für Prometheus (`/metrics`) |
| `builder/release_notes.py` | Release Notes aus `CHANGELOG.md` |
| `builder/doku.py` | erzeugte Doku-Abschnitte und Prüfungen gegen den Code |
| `builder/alte_pfade.py` | alte Importpfade (vor 12/2026) zeigen auf die neuen Module |
| `builder/templatetags/baukasten.py` | Template-Filter und -Tags |

## kern/ — was alle brauchen

| Modul | Zweck |
| --- | --- |
| `builder/kern/policy.py` | wer darf was, alle Rechte-Entscheidungen (ADR 0012) |
| `builder/kern/freigaben.py` | gemeinsame Stammdaten: „app:tabelle“ auflösen, Freigaben setzen, „genutzt von“ (ADR 0018) |
| `builder/kern/geraete.py` | Geräte-Zugang der Tafeln: koppeln, Cookie, `GeraeteNutzer` (ADR 0019) |
| `builder/kern/security.py` | Anmelde-Drosselung, Content-Security-Policy, API-Begrenzung |
| `builder/kern/sanitize.py` | HTML-Bereinigung eigener Bausteine |
| `builder/kern/audit.py` | Änderungsprotokoll (ADR 0010) |
| `builder/kern/nur_lesen.py` | Nur-lesen-Modus (Wartung): ändernde Anfragen abweisen |
| `builder/kern/platform.py` | fachliche Einstellungen: Datenbank vor Umgebung |
| `builder/kern/schicht.py` | Schichtmodell: laufende und vorige Schicht, Schichttag |
| `builder/kern/kontext.py` | Linie und Station dieses Geräts, Vorbelegung neuer Formulare |
| `builder/kern/personen.py` | Feldtyp „Person“: Konto finden, Anzeigename, Suche |
| `builder/kern/checkliste.py` | Feldtyp „Checkliste“: geltende Prüfpunkte, Prüfen, Status, Anzeige |
| `builder/kern/freigabe.py` | Freigabe mit Rolle: Regeln durchsetzen, Sperre, Nachweis (ADR 0020) |
| `builder/kern/auth.py` | Anmeldung über OpenID Connect |
| `builder/kern/accounts.py` | Standardgruppen |
| `builder/kern/forms.py` | Formulare, auch dynamisch aus den Feldern einer Tabelle |
| `builder/kern/app_i18n.py` | Übersetzung von App-Inhalten |
| `builder/kern/rich.py` | formatierter Text (Feldtyp HTML) und Berichte |
| `builder/kern/page_path.py` | Adresse der Seite eines Bausteins |
| `builder/kern/cache.py` | Redis-Cache, der ausfallen darf: Fehler werden zu Fehltreffern, Merker (`add`) führt dann jeder Prozess selbst |

## anbindung/ — andere Systeme

| Modul | Zweck |
| --- | --- |
| `builder/anbindung/datasources.py` | externe Datenbanken, nur lesend, mit Cache und Grenzen (ADR 0006) |
| `builder/anbindung/connections.py` | Verbindungen zu anderen Systemen (unter `/admin/`) |
| `builder/anbindung/services.py` | HTTP-Zugriffe mit Freigabeliste |
| `builder/anbindung/geheim.py` | Geheimnisse verschlüsselt in der Datenbank ablegen (API-Schlüssel der KI-Anbieter je App) |
| `builder/anbindung/ki.py` | KI-Modelle über eine OpenAI-kompatible Schnittstelle (LiteLLM, Model Farm): Auswahl nach Schutzklasse, Aufruf, Grenzen |
| `builder/anbindung/events.py` | ausgehende Ereignisse: Outbox, Webhooks, EventSinks |
| `builder/anbindung/alerts.py` | Alarmierung bei Fehlern im Hintergrunddienst |
| `builder/anbindung/einbettung.py` | lässt sich eine fremde Webseite einbetten? (X-Frame-Options, frame-ancestors) |
| `builder/anbindung/plugins.py` | lädt Plugins und hält ihre Beiträge |

## scripting/ — Skripte und Hintergrunddienst

| Modul | Zweck |
| --- | --- |
| `builder/scripting/python.py` | startet die Python-Sandbox und beantwortet ihre Anfragen |
| `builder/scripting/child.py` | Kindprozess, importiert kein Django (ADR 0002) |
| `builder/scripting/ops.py` | Tabellenzugriff für Skripte und API |
| `builder/scripting/triggers.py` | wann Skripte normaler Apps laufen |
| `builder/scripting/automation.py` | ein Lauf einer Automatisierung (ADR 0004) |
| `builder/scripting/worker.py` | Hintergrunddienst („Aufseher“, ADR 0005) |
| `builder/scripting/schedule.py` | Zeitpläne |

## bausteine/ — woraus Seiten bestehen

| Modul | Zweck |
| --- | --- |
| `builder/bausteine/blocks.py` | Register, Anzeige, Prüfung; die Standard-Bausteine |
| `builder/bausteine/widgets.py` | Filterleiste, Kalender, Checkliste, Schieberegler, Pivot, Gantt, Detail u. a. |
| `builder/bausteine/planning.py` | Einsatzplanung, Wochenübersicht, Kanban |
| `builder/bausteine/datascience.py` | Streudiagramm, Boxplot, Heatmap, Histogramm, Spec-Chart |
| `builder/bausteine/reports.py` | Berichte-Feed |
| `builder/bausteine/embeds.py` | Einbettung über EmbedProvider |
| `builder/bausteine/tableau.py` | Tableau-Ansicht |
| `builder/bausteine/conditions.py` | feste Bedingung eines Bausteins |
| `builder/bausteine/ordner.py` | lädt die Bausteine in eigenen Ordnern (`builder/bausteine/<name>/`) |

Die Bausteine in eigenen Ordnern (z. B. `details/`) stehen nicht einzeln hier; jeder Ordner bringt
Python, Template und Test mit. `bausteinvertrag.json` hält fest, welche Bausteine ausgeliefert wurden.

## appformat/ — der gespeicherte Stand einer App

| Modul | Zweck |
| --- | --- |
| `builder/appformat/versions.py` | Versionen, Export und Import (`baukasten-app/2`, ADR 0009) |
| `builder/appformat/ai_designer.py` | KI-Definitionen prüfen, schützen und anwenden |
| `builder/appformat/dsl/__init__.py` | Textform (`.baukasten`) eines Versionsstands: `dump()` und `parse()` (ADR 0014) |
| `builder/appformat/dsl/syntax.py` | Schlüsselwörter und Feldtypen der Textform |
| `builder/appformat/dsl/parser.py` | Text → Versionsstand, mit Zeilennummern in Fehlern |
| `builder/appformat/dsl/printer.py` | Versionsstand → Text |

## Eingänge

| Modul | Zweck |
| --- | --- |
| `builder/laufzeit/views.py` | Seiten, Formulare, Export, Skript-Aufrufe, Startseite |
| `builder/laufzeit/tafel.py` | Tafel `/tafel/`: freigegebene Seiten ohne Anmeldung, nur lesend |
| `builder/laufzeit/csv_import.py` | CSV-Import für Tabellendaten |
| `builder/laufzeit/pwa.py` | als App installieren: Manifest, Service Worker |
| `builder/laufzeit/profile.py` | Profilseite |
| `builder/laufzeit/help.py` | Handbuch und Tafel-Anleitung in der Oberfläche, Bilder aus `docs/bilder/` |
| `builder/laufzeit/about.py` | „Über den Baukasten“ |
| `builder/laufzeit/context.py` | Template-Kontext |
| `builder/laufzeit/meldungen.py` | Systemmeldungen (Band unter der Kopfzeile für alle) |
| `builder/laufzeit/arbeitsplatz.py` | Linie und Station dieses Browsers setzen (Baustein „Arbeitsplatz“) |
| `builder/laufzeit/personen.py` | Personensuche für Felder vom Typ „Person“ |
| `builder/laufzeit/teams.py` | Teams: Gruppen, die der Baukasten pflegt (Mitglieder, Verantwortliche, Protokoll) |
| `builder/laufzeit/startseite.py` | Startseite: Favoriten, zuletzt geöffnet, Badge „Neu“, „Für mich zu tun“, Suchindex, „Weiterbearbeiten“ |
| `builder/entwurf/designer.py` | Designer: Apps, Tabellen, Seiten, Skripte, Automatisierungen, Protokoll |
| `builder/entwurf/geraete.py` | Geräte verwalten `/geraete/`: anlegen, Seiten freigeben, koppeln, entziehen |
| `builder/entwurf/freigaberegeln.py` | Freigabe-Regeln am Auswahlfeld: Zeilen im Formular, einlesen |
| `builder/entwurf/galerie.py` | Baustein-Galerie mit Beispieldaten |
| `builder/entwurf/tutorial.py` | Einführung „Deine erste App“ |
| `builder/entwurf/tours.py` | Texte der Führungen |
| `builder/entwurf/ki_zugang.py` | KI-Modelle einer App: Anbieter, API-Schlüssel, Modelle laden oder eintippen |
| `builder/entwurf/einstufung.py` | Schutzklasse und Data Owner einer App setzen (Rechtekonzept Schritt 2) |
| `builder/entwurf/personen.py` | Personensuche beim Einladen von Mitbearbeitern |
| `builder/schnittstellen/api.py` | REST-API je App |
| `builder/schnittstellen/openapi.py` | OpenAPI-Beschreibung |
| `builder/schnittstellen/mcp.py` | MCP-Server je App |
| `builder/schnittstellen/mcp_designer.py` | MCP-Server für den Designer (ADR 0007) |
