# Release-Prozess

Wie eine Änderung am Baukasten vom Pull Request bis in die Produktion kommt: Rhythmus, Rollen,
Umgebungen, Freigaben, Rückweg und Kommunikation. Das Dokument beschreibt den **Soll-Prozess**.
Was davon heute schon automatisch läuft und was noch fehlt, steht am Ende
([Stand und offene Punkte](#13-stand-und-offene-punkte)).

Ergänzt [`BETRIEB.md`](BETRIEB.md) (Zuständigkeiten, Sicherung, Störfälle) und
[`CHANGELOG.md`](../CHANGELOG.md) (was sich geändert hat).

**Inhalt**

1. [Grundsätze](#1-grundsätze)
2. [Rollen](#2-rollen)
3. [Umgebungen](#3-umgebungen)
4. [Versionen und Branches](#4-versionen-und-branches)
5. [Release-Arten](#5-release-arten)
6. [Der Wochenrhythmus](#6-der-wochenrhythmus)
7. [Ablauf Schritt für Schritt](#7-ablauf-schritt-für-schritt)
8. [Datenbank-Migrationen](#8-datenbank-migrationen)
9. [Rückweg (Rollback)](#9-rückweg-rollback)
10. [Kommunikation](#10-kommunikation)
11. [Sperrzeiten und Change-Management](#11-sperrzeiten-und-change-management)
12. [Kennzahlen](#12-kennzahlen)
13. [Stand und offene Punkte](#13-stand-und-offene-punkte)
14. [Checklisten](#14-checklisten)

---

## 1. Grundsätze

- **`main` ist jederzeit auslieferbar.** Es wird nur gemergt, was reviewt ist und dessen Pflicht-Checks
  grün sind. Halbfertiges wartet im Branch.
- **Kleine, regelmäßige Releases statt großer, seltener.** Einmal pro Woche geht ein Release in die
  Produktion. Wenig Änderung pro Release heißt wenig Risiko und schnelle Fehlersuche.
- **Ein Image für alle Umgebungen.** Was in der Testumgebung abgenommen wurde, geht unverändert
  (gleicher Image-Digest) in die Produktion. In der Produktion wird nichts neu gebaut.
- **Jedes Release lässt sich zurückdrehen.** Migrationen sind so gebaut, dass die vorige Version mit
  der neuen Datenbank weiterläuft ([Abschnitt 8](#8-datenbank-migrationen)).
- **Vier-Augen-Prinzip.** Niemand bringt eigenen Code allein in die Produktion: Ein Pull Request braucht
  ein Review, ein Produktions-Release eine Freigabe.
- **Nachvollziehbar.** Zu jeder Version gibt es einen Git-Tag, ein GitHub-Release mit Release Notes, ein
  Image mit derselben Nummer und einen Eintrag im Deploy-Protokoll.

## 2. Rollen

| Rolle | Aufgabe | Wer |
|---|---|---|
| **Entwickler/in** | Pull Request mit Tests, Eintrag im CHANGELOG unter „Unveröffentlicht“ | alle, die am Plattform-Code arbeiten |
| **Reviewer/in** | prüft und genehmigt Pull Requests; nie der eigene | zweite Person aus dem Plattform-Team |
| **Release-Verantwortliche/r** | führt das Wochen-Release durch: Kandidat, Abnahme, Go/No-Go, Ausrollen, Ankündigung | **wechselt wöchentlich** (Liste unten) |
| **Betrieb** | Kubernetes, Datenbank, Sicherung, Wartungsfenster; führt das Ausrollen aus oder begleitet es | Team aus [`BETRIEB.md`](BETRIEB.md), Abschnitt 1 |
| **Fachliche Abnahme** | probiert die Neuerungen in der Testumgebung aus, aus Sicht der Nutzer | ein bis zwei App-Eigentümer/innen (z. B. Controlling, Instandhaltung) |
| **Freigabe** | sagt Go oder No-Go für die Produktion | Leitung Plattform oder Vertretung |

Der Wechsel der Release-Verantwortung verhindert, dass nur eine Person den Ablauf kennt. Plan
(Beispiel, eintragen):

| Kalenderwoche | Release-Verantwortliche/r | Vertretung |
|---|---|---|
| _gerade KW_ | _Person A_ | _Person B_ |
| _ungerade KW_ | _Person B_ | _Person A_ |

## 3. Umgebungen

| Umgebung | Zweck | Daten | Wer hat Zugriff | Aktualisiert |
|---|---|---|---|---|
| **Entwicklung** (lokal) | entwickeln, Tests laufen lassen | Beispieldaten, z. B. die Werks-Apps (`beispiel_werk`) | Entwickler/innen | ständig |
| **CI** (GitHub Actions) | Prüfungen je Pull Request | leere Test-Datenbank (SQLite und PostgreSQL) | automatisch | bei jedem Push |
| **Test / Staging** | Release-Kandidat abnehmen, Migrationen proben | **anonymisierte Kopie** der Produktion oder Beispieldaten; nie echte Personendaten ohne Freigabe | Plattform-Team, fachliche Abnahme, Testkonten | jeden Mittwoch, Hotfixes sofort |
| **Produktion** | echter Betrieb | echte Daten | alle Nutzer | jeden Donnerstag im Wartungsfenster |

Die Testumgebung soll der Produktion so ähnlich wie möglich sein: dasselbe Kubernetes-Manifest
(`k8s/`), PostgreSQL in derselben Hauptversion, dieselbe Anmeldung (Keycloak-Testrealm). Für die
Abnahme gibt es feste **Testkonten je Rolle** (z. B. Werker, Controlling, Werksleitung, Designer).
So lassen sich Seiten- und Tabellenrechte prüfen, ohne echte Konten zu benutzen.

## 4. Versionen und Branches

### 4.1 Versionsnummern (Semantic Versioning)

`MAJOR.MINOR.PATCH`, z. B. `1.4.2`:

| Stelle | Steigt bei | Beispiel |
|---|---|---|
| **MAJOR** | Änderungen, die Apps, API oder Betrieb brechen (Apps müssen angepasst werden, API-Felder fallen weg, neuer Pflicht-Parameter im Betrieb) | 1.9.0 → 2.0.0 |
| **MINOR** | neue Funktionen, abwärtskompatibel | 1.3.0 → 1.4.0 |
| **PATCH** | nur Fehlerbehebungen und Sicherheitsupdates | 1.4.0 → 1.4.1 |

Das reguläre Wochen-Release ist meist ein **MINOR**, ein Hotfix immer ein **PATCH**. Die laufende
Version steht in `config/settings.py` (`BAUKASTEN_VERSION`), unter `/ueber/` und in `/metrics`
(`baukasten_info`).

### 4.2 Branches

Wir arbeiten **trunk-basiert**:

- `main` ist der einzige langlebige Branch.
- Arbeit passiert in kurzlebigen Branches (`feat/…`, `fix/…`, `docs/…`, `chore/…`), die per Pull Request
  in `main` kommen und danach gelöscht werden. Ein Branch lebt Tage, nicht Wochen.
- Pflicht-Checks für `main` (Ruleset auf GitHub): `Tests (Python 3.11, sqlite)`,
  `Tests (Python 3.13, sqlite)`, `Tests (Python 3.13, postgres)`, `Docker-Image baut`,
  `GitGuardian Security Checks`. Der Branch muss auf dem Stand von `main` sein.
- Größere Funktionen, die nicht in eine Woche passen, kommen in Teilen und bleiben bis zur
  Fertigstellung ausgeblendet (z. B. nur für Designer sichtbar), statt wochenlang in einem Branch zu
  liegen.
- Ein Release ist ein **Tag** auf `main` (`v1.4.0`), kein eigener Branch. Nur wenn ein Hotfix auf eine
  ältere Version muss, während `main` schon weiter ist, entsteht ein Branch `release/1.4` vom Tag aus
  ([Abschnitt 5](#5-release-arten)).

## 5. Release-Arten

| Art | Wann | Version | Abnahme | Freigabe |
|---|---|---|---|---|
| **Wochen-Release** | jeden Donnerstag | MINOR oder PATCH | volle Abnahme in Test (Mittwoch–Donnerstag) | Go/No-Go durch Freigabe |
| **Hotfix** | jederzeit bei Störung mit Wirkung auf den Betrieb | PATCH | verkürzt: Smoke-Test in Test | zwei Personen (Release-Verantwortliche/r und Freigabe oder Betrieb) |
| **Sicherheitsupdate** | nach Bewertung der Lücke | PATCH | verkürzt | wie Hotfix |
| **Major-Release** | geplant, höchstens wenige Male im Jahr | MAJOR | volle Abnahme plus Migrationsprobe mit Produktionskopie | Freigabe und Change-Board |

**Fristen für Sicherheitsupdates** (ab Bekanntwerden, z. B. über Dependabot oder einen
Sicherheitshinweis zu Django):

| Schwere (CVSS) | Spätestens in Produktion |
|---|---|
| kritisch (9,0–10) | 24 Stunden |
| hoch (7,0–8,9) | 7 Tage (nächstes Wochen-Release oder Hotfix) |
| mittel/niedrig | mit dem nächsten regulären Release |

**Hotfix auf eine ältere Version:** Ist `main` schon weiter, als die Produktion verträgt, vom
laufenden Tag einen Branch anlegen (`git switch -c release/1.4 v1.4.0`), den Fix dort per Pull Request
einbringen, `v1.4.1` taggen, ausrollen und denselben Fix danach auch nach `main` bringen.

## 6. Der Wochenrhythmus

Vorschlag für eine Woche (Zeiten an Schichtplan und Betrieb anpassen; nicht freitags ausrollen):

| Tag | Was | Wer |
|---|---|---|
| **Montag** | Dependabot-Pull-Requests sichten, Sicherheitsupdates einplanen; Planung der Woche | Plattform-Team |
| **Montag–Mittwoch, 12:00** | Pull Requests reviewen und mergen | Entwickler/innen, Reviewer/innen |
| **Mittwoch, 12:00** | **Merge-Schluss** für das Wochen-Release. Was danach gemergt wird, geht in die nächste Woche. | Release-Verantwortliche/r |
| **Mittwoch, 13:00** | **Release-Kandidat:** Version festlegen, Release-PR, Tag, Image bauen, in **Test** ausrollen | Release-Verantwortliche/r |
| **Mittwoch nachmittag – Donnerstag, 10:00** | **Abnahme in Test:** Smoke-Test, Neuerungen ausprobieren, Rechte mit Testkonten prüfen | Release-Verantwortliche/r, fachliche Abnahme |
| **Donnerstag, 10:00** | **Go/No-Go** (15 Minuten, Checkliste [14.2](#142-gono-go)) | Freigabe, Release-Verantwortliche/r, Betrieb |
| **Donnerstag, 13:30–14:30** | **Wartungsfenster:** Sicherung, Migration, Ausrollen, Prüfen. Danach Ankündigung. | Betrieb, Release-Verantwortliche/r |
| **Donnerstag–Freitag** | erhöhte Aufmerksamkeit: Fehler-Alarme, Rückmeldungen | Release-Verantwortliche/r |
| **Freitag** | kein Produktions-Release (außer Hotfix). Kurzer Rückblick, falls etwas schiefging | Plattform-Team |

Das Ausrollen läuft ohne Unterbrechung (Kubernetes ersetzt die Pods nacheinander). Das Wartungsfenster
ist trotzdem fest, damit Betrieb und Ansprechpartner erreichbar sind und niemand mitten in einer
wichtigen Schichtübergabe überrascht wird.

**Kein Release, wenn nichts da ist.** Gibt es in einer Woche keine Änderung für Nutzer, fällt das
Release aus. Sicherheitsupdates kommen trotzdem.

## 7. Ablauf Schritt für Schritt

### 7.1 Während der Woche: jeder Pull Request

1. Branch von `main`, Änderung mit Tests.
2. Eintrag in `CHANGELOG.md` unter **„## Unveröffentlicht“**:
   - `### Für Nutzer` in einfacher Sprache (erscheint unter „Was ist neu“),
   - `### Neu` / `### Behoben` technisch für Entwicklung und Betrieb.
3. Pull Request mit Beschreibung (Was, Warum, Wie geprüft), Review durch eine zweite Person.
4. Mergen erst, wenn alle Pflicht-Checks grün sind und der Branch auf dem Stand von `main` ist.

### 7.2 Mittwoch: Release-Kandidat

1. **Version festlegen.** Neue Funktionen im CHANGELOG → MINOR, nur Fehlerbehebungen → PATCH.
2. **Release-PR** `Release 1.4.0` (Branch `release-pr/1.4.0`):
   - In `CHANGELOG.md` wird aus „## Unveröffentlicht“ `## 1.4.0 – JJJJ-MM-TT`, mit
     „**Kurz gesagt:** …“ (ein Satz, wird zum Titel des Releases). Neue Einträge kommen danach
     wieder unter ein neues „## Unveröffentlicht“, sobald es etwas einzutragen gibt.
   - `BAUKASTEN_VERSION = "1.4.0"` in `config/settings.py`.
   - Image-Tags in `k8s/app.yaml`, `k8s/worker.yaml` und `k8s/migrate-job.yaml` auf `1.4.0`.
   - Prüfen: `python manage.py release_notes pruefen` (läuft auch in der CI).
3. Release-PR reviewen und mergen.
4. **Tag setzen** auf dem Merge-Commit:
   ```
   git switch main && git pull
   git tag -a v1.4.0 -m "Baukasten 1.4.0"
   git push origin v1.4.0
   ```
   Der Workflow **Release** (`.github/workflows/release.yml`) prüft Tag, Version, CHANGELOG und die
   Image-Tags in `k8s/`, baut das Image und legt es als `ghcr.io/turksat46/baukasten:1.4.0` in die
   GitHub Container Registry. Danach legt er das GitHub-Release mit den Release Notes, dem
   Image-Digest und der Stückliste (SBOM) an.
5. **Digest notieren:** Den Digest (`sha256:…`) aus dem GitHub-Release ins Deploy-Protokoll
   übernehmen. Ausgerollt wird genau dieses Image; niemand baut es noch einmal von Hand.
6. **In Test ausrollen**, genau wie später in Produktion (Abschnitt 7.4), mit dem neuen Image.

### 7.3 Mittwoch–Donnerstag: Abnahme in Test

- **Smoke-Test** nach Checkliste [14.1](#141-smoke-test). Dauert etwa 15 Minuten. Den Teil, der nur
  den Browser braucht, prüft schon die CI bei jedem Pull Request (Job „Browser (Playwright)“).
- **Neuerungen ausprobieren:** jede Zeile unter „Für Nutzer“ einmal anklicken.
- **Rechte:** mit den Testkonten je Rolle prüfen, dass niemand mehr sieht als vorher.
- **Migrationen:** Lief der Migrations-Job sauber durch und wie lange? Bei mehr als einer Minute
  im Go/No-Go ansprechen.
- Gefundene Fehler: als Pull Request beheben, neuen Kandidaten (`1.4.1`) bauen, Abnahme wiederholen.
  Ist das bis Donnerstag 10:00 nicht zu schaffen, → No-Go, das Release verschiebt sich um eine Woche.

### 7.4 Donnerstag: Produktion

Im Wartungsfenster, Betrieb und Release-Verantwortliche/r gemeinsam:

1. **Sicherung** der Datenbank direkt vorher ([`BETRIEB.md`](BETRIEB.md), Abschnitt 4.1) und prüfen,
   dass die Datei entstanden ist.
2. **Erst migrieren, dann ausrollen:**
   ```
   kubectl -n baukasten delete job baukasten-migrate --ignore-not-found
   kubectl -n baukasten apply -f k8s/migrate-job.yaml        # Image-Tag 1.4.0
   kubectl -n baukasten wait --for=condition=complete job/baukasten-migrate --timeout=300s
   kubectl -n baukasten set image deploy/baukasten web=ghcr.io/turksat46/baukasten:1.4.0
   kubectl -n baukasten set image deploy/baukasten-worker worker=ghcr.io/turksat46/baukasten:1.4.0
   kubectl -n baukasten rollout status deploy/baukasten
   kubectl -n baukasten rollout status deploy/baukasten-worker
   ```
3. **Prüfen** (Checkliste [14.3](#143-nach-dem-ausrollen)): Startseite, `/metrics` zeigt
   `baukasten_info{version="1.4.0"}` und `baukasten_worker_up 1`, Smoke-Test in Kurzform.
4. **Beobachten:** 30 Minuten auf Fehler-Alarme und 5xx-Antworten achten
   ([`BETRIEB.md`](BETRIEB.md), Abschnitt 5).
5. **Ankündigen** ([Abschnitt 10](#10-kommunikation)) und **Deploy-Protokoll** ergänzen: Version,
   Digest, Zeit, wer, Dauer der Migration, Auffälligkeiten.

Unter „Was ist neu“ (`/ueber/`) erscheinen die Release Notes von selbst: `migrate` gleicht sie mit
`CHANGELOG.md` ab.

## 8. Datenbank-Migrationen

Damit jedes Release zurückgedreht werden kann, gilt **„erweitern, dann aufräumen“**
(expand/contract):

- **Erlaubt in einem Release:** neue Tabellen, neue Spalten mit Standardwert oder `null`, neue
  Indizes, neue Zuordnungen (wie die Gruppen bei Seiten- und Tabellenrechten).
- **Neue Pflichtfelder bekommen `db_default`,** nicht nur `default`: `default` kennt nur Django,
  in der Datenbank steht dann kein Standardwert. Ein alter Pod, der das Feld nicht kennt, lässt die
  Spalte beim Anlegen weg und scheitert an `NOT NULL` – während des Rolling Updates und nach einem
  Rückweg. Beispiel: `Page.display`, `Page.owner_only` und `PlatformSettings.read_only_text`
  (Migration 0036). Prüfen mit
  `python manage.py sqlmigrate builder <nummer>`: In der Spaltendefinition muss `DEFAULT` stehen.
- **Nicht im selben Release** wie der Code, der sie nicht mehr braucht: Spalten oder Tabellen löschen
  oder umbenennen, Typen ändern, Pflichtfelder ohne Standardwert. Erst ein Release, das die alte
  Spalte nicht mehr benutzt; frühestens im **nächsten** Release die Spalte entfernen.
- **Datenmigrationen** (Inhalte umschreiben) nur mit Sicherung direkt davor und in der Testumgebung
  an einer aktuellen, anonymisierten Kopie geprobt.
- **Lange Migrationen** (große Tabellen, neue Indizes auf vielen Einträgen) vorher in Test messen. Über
  einer Minute: im Go/No-Go besprechen, ggf. außerhalb der Schichtzeiten.
- Die CI prüft, dass keine Migration vergessen wurde (`makemigrations --check`).

## 9. Rückweg (Rollback)

**Wann zurück?** Wenn nach dem Ausrollen eines davon zutrifft und sich nicht in 15 Minuten
beheben lässt:

- Anmeldung oder Startseite gehen nicht,
- eine verbreitete App lässt sich nicht öffnen oder speichern,
- Fehlerquote (5xx) deutlich über dem Normalwert,
- der Hintergrunddienst läuft nicht (`baukasten_worker_up 0`),
- Rechte greifen falsch (jemand sieht Daten, die er nicht sehen darf) – dann **sofort** zurück.

**Wie?** Die Entscheidung trifft die/der Release-Verantwortliche mit dem Betrieb, ohne auf weitere
Freigaben zu warten.

```
kubectl -n baukasten rollout undo deploy/baukasten
kubectl -n baukasten rollout undo deploy/baukasten-worker
kubectl -n baukasten rollout status deploy/baukasten
```

**Vorher: Rechte, die die vorige Version nicht kennt.** Neue Spalten bleiben beim Rückweg stehen,
aber der alte Code liest sie nicht. Das betrifft vor allem Seiten mit „Nur Eigentümer der App“
(`Page.owner_only`, nach 1.0.0): Unter 1.0.0 sieht sie wieder jede Person, die die App benutzen darf,
und jeder Mitbearbeiter; es gelten nur die Gruppen der Seite. Eine Migration kann das nicht
verhindern. Deshalb vor `rollout undo` auf 1.0.0:

```
kubectl -n baukasten exec deploy/baukasten -- python manage.py shell -c "from builder.models import Page; print(list(Page.objects.filter(owner_only=True).values_list('app__slug', 'slug')))"
```

Für jede genannte Seite mit der Eigentümerin klären, ob sie kurzzeitig für alle sichtbar sein darf.
Wenn nicht: unter `/admin/` → Seiten bei „Sichtbar für Gruppen“ eine Gruppe ohne Mitglieder setzen
(z. B. „Rückweg gesperrt“). Dann sehen sie unter 1.0.0 nur noch Eigentümerin und Mitbearbeiter;
die neue Version beachtet Gruppen bei „Nur Eigentümer“ nicht, nach dem erneuten Ausrollen die
Gruppe wieder entfernen.

Dasselbe gilt für **Freigabe-Regeln** an Auswahlfeldern (`Field.approvals`, ADR 0020): Eine Version vor
Migration 0039 setzt sie nicht durch. Dort kann jede Person mit Schreibrecht den geschützten Wert setzen, ohne
Nachweis. Eigentümer/innen der betroffenen Apps vorher informieren.

**Löschen kann während des Rolling Updates und nach dem Rückweg scheitern.** Neue Tabellen, die auf
vorhandene zeigen, räumt nur der neue Code mit auf; der alte läuft gegen den Fremdschlüssel und meldet einen
Serverfehler. Es wird nichts gelöscht und nichts halb geändert. Mit Tafeln, gemeinsamen Stammdaten und
Freigaben (Migrationen 0037 bis 0040) betrifft das unter dem alten Code:

| Vorgang | scheitert, wenn |
|---|---|
| Seite löschen, Version oder Datei in die App einspielen | eine Seite der App für eine Tafel freigegeben ist |
| Eintrag, Tabelle oder App löschen | ein Eintrag darin einen Freigabe-Nachweis hat |
| Tabelle löschen | sie für andere Apps freigegeben ist |
| App löschen | sie eine Tabelle freigibt oder eine freigegebene nutzt oder eine Seite auf einer Tafel zeigt |

Alles andere geht weiter. Während des Rolling Updates genügt es, den Vorgang danach zu wiederholen. Nach einem
Rückweg damit bis zum erneuten Ausrollen warten; für Tafeln hilft es, vorher ihre Seiten abzuwählen.

Dank Abschnitt 8 läuft die vorige Version mit der migrierten Datenbank weiter. Nur wenn eine
Datenmigration Inhalte kaputtgemacht hat: Sicherung von vor dem Release zurückspielen
([`BETRIEB.md`](BETRIEB.md), Abschnitt 4.2). Das verliert alle Eingaben seit dem Release und braucht
deshalb die Freigabe.

**Teams nach einem Rückschritt.** Versionen vor den Teams (z. B. 1.0.0) kennen keine Gruppen, die
der Baukasten selbst pflegt. Sie ersetzen bei jeder Anmeldung alle Gruppen einer Person durch die
aus Keycloak: Wer sich auf der alten Version anmeldet, **verliert seine Team-Mitgliedschaften**,
und eine Keycloak-Gruppe mit dem Namen eines Teams nimmt die Person ins Team auf. Dasselbe gilt
für alte Pods während des Ausrollens. Nach dem Rückschritt deshalb Team-Verantwortliche
informieren und die Mitglieder anhand des Änderungsprotokolls (`/admin/` → Änderungsprotokoll,
Ziel „team“) neu eintragen; die Tabelle `builder_groupinfo` bleibt erhalten und gilt nach dem
nächsten Update wieder.

Danach: Nutzer informieren, Fehler als Pull Request beheben, als Hotfix oder mit dem nächsten Release
erneut ausliefern, kurzer Rückblick (was lief schief, wie verhindern wir das künftig?).

## 10. Kommunikation

| Wann | Was | Wo |
|---|---|---|
| Mittwoch | „Release-Kandidat 1.4.0 ist in Test, bitte bis Do 10:00 ausprobieren“ mit Link auf die Release Notes | Kanal des Plattform-Teams, fachliche Abnahme |
| Donnerstag nach dem Ausrollen | „Baukasten 1.4.0 ist da“ mit „Kurz gesagt“ und Link auf „Was ist neu“ | Kanal für alle Nutzer (z. B. Teams) |
| Major-Release | Ankündigung **zwei Wochen vorher**: was sich ändert, was App-Eigentümer/innen tun müssen | Kanal für alle Nutzer und E-Mail an App-Eigentümer/innen |
| Wartung mit Unterbrechung | vorher eine Systemmeldung (`/admin/` → Systemmeldungen), währenddessen „Nur lesen“ | Band auf jeder Seite des Baukastens |
| Störung / Rollback | sofort kurze Info, was nicht geht und bis wann | Kanal für alle Nutzer, Statusseite falls vorhanden |

Vorlage für die Ankündigung:

> **Baukasten 1.4.0 ist da.** Kurz gesagt: _Satz aus dem CHANGELOG_.
> Alle Neuerungen: Baukasten → „Was ist neu“. Fragen und Probleme: _Kanal / Ansprechpartner_.

Die Release Notes unter „Für Nutzer“ sind in einfacher Sprache geschrieben, ohne Fachbegriffe aus der
Entwicklung. Sie sind das Einzige, was die meisten Nutzer von einem Release lesen.

## 11. Sperrzeiten und Change-Management

**Sperrzeiten** (kein Wochen-Release, nur Hotfixes und kritische Sicherheitsupdates), jährlich
festlegen, z. B.:

- Inventur, Jahresabschluss und Monatsabschluss im Controlling (wenn dort Apps im Einsatz sind),
- Werksferien und Brückentage, wenn der Betrieb nicht besetzt ist,
- Audits und Kundenbesuche, bei denen Apps vorgeführt werden.

**Change-Management** (z. B. nach ITIL; für ISO 27001 bzw. TISAX nachweisbar):

| Release-Art | Change-Typ | Vorgehen |
|---|---|---|
| Wochen-Release | **Standard-Change** (einmal genehmigtes, wiederkehrendes Vorgehen nach diesem Dokument) | Ticket je Release mit Version, Link auf GitHub-Release, Go/No-Go-Ergebnis |
| Hotfix, Sicherheitsupdate | **Notfall-Change** | Ticket nachträglich innerhalb eines Arbeitstags |
| Major-Release, neue Infrastruktur | **Normaler Change** | Antrag beim Change-Board mit Risiko, Rückweg, Zeitplan |

**Nachweise**, die ohne Zusatzaufwand entstehen: Pull Request mit Review, grüne Checks, Tag,
GitHub-Release, Image-Digest, Deploy-Protokoll und das Änderungsprotokoll im Baukasten selbst (wer hat
welche App wann geändert).

## 12. Kennzahlen

Vier Kennzahlen (nach DORA), einmal im Monat kurz ansehen:

| Kennzahl | Ziel | Woher |
|---|---|---|
| **Release-Häufigkeit** | wöchentlich | Zahl der Tags im Monat |
| **Durchlaufzeit** (Merge bis Produktion) | höchstens eine Woche | Merge-Datum der PRs gegen Datum des Releases |
| **Fehlerquote der Releases** (Rollback oder Hotfix nötig) | unter 15 % | Deploy-Protokoll |
| **Wiederherstellungszeit** (Störung bis behoben) | unter einer Stunde | Störungsprotokoll ([`BETRIEB.md`](BETRIEB.md), Abschnitt 6) |

## 13. Stand und offene Punkte

| Baustein | Stand |
|---|---|
| Pull Requests mit Pflicht-Checks, Branch muss aktuell sein | ✅ eingerichtet (Ruleset auf `main`) |
| Erstes Release | ✅ [`v1.0.0`](https://github.com/Turksat46/Baukasten/releases/tag/v1.0.0) am 2026-12-07 |
| CHANGELOG mit „Für Nutzer“ und „Was ist neu“ unter `/ueber/` | ✅ eingerichtet |
| GitHub-Release automatisch aus Tag und CHANGELOG | ✅ eingerichtet (`release.yml`), zuerst benutzt für 1.0.0 |
| Dependabot (wöchentlich, Sicherheitsupdates sofort) | ✅ eingerichtet |
| Sicherung und Wiederherstellungsprobe | ✅ eingerichtet ([`BETRIEB.md`](BETRIEB.md), Abschnitt 4) |
| Review durch eine zweite Person | ❌ das Ruleset verlangt heute keine Genehmigung. Sobald zwei Personen am Code arbeiten: „Require a pull request before merging“ mit einer Genehmigung einschalten |
| Rollen und Vertretungen | ⚠️ in [Abschnitt 2](#2-rollen) und [`BETRIEB.md`](BETRIEB.md) eintragen |
| Image beim Tag automatisch bauen und in die Registry legen | ✅ eingerichtet (`release.yml` → `ghcr.io/turksat46/baukasten:<version>`, Digest im GitHub-Release). Ist das Paket privat, braucht der Cluster ein `imagePullSecret` |
| Testumgebung (Staging) | ⚠️ heute die lokale Kubernetes-Umgebung mit Werks-Apps und Testkonten. Für die Produktion: eigener Namespace oder Cluster mit anonymisierter Kopie |
| Smoke-Test automatisch | ⚠️ teilweise: `builder/tests/test_browser.py` (Playwright) prüft Anmelden, Seiten, Einträge, Export, Seitenrechte und Designer bei jedem Pull Request. Keycloak und die Werks-Apps in Test bleiben Handarbeit nach 14.1 |
| Deploy-Protokoll | ❌ festlegen, wo (Wiki-Seite, Ticket oder eine Baukasten-App „Releases“) |

**Nächster Schritt:** das nächste Release (1.1.0) nach diesem Ablauf machen und dabei zum ersten
Mal ein Deploy-Protokoll führen.

## 14. Checklisten

### 14.1 Smoke-Test

In der Testumgebung nach dem Ausrollen, mit den Testkonten:

- [ ] Anmelden geht (lokal und mit Keycloak); Abmelden geht.
- [ ] Startseite lädt, Widgets laden, „Anordnen“ und „+ Widget“ öffnen sich.
- [ ] Drei verbreitete Apps öffnen (z. B. Schichtbuch, Andon, Kostenstellen-Controlling); je eine Liste,
      eine Kennzahl, ein Diagramm sind sichtbar.
- [ ] Einen Eintrag anlegen, bearbeiten und löschen; CSV-Export lädt.
- [ ] Rechte: Werker-Konto sieht gesperrte Seiten nicht und bekommt beim direkten Aufruf die Seite
      „Dafür fehlt dir die Berechtigung“; Controlling-Konto sieht sie.
- [ ] Designer öffnet sich, eine Seite lässt sich speichern.
- [ ] Ein Button-Skript und eine geplante Automatisierung laufen (Worker).
- [ ] Eine gekoppelte Tafel zeigt ihre Seiten und wechselt weiter (falls Tafeln im Einsatz sind).
- [ ] API: `GET /api/v1/<app>/` mit Testschlüssel antwortet.
- [ ] `/metrics` zeigt die neue Version und `baukasten_worker_up 1`.
- [ ] „Was ist neu“ zeigt die Release Notes der neuen Version.

### 14.2 Go/No-Go

- [ ] Alle Pflicht-Checks auf dem Release-Tag grün.
- [ ] GitHub-Release ist angelegt, Release Notes sind verständlich.
- [ ] Smoke-Test in Test bestanden, fachliche Abnahme ohne offene Fehler.
- [ ] Migrationen in Test gelaufen; Dauer bekannt; Rückweg möglich (Abschnitt 8). Neue
      Pflichtfelder haben `db_default` (`sqlmigrate` zeigt `DEFAULT`).
- [ ] Rückweg und Rechte besprochen: Was sieht nach einem Rückschritt wer? Bei 1.1.0 → 1.0.0:
      Seiten „Nur Eigentümer“ werden für alle App-Nutzer sichtbar, Freigabe-Regeln gelten nicht (Abschnitt 9).
- [ ] Keine Sperrzeit, Betrieb und Release-Verantwortliche/r im Fenster erreichbar.
- [ ] Sicherung der letzten Nacht ist vorhanden.
- [ ] Bei Major-Release: Ankündigung ist zwei Wochen vorher raus.

**Go**, wenn alles abgehakt ist. Sonst **No-Go** mit Grund im Ticket; das Release verschiebt sich auf
die nächste Woche oder kommt nach Behebung als eigenes Release.

### 14.3 Nach dem Ausrollen

- [ ] Migrations-Job `Completed`, Pods `Running`, keine Neustarts.
- [ ] `/metrics`: neue Version, `baukasten_worker_up 1`.
- [ ] Smoke-Test in Kurzform (Anmelden, Startseite, eine App, ein Eintrag).
- [ ] 30 Minuten keine neuen Fehler-Alarme.
- [ ] Ankündigung verschickt, Deploy-Protokoll und Change-Ticket ergänzt.
