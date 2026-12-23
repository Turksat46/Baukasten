"""Feldtyp „Checkliste“ (builder/kern/checkliste.py): Prüfpunkte als Teil eines Eintrags."""
import json

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import SimpleTestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from ..appformat import ai_designer, dsl, versions
from ..bausteine import conditions
from ..kern import checkliste
from ..laufzeit.csv_import import run_import
from ..models import ApiKey, App, Entity, Field, Page, Record
from ..scripting import child
from ..scripting.ops import OpsError, TableOps, save_record
from ..testing import render_baustein
from .base import TestCase


def liste(*ergebnisse):
    return [{"punkt": f"P{i}", "ergebnis": e, "bemerkung": "Riss" if e == "nio" else ""} for i, e in enumerate(ergebnisse, 1)]


class RegelTests(SimpleTestCase):
    FAELLE = [([], ""), (None, ""), ("kaputt", ""), (liste("io", "io"), "io"), (liste("io", "entfaellt"), "io"),
              (liste("io", None), "offen"), (liste("nio", None), "nio"), ([1, {"x": 2}], ""), (liste("quatsch"), "offen")]

    def test_status_same_in_app_and_script(self):
        for wert, erwartet in self.FAELLE:
            with self.subTest(wert=wert):
                self.assertEqual(checkliste.status(wert), erwartet)
                self.assertEqual(child.checkliste_status(wert), erwartet)

    def test_script_globals_know_the_rule(self):
        self.assertIs(child._globals({})["checkliste_status"], child.checkliste_status)
        self.assertIs(child._full_globals({})["checkliste_status"], child.checkliste_status)

    def test_spellings(self):
        for text in ("nio", "NIO", "n.i.O.", "n. i. O.", "nok"):
            self.assertEqual(checkliste.schluessel(text), "nio")
        for text in ("io", "i. O.", "OK"):
            self.assertEqual(checkliste.schluessel(text), "io")
        self.assertIsNone(checkliste.schluessel("vielleicht"))

    def test_strict_input(self):
        punkte = ["P1", "P2"]
        for bad in ("kein json", 5, [1], [{"ergebnis": "io"}], [{"punkt": "P9", "ergebnis": "io"}], {"P1": "super"}, {"P1": 1},
                    [{"punkt": "P1", "ergebnis": "io"}] * 2, {"P1": {"ergebnis": "io", "bemerkung": 5}},
                    {"P1": {"ergebnis": "io", "bemerkung": "x" * 501}}, [{"punkt": f"P{i}"} for i in range(201)],
                    {"P1": "nio"}):
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(ValidationError):
                checkliste.bereinige(bad, punkte)

    def test_required_means_all_answered(self):
        with self.assertRaises(ValidationError):
            checkliste.bereinige({"P1": "io"}, ["P1", "P2"], pflicht=True)
        with self.assertRaises(ValidationError):  # keine geltenden Punkte ist kein bestandener Nachweis
            checkliste.bereinige(None, [], pflicht=True)
        self.assertEqual(checkliste.status(checkliste.bereinige({"P1": "io", "P2": "entfällt"}, ["P1", "P2"], pflicht=True)), "io")

    def test_dict_changes_only_named_points(self):
        alt = liste("io", None)
        neu = checkliste.bereinige({"P2": {"ergebnis": "nio", "bemerkung": "Kratzer"}}, ["egal"], alt)
        self.assertEqual([p["ergebnis"] for p in neu], ["io", "nio"])

    def test_text_roundtrip_in_english(self):
        """Export und Import dürfen in der englischen Oberfläche laufen (OK, not OK, n/a, open)."""
        self.assertEqual([checkliste.schluessel(t) for t in ("OK", "not OK", "n/a", "open")],
                         ["io", "nio", "entfaellt", "offen"])

    def test_text_roundtrip(self):
        wert = [{"punkt": "Maß: 5 – 6 mm", "ergebnis": "nio", "bemerkung": "zu – klein"},
                {"punkt": "Maß", "ergebnis": "io", "bemerkung": ""}, {"punkt": "Öl", "ergebnis": None, "bemerkung": ""}]
        punkte = [p["punkt"] for p in wert]
        self.assertEqual(checkliste.bereinige(checkliste.aus_text(checkliste.als_text(wert), punkte), punkte), wert)


class ChecklisteBase(TestCase):
    """Erstteilprüfung: Prüfpunkte aus einer Tabelle, je Station."""

    def setUp(self):
        self.user = User.objects.create_user("werker", password="x")
        self.app = App.objects.create(name="Prüfung", slug="pruefung", published=True)
        self.punkte = Entity.objects.create(app=self.app, name="Prüfpunkte", slug="punkte")
        Field.objects.create(entity=self.punkte, label="Text", key="text", order=1)
        Field.objects.create(entity=self.punkte, label="Station", key="station", order=2)
        for text, station in (("Maß prüfen", "10"), ("Sichtprüfung", ""), ("Drehmoment", "20")):
            Record.objects.create(entity=self.punkte, data={"text": text, "station": station})
        self.entity = Entity.objects.create(app=self.app, name="Prüfungen", slug="pruefungen", api_enabled=True)
        Field.objects.create(entity=self.entity, label="Station", key="station", type=Field.CHOICE, choices="10\n20", order=1)
        self.feld = Field.objects.create(entity=self.entity, label="Prüfung", key="pruefung", type=Field.CHECKLIST,
                                         reference=self.punkte, required=True, order=2)
        self.url = reverse("record_create", args=["pruefung", "pruefungen"])
        self.client.force_login(self.user)

    def daten(self, station, *zeilen):
        data = {"station": station, "pruefung-anzahl": len(zeilen)}
        for i, (punkt, ergebnis, bemerkung) in enumerate(zeilen):
            data.update({f"pruefung-{i}-punkt": punkt, f"pruefung-{i}-bemerkung": bemerkung})
            if ergebnis:
                data[f"pruefung-{i}-ergebnis"] = ergebnis
        return data

    def speichern(self, **werte):
        return save_record(self.entity, {"station": "10", **werte}, user=self.user)


class FormularTests(ChecklisteBase):
    def test_points_follow_prefilled_station(self):
        html = self.client.get(self.url + "?station=10").content.decode()
        self.assertIn("Maß prüfen", html)
        self.assertIn("Sichtprüfung", html)  # ohne Station: gilt überall
        self.assertNotIn("Drehmoment", html)
        self.assertEqual(html.count('type="radio"'), 6)

    def test_save_and_edit(self):
        self.client.post(self.url, self.daten("10", ("Maß prüfen", "io", ""), ("Sichtprüfung", "nio", "Kratzer")))
        record = self.entity.records.get()
        self.assertEqual(record.data["pruefung"], [{"punkt": "Maß prüfen", "ergebnis": "io", "bemerkung": ""},
                                                   {"punkt": "Sichtprüfung", "ergebnis": "nio", "bemerkung": "Kratzer"}])
        # Prüfpunkte ändern sich später: Beim Bearbeiten gelten die gespeicherten.
        self.punkte.records.all().delete()
        url = reverse("record_edit", args=["pruefung", "pruefungen", record.pk])
        self.assertContains(self.client.get(url), "Maß prüfen")
        self.client.post(url, self.daten("10", ("Maß prüfen", "io", ""), ("Sichtprüfung", "io", "")))
        record.refresh_from_db()
        self.assertEqual(checkliste.status(record.data["pruefung"]), "io")

    def test_wrong_station_is_not_saved(self):
        response = self.client.post(self.url, self.daten("20", ("Maß prüfen", "io", ""), ("Sichtprüfung", "io", "")))
        self.assertContains(response, "passen nicht zu den Angaben")
        self.assertContains(response, "Drehmoment")
        self.assertNotContains(response, "Maß prüfen")
        self.assertFalse(self.entity.records.exists())

    def test_missing_answer_and_missing_remark(self):
        response = self.client.post(self.url, self.daten("10", ("Maß prüfen", "io", ""), ("Sichtprüfung", "", "")))
        self.assertContains(response, "Bitte alle Prüfpunkte beantworten")
        response = self.client.post(self.url, self.daten("10", ("Maß prüfen", "nio", ""), ("Sichtprüfung", "io", "")))
        self.assertContains(response, "braucht eine Bemerkung")
        self.assertFalse(self.entity.records.exists())

    def test_forged_point_is_refused(self):
        self.client.post(self.url, self.daten("10", ("Maß prüfen", "io", ""), ("Erfunden", "io", "")))
        self.assertFalse(self.entity.records.exists())

    def test_output_is_escaped(self):
        böse = '<img src=x onerror="a()">'
        self.punkte.records.all().delete()
        Record.objects.create(entity=self.punkte, data={"text": böse})
        self.assertNotIn(böse, self.client.get(self.url).content.decode())
        record = self.speichern(pruefung=[{"punkt": böse, "ergebnis": "nio", "bemerkung": "<script>x</script>"}])
        html = render_baustein(self.app, "detail", user=self.user, params={"id": str(record.pk)}, entity="pruefungen")
        self.assertNotIn("<img src=x", html)
        self.assertNotIn("<script>x", html)
        self.assertIn("&lt;script&gt;", html)

    def test_fixed_points(self):
        Field.objects.filter(pk=self.feld.pk).update(reference=None, choices="Öl\nLuft")
        self.assertEqual(checkliste.punkte(Field.objects.get(pk=self.feld.pk), {}), ["Öl", "Luft"])


class WegeTests(ChecklisteBase):
    VOLL = {"Maß prüfen": "io", "Sichtprüfung": "io"}

    def test_partial_update_leaves_list_alone(self):
        record = self.speichern(pruefung=self.VOLL)
        vorher = record.data["pruefung"]
        self.punkte.records.all().delete()
        TableOps(self.app, user=self.user, enforce_flags=True).update("pruefungen", record.pk, {"station": "20"})
        record.refresh_from_db()
        self.assertEqual(record.data, {"station": "20", "pruefung": vorher})

    def test_api(self):
        _obj, key = ApiKey.issue(self.app, "S", can_write=True)
        auth = {"HTTP_AUTHORIZATION": f"Bearer {key}", "content_type": "application/json"}
        url = "/api/v1/pruefung/pruefungen/"
        response = self.client.post(url, json.dumps({"station": "10", "pruefung": self.VOLL}), **auth)
        self.assertEqual(response.status_code, 201, response.content)
        pk = response.json()["id"]
        self.assertEqual(self.client.post(url, json.dumps({"station": "20", "pruefung": self.VOLL}), **auth).status_code, 400)
        response = self.client.patch(f"{url}{pk}/", json.dumps({"pruefung": {"Maß prüfen": {"ergebnis": "n.i.O.", "bemerkung": "zu groß"}}}), **auth)
        self.assertEqual([p["ergebnis"] for p in response.json()["pruefung"]], ["nio", "io"])
        self.assertEqual(self.client.get(url + "?pruefung=nio", **auth).json()["count"], 1)
        self.assertEqual(self.client.get(url + "?pruefung=io", **auth).json()["count"], 0)

    def test_script_filter(self):
        self.speichern(pruefung=self.VOLL)
        ops = TableOps(self.app)
        self.assertEqual(ops.count("pruefungen", {"pruefung": "io"}), 1)
        self.assertEqual(ops.count("pruefungen", {"pruefung": "nio"}), 0)
        with self.assertRaises(OpsError):
            ops.create("pruefungen", {"station": "10", "pruefung": {"Maß prüfen": "nio"}})

    def test_conditions_and_filter(self):
        gut = self.speichern(pruefung=self.VOLL)
        schlecht = self.speichern(pruefung={"Maß prüfen": {"ergebnis": "nio", "bemerkung": "x"}, "Sichtprüfung": "io"})
        for text, erwartet in (("n. i. O.", schlecht), ("nio", schlecht), ("n.i.O.", schlecht), ("i. O.", gut), ("io", gut)):
            with self.subTest(text=text):
                treffer = [r for r in (gut, schlecht)
                           if conditions.matches([(self.feld, "eq", ("value", [text]))], r.data)]
                self.assertEqual(treffer, [erwartet])
        html = render_baustein(self.app, "table", user=self.user, params={"pruefungen.pruefung": "nio"}, entity="pruefungen")
        self.assertIn("1 von 2 i. O. · 1 n. i. O.", html)
        self.assertNotIn("2 von 2 i. O.", html)

    def test_groups_and_pivot_by_status(self):
        self.speichern(pruefung=self.VOLL)
        for typ, props in (("chart", {"field": "pruefung"}), ("pivot", {"row_field": "pruefung"}), ("filter", {"field": "pruefung"}),
                           ("cards", {})):
            with self.subTest(typ=typ):
                self.assertIn("i. O.", render_baustein(self.app, typ, user=self.user, entity="pruefungen", **props))

    def test_csv(self):
        self.speichern(pruefung={"Maß prüfen": {"ergebnis": "nio", "bemerkung": "zu groß"}, "Sichtprüfung": "io"})
        response = self.client.get(reverse("entity_export", args=["pruefung", "pruefungen"]))
        inhalt = b"".join(response.streaming_content)
        original = self.entity.records.get().data
        url = reverse("entity_import", args=["pruefung", "pruefungen"])
        self.client.post(url, {"step": "upload", "file": SimpleUploadedFile("d.csv", inhalt, content_type="text/csv")})
        kopf = inhalt.decode("utf-8-sig").splitlines()[0].split(";")
        spalten = {f"col_{i}": {"Station": "station", "Prüfung": "pruefung"}.get(k.strip('"'), "") for i, k in enumerate(kopf)}
        self.assertEqual(self.client.post(url, {"step": "import", **spalten}).status_code, 302)
        self.assertEqual([r.data for r in self.entity.records.order_by("id")], [original, original])

    def test_csv_reads_points_once(self):
        def abfragen(anzahl):
            zeilen = [["10", "Maß prüfen: i. O.\nSichtprüfung: i. O."], ["20", "Sichtprüfung: i. O.\nDrehmoment: i. O."]] * anzahl
            entity = Entity.objects.get(pk=self.entity.pk)
            with CaptureQueriesContext(connection) as ctx:
                self.assertEqual(run_import(self.app, entity, zeilen, ["station", "pruefung"], self.user), (2 * anzahl, []))
            return sum(f'FROM "{Record._meta.db_table}"' in q["sql"] or f'FROM "{Field._meta.db_table}"' in q["sql"]
                       for q in ctx.captured_queries)

        self.assertEqual(abfragen(1), abfragen(20))
        falsch = run_import(self.app, self.entity, [["10", "Drehmoment: i. O."]], ["station", "pruefung"], self.user)
        self.assertEqual(falsch[0], 0)

    def test_versions_text_and_ai(self):
        data = versions.snapshot(self.app)
        text = dsl.dump(data)
        self.assertIn('pruefung checkliste "Prüfung" -> punkte', text)
        self.assertEqual(dsl.parse(text)["entities"][1]["fields"], data["entities"][1]["fields"])
        snapshot, _warnings = ai_designer.normalize(ai_designer.export(self.app), app=self.app)
        feld = snapshot["entities"][1]["fields"][1]
        self.assertEqual((feld["type"], feld["reference"]), ("checklist", "punkte"))
        kaputt = ai_designer.export(self.app)
        kaputt["entities"][1]["fields"][1].pop("reference")
        with self.assertRaises(ai_designer.Invalid):
            ai_designer.normalize(kaputt, app=self.app)

    def test_designer_needs_points(self):
        designer = User.objects.create_user("designer", password="x", is_staff=True)
        self.app.created_by = designer
        self.app.save()
        self.client.force_login(designer)
        url = reverse("designer_entity", args=["pruefung", self.entity.pk])
        self.client.post(url, {"kind": "field", "field-label": "Liste", "field-type": "checklist"})
        self.assertFalse(Field.objects.filter(label="Liste").exists())
        self.client.post(url, {"kind": "field", "field-label": "Liste", "field-type": "checklist", "field-choices": "A\nB"})
        self.assertTrue(Field.objects.filter(label="Liste").exists())

    def test_form_block(self):
        Page.objects.create(app=self.app, title="S", slug="s", layout=[])
        html = render_baustein(self.app, "form", user=self.user, entity="pruefungen")
        self.assertIn("pruefliste", html)
