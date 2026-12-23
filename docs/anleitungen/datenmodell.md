# Das Datenmodell des Baukastens ändern

**Wofür:** Eine neue Spalte oder Tabelle **im Baukasten selbst** (`builder/models.py`), z. B. eine
neue Einstellung an jeder Seite. **Nicht** gemeint: Tabellen und Felder, die jemand im Designer
für eine App anlegt; die brauchen nie eine Migration.

**Was du brauchst:** [Vorbereitung](README.md#vorbereitung-einmal) erledigt.

## Die eine Regel

Beim Ausrollen laufen **alte und neue Pods gleichzeitig** auf derselben Datenbank, und die
Migration läuft **vorher**. Die alte Version muss also mit der neuen Datenbank klarkommen.
Darum nur **erweitern**, nie im selben Release entfernen oder umbenennen
(„expand/contract“, Einzelheiten: [TECHNISCHE_DOKUMENTATION.md](../TECHNISCHE_DOKUMENTATION.md#rückwärtskompatibilität-bei-updates)).

| Ich will … | So geht es ohne Ausfall |
|---|---|
| Spalte hinzufügen | mit `default=…` **und** `db_default=…`, oder mit `null=True` |
| Spalte entfernen | Release 1: Code nutzt sie nicht mehr. Release 2: Spalte entfernen |
| Spalte umbenennen | neue Spalte dazu, Daten kopieren (Datenmigration), alte erst im nächsten Release entfernen |
| Pflichtfeld einführen | erst mit Standardwert, später verschärfen |

`default` allein reicht nicht: Den Wert setzt nur Django. Alte Pods kennen das Feld nicht und scheitern beim
Anlegen an `NOT NULL` ([RELEASES.md, Abschnitt 8](../RELEASES.md#8-datenbank-migrationen)).

## Schritte

1. **Modell ändern** in `builder/models.py`, z. B.
   ```python
   hinweis = models.CharField(_("Hinweis"), max_length=200, blank=True, default="", db_default="")
   ```
2. **Migration erzeugen** mit sprechendem Namen:
   ```powershell
   python manage.py makemigrations builder -n seite_hinweis
   ```
   Die neue Datei in `builder/migrations/` ansehen: Steht dort nur, was du wolltest? Dann
   `python manage.py sqlmigrate builder <nummer>`: In der neuen Spalte muss `DEFAULT` stehen.
3. **Lokal anwenden:** `python manage.py migrate`.
4. **Daten umstellen?** Dann eine zweite, leere Migration und darin `RunPython` mit Rückweg:
   ```powershell
   python manage.py makemigrations builder --empty -n seite_hinweis_fuellen
   ```
   Immer `apps.get_model(...)` statt direkt importierter Modelle verwenden, und große Tabellen
   (`Record`) in Stücken bearbeiten (`.iterator()`), nicht alles auf einmal laden.
5. **Überall nachziehen, wo das Modell nach außen geht:** Export und Import von Apps
   (`builder/appformat/versions.py`), Textform (`builder/appformat/dsl/`), KI-Designer
   (`builder/appformat/ai_designer.py`), Änderungsprotokoll (`_tracked` in `builder/kern/audit.py`), Admin
   (`builder/admin.py`), API, falls betroffen. Neue Texte übersetzen (`uebersetzungen ergaenzen`).
6. **Tests:** eigener Test für das neue Verhalten; dann alle Prüfungen aus
   [„Vor jedem Pull Request“](README.md#vor-jedem-pull-request-für-alle-anleitungen-gleich). Wichtig ist
   `python manage.py makemigrations --check --dry-run`: Es meldet eine vergessene Migration.
7. **CHANGELOG** unter „### Neu“ mit dem Hinweis „Migration“, damit der Betrieb weiß, dass der
   Migrations-Job etwas zu tun hat.

## Prüfen, ob es geklappt hat

- `python manage.py migrate` läuft auf einer **Kopie echter Daten** durch (z. B. die Werks-Datenbank,
  [werks-app.md](werks-app.md)), und das in vertretbarer Zeit. Mehr als eine Minute im Release ansprechen.
- Rückweg geht: `python manage.py migrate builder <vorherige_nummer>` läuft ohne Fehler.

## Typische Fehler

| Was du siehst | Ursache | Lösung |
|---|---|---|
| CI rot bei `makemigrations --check` | Migration nicht erzeugt oder nicht committet | Schritt 2, Datei mit committen |
| Zwei Migrationen mit derselben Nummer nach einem Merge | jemand anderes hat parallel eine angelegt | `python manage.py makemigrations --merge` |
| Nach dem Ausrollen kurz Fehler 500 | Spalte im selben Release entfernt oder umbenannt; alte Pods suchen sie noch | Regel oben; Rückweg über [release.md](release.md) |
| Während des Ausrollens Fehler 500 beim Anlegen, `NOT NULL` im Log | neue Spalte ohne `db_default` | `db_default` ergänzen, Migration neu erzeugen |
| Migration dauert in Produktion ewig | Datenmigration über alle `Record` auf einmal | in Stücken, außerhalb der Hauptzeit, vorher auf Kopie messen |
