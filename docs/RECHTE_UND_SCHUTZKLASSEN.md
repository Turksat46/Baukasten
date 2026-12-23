# Rechte und Schutzklassen: Konzept

> Status: **Vorschlag** vom 2026-12-10, Ist-Stand nachgeführt am 2026-12-23. Umgesetzt sind Schritt 1 (Teams,
> ADR 0017), Schritt 2 (Schutzklasse und Data Owner, noch ohne Regeln) und aus Schritt 3 das
> Exportprotokoll. Alles andere ist geplant. Die Regeln je Schutzklasse sind **Annahmen**, bis sie mit der internen
> Richtlinie zur Informationsklassifizierung abgeglichen sind (markiert mit ⚠️ Annahme).

## Worum es geht

Zwei Vorgaben:

1. **Rollen kommen aus oneIdm** (AD-Gruppen). Eine eigene oneIdm-Rolle je App ist nicht
   machbar. Es darf also nur **wenige, stabile** AD-Gruppen für den Baukasten geben.
2. **Governance:** Der Baukasten muss Daten bis **Schutzklasse SC3** tragen können,
   Maschinendaten mindestens **SC2**.

Die Idee in einem Satz: **AD regelt, wer überhaupt rein darf und wer bauen darf. Der Baukasten
regelt pro App, wer was sieht. Die Schutzklasse hängt an der App (und an ihren Datenquellen), und
die Plattform setzt je Klasse feste Regeln durch**, damit nicht jede App-Bauerin selbst
entscheiden muss, was bei SC3 erlaubt ist.

---

## 1. Was der Baukasten heute kann

Geprüft im Code (Stand `main`, Dezember 2026):

| Thema | Heute | Wo |
|---|---|---|
| Rechte-Entscheidungen | Alle an einer Stelle, `darf(user, aktion, objekt)`, mit Matrix-Test | `builder/kern/policy.py`, ADR 0012 |
| App benutzen | Gruppen der App; **leer = alle Angemeldeten** | `App.groups`, `App.user_can_use` |
| App bearbeiten | Eigentümer/in, Mitbearbeiter (Personen oder Gruppen), nur mit Designer-Recht | `App.created_by`, `editors`, `editor_groups` |
| Seiten / Tabellen | Gruppen je Seite oder „Nur Eigentümer der App“, Lese- und Schreibgruppen je Tabelle; leer = alle mit App-Zugriff | `Page.groups`, `Page.owner_only`, `Entity.read_groups/write_groups` |
| Anmeldung | OIDC (Keycloak, Entra, generisch), lokale Anmeldung abschaltbar (`OIDC_ONLY`) | `builder/kern/auth.py`, `config/oidc.py` |
| Rollen aus dem IdP | Gruppen-Claim → Django-Gruppen, Designer-Rolle → „Baukasten-Designer“; Teams bleiben stehen | `KeycloakBackend.sync_groups` |
| Teams | Gruppen, die Verantwortliche und Vertretung im Baukasten pflegen | `GroupInfo`, `/teams/`, ADR 0017 |
| Schutzklasse | SC1 bis SC3 und Data Owner je App, Schutzklasse je Datenquelle; angezeigt, noch ohne Sperren | `App.schutzklasse`, `App.wirksame_schutzklasse`, `Connection.schutzklasse` |
| Freigabe mit Rolle | geschützte Auswahlwerte nur für bestimmte Gruppen, Vier Augen, Sperre, Nachweis | `Field.approvals`, `RecordApproval`, ADR 0020 |
| Tabellen anderer Apps | nur lesen, nach Freigabe durch die Quell-App; Lesegruppen der Quelltabelle gelten weiter | `Entity.shared_apps`, ADR 0018 |
| Tafeln | Bildschirme als Gerät ohne Person, nur freigegebene Seiten, nur lesen | `Device`, ADR 0019 |
| KI-Chat | Daten gehen nur an Modelle, deren höchste Schutzklasse zur Angabe am Baustein passt | `builder/anbindung/ki.py`, ADR 0021 |
| Änderungsprotokoll | Alle Änderungen über Signale, inkl. Weg (UI, API, MCP, KI, Skript …), Freigaben als „share“, CSV-Exporte als „export“ | `builder/kern/audit.py`, ADR 0010 |
| Daten nach außen | CSV-Export, API-Schlüssel je App, MCP je App, Webhooks (nur `HTTP_ALLOWED_HOSTS`), Einbettungen (nur `EMBED_HOSTS`), öffentliche Seiten für Gäste | `views.entity_export`, `api.py`, `mcp.py`, `events.py`, `embeds.py` |
| Externe Datenquellen | Verbindungen vom Betrieb, Geheimnisse nur aus der Umgebung, optional auf Apps beschränkt | `Connection`, ADR 0006 |
| Ablage | Alles in PostgreSQL, auch Bilder (`Attachment`); kein Datei-Volume | `models.py` |

**Gute Nachricht:** Die Policy (ADR 0012) ist genau der Ort, an dem Schutzklassen-Regeln
hingehören. Jede Regel unten wird dort eine Zeile, und der Matrix-Test prüft sie gegen alle
Zugriffswege.

**Lücken, die für das Konzept wichtig sind:**

1. ~~**`sync_groups` überschreibt bei jeder Anmeldung alle Gruppen** einer Person mit denen aus
   dem IdP (`user.groups.set(...)`). Gruppen, die man im Baukasten selbst anlegt und Personen
   zuweist, sind nach dem nächsten Login weg. Deshalb muss heute **jede Rechtegruppe aus dem AD
   kommen**: genau das Problem mit oneIdm.~~ Seit Schritt 1 ersetzt die Anmeldung nur Gruppen aus dem
   IdP; Teams bleiben.
2. **„Leer = alle“** bei App, Seite und Tabelle. Für SC2/SC3 ist das gefährlich, weil ein
   vergessenes Feld die App für alle öffnet.
3. ~~Es gibt **keine Einstufung** (Schutzklasse) und **keinen fachlich Verantwortlichen** (Data
   Owner) an der App, nur eine technische Eigentümerin.~~ Seit Schritt 2 vorhanden (`App.schutzklasse`,
   `App.data_owner`, `Connection.schutzklasse`), noch ohne Regeln.
4. **Lesezugriffe werden nicht protokolliert**, nur Änderungen und (seit Dezember 2026) die
   CSV-Exporte der Oberfläche und des Designers. Lesen über API und MCP fehlt noch.
5. **API-Schlüssel gehören zur App, nicht zu einer Person.** Wer damit liest, ist im Protokoll
   nur „API-Schlüssel X“.
6. **Sitzungen laufen 14 Tage** (`SESSION_HOURS=336`), MFA wird nicht geprüft.
7. Python-Automatisierungen und Skripte können Daten an erlaubte Hosts schicken; das ist
   bewusst so, muss für SC3 aber eingeschränkt werden.

---

## 2. Rollenmodell

### 2.1 In oneIdm: einmalig, wenige Gruppen

| AD-Gruppe (Vorschlag) | Bedeutet | Im Baukasten |
|---|---|---|
| `Baukasten-Nutzer` | darf sich anmelden | Voraussetzung für jeden Login (in Keycloak erzwungen) |
| `Baukasten-Designer` | darf Apps bauen | Designer-Recht (gibt es schon: `OIDC_DESIGNER_ROLE`) |
| `Baukasten-Automatisierer` | darf Python-Automatisierungen bauen | Recht `automate_apps` (gibt es schon, heute per Hand) |
| `Baukasten-Admin` | Plattformbetrieb | Staff/Superuser, `/admin/` |
| `Baukasten-SC3` | darf überhaupt in SC3-Apps eingetragen werden | Vorbedingung, gibt selbst **keinen** Zugriff auf eine App |

Das sind fünf Anträge, einmal. Neue Apps brauchen danach **keinen** oneIdm-Antrag mehr.

`Baukasten-SC3` ist bewusst eine eigene Gruppe: So bleibt die Frage „wer darf überhaupt mit
SC3-Daten arbeiten“ (Schulung, Vertraulichkeitserklärung, Vorgesetzte) bei oneIdm und dem dort
üblichen Antrags- und Rezertifizierungsprozess. Der Baukasten entscheidet nur noch „welche dieser
Personen sieht **diese** App“.

Zusätzlich gibt Keycloak **Attribute** aus dem AD mit, z. B. `department`, `werk`,
`kostenstelle`. Die braucht man für Regelgruppen (2.3). ⚠️ Annahme: Diese Attribute sind im AD
gepflegt und dürfen an Keycloak gegeben werden.

### 2.2 Keycloak: Durchreichen, nichts erfinden

- **User Federation** auf das AD (LDAP), **Group-LDAP-Mapper** nur für die Gruppen oben (Filter
  auf `CN=Baukasten-*`), damit nicht hunderte AD-Gruppen im Token landen.
- **Attribut-Mapper** für `department`, `werk`, `kostenstelle` → Claims im ID-Token.
- Im Client `baukasten`: Login nur mit Gruppe `Baukasten-Nutzer` (Client-Policy bzw.
  Authentication-Flow mit Bedingung).
- **MFA** als Step-up: Keycloak liefert im Token `acr` (z. B. `gold` bei OTP/WebAuthn).
  Der Baukasten fordert für SC3-Apps diesen Wert an (Abschnitt 3).

Der lokale Realm `baukasten` (Gruppen `plattform-admins`, `baukasten-designer`) wird auf diese
Namen umgestellt, damit die lokale Umgebung der Produktion entspricht.

### 2.3 Baukasten: feine Rechte pro App

Statt neuer Rechte-Mechanik bekommt der Baukasten **eigene Gruppen**, die beim Login
**nicht** überschrieben werden. Alle vorhandenen Auswahlfelder (App-Gruppen, Seitengruppen,
Lese-/Schreibgruppen der Tabelle) arbeiten schon mit Django-Gruppen und funktionieren damit sofort.

Drei Arten von Gruppen, an der Gruppe gespeichert (Feld „Herkunft“). IdP und Team gibt es, **Regel** ist geplant:

| Herkunft | Wer pflegt die Mitglieder | Beispiel | Erlaubt bis |
|---|---|---|---|
| **IdP** | oneIdm, beim Login synchronisiert (wie heute) | `Baukasten-Designer` | – (Rollen, keine App-Rechte) |
| **Team** | Team-Verantwortliche im Baukasten, Personen einzeln | „Instandhaltung Linie 3“ | SC3 |
| **Regel** | Baukasten beim Login aus Claims | „alle mit `werk = Bremen`“ | SC2 |

- `sync_groups` ersetzt **nur Gruppen der Herkunft IdP** (künftig auch Regel) und lässt Teams in
  Ruhe. Bestehende Gruppen gelten als IdP, damit ändert sich für heutige Installationen nichts.
- **Teams** haben eine verantwortliche Person (plus Vertretung). Sie fügen Personen hinzu oder
  entfernen sie im Baukasten, ohne IT. Jede Änderung landet im Änderungsprotokoll (`share`).
- **Regelgruppen** legt eine Designerin an („alle aus Werk Bremen“). Mitgliedschaft wird bei
  jedem Login neu berechnet, Abgänge im AD wirken also beim nächsten Login.
- Pro App bleiben die drei Stufen, die es schon gibt: **Benutzen** (App-Gruppen),
  **Bearbeiten** (Mitbearbeiter), **Verwalten** (Eigentümer/in). Neu ist nur, dass man dort
  Teams und Regelgruppen auswählen kann.

Warum keine Rechte direkt an Personen pro App? Gruppen überleben Personalwechsel besser („das
Team Linie 3“ statt „Herr X“), und es bleibt bei einer Mechanik. Ein Team mit einer Person ist
trotzdem möglich.

---

## 3. Schutzklassen

### 3.1 Einstufen

Umgesetzt mit Schritt 2, bis auf die Vorschau beim Hochstufen. SC3 setzt nur ein Superuser.

- Jede App bekommt das Feld **Schutzklasse** (SC1, SC2, SC3) und einen **Data Owner** (Person
  aus dem Fachbereich, verantwortlich für Daten und Berechtigte; kann die Eigentümerin sein).
- Jede **Verbindung** (Datenquelle) bekommt ebenfalls eine Schutzklasse, gesetzt vom Betrieb.
  Maschinendaten-Quellen stehen auf **mindestens SC2**.
- **Wirksame Schutzklasse** einer App = Maximum aus eigener Einstufung und allen Verbindungen,
  die sie nutzt. Wer eine SC2-Quelle einbindet, macht die App automatisch zu SC2. So kann man
  Maschinendaten nicht versehentlich in eine SC1-App holen.
- **Neue Apps:** Einstufung ist Pflicht beim Anlegen (Vorschlag: SC2 vorausgewählt).
  **Bestehende Apps** gelten als SC1 und bekommen im Designer einen Hinweis „bitte einstufen“.
  Nichts wird bestehenden Apps weggenommen, bis jemand sie hochstuft (kein Breaking Change).
- **Hochstufen** auf SC3: nur Admin oder mit Freigabe eines Admins. **Herunterstufen**: nur mit
  Begründung, protokolliert. Beim Hochstufen zeigt der Designer vorher, was danach nicht mehr geht
  (z. B. „2 öffentliche Seiten, 1 API-Schlüssel, 1 Regelgruppe werden gesperrt“).

### 3.2 Regeln je Klasse

Die Plattform setzt das durch; die App-Bauerin kann es nicht abschalten. ⚠️ Alle Werte sind
Annahmen, bitte mit der Richtlinie abgleichen.

| Regel | SC1 | SC2 (Maschinendaten) | SC3 |
|---|---|---|---|
| Anmeldung | lokal oder SSO | nur SSO | nur SSO **mit MFA** (`acr` aus Keycloak) |
| Wer darf eingetragen werden | alle | alle | nur Mitglieder von `Baukasten-SC3` |
| „Leer = alle Angemeldeten“ | ja (wie heute) | **nein**, App-Gruppen Pflicht | **nein** |
| Regelgruppen („alle im Werk“) | ja | ja | **nein**, nur Teams |
| Öffentliche Seiten (Gäste) | ja | **nein** | **nein** |
| Einbettungen fremder Seiten | ja | ja (nur `EMBED_HOSTS`) | **nein** |
| CSV-Export | ja | ja, **protokolliert** | nur Data Owner bzw. eigene Gruppe „Export“, protokolliert |
| CSV-Import | ja | ja | ja (ist eine Änderung, wird schon protokolliert) |
| API-Schlüssel / MCP je App | ja | ja, nur lesend oder mit Begründung | **nein** (später: nur persönliche, kurzlebige Schlüssel) |
| Webhooks (Abonnements) | ja | ja, nur `HTTP_ALLOWED_HOSTS` | **nein**, oder nur Ziele mit eigener SC3-Freigabe |
| KI-Zugang zum Designer | ja | ja (ändert nur Aufbau, keine Daten, ADR 0009) | ja, aber keine Daten-Werkzeuge |
| Python-Automatisierungen | ja | ja | nur von Admins freigegeben |
| Lesezugriffe protokollieren | nein | nein | **ja** (wer hat welche Tabelle/Eintrag gesehen) |
| Sitzungsdauer | 14 Tage | 14 Tage | **8 Stunden**, neu anmelden nach Inaktivität |
| Rezertifizierung | – | jährlich | **halbjährlich** durch den Data Owner |
| Speicherort | gemeinsame Instanz | gemeinsame Instanz | **eigene Instanz** (siehe 3.3) |

### 3.3 Betrieb: SC3 in eine eigene Instanz

Empfehlung: **SC1 und SC2 auf der gemeinsamen Instanz, SC3 auf einer eigenen Baukasten-Instanz**
(eigener Namespace, eigene PostgreSQL, eigenes Backup).

- Der Code ist derselbe, nur die Umgebung ist strenger: `BAUKASTEN_MAX_SCHUTZKLASSE=SC3`,
  `OIDC_ONLY=1`, kurze Sitzungen, keine Gäste, keine Webhooks. Auf der gemeinsamen Instanz steht
  `BAUKASTEN_MAX_SCHUTZKLASSE=SC2`, dort lässt sich eine App gar nicht erst auf SC3 setzen.
- **Verschlüsselung at rest** passiert unter der Datenbank (verschlüsseltes Volume bzw.
  Storage-Klasse, verschlüsseltes Backup). Da alles in PostgreSQL liegt, auch Bilder, gibt es
  keine zweite Ablage, die man vergessen kann. Feldweise Verschlüsselung im Baukasten würde Suche,
  Filter und Kennzahlen kaputt machen und bringt gegenüber einem verschlüsselten Volume wenig.
- **Netz:** NetworkPolicy für SC3 nur zu Keycloak, PostgreSQL und freigegebenen Datenquellen.
- Vorteil: Prüfer sehen eine klar abgegrenzte Umgebung. Ein Fehler in einer Regel auf der
  gemeinsamen Instanz kann keine SC3-Daten treffen.

Alternative: alles in einer Instanz, nur durch die Regeln oben getrennt. Weniger Betrieb, aber
jeder Rechtefehler betrifft dann auch SC3. ⚠️ Was die Richtlinie verlangt, entscheidet das.

### 3.4 Nachweise

- **Änderungsprotokoll** und **Exportprotokoll** (gibt es, für alle Apps, ohne Export über API und MCP) + neu:
  **Leseprotokoll** für SC3. Aufbewahrung nach Richtlinie (`AUDIT_RETENTION_DAYS`, heute 365 Tage).
- **Rezertifizierung:** Der Baukasten erinnert den Data Owner, zeigt alle Berechtigten (Teams,
  Mitbearbeiter, API-Zugänge) und lässt „bestätigen“ oder „entfernen“. Ohne Bestätigung nach
  Frist: Hinweis an Admins (später optional: Rechte automatisch einfrieren).
- **Übersicht für Admins:** alle Apps mit Schutzklasse, Data Owner, letzte Rezertifizierung,
  Anzahl Berechtigte, offene Ausnahmen. Das ist das, was man einem Auditor zeigt.

---

## 4. Umsetzung in der Policy

Alles läuft über `builder/kern/policy.py` (ADR 0012). Skizze:

```python
def _schutzklasse_erlaubt(user, action, app):
    sc = app.wirksame_schutzklasse          # max(App, Verbindungen)
    if sc >= SC2 and action in (GAST_ZUGRIFF, EINBETTEN):     # öffentliche Seiten, Gäste
        return False
    if sc >= SC3:
        if not ist_in_gruppe(user, "Baukasten-SC3"):
            return False
        if not mfa_bestaetigt(user):                             # acr aus der Sitzung
            return False
        if action == EXPORTIEREN and not darf_exportieren(user, app):
            return False
    return True
```

`darf()` ruft das **vor** den bisherigen Regeln auf. Für SC1-Apps ist das Ergebnis immer True,
die heutige Matrix bleibt also unverändert grün. Der Matrix-Test bekommt eine zweite Achse
„Schutzklasse“.

---

## 5. Schrittplan

Jeder Schritt ist für sich nützlich und bricht nichts. Reihenfolge nach Nutzen:

| # | Schritt | Bricht etwas? | Aufwand |
|---|---|---|---|
| 0 | **Mit der Richtlinie abgleichen:** Tabelle 3.2 durchgehen, ⚠️ auflösen. oneIdm-Anträge für die 5 Gruppen stellen. | – | Gespräch |
| 1 | **Teams:** Feld „Herkunft“ an Gruppen, `sync_groups` lässt Teams stehen, Team-Seite im Baukasten (Mitglieder pflegen, protokolliert). **Umgesetzt** (`GroupInfo`, `/teams/`, ADR 0017). | Nein, bestehende Gruppen bleiben IdP | klein–mittel |
| 2 | **Schutzklasse + Data Owner** an App und Verbindung, wirksame Klasse, Hinweis „bitte einstufen“, Pflicht bei neuen Apps. Noch ohne Regeln. **Umgesetzt** (`App.schutzklasse`, `App.eingestuft`, `App.data_owner`, `Connection.schutzklasse`, `App.wirksame_schutzklasse`; Policy `EINSTUFEN`, `SC3_EINSTUFEN`; Karte im Designer). Offen aus §3.1: Vorschau „was danach nicht mehr geht“ beim Hochstufen (kommt mit Schritt 3). | Nein, Bestand = SC1 | klein |
| 3 | **Regeln SC2** in der Policy: keine Gäste, „leer = alle“ gesperrt, Export protokolliert (**umgesetzt**, für alle Apps). Hochstufen zeigt vorher, was wegfällt. | Nur für Apps, die jemand auf SC2 stellt | mittel |
| 4 | **Regelgruppen** aus Claims (Werk, Abteilung), Keycloak-Attribut-Mapper. | Nein | klein–mittel |
| 5 | **SC3:** MFA über `acr`, Gruppe `Baukasten-SC3`, Lese-Protokoll, kurze Sitzungen, keine API-Schlüssel/Webhooks, `BAUKASTEN_MAX_SCHUTZKLASSE`. | Nur SC3-Apps | mittel–groß |
| 6 | **Rezertifizierung** und Admin-Übersicht. | Nein | mittel |
| 7 | **SC3-Instanz** aufsetzen (Namespace, DB, verschlüsseltes Volume, NetworkPolicy, Backup). | Nein, neue Umgebung | Betrieb |

Schritt 1 löst das oneIdm-Problem sofort, auch ohne alles andere. Schritte 2–3 reichen für
Maschinendaten (SC2). SC3 (5–7) lohnt sich, sobald die erste SC3-App konkret ansteht.

## 6. Offene Fragen

1. Was verlangt die Richtlinie konkret je Klasse (MFA, Protokoll, Aufbewahrung, Export,
   Speicherort, Verschlüsselung)? Gibt es Vorgaben zu Cloud/On-Prem für SC3?
2. Darf SC3 auf demselben Kubernetes-Cluster laufen (anderer Namespace), oder braucht es einen
   eigenen Cluster?
3. Welche AD-Attribute gibt es zuverlässig (Werk, Abteilung, Kostenstelle)?
4. Wer ist bei Maschinendaten Data Owner: der Fachbereich der App oder der Betreiber der Quelle?
5. Muss der Baukasten Lesezugriffe auch bei SC2 protokollieren?
6. Unterstützt der Keycloak (bzw. das AD dahinter) MFA, und welcher `acr`-Wert steht dafür?
7. Folgefrage aus Schritt 2: Soll der Baustein KI-Chat statt seiner eigenen Angabe „Schutzklasse der
   Daten“ die wirksame Schutzklasse der App nutzen (oder mindestens diese)? Bisher bewusst nicht
   umgestellt.
