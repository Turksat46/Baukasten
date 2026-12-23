"""Textform für Apps (builder/appformat/dsl): Roundtrip, Fehlermeldungen, Anbindung an Designer, MCP und manage.py."""
import copy
import io
import json
import tempfile
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.urls import reverse

from ..appformat import ai_designer, dsl, versions
from ..models import App, DesignerToken
from ..scripting import triggers
from .base import TestCase

WERK = Path(settings.BASE_DIR) / "beispiele" / "werk"

HANDGESCHRIEBEN = """\
format: baukasten-app/2

# Kommentarzeilen beginnen mit #
app "Urlaubsanträge"
  symbol: 🏖️
  beschreibung: Anträge stellen, genehmigen, Resturlaub sehen

tabelle mitarbeitende "Mitarbeitende"
  name text "Name" pflicht
  anspruch zahl "Urlaubsanspruch (Tage)"

tabelle antraege "Anträge"
  person verweis -> mitarbeitende "Person" pflicht
  art auswahl "Art" [Urlaub, Gleitzeit, Sonderurlaub] pflicht
  von datum "Von"
  bis datum "Bis"
  tage zahl "Tage" nicht-im-formular formel="bis - von + 1"
  status auswahl "Status" [Offen, Genehmigt, Abgelehnt]

seite start "Übersicht"
  heading 12
    text: Urlaubsanträge
    level: "1"
  stat 4
    label: Offene Anträge
    entity: antraege
    where: |
      status = Offen
  table 8
    entity: antraege

seite antrag "Antrag stellen"
  form
    entity: antraege
    submit_label: Antrag senden

skript tage-pruefen "Tage prüfen"
  auslöser: speichern
  tabelle: antraege
  code: |
    for r in app.table("antraege").filter(status="Offen"):
        if (r["tage"] or 0) > 30:
            message("Mehr als 30 Tage beantragt.")
"""


def _without_ids(snapshot):
    data = copy.deepcopy(snapshot)
    for page in data.get("pages") or []:
        for block in page.get("layout") or []:
            block.pop("id", None)
    return data


class RoundtripTests(TestCase):
    """Stand → Text → Stand muss genau gleich sein, für alle Werks-Apps aus dem Produkttest."""

    def setUp(self):
        self.user = User.objects.create_user("designer", password="x", is_staff=True)

    def _app_from_werk(self, path):
        definition = json.loads(path.read_text(encoding="utf-8"))
        snapshot, _warnings = ai_designer.normalize(definition)
        return versions.import_app(snapshot, self.user)

    def test_all_werk_apps_roundtrip(self):
        # Über den Lader: Einige Apps verweisen auf Tabellen anderer Werks-Apps, die dafür freigegeben sein müssen.
        with mock.patch.object(triggers, "on_save"):
            call_command("beispiel_werk", verbosity=0)
        apps = App.objects.filter(slug__startswith="gmd-").order_by("slug")
        self.assertEqual([a.slug for a in apps], sorted(p.stem for p in WERK.glob("gmd-*.json")))
        for app in apps:
            with self.subTest(app=app.slug):
                snapshot = versions.snapshot(app)
                with_ids = dsl.dump(snapshot, ids=True)
                self.assertEqual(dsl.parse(with_ids), snapshot)  # verlustfrei
                text = dsl.dump(snapshot)
                self.assertNotIn("id=", text)
                self.assertEqual(dsl.parse(text), _without_ids(snapshot))
                self.assertEqual(dsl.dump(dsl.parse(text)), text)  # kanonisch: gleicher Stand, gleicher Text
                self.assertLess(len(text), len(json.dumps(snapshot, ensure_ascii=False, indent=1)))

    def test_text_import_gives_same_app_and_no_diff(self):
        app = self._app_from_werk(WERK / "gmd-sfm.json")
        before = versions.snapshot(app)
        copy_of = versions.import_app(dsl.parse(dsl.dump(before)), self.user)
        after = versions.snapshot(copy_of)
        self.assertEqual(_without_ids(after), _without_ids(before))
        # Einspielen in dieselbe App vergibt neue Baustein-IDs; das zählt nicht als Änderung
        versions.apply(app, dsl.parse(dsl.dump(before)))
        self.assertNotEqual(versions.snapshot(app)["pages"][0]["layout"][0]["id"],
                            before["pages"][0]["layout"][0]["id"])
        self.assertEqual(versions.diff(versions.snapshot(app), before), [])

    def test_edge_cases_survive(self):
        snapshot = {
            "format": versions.FORMAT, "baukasten_version": "1.4.0",
            "app": {"name": 'Sonder"zeichen', "description": "  führende Leerzeichen", "icon": "📦",
                    "translations": {"en": {"name": "Special"}}, "kind": "automation", "groups": ["Werk, Nord"]},
            "entities": [{
                "slug": "t", "name": "T", "allow_create": False, "allow_edit": True, "allow_delete": False,
                "api_enabled": True, "read_groups": ["Lesen, mit Komma"], "write_groups": ["Schreiben"],
                "fields": [
                    {"key": "a", "label": "ja", "type": "choice", "required": False,
                     "choices": "x\n\n y \n[z]\n12\nja", "reference": None, "show_in_list": False,
                     "show_in_form": True, "formula": "", "default": "", "order": 7},
                    {"key": "b", "label": "B", "type": "text", "required": True, "choices": "Rest",
                     "reference": None, "show_in_list": True, "show_in_form": True, "formula": "", "default": "", "order": 2},
                ]}],
            "pages": [{"slug": "p", "title": "P", "show_in_nav": False, "public": True, "display": "standard", "order": 3, "groups": ["G"], "owner_only": False,
                       "layout": [
                           {"id": "b1", "type": "x-plugin", "width": 6, "name": "n", "refresh": 30,
                            "props": {"zahl": 3, "komma": 2.5, "leer": "", "nichts": None, "liste": [1, "a"],
                                      "objekt": {"k": [True]}, "zahltext": "42", "jatext": "nein",
                                      "mehr": "a\nb", "ohne_ende": "a\n", "viele": "a\n\n", "einr": "  a\nb\n",
                                      "seltsamer schlüssel": 1, "json": "j", "rohr": "| x", "texte": ["a", "b"]}},
                           {"id": "b2", "type": "heading", "props": {}},
                       ]}],
            "scripts": [{"slug": "s", "name": "S", "language": "python", "trigger": "daily", "page": None,
                         "entity": "t", "interval_minutes": 15, "enabled": False,
                         "code": "def f():\n    return 1\n\n\nprint(f())\n", "daily_time": "06:00",
                         "weekdays_only": True, "timeout_minutes": 5}],
            "queries": [{"slug": "q", "name": "Q", "source": "lager", "sql": "SELECT 1\nFROM x",
                         "cache_seconds": 60, "sync_entity": "t", "key_column": "id", "sync_interval": 15}],
        }
        text = dsl.dump(snapshot, ids=True)
        self.assertEqual(dsl.parse(text), snapshot, text)
        self.assertIn("  code: |\n    def f():\n        return 1\n\n\n    print(f())\n", text)
        self.assertIn("art: automatisierung", text)

    def test_handwritten_text_is_a_valid_app(self):
        data = dsl.parse(HANDGESCHRIEBEN)
        snapshot, warnings = ai_designer.normalize(data)
        self.assertEqual(warnings, [])
        app = versions.import_app(snapshot, self.user)
        antraege = app.entities.get(slug="antraege")
        self.assertEqual(antraege.fields.get(key="person").reference.slug, "mitarbeitende")
        self.assertEqual(antraege.fields.get(key="art").choice_list(), ["Urlaub", "Gleitzeit", "Sonderurlaub"])
        self.assertEqual(antraege.fields.get(key="tage").formula, "bis - von + 1")
        stat = app.pages.get(slug="start").layout[1]
        self.assertEqual((stat["type"], stat["width"], stat["props"]["where"]), ("stat", 4, "status = Offen\n"))
        self.assertEqual(app.pages.get(slug="antrag").layout[0]["width"], 12)  # Standardbreite
        self.assertEqual(app.scripts.get().trigger, "save")
        self.assertTrue(app.scripts.get().code.startswith('for r in app.table("antraege")'))
        self.assertIn('\n    if (r["tage"] or 0) > 30:\n', app.scripts.get().code)

    def test_ascii_spellings_and_english_types(self):
        text = ('app "A"\ntabelle t "T"\n  loeschen: nein\n  x number "X"\n  y choice "Y" [a]\n'
                'skript s\n  ausloeser: taeglich\n  uhrzeit: 07:30\n')
        data = dsl.parse(text)
        self.assertFalse(data["entities"][0]["allow_delete"])
        self.assertEqual([f["type"] for f in data["entities"][0]["fields"]], ["number", "choice"])
        self.assertEqual((data["scripts"][0]["trigger"], data["scripts"][0]["daily_time"]), ("daily", "07:30"))

    def test_json_files_still_load(self):
        snapshot = dsl.parse(HANDGESCHRIEBEN)
        self.assertEqual(dsl.load(json.dumps(snapshot)), snapshot)
        self.assertEqual(dsl.load(HANDGESCHRIEBEN), snapshot)


class ErrorTests(TestCase):
    """Fehler nennen Zeile und Spalte und sagen, was stattdessen geht; alle auf einmal."""

    def errors(self, text):
        with self.assertRaises(dsl.DslError) as ctx:
            dsl.parse(text)
        return ctx.exception

    def test_messages_with_line_and_column(self):
        exc = self.errors('app "A"\n'
                          'tabelle t "T"\n'
                          '  x zeichen "X"\n'                      # 3: unbekannter Feldtyp
                          '  y verweis -> fehlt "Y"\n'             # 4: Zieltabelle fehlt
                          '  x text "doppelt"\n'                   # 5: doppelter Key
                          'seite s "S\n'                           # 6: Zeichenkette offen
                          'tabele u\n'                             # 7: Tippfehler im Schlüsselwort
                          'seite p "P"\n'
                          '  heading 5x\n'                         # 9: Breite
                          '   text: falsch eingerückt\n'           # 10: passt nicht
                          'skript k\n'
                          '  auslöser: irgendwann\n'               # 12: unbekannter Auslöser
                          '  farbe: rot\n')                        # 13: unbekannte Einstellung
        lines = [line for line, _col, _msg in exc.errors]
        self.assertEqual(lines, [3, 4, 5, 6, 7, 9, 12, 13])
        text = "\n".join(exc.messages())
        self.assertIn("Zeile 3, Spalte 5: Den Feldtyp „zeichen“ gibt es nicht. Möglich: text, langtext", text)
        self.assertIn("Zeile 4, Spalte 16: Eine Tabelle „fehlt“ gibt es im Text nicht. Vorhanden: t.", text)
        self.assertIn("Zeile 5", text)
        self.assertIn("„tabele“", text)
        self.assertIn("Möglich: seite, button, speichern", text)
        self.assertIn("„farbe“ gibt es bei skript nicht", text)

    def test_indentation_and_tabs(self):
        exc = self.errors('app "A"\n  symbol: x\n    beschreibung: y\n\tz\n  zu_tief\n')
        text = "\n".join(exc.messages())
        self.assertIn("Zeile 3", text)
        self.assertIn("Tabulator", text)

    def test_missing_app_and_wrong_format(self):
        text = "\n".join(self.errors("format: baukasten-app/1\n").messages())
        self.assertIn("baukasten-app/2", text)
        self.assertIn("Es fehlt die Zeile „app", text)

    def test_limits(self):
        exc = self.errors("x" * (dsl.parser.MAX_CHARS + 1))
        self.assertIn("zu lang", exc.messages()[0])
        exc = self.errors('app "A"\n' + "tabelle t\n" * 200)
        self.assertEqual(len(exc.errors), dsl.parser.MAX_ERRORS)
        exc = self.errors('app "A"\nseite s\n  x\n    y: json ' + "[" * 200000 + "]" * 200000 + "\n")
        self.assertTrue(exc.errors)


class IntegrationTests(TestCase):
    """Designer (Import, Version herunterladen und einspielen), MCP und manage.py textform."""

    def setUp(self):
        self.designer = User.objects.create_user("designer", password="x", is_staff=True)
        self.client.force_login(self.designer)

    def test_designer_import_download_and_upload(self):
        upload = SimpleUploadedFile("urlaub.baukasten", HANDGESCHRIEBEN.encode("utf-8"), content_type="text/plain")
        self.client.post(reverse("designer_app_import"), {"file": upload})
        app = App.objects.get(name="Urlaubsanträge")
        self.assertEqual(app.entities.count(), 2)
        version = versions.create_version(app, self.designer, "Test")
        response = self.client.get(reverse("designer_version_download", args=[app.slug, version.pk]) + "?als=text")
        self.assertEqual(response["Content-Type"], "text/plain; charset=utf-8")
        self.assertIn(".baukasten", response["Content-Disposition"])
        text = response.content.decode("utf-8")
        self.assertIn('art auswahl "Art" [Urlaub, Gleitzeit, Sonderurlaub] pflicht', text)
        changed = text.replace("[Urlaub, Gleitzeit, Sonderurlaub]", "[Urlaub, Gleitzeit, Sonderurlaub, Elternzeit]")
        upload = SimpleUploadedFile("urlaub.baukasten", changed.encode("utf-8"))
        self.client.post(reverse("designer_version_upload", args=[app.slug]), {"file": upload})
        self.assertIn("Elternzeit", app.entities.get(slug="antraege").fields.get(key="art").choice_list())
        # Kaputter Text: Meldung mit Zeile, nichts geändert
        upload = SimpleUploadedFile("kaputt.baukasten", b'app "A"\ntabelle t\n  x zeichen\n')
        response = self.client.post(reverse("designer_app_import"), {"file": upload}, follow=True)
        self.assertContains(response, "Zeile 3")
        self.assertFalse(App.objects.filter(name="A").exists())

    def test_mcp_accepts_and_returns_text(self):
        _obj, key = DesignerToken.issue(self.designer, "Claude")

        def call(name, arguments):
            body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
            result = self.client.post(reverse("mcp_designer"), json.dumps(body), content_type="application/json",
                                      HTTP_AUTHORIZATION=f"Bearer {key}").json()["result"]
            text = result["content"][0]["text"]
            return result.get("isError"), (text if result.get("isError") else json.loads(text))

        error, guide = call("guide", {})
        self.assertFalse(error)
        example = guide["text_syntax"]["example"]
        self.assertEqual(call("validate_app", {"text": example})[1]["valid"], True)
        error, result = call("validate_app", {"text": 'app "A"\ntabelle t\n  x zeichen\n'})
        self.assertIn("text: Zeile 3", result["errors"][0])
        error, created = call("create_app", {"text": HANDGESCHRIEBEN})
        self.assertFalse(error, created)
        slug = created["app"]["slug"]
        self.assertFalse(App.objects.get(slug=slug).scripts.get().enabled)  # wie bei JSON: Skripte aus
        error, current = call("get_app", {"app": slug, "as_text": True})
        self.assertIn("tabelle antraege", current["text"])
        error, updated = call("update_app", {"app": slug, "text": current["text"].replace('"Von"', '"Ab"')})
        self.assertFalse(error, updated)
        self.assertEqual(App.objects.get(slug=slug).entities.get(slug="antraege").fields.get(key="von").label, "Ab")
        error, message = call("create_app", {"text": "x", "definition": {"name": "B"}})
        self.assertIn("nicht beides", message)

    def test_management_command(self):
        folder = Path(tempfile.mkdtemp())
        source = folder / "urlaub.baukasten"
        source.write_text(HANDGESCHRIEBEN, encoding="utf-8")
        out = io.StringIO()
        call_command("textform", "pruefen", str(source), stdout=out)
        self.assertIn("In Ordnung: „Urlaubsanträge“, 2 Tabellen, 2 Seiten, 1 Skripte.", out.getvalue())
        call_command("textform", "einspielen", str(source), stdout=io.StringIO())
        app = App.objects.get(name="Urlaubsanträge")
        target = folder / "export.baukasten"
        call_command("textform", "export", app.slug, "-o", str(target), stdout=io.StringIO())
        self.assertIn("antraege", [e["slug"] for e in dsl.parse(target.read_text(encoding="utf-8"))["entities"]])
        json_file = folder / "urlaub.json"
        call_command("textform", "umwandeln", str(target), "-o", str(json_file), stdout=io.StringIO())
        back = folder / "zurueck.baukasten"
        call_command("textform", "umwandeln", str(json_file), "-o", str(back), stdout=io.StringIO())
        self.assertEqual(back.read_text(encoding="utf-8"), target.read_text(encoding="utf-8"))
        call_command("textform", "pruefen", str(WERK / "gmd-5s.json"), stdout=io.StringIO())  # KI-Format geht auch
        source.write_text('app "A"\ntabele t\n', encoding="utf-8")
        with self.assertRaisesMessage(CommandError, "Zeile 2"):
            call_command("textform", "pruefen", str(source))
