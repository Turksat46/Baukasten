# Einen neuen Feldtyp einführen

**Wofür:** Eine neue Art Feld für Tabellen, z. B. „Telefon“, „Uhrzeit“ oder „Geldbetrag“.
Ein Feldtyp wirkt überall: Formular, Liste, API, Skripte, Import, KI-Designer, Textform. Darum
gibt es keinen Generator, sondern diese Liste der Stellen. Erst fragen: Reicht ein vorhandener
Typ mit einer Formel oder einer Auswahl?

**Was du brauchst:** [Vorbereitung](README.md#vorbereitung-einmal) erledigt.
Zum Abschauen: der Feldtyp „Person“ (Commit `b0fea10`, `git show b0fea10 --stat`).

Im Beispiel: **„Telefon“**, intern `phone`. Dieses Beispiel wurde komplett durchgespielt, alle
Tests waren danach grün.

## Schritte

1. **Typ anmelden** in `builder/models.py`, Klasse `Field`. Der interne Schlüssel ist englisch
   und höchstens 12 Zeichen lang; die Beschriftung ist deutsch.
   ```python
   HTML, PHOTO, PERSON, CHECKLIST = "html", "photo", "person", "checklist"
   PHONE = "phone"
   TYPES = [
       ...
       (CHECKLIST, _("Checkliste")),
       (PHONE, _("Telefon")),
   ]
   ```
   Damit kennen ihn schon: Auswahl im Designer, KI-Designer, MCP-Designer, Import von App-Dateien.

2. **Migration erzeugen.** Es ändert sich nur die Liste der erlaubten Werte, nicht die Datenbank.
   ```powershell
   python manage.py makemigrations builder -n feldtyp_telefon
   ```

3. **Eingabe und Prüfung** in `builder/kern/forms.py`, Funktion `_form_field`. Diese eine Stelle
   prüft Werte für Formular, **API, MCP und Skripte** (alle laufen über `RecordForm`).
   ```python
   if t == Field.PHONE:
       from django.core.validators import RegexValidator

       return forms.CharField(max_length=40, widget=forms.TextInput(attrs={"type": "tel"}),
                              validators=[RegexValidator(r"^\+?[0-9 ()/-]{3,40}$",
                                                         _("Bitte eine Telefonnummer eingeben."))],
                              **kw)
   ```
   Ohne eigenen Zweig wird das Feld ein einfaches Textfeld (bis 500 Zeichen).

4. **Anzeige** in `builder/bausteine/blocks.py`:
   - `display_value`: wie der Wert in Listen und Karten aussieht (Standard: der Text selbst).
   - `rich_value`: Detailansicht, falls es dort anders aussehen soll (z. B. Foto als Bild).
   - `link_target`: falls der Wert klickbar sein soll.

5. **Filtern und Suchen** in `builder/bausteine/blocks.py`, Funktion `filtered`: Textartige Typen
   in die Liste für „enthält“ aufnehmen, sonst wird nur genau verglichen.
   ```python
   elif f.type in (Field.TEXT, Field.LONGTEXT, Field.HTML, Field.EMAIL, Field.URL, Field.PERSON, Field.PHONE):
   ```
   Feste Bedingungen von Bausteinen („Status = Offen“) stehen in `builder/bausteine/conditions.py`;
   dort nur etwas tun, wenn der Typ wie Zahl, Datum oder Ja/Nein verglichen werden soll.

6. **Textform** (`.baukasten`-Dateien) in `builder/appformat/dsl/syntax.py`: deutscher Name.
   ```python
   "verweis": "reference", "foto": "photo", "person": "person", "checkliste": "checklist", "telefon": "phone",
   ```

7. **API-Beschreibung** in `builder/schnittstellen/openapi.py`, `TYPE_SCHEMAS` (gilt auch für MCP):
   ```python
   Field.PHONE: {"type": "string", "maxLength": 40, "example": "+49 7171 123-0"},
   ```

8. **CSV-Import** (optional) in `builder/laufzeit/csv_import.py`, `_CONVERTERS`: nur nötig, wenn
   der Text aus der Datei umgewandelt oder geprüft werden muss. Sonst wird er übernommen.

9. **Übersetzen:** `python manage.py uebersetzungen ergaenzen`, englische Texte in
   `builder/locale/en/LC_MESSAGES/django.po` eintragen, `… kompilieren`, `… pruefen`.

10. **Testen.** `builder/tests/test_feldtypen.py` prüft schon, dass Schritt 6 und 7 nicht fehlen.
    Ergänze dort einen Test für Eingabe und Prüfung:
    ```python
    class TelefonTests(TestCase):          # TestCase aus .base
        def test_form_checks_number(self):
            app = App.objects.create(name="Probe", slug="probe")
            entity = app.entities.create(name="Kontakte", slug="kontakte")
            entity.fields.create(label="Telefon", key="telefon", type=Field.PHONE)
            self.assertTrue(RecordForm(entity, {"telefon": "+49 7171 123-0"}).is_valid())
            self.assertFalse(RecordForm(entity, {"telefon": "abc"}).is_valid())
    ```

11. **Doku von Hand** (das prüft kein Test!):
    - `docs/HANDBUCH.md` und `docs/HANDBOOK.en.md`: Tabelle „Feldtyp | Eingabe | Hinweis“ im Abschnitt „Tabellen und Felder“,
    - `docs/TECHNISCHE_DOKUMENTATION.md`, Abschnitt „Feldtypen“,
    - `CHANGELOG.md` unter „## Unveröffentlicht“ („Für Nutzer“ und „Neu“).

12. Alle Prüfungen aus [„Vor jedem Pull Request“](README.md#vor-jedem-pull-request-für-alle-anleitungen-gleich), dann Pull Request.

## Prüfen, ob es geklappt hat

Im Browser: Tabelle mit dem neuen Feld anlegen, Eintrag speichern (gültig und ungültig), in einer
Liste ansehen, über die Filterleiste suchen. Dann im Designer „Herunterladen“ und in der
`.baukasten`-Datei nachsehen, dass `telefon` dort steht und nicht `phone`.

## Typische Fehler

| Was du siehst | Ursache | Lösung |
|---|---|---|
| `test_feldtypen` schlägt fehl | Schritt 6 oder 7 vergessen | Eintrag ergänzen |
| Alle Tests grün, aber die Textform schreibt `phone` | ohne den Test aus Schritt 10 merkt das niemand | Schritt 6 |
| Suche in der Filterleiste findet Teilwörter nicht | Typ fehlt in der Liste in `filtered` | Schritt 5 |
| Migration schlägt fehl: „value too long“ | Schlüssel länger als 12 Zeichen | kürzeren Schlüssel |
| `makemigrations --check` in der CI rot | Migration vergessen | Schritt 2, Datei mit committen |

**Beim Ausrollen** kennen alte Pods den neuen Typ noch nicht. Das ist harmlos: Sie zeigen das
Feld als einfachen Text. Einen Feldtyp aber **nie entfernen oder umbenennen**, solange
Tabellen ihn nutzen; gespeicherte Apps und Versionen verweisen auf den Schlüssel.
