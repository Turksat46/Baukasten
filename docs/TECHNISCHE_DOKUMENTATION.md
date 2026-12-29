# Baukasten – Technische Dokumentation

> Zielgruppe: Entwickler/innen und Betrieb. Für die Bedienung siehe
> [HANDBUCH.md](HANDBUCH.md). Die Diagramme sind in Mermaid geschrieben und werden
> auf GitHub, GitLab und in den meisten Markdown-Viewern direkt gerendert.
>
> Farben in allen Diagrammen: **türkis** = Web-Pods, **orange** = Hintergrunddienst,
> **blau** = Daten, **grau** = außerhalb des Baukastens.

## Inhalt

1. [Überblick](#1-überblick)
2. [Systemarchitektur](#2-systemarchitektur)
3. [Projektstruktur und Module](#3-projektstruktur-und-module)
4. [Datenmodell](#4-datenmodell)
5. [Anfrageverarbeitung und Routing](#5-anfrageverarbeitung-und-routing)
6. [Berechtigungskonzept](#6-berechtigungskonzept)
7. [Skript-Engine](#7-skript-engine)
8. [Hintergrunddienst (Worker)](#8-hintergrunddienst-worker)
9. [Externe Datenquellen](#9-externe-datenquellen)
10. [API, OpenAPI und MCP](#10-api-openapi-und-mcp)
11. [Versionierung und Übersetzungen](#11-versionierung-und-übersetzungen)
12. [Deployment auf Kubernetes](#12-deployment-auf-kubernetes)
13. [Konfiguration (Umgebungsvariablen)](#13-konfiguration-umgebungsvariablen)
14. [Sicherheit](#14-sicherheit)
15. [Entwicklung und Tests](#15-entwicklung-und-tests)
- [Anhang: Baustein-Referenz](#anhang-baustein-referenz) (erzeugt)

---

## 1. Überblick

Der Baukasten ist eine **Low-Code-Plattform auf Basis von Django**. Fachabteilungen
bauen im Browser interne Apps aus Tabellen, Seiten und Bausteinen; Entwickler/innen
ergänzen Logik in Python oder JavaScript. Eine zweite App-Art, die **Automatisierung**,
hat keine Seiten und führt nur Python-Skripte im Hintergrund aus.

| Eigenschaft | Umsetzung |
|---|---|
| Sprache / Framework | Python ≥ 3.11 (Image: 3.13), Django ≥ 5.2 (Lockdatei: 6.1) |
| Datenbank | SQLite (lokal), PostgreSQL 16 (produktiv) über `DATABASE_URL` |
| Cache | Redis, Datenbank-Tabelle oder Arbeitsspeicher (`CACHE_BACKEND`) |
| Anwendungsserver | gunicorn (`gunicorn.conf.py`), statische Dateien über WhiteNoise |
| Anmeldung | lokale Konten oder Keycloak (OpenID Connect, `mozilla-django-oidc`) |
| Skripte | Python: Kindprozess mit RestrictedPython; JavaScript: iframe-Sandbox; Automatisierungen: echtes Python im Worker |
| Betrieb | ein Docker-Image für Web und Worker, Kubernetes-Manifeste in `k8s/` |
| Sprachen der Oberfläche | Deutsch (Quelle), Englisch (`builder/locale/en`) |

**Kernidee:** Die Datensätze aller App-Tabellen liegen als JSON in einer gemeinsamen
Tabelle (`Record.data`). Änderungen im Designer brauchen daher **keine
Datenbank-Migration**.

---

## 2. Systemarchitektur

```mermaid
flowchart LR
    subgraph Zugriff["Zugriff"]
        direction TB
        U["Nutzer und Designer"] ~~~ G["Gäste"] ~~~ X["Programme · API"] ~~~ K["KI-Agenten · MCP"]
    end

    ING["Ingress<br/>TLS"]

    subgraph Pods["Kubernetes"]
        direction TB
        subgraph Web["baukasten · 2–6 Pods"]
            direction TB
            GU["gunicorn + Django"] -. startet .-> SB["Skripte normaler Apps<br/>RestrictedPython"]
        end
        subgraph Worker["baukasten-worker · 1 Pod"]
            direction TB
            WK["Hintergrunddienst"] -. startet .-> AU["Automatisierungen<br/>echtes Python"]
        end
        Web ~~~ Worker
    end

    subgraph Daten["Daten"]
        direction TB
        PG[("PostgreSQL")] ~~~ RD[("Redis · optional")]
    end

    subgraph Extern["Außerhalb"]
        direction TB
        KC["Keycloak"] ~~~ DS[("Datenquellen<br/>SQL, Databricks")] ~~~ NET["HTTP-Dienste<br/>KI-Modelle"]
    end

    Zugriff --> ING --> Web
    Pods --> Daten
    Pods --> Extern

    classDef web fill:#e3f4f6,stroke:#0b7285,color:#0b3d47
    classDef worker fill:#fff4e6,stroke:#d9480f,color:#5c2400
    classDef data fill:#e7f0ff,stroke:#364fc7,color:#1b2a6b
    classDef ext fill:#f1f3f5,stroke:#868e96,color:#212529
    class ING,GU,SB web
    class WK,AU worker
    class PG,RD,DS data
    class U,G,X,K,KC,NET ext
```

**Zwei Prozessarten aus demselben Image:**

- **Web** (`gunicorn config.wsgi`): Laufzeit der Apps, Designer, API, MCP, Verwaltung.
  Skripte normaler Apps laufen hier als kurzlebige Kindprozesse; ihre HTTP-Aufrufe
  macht der Elternprozess, und nur an `HTTP_ALLOWED_HOSTS`.
- **Worker** (`python manage.py hintergrund --dauerhaft`): Automatisierungen,
  zeitgesteuerte Skripte normaler Apps, Abgleich mit Datenquellen. Automatisierungen
  sind echtes Python und erreichen das Netz direkt.

Tableau-Dashboards lädt der Browser selbst (Einbettung); der Server erzeugt nur das
Token einer Connected App.

---

## 3. Projektstruktur und Module

```
baukasten/
├── config/                 Django-Projekt (settings, urls, wsgi)
├── builder/                die eigentliche Anwendung, nach Bereichen (jedes Modul: docs/MODULKARTE.md)
│   ├── models.py           Datenmodell
│   ├── hooks.py, sdk/      öffentliche Schnittstelle für extensions/ und Plugins
│   ├── urls.py, apps.py, admin.py, middleware.py   Django-Verdrahtung
│   ├── metrics.py, release_notes.py, doku.py       Betrieb
│   ├── alte_pfade.py       alte Importpfade (vor 12/2026) zeigen auf die neuen Module
│   ├── laufzeit/           was Nutzer einer fertigen App sehen (views, startseite, tafel, teams, personen, meldungen, csv_import, pwa, profile …)
│   ├── entwurf/            Designer (designer, einstufung, freigaberegeln, geraete, ki_zugang, galerie, personen, tutorial, tours)
│   ├── schnittstellen/     REST-API, OpenAPI, MCP je App, MCP für den Designer
│   ├── appformat/          Versionen, Export/Import, KI-Definitionen, Textform (versions, ai_designer, dsl/)
│   ├── bausteine/          Register und alle Bausteine; neue je in einem Ordner (<name>/)
│   ├── scripting/          Python-Sandbox, Auslöser, Automatisierungen, Hintergrunddienst
│   ├── anbindung/          Datenquellen, Verbindungen, HTTP, KI-Modelle, Ereignisse, Alarme, Plugins
│   ├── kern/               Rechte, Schutz, Protokoll, Einstellungen, Nur lesen, Cache, Anmeldung, Formulare
│   ├── management/commands/  demo, beispiel_*, hintergrund, lokal_einrichten, plugin_neu, textform, doku …
│   ├── templates/, static/   Oberfläche (Vanilla JS und CSS)
│   └── tests/              automatische Tests, eine Datei je Bereich (base.py: Testdaten)
├── extensions/             eigene Python-Erweiterungen (beispiel.py)
├── plugins/                Plugins als eigene Pakete (Vorlage: manage.py plugin_neu, docs/PLUGINS.md); maschinendaten/: Edge-Gateway
├── beispiele/werk/         31 Werks-Apps als JSON (manage.py beispiel_werk)
├── clients/python/         Bibliothek baukasten-client
├── tools/                  Prüfungen für die CI (Architektur, CHANGELOG, Lockdatei, Manifeste, Dev Container)
├── k8s/                    Kubernetes-Manifeste (lokal/ für Docker Desktop, lokal/plattform/ für Keycloak, Argo CD, Rancher)
└── docs/                   Dokumentation
```

### Wie die Module zusammenhängen

Vereinfacht, nur die wichtigen Abhängigkeiten. Alle Module greifen auf `models.py` zu;
gestrichelt heißt „startet als eigenen Prozess“.

```mermaid
flowchart LR
    subgraph E["Eingänge"]
        direction TB
        mcp_designer
        designer
        views
        worker
        api
        mcp
    end

    subgraph F["Seiten und Aufbau"]
        direction TB
        ai_designer
        versions
        blocks
    end

    subgraph S["scripting/"]
        direction TB
        triggers
        automation
        python
    end

    subgraph B["Grundlagen"]
        direction TB
        datasources
        ops
        child[["child.py<br/>Kindprozess"]]
    end

    mcp_designer --> ai_designer --> versions
    designer --> versions
    designer --> blocks
    views --> blocks
    views --> triggers
    worker --> triggers
    worker --> automation
    triggers --> python
    automation --> python
    blocks --> datasources
    python --> datasources
    python --> ops
    api --> ops
    mcp --> ops
    python -.-> child
    automation -.-> child

    classDef web fill:#e3f4f6,stroke:#0b7285,color:#0b3d47
    classDef worker fill:#fff4e6,stroke:#d9480f,color:#5c2400
    classDef data fill:#e7f0ff,stroke:#364fc7,color:#1b2a6b
    classDef ext fill:#f1f3f5,stroke:#868e96,color:#212529
    class views,designer,api,mcp,mcp_designer web
    class worker,automation worker
    class ops,datasources,child data
```

`automation.py` nutzt den `Handler` aus `python.py`: Beide Skriptarten beantworten die
Anfragen ihres Kindprozesses gleich (Tabellen, Abfragen, Geheimnisse).

---

## 4. Datenmodell

Das Modell ist auf zwei Diagramme verteilt: der Aufbau einer App und alles, was um sie
herum gespeichert wird.

### Aufbau einer App

```mermaid
erDiagram
    APP ||--o{ ENTITY : "Tabellen"
    APP ||--o{ PAGE : "Seiten"
    ENTITY ||--o{ FIELD : "Felder"
    ENTITY ||--o{ RECORD : "Einträge"
    RECORD ||--o{ RECORDAPPROVAL : "Freigaben"
    FIELD }o--o| ENTITY : "Verweis (reference)"
    ENTITY }o--o{ APP : "freigegeben für (shared_apps, nur lesen)"

    APP {
        string name
        slug slug UK
        string kind "app oder automation"
        bool published
        json translations
        string schutzklasse "SC1, SC2, SC3"
        bool eingestuft
        int data_owner FK "User"
    }
    ENTITY {
        string name
        slug slug "eindeutig je App"
        bool allow_create
        bool allow_edit
        bool allow_delete
        bool api_enabled
        m2m read_groups "leer = alle mit App-Zugriff"
        m2m write_groups
    }
    FIELD {
        string label
        slug key "eindeutig je Tabelle"
        string type "text, number, date, choice, reference …"
        bool required
        text choices
        string formula "optionaler AST-Formelausdruck"
        string default "Vorbelegung im neuen Formular"
        bool show_in_list
        bool show_in_form
        json approvals "Freigabe-Regeln je Auswahlwert"
        string reference_offen "Adresse, solange die Freigabe fehlt"
        int order
    }
    RECORD {
        json data "Werte nach Feld-key"
        int created_by FK "User"
        datetime created_at
        datetime updated_at
    }
    PAGE {
        string title
        slug slug "eindeutig je App"
        bool public
        bool owner_only "Nur Eigentümer"
        m2m groups "leer = alle mit App-Zugriff"
        string display "standard oder shopfloor"
        int version "Optimistic Locking (409)"
        json layout "Liste von Bausteinen"
    }
    RECORDAPPROVAL {
        string field_key
        string value
        string username "bleibt, wenn das Konto gelöscht wird"
        datetime created_at
    }
```

### Logik, Zugänge und Verlauf

```mermaid
erDiagram
    APP ||--o{ SCRIPT : "Skripte"
    APP ||--o{ DATAQUERY : "Abfragen"
    APP ||--o{ APIKEY : "API-Schlüssel"
    APP ||--o{ APPVERSION : "Versionen"
    APP ||--o{ APPKIZUGANG : "KI-Modelle"
    SCRIPT ||--o{ SCRIPTRUN : "Läufe"
    USER ||--o{ APP : "Eigentümer/in"
    USER }o--o{ APP : "Mitbearbeiter"
    GROUP }o--o{ APP : "Nutzung, Mitbearbeiter-Gruppen"
    USER ||--o{ DESIGNERTOKEN : "KI-Zugänge"
    USER ||--o| TUTORIAL : "Einführung"
    GROUP ||--o| GROUPINFO : "Herkunft, Team"

    SCRIPT {
        string language "python oder javascript"
        string trigger
        text code
        datetime next_run_at
        datetime running_since "Sperre"
        datetime heartbeat_at
        bool run_requested
        bool stop_requested
    }
    SCRIPTRUN {
        string status "running, ok, error, skipped, aborted, stopped"
        text log
        text error
        int duration_ms
    }
    DATAQUERY {
        string source
        text sql
        int cache_seconds
        int sync_interval
        string key_column
    }
    APIKEY {
        string prefix "bk_…"
        string key_hash "SHA-256"
        bool can_write
    }
    DESIGNERTOKEN {
        string prefix "bkd_…"
        string key_hash "SHA-256"
    }
    APPVERSION {
        int number
        json snapshot "Aufbau ohne Daten"
        bool automatic
    }
    APPKIZUGANG {
        string anbieter "eindeutig je App"
        string base_url "nur wenn abweichend vom Betrieb"
        text api_key "verschlüsselt (Fernet)"
        string api_key_ende "letzte 4 Zeichen"
        json modelle
    }
    GROUPINFO {
        string origin "idp oder team"
        int owner FK "Verantwortliche/r"
        int deputy FK "Vertretung"
    }
```

Außerdem gibt es `CustomBlock` (eigene HTML-Bausteine und Vorlagen, für alle Apps),
`Attachment` (Fotos und Bilder aus formatiertem Text, Inhalt in der Datenbank), `AuditEntry` (Änderungsprotokoll),
`PlatformSettings` (Einstellungen unter `/admin/`, darunter „Nur lesen“ und das Schichtmodell), `ReleaseNote` und
`Announcement` (Release Notes und Systemmeldungen), `Device` und `DevicePage` (Tafeln und
ihre freigegebenen Seiten, Token und Kopplungscode nur als Hash), `HomeWidget`, `AppUsage` (Favoriten,
„Zuletzt geöffnet“ und Badge „Neu“ je Person) und `TourSeen` für die Startseite und die Führung, `Connection`
(Datenquellen und KI-Modelle des Betriebs, mit Schutzklasse), `Subscription`, `Event` und `Delivery` für Webhooks sowie die
Django-Standardmodelle `User`, `Group` und `Session`. Skripte können an eine Seite
oder Tabelle gebunden sein, Abfragen an eine Tabelle, in die sie spiegeln; diese
Verweise fehlen im Diagramm der Übersicht halber.

### Wichtige Designentscheidungen

| Entscheidung | Begründung |
|---|---|
| `Record.data` als JSON | Schemaänderungen im Designer ohne Migration |
| `UnicodeJSONEncoder` (`ensure_ascii=False`) | die Textsuche findet Umlaute auf jeder Datenbank |
| Kurznamen automatisch, eindeutig je App bzw. Tabelle | stabile, lesbare Adressen und Namen für Skripte |
| `Page.layout` als JSON-Liste | der Seiten-Designer speichert Bausteine und Einstellungen direkt |
| Schlüssel nur als SHA-256-Hash | der Klartext erscheint nur einmal beim Erzeugen |
| Ausnahme: KI-Schlüssel (`AppKiZugang.api_key`) verschlüsselt statt gehasht | der Server braucht den Klartext für den Aufruf beim Anbieter (ADR 0021) |
| Sperre über `Script.running_since` | ein Skript läuft nie doppelt, auch nicht über Pods hinweg |

### Feldtypen

`text`, `longtext`, `html` (formatierter Text), `number`, `decimal`, `date`, `bool`, `choice`,
`email`, `url`, `reference` (Verweis auf eine andere Tabelle der App), `photo` (Foto, abgelegt
als `Attachment`, über API und Skripte als `data:image/…`), `person` (Benutzername einer
Person mit Zugriff auf die App; Grundlage für „Für mich zu tun“ auf der Startseite) und
`checklist` (Prüfpunkte mit Ergebnis, `kern/checkliste.py`; gespeichert als Liste von
`{"punkt", "ergebnis": "io"|"nio"|"entfaellt"|null, "bemerkung"}`, der Text wandert mit in den
Eintrag). Den Status einer Checkliste (io, nio, offen) kennt die Datenbank nicht; Filter danach
lesen die Einträge der Tabelle.

### Freigaben

`Field.approvals` hält Regeln je Auswahlwert (`value`, `groups`, `four_eyes`, `lock`),
`RecordApproval` den Nachweis. Die Policy entscheidet (`FREIGEBEN`, `AENDERN` und `LOESCHEN` an
einem Eintrag), `kern/freigabe.py` setzt durch: `RecordForm.save()` sperrt die Zeile und prüft
gegen ihren jetzigen Stand; CSV-Import, Löschwege und `/admin/` rufen dieselben Funktionen auf.
`RecordForm(…, user=…)` braucht die Person: Ohne sie ist jeder geschützte Wechsel verboten.
Einzelheiten und Grenzen: ADR 0020.

---

## 5. Anfrageverarbeitung und Routing

### Middleware (in dieser Reihenfolge)

| # | Middleware | Aufgabe |
|---|---|---|
| 1 | `HealthCheckMiddleware` | beantwortet `/healthz`, `/readyz` (503 ohne Datenbank) und `/metrics` vor der Host-Prüfung, damit Kubernetes-Probes immer durchkommen |
| 2 | `SecurityMiddleware` | HTTPS-Weiterleitung, Sicherheits-Header |
| 3 | `WhiteNoiseMiddleware` | statische Dateien |
| 4 | `SessionMiddleware` | Sitzungen (in der Datenbank) |
| 5 | `LocaleMiddleware` | Sprache der Oberfläche |
| 6 | `AppTranslationMiddleware` | setzt die Übersetzungen der App je Anfrage zurück |
| 7 | `CommonMiddleware` | Host-Prüfung, Schrägstriche |
| 8 | `CsrfViewMiddleware` | CSRF-Schutz (API und MCP sind ausgenommen, sie nutzen Schlüssel) |
| 9 | `AuthenticationMiddleware` | angemeldete Person |
| 10 | `AuditMiddleware` (`kern/audit.py`) | Kontext für das Änderungsprotokoll: Person oder Gast und Weg (Oberfläche, API, MCP …) |
| 11 | `MessageMiddleware` | Meldungen nach Aktionen |
| 12 | `NurLesenMiddleware` (`kern/nur_lesen.py`) | im Modus „Nur lesen“: ändernde Anfragen mit 503 und `Retry-After` ablehnen (Superuser, An-/Abmelden und Sprache bleiben frei) |
| 13 | `XFrameOptionsMiddleware` | kein Einbetten in fremde Seiten |
| 14 | `SecurityHeadersMiddleware` (`kern/security.py`) | Content-Security-Policy mit Nonce je Antwort |

Welche Übersetzungen einer App gelten, setzen die Views selbst (`app_i18n.activate`),
sobald klar ist, um welche App es geht.

### URL-Bereiche

| Präfix | Modul | Zweck |
|---|---|---|
| `/`, `/a/<app>/…` | `laufzeit/views.py` | Laufzeit: Seiten, Einträge, Scannen, Import und Export, Bilder, Skripte (`skript-bruecke/` für JavaScript), nachladende Bausteine |
| `/`, `/start/…` | `laufzeit/startseite.py` | Startseite: Suche, Favoriten, Zuletzt geöffnet, Badge „Neu“ (`neue_apps`), „Für mich zu tun“, „Weiterbearbeiten“ (letzte Designer-Änderung laut Änderungsprotokoll) |
| `/a/<app>/personen.json` | `laufzeit/personen.py` | Personensuche für Felder vom Typ „Person“ |
| `/a/<app>/platz/<baustein>/` | `laufzeit/arbeitsplatz.py` | Linie und Station dieses Geräts merken |
| `/teams/…` | `laufzeit/teams.py` | Teams anlegen, Mitglieder pflegen |
| `/designer/…` | `entwurf/designer.py` | Apps, Tabellen, Felder, Seiten, Entwurfs-Vorschau, Daten-Ansicht (auch Löschen und Leeren), Skripte, Abfragen, Versionen, Webhooks (`ereignisse/`), Änderungsprotokoll |
| `/designer/<app>/einstufung/`, `/designer/<app>/ki/modelle.json` | `entwurf/einstufung.py`, `entwurf/ki_zugang.py` | Schutzklasse und Data Owner; „Modelle laden“ beim KI-Anbieter |
| `/geraete/…` | `entwurf/geraete.py` | Tafeln anlegen, Seiten freigeben, koppeln, Zugang entziehen |
| `/tafel/…` | `laufzeit/tafel.py` | Tafel: koppeln, nächste Seite, einzelner Baustein, Bild, Puls; nur mit Geräte-Cookie |
| `/api/v1/<app>/…` | `schnittstellen/api.py` | REST-API, OpenAPI, eigene Endpunkte, Webhooks (`ausloesen/`), Berichte (`eingang/`) |
| `/a/<app>/api-doku/…` | `laufzeit/views.py`, `schnittstellen/openapi.py` | Dokumentation und Swagger je App, Import-Link für Bruno/Postman (24 h) |
| `/mcp/<app>/` | `schnittstellen/mcp.py` | MCP-Server je App |
| `/mcp/designer/` | `schnittstellen/mcp_designer.py` | MCP-Server für den Designer |
| `/profil/`, `/hilfe/` | `laufzeit/profile.py`, `laufzeit/help.py` | Profil, Schlüssel, KI-Zugänge, Handbuch mit Bildern (`/hilfe/bilder/`), Tafel-Anleitung (`/hilfe/tafeln/`) |
| `/admin/` | Django Admin | Verwaltung, Daten je App (`/verwaltung/` leitet hierher) |
| `/ueber/`, `/verwaltung/plugins/` | `laufzeit/about.py` | Version und Release Notes, installierte Plugins |
| `/manifest.webmanifest`, `/sw.js`, `/offline/` | `laufzeit/pwa.py` | als App installieren, Offline-Seite |
| `/login/`, `/logout/`, `/oidc/…`, `/passwort/`, `/i18n/` | `config/urls.py` | Anmeldung, Passwort, Sprache |

### Systemmeldungen und „Nur lesen“

`laufzeit/meldungen.py` zeigt laufende `Announcement` als Band unter der Kopfzeile, in der Reihenfolge Wartung,
Warnung, Information. Der Cache hält 60 Sekunden, ein Speichern leert ihn sofort. In `/admin/`, API und MCP erscheint
nichts. „Nur lesen“ (`kern/nur_lesen.py`) beantwortet ändernde Anfragen mit 503 und `Retry-After: 300`, bei API und
MCP als JSON; der Worker startet nichts Neues, laufende Skripte enden normal.

### Seitenaufruf

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant V as views.page
    participant T as triggers
    participant BL as blocks
    participant DS as datasources

    B->>V: GET /a/inventar/p/uebersicht/
    V->>V: runtime_access(): benutzen oder Gast auf öffentlicher Seite?
    V->>T: Python-Skripte mit Auslöser „page“
    T-->>V: Werte für Bausteine, Meldungen
    loop je Baustein im Layout
        V->>BL: render_block()
        alt Abfrage-Baustein (LAZY_QUERIES)
            BL-->>V: Platzhalter
        else alle anderen
            BL->>DS: Daten (Cache, Parallelitätsgrenze)
            DS-->>BL: Zeilen
            BL-->>V: HTML des Bausteins
        end
    end
    V-->>B: Seite
    B->>V: GET …/b/‹baustein›/ (Platzhalter nachladen)
    V-->>B: HTML des Bausteins
```

JavaScript-Skripte mit Auslöser „page“ startet der Browser nach dem Laden in seiner
Sandbox.

---

## 6. Berechtigungskonzept

Alle Entscheidungen trifft `builder/kern/policy.py` (`darf(user, aktion, objekt)`, ADR 0012).
Ansichten, Bausteine und Skript-Brücke prüfen nicht selbst; `tests/test_policy.py` hält eine
Matrix aus Rollen und Zugriffswegen gegen die Policy und die echten Antworten.

```mermaid
flowchart LR
    A(["Anfrage an<br/>eine App"]) --> L{{"angemeldet?"}}
    L -- ja --> E{{"darf sie<br/>bearbeiten? ¹"}}
    E -- ja --> FULL["Designer und Laufzeit,<br/>auch als Entwurf"]
    E -- nein --> U{{"veröffentlicht,<br/>Gruppe passt? ²"}}
    U -- ja --> USE["App benutzen"]
    U -- nein --> P
    L -- nein --> P{{"öffentliche<br/>Seite?"}}
    P -- ja --> GAST["Gast: Formulare und<br/>Buttons dieser Seite"]
    P -- nein --> NO["Anmeldung<br/>bzw. 403"]

    classDef ok fill:#ebfbee,stroke:#2b8a3e,color:#1b4d2a
    classDef limited fill:#fff4e6,stroke:#d9480f,color:#5c2400
    classDef no fill:#fff5f5,stroke:#c92a2a,color:#5c1111
    class FULL,USE ok
    class GAST limited
    class NO no
```

¹ Designer-Recht **und** Eigentümer/in, Mitbearbeiter/in (einzeln oder über eine
Gruppe), Superuser oder App ohne Eigentümer/in. Bei Automatisierungen zusätzlich das
Recht `automate_apps`. Mitbearbeiter verwalten und die App löschen dürfen nur
Eigentümer/in und Superuser.
² Die App hat keine Nutzergruppen, oder die Person ist in einer davon.
Gäste sind auf `PUBLIC_RATE` Anfragen je Adresse und Minute begrenzt.
Automatisierungen haben keine Laufzeit; sie werden nur im Designer bedient.

| Rolle | Herkunft | Rechte |
|---|---|---|
| Gast | nicht angemeldet | nur öffentliche Seiten, deren Formulare und Skript-Buttons |
| Gerät (Tafel) | gekoppeltes `Device`, Cookie nur unter `/tafel/` | freigegebene Seiten und deren Tabellen lesen, sonst nichts |
| Nutzer/in | jedes Konto, Standardgruppe `Viewer` (`DEFAULT_USER_GROUPS`) | veröffentlichte Apps benutzen, die für alle oder eine eigene Gruppe frei sind |
| Designer/in | Recht `design_apps`, Mitarbeiter-Status oder Keycloak-Rolle `baukasten-designer` | eigene und geteilte Apps bauen |
| Automatisierer/in | Gruppe „Automatisierer“ (Recht `automate_apps`) zusätzlich zum Designer-Recht | Automatisierungen mit echtem Python |
| Superuser | Django | alles, auch `/admin/` |
| API-Schlüssel | `ApiKey` je App | lesen, optional schreiben; nur Tabellen mit `api_enabled` |
| KI-Zugang | `DesignerToken` je Person | MCP-Designer mit den Rechten dieser Person |

Bei Keycloak kommen die Gruppen aus dem Claim `OIDC_GROUPS_CLAIM` (`builder/kern/auth.py`).
`sync_groups` ersetzt dabei nur Gruppen aus dem IdP. **Teams** (`GroupInfo.origin = "team"`,
`builder/laufzeit/teams.py`, ADR 0017) pflegen Verantwortliche und Vertretung im Baukasten; die
Anmeldung behält sie und übergeht IdP-Gruppen mit dem Namen eines Teams. Gruppen ohne
`GroupInfo` gelten als IdP. Rechte: `TEAM_ANLEGEN`, `MITGLIEDER_PFLEGEN`, `TEAM_VERWALTEN` in der
Policy.

**Tabellen anderer Apps** (`builder/kern/freigaben.py`, ADR 0018): `Entity.shared_apps` erlaubt
anderen Apps das Lesen. `freigaben.tabelle(app, "werk:linien")` liefert die Tabelle oder `None` und
markiert sie mit `fremd_in`; an ihr erlaubt die Policy nur `LESEN`, geprüft in
`policy.darf_lesen_in(user, app, entity)` (Mitglied der nutzenden App, Lesegruppen der Quelltabelle,
nie Gäste). Je Anfrage sind die freigegebenen Tabellen am App-Objekt gemerkt; `TableOps` fragt die
Freigabe bei jedem Aufruf neu ab. Namen aus fremden Tabellen gibt es nur mit einer Person:
`blocks.person(user)` bzw. `RecordForm(leser=…)`, ohne sie steht „#id“.

**Schutzklasse** (`App.schutzklasse`, `App.data_owner`): Einstufen darf, wer die App verwaltet (`EINSTUFEN`), SC3 nur
ein Superuser (`SC3_EINSTUFEN`); Senken braucht eine Begründung. `App.wirksame_schutzklasse` ist das Maximum aus der
eigenen Stufe und den Datenquellen in Abfragen und Skripten. Die Stufe sperrt noch nichts; geplante Regeln stehen in
[RECHTE_UND_SCHUTZKLASSEN.md](RECHTE_UND_SCHUTZKLASSEN.md).

**Seiten „Nur Eigentümer der App“** (`Page.owner_only`) sehen und ändern nur Personen, die die App verwalten, auch nicht
Mitbearbeiter. Solche Seiten sind nie öffentlich und nie auf einer Tafel.

**Exportprotokoll:** CSV-Exporte von Tabellen, Abfragen und des Protokolls selbst stehen als `action="export"` im Änderungsprotokoll,
mit den gesetzten Filtern (`audit.filter_note()`), ohne Zeilenzahl. Lesen über API und MCP wird nicht protokolliert.

**Tafeln** (`Device`, ADR 0019, Überblick in [TAFELN.md](TAFELN.md)): In den Ansichten unter `/tafel/` ist `request.user` ein
`GeraeteNutzer` (nicht angemeldet, mit `.geraet`) und `request.geraet` das Gerät; sonst wird das
Cookie nirgends gelesen. Lesbar sind Tabellen, die ein Baustein einer freigegebenen Seite zeigt
(`policy.tabellen_der_seite`). Rechte: `GERAET_ANLEGEN`, `GERAET_VERWALTEN`, `TAFEL_FREIGEBEN`.
Seitenskripte laufen dort mit `nur_lesen=True` (`scripting/python.py`, `Handler.NUR_LESEN`).

---

## 7. Skript-Engine

### Die drei Skriptarten

| | Python (normale App) | JavaScript | Python (Automatisierung) |
|---|---|---|---|
| Läuft | Web-Pod, Kindprozess | Browser, iframe-Sandbox | Worker-Pod, Kindprozess |
| Einschränkung | RestrictedPython, Modul-Liste | Sandbox ohne Seite, Cookies und Netz | keine (echtes Python) |
| Auslöser | page, button, save, schedule | page, button | schedule, daily, continuous, manual |
| Zeitlimit | `SCRIPT_TIMEOUT` (10 s) | `SCRIPT_TIMEOUT` | je Skript, höchstens `AUTOMATION_MAX_TIMEOUT_MINUTES` |
| Speicher | `SCRIPT_MEMORY_MB` | Browser | `AUTOMATION_MEMORY_MB` |
| Tabellen | alle der App | mit den Rechten der Person | alle der App |
| Netz | `http.get_json` über den Elternprozess, Freigabeliste | – | direkt (z. B. `requests`) |
| Geheimnisse | – | – | `secret("NAME")` |

### Python: Kindprozess und Elternprozess

Der Kindprozess (`child.py`) importiert **kein Django**, hat **keine Zugangsdaten**
und **keine Datenbankverbindung**. Er spricht nur über JSON-Zeilen auf stdin/stdout
mit dem Elternprozess, und der prüft jede Anfrage.

```mermaid
sequenceDiagram
    autonumber
    participant A as Aufrufer<br/>triggers.execute
    participant P as python.run<br/>Elternprozess
    participant C as child.py<br/>Kindprozess

    A->>P: run(code, app, user, event, …)
    P->>C: starten: python -I, fast leere Umgebung, rlimits
    P->>C: Kontext: code, app, user, event, record, params, session
    C->>C: compile_restricted(code)
    loop solange das Skript läuft
        C->>P: {"call": "table.filter", "args": …}
        P->>P: Handler prüft und führt aus
        P-->>C: {"result": …} oder {"error": …}
    end
    C->>P: {"done": true, ok, log, ui, messages, record, session}
    P->>C: Prozess beenden
    P-->>A: Result
```

**Anfragen, die der Handler beantwortet:** `table.filter|get|count|aggregate|create|update|delete`,
`http.get_json`, `http.post_json` (nur `HTTP_ALLOWED_HOSTS`), `db.query`, `db.saved`,
`plugin.call` (`plugin("name", …)`, Funktionen aus Plugins),
bei Automatisierungen zusätzlich `secret`. Mit `nur_lesen=True` bleiben nur die lesenden übrig.

**Schutz:**

- eigener Prozess, `python -I`; die Umgebung enthält nur `PATH`, `TZ` und zwei
  Python-Schalter (unter Windows zusätzlich `SYSTEMROOT`)
- Linux: `RLIMIT_CPU`, `RLIMIT_AS`, `RLIMIT_FSIZE=0`, `RLIMIT_NOFILE=32`, eigene Sitzung
- Zeitlimit mit hartem Beenden, höchstens `SCRIPT_MAX_CALLS` Anfragen je Lauf

Automatisierungen nutzen denselben Kindprozess im Modus „full“: echtes `exec`,
Ausgaben gehen laufend als Protokollzeilen an den Elternprozess, Stoppen per SIGTERM.

Beide bekommen beim Start `schicht`, `vorige_schicht` und `letzte_schichten` (bis zu 6 beendete) mit (`kern/schicht.py`, als Text; der
Kindprozess rechnet nicht selbst). Ein Dauerläufer sieht die Schicht seines Starts. Skripte in Seiten
bekommen zusätzlich `platz` (`kontext.arbeitsplatz(request)`), auch auf Tafeln.

### Schicht, Arbeitsplatz und Vorbelegung

| Was | Wo | Wichtig |
|---|---|---|
| Schicht | `kern/schicht.py`: `aktuelle()`, `vorige()`, `schichttag()` | `beginn`/`ende` mit festem UTC-Abstand, damit die Differenz auch bei der Zeitumstellung stimmt; ein ungültiges `SHIFTS` wird protokolliert, dann gilt der Standard |
| Platz | `kern/kontext.py`: `arbeitsplatz(request)` | `request.geraet` vor Cookie `baukasten_platz` (signiert, HttpOnly, 400 Tage, ohne Person); setzen nur über `laufzeit/arbeitsplatz.py` mit Werten, die der Baustein anbietet |
| Vorbelegung | `kern/kontext.py`: `vorbelegung(request, entity)` | einzige Stelle für `Field.default` und `?feld=wert`; genutzt von Formularseite und Baustein „Formular“ |
| Bedingungen | `bausteine/conditions.py`: `parse(text, entity, request)` | setzt Wörter und `{parameter}` beim Lesen ein; eingesetzte Werte sind `_Fixed` und werden nie mehr gedeutet. Fehlt einer, steht rechts `("never", Grund)` und nichts trifft zu |

`runtime.js` hängt beim Nachladen eines Bausteins die Parameter der Seite an, damit Filter, `?id=…` und
`{parameter}` nach der automatischen Aktualisierung weiter gelten.

### Auslöser normaler Apps

```mermaid
flowchart LR
    PG["Seite geöffnet"] -- page --> EX
    BT["Button geklickt"] -- button --> EX
    SV["Eintrag gespeichert"] -- save --> EX
    WK["Worker, alle 30 s"] -- schedule --> EX
    EX["triggers.execute"] --> PR["python.run"] --> RUN[("ScriptRun<br/>letzte 20 je Skript")]

    classDef web fill:#e3f4f6,stroke:#0b7285,color:#0b3d47
    classDef worker fill:#fff4e6,stroke:#d9480f,color:#5c2400
    classDef data fill:#e7f0ff,stroke:#364fc7,color:#1b2a6b
    class PG,BT,SV,EX,PR web
    class WK worker
    class RUN data
```

Bei Seitenaufrufen werden nur Fehlläufe protokolliert (`store="errors"`), sonst entstünde
für jeden Aufruf ein Eintrag. Was ein Skript selbst speichert, löst keine weiteren
„save“-Skripte aus.

---

## 8. Hintergrunddienst (Worker)

Der Worker (`builder/scripting/worker.py`) läuft als genau ein Pod und prüft alle
**2 Sekunden** (`TICK`) den Zustand.

```mermaid
flowchart TB
    S(["serve()"]) --> Tick
    S -. SIGTERM .-> END(["shutdown()<br/>Läufe stoppen"])

    subgraph Tick["tick() · alle 2 Sekunden"]
        direction LR
        HB["Lebenszeichen,<br/>Stopp-Wünsche"] --> RC["recover()<br/>verwaiste Läufe"] --> PL["plan()<br/>erste Termine"] --> DU["due()<br/>fällige Skripte"] --> CL{{"Platz frei und<br/>claim() gewonnen?"}} -- ja --> JOB["Job-Thread<br/>automation.run"]
    end

    subgraph Danach["nach jedem tick()"]
        direction LR
        AL["alive()<br/>livenessProbe"] ~~~ BG["alle 30 s: background_once()<br/>normale Apps, Abgleiche"]
    end

    Tick --> Danach

    classDef worker fill:#fff4e6,stroke:#d9480f,color:#5c2400
    class HB,RC,PL,DU,JOB,AL,BG worker
```

`claim()` ist ein bedingtes `UPDATE … WHERE running_since IS NULL`. Nur wer die Zeile
ändert, darf das Skript starten; so läuft es nie doppelt, auch nicht über Pods hinweg.

`background_once()` läuft in einem eigenen Thread und erledigt nacheinander:

- altes Änderungsprotokoll löschen (höchstens stündlich, `AUDIT_RETENTION_DAYS`),
- fällige Skripte normaler Apps starten,
- wartende Webhooks und Plugin-Ereignisse zustellen, alte aufräumen,
- Verbindungen prüfen (alle `CONNECTION_CHECK_MINUTES`; ein Ausfall löst einen Alarm aus),
- fällige Abgleiche mit Datenquellen (Fehler lösen einen Alarm aus).

### Zustände eines Skripts

```mermaid
stateDiagram-v2
    direction LR
    state "wartet" as waiting
    state "angefordert" as requested
    state "läuft" as running
    state "Ergebnis (ScriptRun.status)" as result {
        direction TB
        state "ok" as ok
        state "Fehler" as error
        state "gestoppt" as stopped
        state "abgebrochen" as aborted
    }

    [*] --> waiting
    waiting --> requested: Knopf, Webhook, MCP
    requested --> running: claim()
    waiting --> running: Termin fällig, Dauerläufer
    running --> ok: Skript endet
    running --> error: Ausnahme, Zeitlimit
    running --> stopped: Stoppen, ausgeschaltet
    running --> aborted: Dienst endet
    result --> waiting: nächster Termin
```

Während eines Laufs hält `running_since` die Sperre, `heartbeat_at` zeigt, dass der
Dienst lebt, und das Protokoll landet alle 2 Sekunden in `ScriptRun.log` (höchstens
50.000 Zeichen, das Ende bleibt).

**Garantien:**

- **Kein Überholen:** Ein Skript läuft nie doppelt (Sperre per bedingtem `UPDATE`).
- **Kein Nachholen:** Fällt ein Termin in einen laufenden Lauf, entfällt er und steht als
  `skipped` im Protokoll. Lag der Dienst länger still, startet der nächste Lauf zum
  nächsten Termin ab jetzt, ohne Vermerk.
- **Dauerläufer** starten nach dem Ende neu, nach Fehlern mit 10, 30, 120, 300 und 600 s
  Wartezeit. Nach 10 Minuten fehlerfreier Laufzeit beginnt die Zählung von vorn.
- **Sauberes Beenden:** SIGTERM an den Dienst stoppt laufende Skripte (SIGTERM, nach
  10 s SIGKILL), wartet bis zu 20 s und vermerkt sie als `aborted`;
  `terminationGracePeriodSeconds: 45`.
- **Parallelität:** höchstens `AUTOMATION_PARALLEL` Läufe, Dauerläufer zählen nicht mit.
- Aufbewahrt werden die letzten 30 Läufe je Skript.

---

## 9. Externe Datenquellen

Datenquellen richtet nur der Betrieb ein, über Umgebungsvariablen:
`DATASOURCE_<NAME>=<verbindungs-url>` (z. B. `DATASOURCE_DWH=databricks://…`).
Im Designer wird nur der Name gewählt; Zugangsdaten sind dort nie sichtbar.

### Gespeicherte Abfrage unter Last

```mermaid
flowchart LR
    A(["Abfrage<br/>angefragt"]) --> B{{"frisch im<br/>Cache?"}}
    B -- ja --> R(["Zeilen"])
    B -- nein --> C{{"läuft sie<br/>gerade schon?"}}
    C -- ja --> D{{"letzter Stand<br/>da?"}}
    D -- ja --> R
    D -- nein --> WAIT(["„wird geladen“,<br/>Browser fragt nach"])
    C -- nein --> F{{"Platz frei?<br/>QUERY_PARALLEL"}}
    F -- nein --> BUSY(["„ausgelastet“"])
    F -- ja --> Q["Abfrage an die<br/>Datenbank"]
    Q -- ok --> SAVE["in den Cache"] --> R
    Q -- Fehler --> STALE(["letzter Stand<br/>oder Fehler"])

    classDef data fill:#e7f0ff,stroke:#364fc7,color:#1b2a6b
    classDef warn fill:#fff4e6,stroke:#d9480f,color:#5c2400
    class Q,SAVE,R data
    class WAIT,BUSY,STALE warn
```

- **Frisch** heißt: jünger als `cache_seconds` der Abfrage. Der Cache ist für alle Pods
  gemeinsam (Redis oder Datenbank).
- **Läuft gerade** erkennt eine Sperre im Cache, auch in einem anderen Pod. Wer keinen
  letzten Stand hat, wartet bis zu `QUERY_WAIT` Sekunden; nachladende Bausteine warten gar
  nicht, sondern fragen nach 2 Sekunden erneut.
- **Platz frei** zählt die Abfragen je Quelle im ganzen Cluster (`QUERY_PARALLEL`,
  einzeln `QUERY_PARALLEL_<NAME>`).
- Die Abfrage selbst darf `QUERY_TIMEOUT` Sekunden dauern, beim Spiegeln im Hintergrund
  `SYNC_TIMEOUT`. Schlägt sie fehl, kommt der letzte Stand mit `stale: true` zurück.

Erlaubt sind nur Abfragen, die mit `SELECT` oder `WITH` beginnen, mit Parametern als
`:name`. Die eigentliche Sicherheit ist ein Datenbank-Benutzer, der nur lesen darf.

**Spiegeln:** Eine `DataQuery` mit `sync_entity` schreibt ihr Ergebnis in eine
App-Tabelle, per Knopf oder alle `sync_interval` Minuten durch den Worker
(`SYNC_TIMEOUT`). Mit `key_column` wird abgeglichen, sonst neu befüllt.

---

## 10. API, OpenAPI und MCP

### REST-API

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/api/v1/<app>/` | Beschreibung der App |
| GET | `/api/v1/<app>/openapi.json` | OpenAPI-Spezifikation (OpenAPI 3.0, formal gültig) |
| GET | `/a/<app>/api-doku/import/<token>/openapi.json` | dieselbe Spezifikation ohne Schlüssel für den Import in Bruno, Postman oder Insomnia: signiert, 24 h gültig, an Person und App gebunden, Rechte bei jedem Abruf geprüft |
| GET, POST | `/api/v1/<app>/<tabelle>/` | Liste (Filter, Seiten) oder anlegen |
| GET, PATCH, PUT, DELETE | `/api/v1/<app>/<tabelle>/<id>/` | einzelner Eintrag |
| beliebig | `/api/v1/<app>/x/<name>/` | eigene Endpunkte aus `extensions/` |
| POST | `/api/v1/<app>/ausloesen/<skript>/` | Webhook für Automatisierungen |
| POST | `/api/v1/<app>/<tabelle>/eingang/` | Bericht ablegen (HTML, Markdown, Teams-Formate, bis 10 MB) |

Angemeldet wird mit einem API-Schlüssel der App (`bk_…`). Schlüssel ohne `can_write`
dürfen nur lesen; erreichbar sind nur Tabellen mit `api_enabled`. Der Tabellenzugriff
läuft über dieselbe Schicht wie bei Skripten (`scripting/ops.py`).

### Die zwei MCP-Server

Beide sprechen MCP über „Streamable HTTP“ ohne Streaming: jede Anfrage ein POST mit
einer JSON-RPC-Nachricht. Den Protokollteil teilen sie sich (`mcp.dispatch`, `mcp.serve`).

```mermaid
flowchart LR
    subgraph App["MCP je App · /mcp/‹app›/"]
        direction TB
        A1["API-Schlüssel der App<br/>bk_…"] --> A2["Tools je freigegebener Tabelle<br/>lesen; schreiben nur mit can_write"]
        A2 --> A3["bei Automatisierungen:<br/>start_‹skript›, automation_status"]
    end
    subgraph Des["MCP für den Designer · /mcp/designer/"]
        direction TB
        D1["persönlicher KI-Zugang<br/>bkd_…"] --> D2["guide, list_apps, get_app,<br/>validate_app, create_app,<br/>update_app, restore_version,<br/>get_/set_translations"]
        D2 --> D3["ai_designer.py: prüfen, schützen,<br/>Version vor jeder Änderung,<br/>höchstens AI_WRITES je 10 min"]
    end
    AG(["KI-Agent<br/>n8n, Claude, Cursor"]) --> A1
    AG --> D1

    classDef web fill:#e3f4f6,stroke:#0b7285,color:#0b3d47
    classDef ext fill:#f1f3f5,stroke:#868e96,color:#212529
    class A1,A2,A3,D1,D2,D3 web
    class AG ext
```

Der Designer-Server handelt mit den Rechten der Person, der der Schlüssel gehört. Er
legt Apps nur als Entwurf an und kann nicht veröffentlichen, nichts öffentlich machen,
keine Tabelle für die API freigeben und keine Skripte einschalten.

### KI-Chat und KI-Modelle

Beim MCP kommt die KI von außen. Beim Baustein „KI-Chat“ ruft der Baukasten selbst ein Modell auf, über eine
OpenAI-kompatible Schnittstelle (ADR 0016 und 0021).

```mermaid
flowchart LR
    B["Browser<br/>Verlauf nur in sessionStorage"] -- "Nachrichten, CSRF" --> C["bausteine/chat"]
    C --> K["anbindung/ki.py<br/>Modell, Schutzklasse, Tageslimit"]
    K -- "Verlauf, Tabellenzeilen" --> M["KI-Modell<br/>nur HTTP_ALLOWED_HOSTS"]
    M -- "Antwort oder Tool-Aufruf" --> K
    K <-- "Rechte der Person" --> T[("Tabellen der App")]
    K -- "Antwort, signierte Vorschläge" --> B

    classDef web fill:#e3f4f6,stroke:#0b7285,color:#0b3d47
    classDef data fill:#e7f0ff,stroke:#364fc7,color:#1b2a6b
    classDef ext fill:#f1f3f5,stroke:#868e96,color:#212529
    class B,C,K web
    class T data
    class M ext
```

- **Woher die Modelle kommen:** je App aus der Karte „KI-Modelle“ im Designer (`AppKiZugang`; Anbieter und Adressen
  gibt der Betrieb mit `KI_LITELLM_*` und `KI_MODELFARM_*` vor) oder für mehrere Apps aus einer Verbindung der Art
  „KI-Modell“ unter `/admin/`. Modelle der App haben Vorrang.
- **Schlüssel:** `anbindung/geheim.py` verschlüsselt sie mit Fernet; der Schlüssel dafür entsteht aus
  `KI_SCHLUESSEL_KEY`, sonst aus `SECRET_KEY`. Ändert er sich, müssen die KI-Schlüssel neu eingetragen werden. Der Browser
  sieht nur die letzten 4 Zeichen, das Protokoll nur `***`. Versionen, Export und Kopien enthalten sie nicht.
- **Schutzklasse:** Der Baustein nennt die Schutzklasse seiner Daten; Modelle mit niedrigerer Grenze lehnt er
  ab. Die Einstufung der App zählt dabei nicht mit.
- **Tools:** `list_…` und `get_…` lesen eigene Tabellen mit den Rechten der Person. Anlegen und Ändern gibt es nur mit
  eingeschaltetem Schreiben und nur als signierter Vorschlag, den die Person bestätigt (1 Stunde gültig, einmal).
- **Grenzen:** 5 Runden mit Tools, 20 Nachrichten zu je 4.000 Zeichen, `KI_ANFRAGEN_PRO_TAG` je Person. Der Server speichert
  keine Gespräche, nur Summen je App (`/metrics`: `baukasten_ki_anfragen`, `baukasten_ki_tokens`).

### Python-Client

`clients/python/baukasten_client` bietet gegen die REST-API dieselben Befehle wie
Skripte (`filter`, `get`, `create`, …).

---

## 11. Versionierung und Übersetzungen

### Versionen (`versions.py`)

```mermaid
flowchart LR
    APP["App<br/>Einstellungen, Tabellen,<br/>Felder, Seiten, Skripte"] -- snapshot --> V[("AppVersion<br/>JSON ohne Daten")]
    V -- wiederherstellen --> APP
    V -- herunterladen --> F["Datei .json"]
    F -- "/designer/import/" --> APP2["App in einer<br/>anderen Umgebung"]
    KI(["KI-Zugang"]) -- "update_app sichert vorher" --> V

    classDef web fill:#e3f4f6,stroke:#0b7285,color:#0b3d47
    classDef data fill:#e7f0ff,stroke:#364fc7,color:#1b2a6b
    classDef ext fill:#f1f3f5,stroke:#868e96,color:#212529
    class APP,APP2 web
    class V,F data
    class KI ext
```

Automatische Versionen (`automatic=True`) entstehen vor dem Wiederherstellen, vor dem
Einspielen einer Datei und bei jeder Änderung über den KI-Zugang.

**Format-Versionen:** Jeder Stand trägt `format` (`baukasten-app/2`) und `baukasten_version`.
`versions.upgrade()` hebt ältere Stände Schritt für Schritt an (`UPGRADES`: 1 → 2 → …), bevor
sie eingespielt werden; das gilt für Dateien und für alte, gespeicherte Versionen. Stände aus
einem neueren Format werden abgelehnt. Bei einer inkompatiblen Änderung: `FORMAT_VERSION`
erhöhen, eine Funktion in `UPGRADES` ergänzen, eine alte Beispieldatei in die Tests
(`FormatUpgradeTests`). Tabellen werden beim Wiederherstellen nie gelöscht;
ihre Einträge bleiben erhalten.

**Nicht im Stand** sind Einträge, KI-Zugänge samt Schlüssel, API-Schlüssel und Data Owner. Die
Schutzklasse steht darin: Der Import übernimmt sie und bittet um Einstufung, das Wiederherstellen ändert sie nicht.
Ebenso die Nutzergruppen der App (`app.groups`, nur wenn beschränkt): Import und Kopie übernehmen sie, Wiederherstellen nicht.

**Fehlende Gruppen** (App, Seiten, Tabellen) legt das Einspielen leer an (`_gruppen`), statt sie wegzulassen: Ohne Gruppe
hieße „für alle offen“. Hinweis und Änderungsprotokoll nennen sie, höchstens `MAX_NEUE_GRUPPEN` (50) je Datei.

**Tabellen anderer Apps** stehen als `app:tabelle` im Stand, die Freigabe selbst nie. Fehlt sie beim
Einspielen, bleibt `Field.reference` leer und `reference_offen` hält die Adresse (auch für den
nächsten Export); `freigaben.setze()` macht daraus wieder einen Verweis. `versions.missing_shares(app)`
liefert die Hinweise dazu.

### Textform (`dsl/`)

Zweite Schreibweise desselben Stands, keine zweite Engine (ADR 0014). `dsl.parse()` macht aus Text
genau das dict, das `snapshot()` liefert (`format: baukasten-app/2`); danach prüft und schreibt
der vorhandene Weg (`upgrade()` → `apply()` bzw. `ai_designer.normalize()`). `dsl.dump()` schreibt
einen Stand kanonisch zurück: feste Reihenfolge, 2 Leerzeichen, Standardwerte weggelassen,
Baustein-IDs nur mit `ids=True`. `dsl.load()` nimmt JSON oder Text (erkennt `{` am Anfang).

| Modul | Aufgabe |
|---|---|
| `dsl/syntax.py` | Schlüsselwörter (deutsch, ASCII-Schreibweisen), Werte, `\|`-Blöcke, Formatieren |
| `dsl/parser.py` | Zeilen → Baum (Einrückung) → Stand; sammelt alle Fehler mit Zeile und Spalte |
| `dsl/printer.py` | Stand → Text |

Angebunden an: Designer (Import, „als Text“ herunterladen, Datei einspielen), MCP-Designer
(`text` statt `definition`, `get_app` mit `as_text`), `manage.py textform`. Der Roundtrip
`snapshot → Text → snapshot` läuft in `test_dsl` für alle Werks-Apps. Wer das Format ändert
(neues Feld im Stand), muss `parser.py` und `printer.py` anfassen; der Roundtrip-Test schlägt
sonst an. `versions.diff()` vergleicht Layouts ohne Baustein-IDs.

### Übersetzungen (`app_i18n.py`)

- Oberflächentexte: Django-gettext (`builder/locale/en`).
- App-Inhalte: `App.translations = {"en": {"Quelltext": "Übersetzung"}}`, aktiviert in
  den Views; `AppTranslationMiddleware` setzt sie nach jeder Anfrage zurück. Export und
  Import als CSV.
- Übersetzbar sind Texteinstellungen der Bausteine außer `NOT_TEXT` (Bedingungen, Spalten, Grenzwerte …).
  Bekommt ein Baustein eine Texteinstellung, die der Baukasten auswertet, gehört ihr Schlüssel dort hinein.
- Designer-MCP: `get_translations` und `set_translations` (`app_i18n.merge`, `ai_designer.translate`). Vorhandene
  Übersetzungen ersetzt nur `overwrite`, mit Version davor. `get_app` und `update_app` enthalten keine Übersetzungen.
- Gespeicherte Daten, API und Skripte bleiben unübersetzt (stabile Schlüssel).

---

## 12. Deployment auf Kubernetes

```mermaid
flowchart LR
    USR(["Nutzer, Programme,<br/>KI-Agenten"]) --> ING["Ingress<br/>TLS"] --> SVC["Service<br/>:80"] --> WL

    subgraph NS["Namespace baukasten"]
        direction LR
        subgraph CFGS["Konfiguration"]
            direction TB
            CFG[["ConfigMap und Secret<br/>baukasten-config, -secret"]] ~~~ SSEC[["Secret<br/>baukasten-skript-geheimnisse"]]
        end
        subgraph WL["Workloads"]
            direction TB
            WEB["Deployment baukasten<br/>2–6 Pods · HPA · PDB"] ~~~ WRK["Deployment baukasten-worker<br/>1 Pod · Recreate · kein SA-Token"] ~~~ JOB["Job baukasten-migrate"]
        end
        RD[("Redis<br/>optional")]
    end
    PG[("PostgreSQL")]

    CFGS -. Umgebung .-> WL
    WL --> PG
    WL -.-> RD

    classDef web fill:#e3f4f6,stroke:#0b7285,color:#0b3d47
    classDef worker fill:#fff4e6,stroke:#d9480f,color:#5c2400
    classDef data fill:#e7f0ff,stroke:#364fc7,color:#1b2a6b
    classDef ext fill:#f1f3f5,stroke:#868e96,color:#212529
    class ING,SVC,WEB,JOB web
    class WRK,SSEC worker
    class PG,RD,CFG data
    class USR ext
```

Die Konfiguration bekommen alle drei Workloads; das Secret mit den Geheimnissen für
Skripte nur der Worker. Der Service leitet nur auf die Web-Pods. Lokal mit Docker
Desktop läuft PostgreSQL mit im Namespace; Ingress und HPA entfallen dort.

### Ausrollen

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Entwickler/in
    participant Reg as Registry
    participant K as Kubernetes
    Dev->>Reg: docker build und push (python:3.13-slim, collectstatic)
    Dev->>K: alten Job löschen, k8s/migrate-job.yaml anwenden
    K->>K: manage.py migrate
    Dev->>K: kubectl apply -f k8s/app.yaml -f k8s/worker.yaml
    K->>K: Web: neue Pods (readiness /healthz), dann alte beenden
    K->>K: Worker: SIGTERM, Läufe „abgebrochen“, neuer Pod
```

Lokal mit Docker Desktop erledigt das `k8s\lokal\deploy.ps1 -OhneBeispiele` (Kustomize,
eigene PostgreSQL, die beim Update weiterläuft; vor anstehenden Migrationen sichert es sie);
danach unter http://localhost:8080 erreichbar.

### Kapazität

Datenbankverbindungen ≈ `Pods × GUNICORN_WORKERS × GUNICORN_THREADS` plus Worker. Bei
6 Pods × 3 × 4 sind das 72; `max_connections` von PostgreSQL muss reichen.

---

## 13. Konfiguration (Umgebungsvariablen)

| Variable | Standard | Bedeutung |
|---|---|---|
| `DEBUG` | `0` | Entwicklungsmodus |
| `SECRET_KEY` | – (produktiv Pflicht) | Django-Schlüssel |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | `localhost,127.0.0.1` | Hostnamen |
| `DATABASE_URL` | SQLite | z. B. `postgres://user:pass@host:5432/db` |
| `DB_CONN_MAX_AGE` | `60` | Datenbankverbindungen offen halten (s) |
| `REDIS_URL`, `CACHE_BACKEND` | –, automatisch | `redis`, `database` oder `memory` |
| `DEFAULT_USER_GROUPS` | `Viewer` | Standardgruppen |
| `OIDC_PROVIDER`, `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` | `keycloak`, –, –, – | Anmeldung über Keycloak, Entra ID oder OIDC allgemein |
| `OIDC_ONLY`, `OIDC_GROUPS_CLAIM`, `OIDC_DESIGNER_ROLE` | `0`, `groups`, `baukasten-designer` | Anmeldung im Detail |
| `OIDC_GROUP_MAP`, `OIDC_GROUP_PREFIX`, `OIDC_SCOPES`, `OIDC_VERIFY_SSL` | –, –, `openid email profile`, `1` | Gruppen umbenennen und filtern, Scopes, Zertifikat prüfen |
| `LOGIN_MAX_FAILURES`, `LOGIN_LOCK_MINUTES` | `10`, `15` | Anmeldung nach Fehlversuchen sperren |
| `SESSION_HOURS`, `SESSION_SLIDING` | `336`, `0` | Dauer der Sitzung (h); mit `SESSION_SLIDING` zählt sie ab der letzten Aktivität |
| `PROXY_HOPS` | `0` | Proxys vor der App, für die Adresse der Person |
| `SCRIPT_TIMEOUT`, `SCRIPT_MEMORY_MB`, `SCRIPT_MAX_CALLS` | `10`, `512`, `1000` | Grenzen der Python-Sandbox |
| `AUTOMATION_PARALLEL`, `AUTOMATION_MEMORY_MB` | `4`, `2048` | Worker |
| `AUTOMATION_MAX_TIMEOUT_MINUTES`, `AUTOMATION_MAX_CALLS` | `240`, `0` | Worker |
| `SCRIPT_SECRET_<NAME>` | – | Geheimnis für Automatisierungen (nur Worker) |
| `AUDIT_RETENTION_DAYS` | `365` | Änderungsprotokoll aufbewahren (Tage, 0 = nie) |
| `METRICS_TOKEN` | – | Schlüssel für `/metrics`; leer = abgeschaltet |
| `AI_WRITES` | `30` | Änderungen je KI-Zugang in 10 Minuten |
| `PUBLIC_RATE` | `120` | Anfragen von Gästen je Adresse und Minute |
| `API_RATE` | `600` | Anfragen je API-Schlüssel und Minute, API und MCP je App zusammen (0 = keine Grenze) |
| `DATASOURCE_<NAME>` | – | externe Datenquelle |
| `CONNECTION_SECRET_<NAME>` | – | Geheimnis für `{secret:NAME}` in Verbindungen |
| `CONNECTION_CHECK_MINUTES` | `10` | Verbindungen im Hintergrund prüfen |
| `KI_LITELLM_*`, `KI_MODELFARM_*` | – | KI-Anbieter für die Karte „KI-Modelle“: `_NAME`, `_URL`, `_SCHUTZKLASSE`, `_WERKZEUGE` |
| `KI_SCHLUESSEL_KEY` | `SECRET_KEY` | verschlüsselt die KI-Schlüssel der Apps |
| `KI_ANFRAGEN_PRO_TAG`, `KI_TIMEOUT` | `200`, `45` | KI-Chat je Person und Tag; Zeitlimit (s), kleiner als `GUNICORN_TIMEOUT` |
| `QUERY_TIMEOUT`, `SYNC_TIMEOUT` | `25`, `300` | Zeitlimits für Abfragen (s) |
| `QUERY_PARALLEL`, `QUERY_PARALLEL_<NAME>`, `QUERY_WAIT` | `4`, –, `2` | Lastbegrenzung |
| `LAZY_QUERIES` | `true` | Abfrage-Bausteine nachladen |
| `HTTP_ALLOWED_HOSTS`, `HTTP_TIMEOUT` | –, `10` | ausgehende HTTP-Aufrufe |
| `EMBED_HOSTS` | – | erlaubte Adressen für den Baustein „Einbettung“ |
| `TABLEAU_HOSTS`, `TABLEAU_CONNECTED_APP_*`, `TABLEAU_USER_ATTRIBUTE` | – | Tableau |
| `ALERT_CHANNEL`, `ALERT_TARGET`, `ALERT_AUTH_HEADER` | `off`, –, – | Fehler-Alarmierung (`teams`, `email`, `api`) |
| `ALERT_REPEAT_MINUTES` | `60` | derselbe Fehler höchstens einmal je Zeitraum (0 = jedes Mal) |
| `GUNICORN_WORKERS`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT` | `3`, `4`, `60` | Webserver |
| `GUNICORN_GRACEFUL_TIMEOUT`, `GUNICORN_MAX_REQUESTS`, `GUNICORN_FORWARDED_ALLOW_IPS` | wie `GUNICORN_TIMEOUT` (mind. 30), `2000`, `127.0.0.1` | Webserver im Detail |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | – | Mailserver für Alarme per E-Mail |
| `REDIS_PASSWORD` | – | Passwort für Redis aus `k8s/redis.yaml` |
| `READ_ONLY`, `READ_ONLY_TEXT` | `0`, – | Modus „Nur lesen“ für Wartungen und Text des Wartungs-Bands (auch unter `/admin/` → Einstellungen) |
| `SHIFTS` | Früh, Spät, Nacht zu je 8 h ab 06:00 | Schichtmodell (auch unter `/admin/` → Einstellungen), siehe `kern/schicht.py` |
| `PROBLEM_MELDEN_URL` | – | Ziel für „Problem melden“ (GitHub-Issue-Adresse oder `mailto:`); leer = kein Link |
| `CSP` | `on` | Content-Security-Policy: `on`, `report-only` oder `off` |
| `SECURE_SSL_REDIRECT`, `SECURE_HSTS_*` | `0` | HTTPS erzwingen |
| `COOKIE_SECURE`, `LOG_LEVEL` | `true`, `INFO` | Sonstiges |

---

## 14. Sicherheit

Die Schutzmaßnahmen wirken auf mehreren Ebenen nebeneinander:

| Ebene | Maßnahmen |
|---|---|
| Netz | Ingress mit TLS, `ALLOWED_HOSTS`, CSRF-Schutz, sichere Cookies, Content-Security-Policy, kein Einbetten in fremde Seiten |
| Identität | lokale Konten oder Keycloak; API-Schlüssel und KI-Zugänge nur als SHA-256-Hash; Drosselung nach Fehlversuchen |
| Rechte | Designer-Recht je App (Eigentümer/in, Mitbearbeiter), Tabellenrechte, Schreibrecht des Schlüssels, `public_reach` für Gäste, `automate_apps` für Automatisierungen |
| Ausführung | Kindprozesse mit fast leerer Umgebung; RestrictedPython und rlimits für normale Skripte; Sandbox im Browser für JavaScript |
| Ausgang | HTTP nur an `HTTP_ALLOWED_HOSTS` (normale Skripte, Bausteine), Abfragen nur lesend |
| Betrieb | Container ohne root, alle Capabilities entfernt, kein ServiceAccount-Token im Worker |

Im Einzelnen:

- **HTML eigener Bausteine** wird über `sanitize.py` bereinigt.
- **Worker-Härtung:** `PR_SET_DUMPABLE=0`, damit Skripte `/proc/<pid>/environ` des
  Dienstes nicht lesen können; Kindprozesse starten ohne Zugangsdaten. Läuft der Dienst
  als root, laufen Skripte als `nobody`.
- **Geheimnisse** für Automatisierungen liegen in einem eigenen Secret, das nur der
  Worker-Pod bekommt.
- **Schlüssel für KI-Modelle** liegen verschlüsselt in der Datenbank. Wer Datenbank und `KI_SCHLUESSEL_KEY` (bzw.
  `SECRET_KEY`) hat, kann sie lesen.
- **Nicht abgeschottet** ist das Netz der Automatisierungen: Sie erreichen alles, was
  der Worker-Pod erreicht. Deshalb dürfen nur Automatisierer sie bauen, Redis verlangt
  ein Passwort, und NetworkPolicies können den Worker weiter einschränken.
- **Öffentliche Seiten:** Gäste erreichen nur die Formulare und Buttons dieser Seite,
  mit Anfragebegrenzung je Adresse.

---

### Plugins, Verbindungen und Ereignisse

| Modul | Aufgabe |
|---|---|
| `builder/sdk/` | öffentliche Schnittstelle für Plugins (`SDK_VERSION`), eingebautes Plugin (`builtin.py`), Konformitätstests (`testing.py`) |
| `builder/anbindung/plugins.py` | lädt Plugins aus Entry Points (`baukasten.plugins`), Register `CHANNELS`, `DRIVERS`, `SINKS`, `EMBEDS`, `SCRIPT_FUNCTIONS` |
| `builder/anbindung/connections.py` | Verbindungen (Modell `Connection`): Geheimnisse `{secret:NAME}`, Freigabe je App, Prüfung |
| `builder/anbindung/events.py` | Outbox (`Event`, `Delivery`), Abonnements (`Subscription`), Zustellung mit HMAC und Wiederholung im Worker |
| `builder/bausteine/embeds.py` | Baustein „Einbettung“ über `EmbedProvider`; auf Tafeln nur zum Ansehen |
| `builder/anbindung/einbettung.py` | fragt für Tafeln ab, ob eine Webseite das Einbetten erlaubt (`X-Frame-Options`, `frame-ancestors`) |
| `config/oidc.py` | Endpunkte für Keycloak, Entra ID oder generisches OIDC |

### Maschinendaten (`plugins/maschinendaten/`)

Der Baukasten spricht nicht selbst mit Maschinen. Das Edge-Gateway läuft als eigenes Programm nahe an der
Linie, liest MQTT, OPC UA, SQL oder CSV und schreibt Stundenwerte über die REST-API:

```
Maschine / MES ──nur lesen──► Gateway: Punkte → Stundenwerte → Puffer (SQLite) ──HTTPS──► /api/v1/<app>/maschinenstunden/
```

- **Verdichtet, keine Rohsignale:** Im Baukasten steht je Anlage und Stunde eine Zeile. Punkte bleiben
  nur lokal und nur für den Nachlauf (24 Stunden), damit verspätete Werte ihre Stunde noch ändern.
- **Idempotent:** Gespeichert werden Punkte statt Summen; Stunden werden daraus neu gerechnet. Die API hat
  kein Upsert, deshalb sucht das Gateway nach `schluessel` (`ANLAGE|JJJJ-MM-TT|HH`, zweite 02-Uhr-Stunde im
  Herbst `02B`) und ändert oder legt an. Voraussetzung: je Anlage ein Gateway.
- **Netz:** nur ausgehende Verbindungen; der Baukasten braucht keinen Weg ins Maschinennetz.

Rechenregeln und Grenzen: `plugins/maschinendaten/README.md`; Einrichten:
[anleitungen/maschinendaten.md](anleitungen/maschinendaten.md).

## 15. Entwicklung und Tests

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.in -r requirements-automation.in
$env:DEBUG=1
python manage.py migrate
python manage.py createsuperuser
python manage.py demo                    # Beispiel-App „Inventar“
python manage.py runserver
python manage.py hintergrund --dauerhaft # zweites Terminal: Worker
python manage.py test builder            # automatische Tests
```

Prüfungen vor einem Pull Request, Codeprüfung mit ruff und das Pflegen der Abhängigkeiten
(Lockdatei): [CONTRIBUTING.md](../CONTRIBUTING.md).

### Erweiterungen (`extensions/`)

Module in `extensions/` registrieren über `builder/hooks.py` eigene **Aktionen**,
**Hooks** (z. B. nach dem Speichern), **Bausteine** und **API-Endpunkte**
(`/api/v1/<app>/x/<name>/`). Siehe [beispiel.py](../extensions/beispiel.py).

### Neue Migration

Änderungen an `builder/models.py` (nicht an App-Tabellen!) brauchen
`python manage.py makemigrations builder` und eine neue Datei in `builder/migrations/`.

### Rückwärtskompatibilität bei Updates

Beim Ausrollen laufen kurz alte und neue Pods nebeneinander auf derselben Datenbank, und
offene Designer-Tabs haben noch den alten Stand. Damit dabei nichts bricht:

- **Migrationen nur erweitern** (expand/contract): Spalten und Tabellen hinzufügen, neue Felder
  mit Standardwert oder `null=True`. Entfernen oder Umbenennen frühestens eine Version später,
  wenn kein alter Pod mehr läuft. Die Migration läuft vor dem Ausrollen (Migrations-Job).
- **Neue Pflichtfelder mit `db_default`:** `default=…` allein setzt Django beim Speichern, in der
  Datenbank hat die Spalte dann keinen Standardwert. Ein alter Pod kennt das Feld nicht, lässt
  die Spalte im `INSERT` weg und scheitert an `NOT NULL`. Deshalb `default=X, db_default=X`
  (Beispiel `Page.display`, `Page.owner_only`, `PlatformSettings.read_only_text`, Migration 0036;
  Tests `test_old_pod_can_still_create_pages` und `…_platform_settings`). Prüfen mit `python manage.py sqlmigrate builder <nummer>`.
- **Neue Rechte überleben keinen Rückweg:** Eine Spalte, die die alte Version nicht liest, schützt
  nach einem Rückschritt nichts mehr (z. B. „Nur Eigentümer“ unter 1.0.0). Solche Fälle im
  CHANGELOG unter „Rückwärtskompatibel bei Updates“ und im Go/No-Go nennen
  ([RELEASES.md](RELEASES.md), Abschnitt 9).
- **Bausteine und Einstellungen nie entfernen oder umbenennen**, ohne die gespeicherten Seiten
  per Datenmigration umzustellen. `builder/bausteine/bausteinvertrag.json` hält alle ausgelieferten
  Namen fest. Ein Test schlägt fehl, wenn einer fehlt. Neue trägt
  `python manage.py bausteinvertrag` ein.
- **Neue Einstellungen brauchen einen Standardwert** (`default`): Alte Seiten und alte Tabs
  speichern ohne sie.
- **Unbekanntes bleibt erhalten:** `clean_layout(raw, previous=…)` übernimmt Bausteine und
  Einstellungen, die diese Version nicht kennt, unverändert aus dem gespeicherten Stand der
  Seite. Beispiele sind ein entfernter Baustein, eine abgeschaltete Erweiterung oder eine Seite
  aus einer neueren Version. App-Dateien und Versionen (`keep_unknown=True`) behalten sie in
  begrenzter Größe. Der Designer zeigt dafür einen Platzhalter, die Seite lässt sie aus.
- **Designer nach einem Update:** Die Antwort aufs Speichern enthält `baukasten_version`. Weicht
  sie vom Stand beim Öffnen ab, bittet der Designer ums Neuladen. Ungespeicherte Änderungen
  liegen bis zum Speichern als Entwurf im Browser (localStorage) und werden nach dem Neuladen
  angeboten. Die Versionsnummer der Seite (409 bei Konflikt) verhindert gegenseitiges
  Überschreiben.

---

*Siehe auch:* [HANDBUCH.md](HANDBUCH.md) · [HANDBOOK.en.md](HANDBOOK.en.md) ·
[README](../README.md)

## Anhang: Baustein-Referenz

Erzeugt aus `REGISTRY` in `builder/bausteine/blocks.py` mit `python manage.py doku aktualisieren`; nicht von
Hand ändern. Die Spalte „Einstellungen“ nennt die Schlüssel in `props`, die gespeicherte Seiten
verwenden (siehe `builder/bausteine/bausteinvertrag.json`). „Interaktiv“: Der Baustein nimmt Aktionen über
`/a/<app>/p/<seite>/b/<baustein>/aktion/` an.

<!-- auto:baustein-referenz -->
| Schlüssel | Baustein | Gruppe | Einstellungen | Interaktiv |
|---|---|---|---|---|
| `chat` | KI-Chat | Anbindung | `title`, `protection`, `model`, `instructions`, `read_data`, `write_data`, `tables`, `greeting`, `placeholder` | ja |
| `embed` | Einbettung | Anbindung | `title`, `provider`, `url`, `height` |  |
| `http` | Web-Request | Anbindung | `label`, `url`, `path`, `max_rows` |  |
| `query` | Datenbank-Abfrage | Anbindung | `query`, `title`, `max_rows`, `show_time` |  |
| `tableau` | Tableau-Ansicht | Anbindung | `label`, `url`, `height`, `toolbar`, `hide_tabs`, `filters`, `selection_map` |  |
| `boxplot` | Boxplot & Verteilung | Auswertung | `title`, `entity`, `query`, `field`, `group_field`, `show_outliers`, `where` |  |
| `chart` | Balkendiagramm | Auswertung | `label`, `entity`, `field`, `agg`, `value_field`, `pareto`, `target_field`, `order`, `where` |  |
| `donut` | Kreisdiagramm | Auswertung | `label`, `entity`, `field`, `where` |  |
| `heatmap` | Heatmap & Korrelation | Auswertung | `title`, `entity`, `query`, `mode`, `row_field`, `col_field`, `agg`, `value_field`, `where` |  |
| `histogram` | Histogramm & Drift | Auswertung | `title`, `entity`, `query`, `field`, `bins`, `group_field`, `where` |  |
| `line` | Liniendiagramm | Auswertung | `label`, `entity`, `date_field`, `aggregate`, `field`, `period`, `count`, `unit`, `show_band`, `threshold`, `threshold_low`, `where` |  |
| `pivot` | Kreuztabelle | Auswertung | `title`, `entity`, `row_field`, `col_field`, `agg`, `value_field`, `show_totals`, `where` |  |
| `progress` | Fortschritt | Auswertung | `label`, `entity`, `aggregate`, `field`, `target`, `unit`, `where` |  |
| `scatter` | Streudiagramm | Auswertung | `title`, `entity`, `query`, `x_field`, `y_field`, `color_field`, `size_field`, `label_field`, `trendline`, `where` |  |
| `spec_chart` | Spec-Chart (Vega-Lite) | Auswertung | `title`, `entity`, `query`, `spec` |  |
| `stat` | Kennzahl | Auswertung | `label`, `entity`, `aggregate`, `field`, `unit`, `direction`, `warn_at`, `alarm_at`, `compare_field`, `compare_days`, `where` |  |
| `timeline` | Verlauf | Auswertung | `label`, `entity`, `field`, `months`, `where` |  |
| `arbeitsplatz` | Arbeitsplatz | Daten | `title`, `entity`, `line_field`, `station_field` |  |
| `cards` | Karten | Daten | `entity`, `title`, `page_size`, `sort`, `sort_dir`, `target_page`, `where` |  |
| `csv_import` | CSV-Import | Daten | `entity`, `label` |  |
| `detail` | Detailansicht | Daten | `title`, `entity`, `param`, `show_actions` |  |
| `export` | CSV-Export | Daten | `entity`, `label` |  |
| `filter` | Filterleiste | Daten | `entity`, `field`, `field2`, `field3`, `field4` |  |
| `form` | Formular | Daten | `entity`, `submit_label` |  |
| `related_list` | Unterliste | Daten | `title`, `entity`, `ref_field`, `param`, `show_add` |  |
| `report_feed` | Berichte-Feed | Daten | `title`, `entity`, `field`, `title_field`, `source_field`, `page_size`, `where` |  |
| `scan` | Scannen | Daten | `title`, `entity`, `field`, `mode`, `create_unknown`, `prefill`, `target_page`, `open_unknown`, `placeholder` |  |
| `search` | Suchbox | Daten | `title`, `entity`, `field`, `target_page`, `placeholder` |  |
| `sliders` | Schieberegler | Daten | `title`, `entity`, `field`, `label_field`, `min`, `max`, `step`, `unit`, `where` | ja |
| `table` | Liste | Daten | `entity`, `title`, `page_size`, `searchable`, `columns`, `sort`, `sort_dir`, `target_page`, `where` |  |
| `details` | Aufklappbereich | Inhalt | `title`, `text`, `open` |  |
| `greeting` | Begrüßung | Inhalt | `text` |  |
| `heading` | Überschrift | Inhalt | `text`, `subtitle`, `level` |  |
| `image` | Bild | Inhalt | `url`, `alt`, `caption` |  |
| `notice` | Hinweis | Inhalt | `title`, `text`, `tone` |  |
| `text` | Text | Inhalt | `text` |  |
| `divider` | Trennlinie | Layout | – |  |
| `spacer` | Abstand | Layout | `size` |  |
| `button` | Button | Navigation | `label`, `target`, `page`, `url`, `script`, `action`, `style`, `align` |  |
| `pagelinks` | Seitenkacheln | Navigation | `title` |  |
| `assign` | Einsatzplanung | Planung | `title`, `source`, `source_label`, `source_info`, `source_active`, `target`, `capacity_field`, `group_field`, `priority_field`, `link`, `link_source`, `link_target`, `link_date`, `overbook`, `double_check`, `priority_check` | ja |
| `calendar` | Kalender | Planung | `title`, `entity`, `date_field`, `end_field`, `label_field`, `color_field`, `create_links`, `where` |  |
| `checklist` | Checkliste | Planung | `title`, `entity`, `field`, `label_field`, `detail`, `hide_done`, `where` | ja |
| `gantt` | Zeitstrahl | Planung | `title`, `entity`, `start_field`, `end_field`, `label_field`, `group_field`, `color_field`, `where` |  |
| `kanban` | Kanban-Board | Planung | `title`, `entity`, `field`, `detail`, `limit`, `where` | ja |
| `stepper` | Status-Leiste | Planung | `title`, `entity`, `field`, `param` | ja |
| `weekplan` | Wochenübersicht | Planung | `title`, `source`, `target`, `capacity_field`, `group_field`, `priority_field`, `link`, `link_source`, `link_target`, `link_date`, `show_names`, `weekdays_only`, `page` |  |
| `input` | Eingabefeld | Skripte | `label`, `param`, `kind`, `required`, `placeholder`, `min`, `max`, `step`, `options` |  |
| `output` | Ausgabe | Skripte | `label`, `unit`, `text` |  |
<!-- /auto:baustein-referenz -->
