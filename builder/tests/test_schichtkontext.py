"""Schichtmodell, Vorbelegung neuer Formulare und Bedingungen mit Schicht, Platz und Adress-Parametern."""
from datetime import date, datetime, timedelta
from datetime import timezone as dt_timezone
from unittest import mock
from zoneinfo import ZoneInfo

from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse

from .base import TestCase
from ..appformat import ai_designer, dsl, versions
from ..bausteine import conditions
from ..bausteine.blocks import make_block
from ..kern import kontext, platform, schicht
from ..kern.forms import FieldForm
from ..models import App, AuditEntry, Entity, Field, PlatformSettings, Record
from ..scripting import python as python_scripts
from ..testing import render_baustein, request_for

BERLIN = ZoneInfo("Europe/Berlin")


def ort(*args, **kw):
    return datetime(*args, tzinfo=BERLIN, **kw)


def um(*args, **kw):
    """Uhr anhalten (django.utils.timezone.now)."""
    return mock.patch("django.utils.timezone.now", return_value=ort(*args, **kw).astimezone(dt_timezone.utc))


def platz(request, linie="", station=""):
    """Cookie des Browsers wie nach „Für dieses Gerät merken“."""
    from django.http import HttpResponse

    response = HttpResponse()
    kontext.merke_arbeitsplatz(response, linie, station)
    request.COOKIES[kontext.COOKIE] = response.cookies[kontext.COOKIE].value
    return request


class ShiftModelTests(TestCase):
    def test_standard_and_boundaries(self):
        for stunde, name in ((6, "Früh"), (13, "Früh"), (14, "Spät"), (21, "Spät"), (22, "Nacht")):
            jetzt = schicht.aktuelle(ort(2026, 12, 23, stunde))
            self.assertEqual((jetzt.name, jetzt.datum), (name, date(2026, 12, 23)), stunde)

    def test_night_shift_belongs_to_the_day_it_starts(self):
        nacht = schicht.aktuelle(ort(2026, 12, 23, 2))
        self.assertEqual((nacht.name, nacht.datum), ("Nacht", date(2026, 12, 22)))
        self.assertEqual(nacht.beginn, ort(2026, 12, 22, 22))
        self.assertEqual(nacht.ende, ort(2026, 12, 23, 6))
        self.assertEqual(schicht.aktuelle(ort(2026, 12, 23, 0)).datum, date(2026, 12, 22))
        self.assertEqual(schicht.aktuelle(ort(2027, 1, 1, 0, 30)).datum, date(2026, 12, 31))

    def test_previous(self):
        davor = schicht.vorige(ort(2026, 12, 23, 7))
        self.assertEqual((davor.name, davor.datum), ("Nacht", date(2026, 12, 22)))
        davor = schicht.vorige(ort(2026, 12, 23, 2))
        self.assertEqual((davor.name, davor.datum), ("Spät", date(2026, 12, 22)))

    def test_daylight_saving(self):
        kurz = schicht.aktuelle(ort(2026, 3, 29, 1))  # Nacht auf Sommerzeit
        self.assertEqual(kurz.ende - kurz.beginn, timedelta(hours=7))
        self.assertEqual(kurz.ende.isoformat(), "2026-03-29T06:00:00+02:00")
        self.assertEqual(kurz.beginn.isoformat(), "2026-03-28T22:00:00+01:00")
        lang = schicht.aktuelle(ort(2026, 10, 25, 5, 59))
        self.assertEqual(lang.name, "Nacht")
        self.assertEqual(lang.ende - lang.beginn, timedelta(hours=9))
        self.assertEqual(schicht.aktuelle(ort(2026, 10, 25, 6)).name, "Früh")

    @override_settings(BAUKASTEN_SHIFTS="A=22:00-02:30\nB=02:30-06:00")
    def test_boundary_inside_the_repeated_and_the_missing_hour(self):
        # 25.10.: 02:30 gibt es zweimal, die erste zählt; danach läuft lückenlos B
        utc = dt_timezone.utc
        self.assertEqual(schicht.aktuelle(datetime(2026, 10, 25, 0, 29, tzinfo=utc)).name, "A")
        self.assertEqual(schicht.aktuelle(datetime(2026, 10, 25, 0, 31, tzinfo=utc)).name, "B")
        self.assertEqual(schicht.aktuelle(datetime(2026, 10, 25, 1, 10, tzinfo=utc)).name, "B")
        for minuten in range(0, 8 * 60, 7):  # 29.03.: 02:30 gibt es nicht; keine Lücke, keine Doppelung
            jetzt = datetime(2026, 3, 28, 21, 0, tzinfo=utc) + timedelta(minutes=minuten)
            if jetzt < datetime(2026, 3, 29, 4, 0, tzinfo=utc):
                self.assertIsNotNone(schicht.aktuelle(jetzt), jetzt)

    @override_settings(BAUKASTEN_SHIFTS="Früh=06:00-14:00")
    def test_gap(self):
        self.assertIsNone(schicht.aktuelle(ort(2026, 12, 23, 14)))
        self.assertEqual(schicht.vorige(ort(2026, 12, 23, 15)).datum, date(2026, 12, 23))
        self.assertEqual(schicht.vorige(ort(2026, 12, 23, 5)).datum, date(2026, 12, 22))
        self.assertEqual(schicht.vorige(ort(2026, 12, 23, 7)).datum, date(2026, 12, 22))
        self.assertEqual(schicht.schichttag(ort(2026, 12, 23, 5)), date(2026, 12, 22))

    def test_validation(self):
        for gut in ("Früh=06:00-14:00", "A=0:00-24:00", "A=06:00–18:00\n\nB=18:00-06:00", "A=22:00-06:00;B=6:00-22:00"):
            schicht.pruefen(gut)
        for schlecht in ("Früh", "=06:00-14:00", "A=25:00-26:00", "A=24:00-06:00", "A=06:60-14:00", "A=06:00-06:00",
                         "A=06:00-14:00\nB=13:00-20:00", "A=22:00-06:00\nB=05:00-12:00",
                         "A=06:00-14:00\na=14:00-22:00", "A=6-14", "A" * 41 + "=06:00-14:00"):
            with self.assertRaises(ValidationError, msg=schlecht):
                schicht.pruefen(schlecht)

    def test_broken_environment_falls_back(self):
        with override_settings(BAUKASTEN_SHIFTS="Unsinn"), self.assertLogs("builder.kern.schicht", "WARNING"):
            self.assertEqual(schicht.aktuelle(ort(2026, 12, 23, 7)).name, "Früh")

    def test_admin_validates_and_overrides(self):
        self.client.force_login(User.objects.create_superuser("chef", password="x"))
        PlatformSettings.objects.create()
        url = reverse("admin:builder_platformsettings_change", args=[1])
        self.assertContains(self.client.get(url), "Früh=06:00-14:00")
        response = self.client.post(url, {"shifts": "A=06:00-14:00\nB=13:00-20:00"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "überschneiden sich")
        self.assertEqual(self.client.post(url, {"shifts": "Tag=06:00-18:00"}).status_code, 302)
        platform.forget()
        self.assertEqual(schicht.aktuelle(ort(2026, 12, 23, 7)).name, "Tag")
        self.assertTrue(AuditEntry.objects.filter(target_type="settings").exists())


class KontextBase(TestCase):
    def setUp(self):
        self.app = App.objects.create(name="Linie", slug="linie", published=True)
        self.linien = Entity.objects.create(app=self.app, name="Linien", slug="linien")
        Field.objects.create(entity=self.linien, label="Name", key="name")
        self.l1 = Record.objects.create(entity=self.linien, data={"name": "Härterei 1"})
        self.l2 = Record.objects.create(entity=self.linien, data={"name": "Montage 2"})
        self.meldungen = Entity.objects.create(app=self.app, name="Meldungen", slug="meldungen")
        self.felder = {}
        for key, typ, extra in (("titel", Field.TEXT, {}), ("linie", Field.REFERENCE, {"reference": self.linien}),
                                ("datum", Field.DATE, {}), ("schicht", Field.CHOICE, {"choices": "Früh\nSpät\nNacht"}),
                                ("code", Field.TEXT, {}), ("menge", Field.NUMBER, {}), ("melder", Field.PERSON, {}),
                                ("ok", Field.BOOL, {}), ("stunde", Field.TEXT, {})):
            self.felder[key] = Field.objects.create(entity=self.meldungen, label=key.capitalize(), key=key, type=typ, **extra)
        self.user = User.objects.create_user("werker", password="x")
        self.client.force_login(self.user)

    def default(self, **werte):
        for key, wert in werte.items():
            Field.objects.filter(pk=self.felder[key].pk).update(default=wert)


class DefaultTests(KontextBase):
    def werte(self, params=None, user=None, **ort_):
        request = request_for(user or self.user, "/", params)
        if ort_:
            platz(request, **ort_)
        return kontext.vorbelegung(request, self.meldungen)

    def test_words(self):
        self.default(linie="meine-linie", datum="schichttag", schicht="aktuelle-schicht", stunde="aktuelle-stunde",
                     melder="ich", titel="Meldung", menge="5", ok="nein")
        with um(2026, 12, 23, 2, 40):
            self.assertEqual(self.werte(linie="härterei 1"), {
                "linie": self.l1.pk, "datum": "2026-12-22", "schicht": "Nacht", "stunde": "02:00",
                "melder": "werker", "titel": "Meldung", "menge": 5, "ok": False})
        self.default(datum="heute")
        with um(2026, 12, 23, 0, 10):
            self.assertEqual(self.werte()["datum"], "2026-12-23")

    def test_missing_context_leaves_field_empty(self):
        self.default(linie="meine-linie", melder="ich", schicht="aktuelle-schicht")
        with override_settings(BAUKASTEN_SHIFTS="Früh=06:00-14:00"), um(2026, 12, 23, 20):
            self.assertEqual(self.werte(user=AnonymousUser()), {})
        self.assertNotIn("linie", self.werte(linie="Gibt es nicht"))
        Record.objects.create(entity=self.linien, data={"name": "Montage 2"})  # nicht eindeutig
        self.assertNotIn("linie", self.werte(linie="Montage 2"))

    def test_choice_only_if_allowed(self):
        Field.objects.filter(pk=self.felder["schicht"].pk).update(choices="Tag\nNacht")
        self.default(schicht="aktuelle-schicht")
        with um(2026, 12, 23, 8):
            self.assertNotIn("schicht", self.werte())
        with um(2026, 12, 23, 23):
            self.assertEqual(self.werte()["schicht"], "Nacht")

    def test_address_wins_and_knows_the_words(self):
        self.default(linie="meine-linie", datum="heute", titel="Meldung")
        werte = self.werte({"linie": str(self.l2.pk), "datum": "2026-01-02", "titel": ""}, linie="Härterei 1")
        self.assertEqual(werte, {"linie": self.l2.pk, "datum": "2026-01-02"})
        with um(2026, 12, 23, 1):
            werte = self.werte({"linie": "Montage 2", "datum": "schichttag", "melder": "ich"})
        self.assertEqual(werte, {"linie": self.l2.pk, "datum": "2026-12-22", "melder": "werker", "titel": "Meldung"})

    def test_reference_number_of_another_table_is_ignored(self):
        fremd = Record.objects.create(entity=self.meldungen, data={"titel": "x"})
        self.assertNotIn("linie", self.werte({"linie": str(fremd.pk)}))

    def test_applies_to_new_form_and_form_block_but_not_to_edit_or_api(self):
        self.default(titel="Vorschlag")
        neu = self.client.get(reverse("record_create", args=["linie", "meldungen"]))
        self.assertContains(neu, 'value="Vorschlag"')
        self.assertContains(self.client.get(reverse("record_create", args=["linie", "meldungen"]) + "?titel=Adresse"),
                            'value="Adresse"')
        self.assertIn('value="Vorschlag"', render_baustein(self.app, "form", user=self.user, entity="meldungen"))
        record = Record.objects.create(entity=self.meldungen, data={"titel": ""})
        self.assertNotContains(self.client.get(reverse("record_edit", args=["linie", "meldungen", record.pk])), "Vorschlag")
        from ..scripting.ops import TableOps

        angelegt = TableOps(self.app, user=self.user, enforce_flags=True).create(table="meldungen", data={"code": "A"})
        self.assertFalse(angelegt.get("titel"))

    def test_script_values_keep_other_defaults(self):
        from ..bausteine.blocks import render_block

        self.default(titel="Vorschlag")
        block = {**make_block("form", entity="meldungen"), "name": "formular"}
        html = render_block(request_for(self.user), self.app, block, overrides={"formular": {"values": {"code": "XY"}}})
        self.assertIn('value="Vorschlag"', html)
        self.assertIn('value="XY"', html)

    def test_scan_prefill(self):
        with um(2026, 12, 23, 2):
            response = self.client.get(reverse("scan", args=["linie", "meldungen"]), {
                "feld": "code", "code": "T-1", "modus": "new", "vorbelegung": "schicht=aktuelle-schicht; datum=schichttag"})
            form = self.client.get(response["Location"])
        self.assertContains(form, '<option value="Nacht" selected>')
        self.assertContains(form, 'value="2026-12-22"')
        self.assertContains(form, 'value="T-1"')

    def test_field_form_checks(self):
        def fehler(typ, wert, **extra):
            form = FieldForm({"label": "X", "type": typ, "default": wert, **extra}, app=self.app)
            form.is_valid()
            return "default" in form.errors

        for typ, wert, extra in (("text", "ich", {}), ("text", "heute", {}), ("date", "bald", {}), ("number", "viel", {}),
                                 ("decimal", "nan", {}), ("photo", "x", {}), ("choice", "C", {"choices": "A\nB"}),
                                 ("bool", "vielleicht", {})):
            self.assertTrue(fehler(typ, wert, **extra), (typ, wert))
        for typ, wert, extra in (("person", "ich", {}), ("date", "schichttag", {}), ("date", "2026-01-01", {}),
                                 ("choice", "aktuelle-schicht", {"choices": "A\nB"}), ("choice", "a", {"choices": "A\nB"}),
                                 ("decimal", "1,5", {}), ("bool", "ja", {}), ("text", "", {})):
            self.assertFalse(fehler(typ, wert, **extra), (typ, wert))

    def test_designer_shows_help(self):
        self.client.force_login(User.objects.create_superuser("chef", password="x"))
        page = self.client.get(reverse("designer_field", args=["linie", self.felder["titel"].pk]))
        self.assertContains(page, "Was kann ich vorbelegen?")
        self.assertContains(page, 'name="default"')

    def test_snapshot_dsl_and_ai(self):
        self.default(linie="meine-linie", titel='Text mit "Zitat" = und Leerzeichen', menge="5")
        stand = versions.snapshot(self.app)
        text = dsl.dump(stand)
        self.assertIn('vorbelegung="meine-linie"', text)
        felder = {f["key"]: f["default"] for e in dsl.parse(text)["entities"] if e["slug"] == "meldungen" for f in e["fields"]}
        self.assertEqual((felder["linie"], felder["titel"], felder["menge"], felder["code"]),
                         ("meine-linie", 'Text mit "Zitat" = und Leerzeichen', "5", ""))
        self.default(linie="", titel="", menge="")
        versions.apply(self.app, stand)
        self.assertEqual(self.meldungen.fields.get(key="linie").default, "meine-linie")
        export = ai_designer.export(self.app)
        feld = {f["key"]: f for e in export["entities"] for f in e["fields"]}
        self.assertEqual(feld["linie"]["default"], "meine-linie")
        self.assertNotIn("default", feld["code"])
        normal, warnungen = ai_designer.normalize({"name": "X", "entities": [{"name": "T", "fields": [
            {"label": "D", "type": "date", "default": "heute"}, {"label": "E", "type": "date", "default": "irgendwann"}]}]})
        self.assertEqual([f["default"] for f in normal["entities"][0]["fields"]], ["heute", "irgendwann"])
        self.assertTrue(any("fields[1].default" in w for w in warnungen))

    def test_old_snapshot_without_default(self):
        self.default(titel="weg")
        stand = versions.snapshot(self.app)
        for entity in stand["entities"]:
            for feld in entity["fields"]:
                feld.pop("default")
        versions.apply(self.app, stand)
        self.assertEqual(self.meldungen.fields.get(key="titel").default, "")


class ConditionContextTests(KontextBase):
    def setUp(self):
        super().setUp()
        for titel, linie, datum, schicht_, code in (
                ("A", self.l1.pk, "2026-12-22", "Nacht", "T-1"), ("B", str(self.l2.pk), "2026-12-23", "Früh", "T-2"),
                ("C", None, "2026-12-21", "Spät", ""), ("D", self.l1.pk, "2026-12-23", "Früh", "a, T-1")):
            Record.objects.create(entity=self.meldungen, data={
                "titel": titel, "linie": linie, "datum": datum, "schicht": schicht_, "code": code, "menge": len(titel)})

    def titel(self, text, params=None, **ort_):
        request = request_for(self.user, "/", params)
        if ort_:
            platz(request, **ort_)
        parsed = conditions.parse(text, self.meldungen, request)
        return "".join(sorted(conditions.apply(self.meldungen.records.all(), self.meldungen, parsed)
                              .values_list("data__titel", flat=True)))

    def test_all_lines_count_and_too_many_are_an_error(self):
        zeilen = ["Titel != X"] * 12
        self.assertEqual(self.titel("\n".join([*zeilen, "Titel = B"])), "B")  # Zeile 13 zählte früher nicht
        with self.assertRaisesMessage(conditions.ConditionError, "Höchstens 50"):
            self.titel("\n".join(["Titel != X"] * 51))

    def test_shift_words(self):
        with um(2026, 12, 23, 2):
            self.assertEqual(self.titel("Datum >= schichtbeginn"), "ABD")
            self.assertEqual(self.titel("Datum = shiftstart"), "A")
            self.assertEqual(self.titel("Datum = schichtbeginn-1"), "C")
            self.assertEqual(self.titel("Schicht = aktuelle-schicht"), "A")
            self.assertEqual(self.titel("Schicht != current-shift"), "BCD")
        with override_settings(BAUKASTEN_SHIFTS="Früh=06:00-14:00"), um(2026, 12, 23, 20):
            self.assertEqual(self.titel("Datum = schichtbeginn"), "BD")  # Lücke: letzte Schicht
            self.assertEqual(self.titel("Schicht = aktuelle-schicht"), "")
            self.assertEqual(self.titel("Schicht != aktuelle-schicht"), "")

    def test_a_field_named_like_the_date_word_still_wins(self):
        Field.objects.create(entity=self.meldungen, label="Schichtbeginn", key="schichtbeginn", type=Field.DATE)
        (_f, _op, (kind, _rhs)), = conditions.parse("Datum = schichtbeginn", self.meldungen)
        self.assertEqual(kind, "field")

    def test_line(self):
        self.assertEqual(self.titel("Linie = meine-linie", linie="HÄRTEREI 1".title()), "AD")
        self.assertEqual(self.titel("Linie = my-line", linie="Montage 2"), "B")  # als Text gespeicherte Nummer
        self.assertEqual(self.titel("Linie != meine-linie", linie="Montage 2"), "ACD")
        self.assertEqual(self.titel("Linie = meine-linie", linie="Unbekannt"), "")
        self.assertEqual(self.titel("Linie = meine-linie"), "")
        self.assertEqual(self.titel("Linie != meine-linie"), "")
        self.assertEqual(self.titel("Linie = meine-linie, Montage 2"), "B")
        self.assertEqual(self.titel("Linie = Härterei 1"), "AD")
        self.assertEqual(self.titel("Linie enthält montage"), "B")
        self.assertEqual(self.titel(f"Linie = {self.l1.pk}"), "AD")  # wie bisher

    def test_parameter(self):
        self.assertEqual(self.titel("Code = {code}", {"code": "t-1"}), "A")
        self.assertEqual(self.titel("Code = {code}"), "")
        self.assertEqual(self.titel("Code != {code}"), "")
        self.assertEqual(self.titel("Code = {code}", {"code": "  "}), "")
        self.assertEqual(self.titel("Code = T-{nr}", {"nr": "2"}), "B")
        self.assertEqual(self.titel("Code = {a}, {b}", {"b": "T-2"}), "B")
        self.assertEqual(self.titel("Linie = {id}", {"id": str(self.l1.pk)}), "AD")
        self.assertEqual(self.titel("Linie = {code}", {"code": "Montage 2"}), "B")
        self.assertEqual(self.titel("Linie = {code}", {"code": str(self.l1.pk)}), "")  # Code ist nie eine Nummer

    def test_malicious_parameters_are_only_values(self):
        for boese in ("T-1, T-2", "a, T-1x", "T-1\nTitel = A", "!= x", "ist leer", "titel", "Titel", "{code}", "{b}",
                      "aktuelle-schicht", "' OR 1=1 --", "%", "\x00", "*"):
            self.assertEqual(self.titel("Code = {code}", {"code": boese, "b": "T-1"}), "", boese)
        self.assertEqual(self.titel("Code = {code}", {"code": "a, T-1"}), "D")  # Komma gehört zum Wert
        self.assertEqual(self.titel("Schicht = {code}", {"code": "aktuelle-schicht"}), "")
        self.assertEqual(self.titel("Linie = {code}", {"code": "meine-linie"}, linie="Montage 2"), "")
        self.assertEqual(self.titel("Linie = {code}", {"code": "Mon\x00tage"}), "")
        for boese in ("heute", "schichtbeginn", "zzz", "2026-99-99", "datum"):
            self.assertEqual(self.titel("Datum <= {d}", {"d": boese}), "", boese)
            self.assertEqual(self.titel("Datum != {d}", {"d": boese}), "", boese)
        self.assertEqual(self.titel("Datum <= {d}", {"d": "2026-12-22"}), "AC")
        for boese in ("inf", "nan", "viel"):
            self.assertEqual(self.titel("Menge < {m}", {"m": boese}), "", boese)

    def test_without_request_nothing_is_guessed(self):
        parsed = conditions.parse("Code = {code}", self.meldungen)
        self.assertFalse(conditions.matches(parsed, {"code": "{code}"}))
        self.assertFalse(conditions.matches(conditions.parse("Linie = meine-linie", self.meldungen), {"linie": None}))

    def test_block_shows_calm_hint_without_line(self):
        seite = self.app.pages.create(title="Einrichten", slug="einrichten",
                                      layout=[make_block("arbeitsplatz", entity="meldungen", line_field="linie")])
        props = {"entity": "meldungen", "where": "Linie = meine-linie"}
        html = render_baustein(self.app, "table", user=self.user, **props)
        self.assertNotIn("block-error", html)
        self.assertIn("noch keine Linie eingestellt", html)
        self.assertIn(reverse("page", args=["linie", "einrichten"]), html)
        self.assertNotIn("<table", html)
        seite.delete()
        self.assertIn("mit dem Baustein „Arbeitsplatz“", render_baustein(self.app, "table", user=self.user, **props))
        # ein Parameter, der so heißt wie das Wort, löst den Hinweis nicht aus
        html = render_baustein(self.app, "table", user=self.user, entity="meldungen", where="Code = {meine-linie}")
        self.assertNotIn("eingestellt", html)

    def test_page_and_block_refresh_use_the_parameters(self):
        block = make_block("table", entity="meldungen", where="Code = {code}")
        self.app.pages.create(title="Teil", slug="teil", layout=[block])
        for url in (reverse("page", args=["linie", "teil"]), reverse("page_block", args=["linie", "teil", block["id"]])):
            html = self.client.get(url, {"code": "T-2"}).content.decode()
            self.assertIn(">B<", html)
            self.assertNotIn(">A<", html)
            self.assertNotIn(">B<", self.client.get(url).content.decode())

    def test_runtime_passes_the_query(self):
        from pathlib import Path

        js = (Path(__file__).resolve().parents[1] / "static/builder/runtime.js").read_text(encoding="utf-8")
        self.assertIn('replace("BLOCK", el.dataset.block) + window.location.search', js)


class ScriptShiftTests(KontextBase):
    def test_python_script(self):
        with um(2026, 12, 23, 2):
            result = python_scripts.run(
                "print(schicht['name'], schicht['datum'], schicht['beginn'])\nprint(vorige_schicht['name'])", self.app)
        self.assertTrue(result.ok, result.error)
        self.assertEqual(result.log, ["Nacht 2026-12-22 2026-12-22T22:00:00+01:00", "Spät"])

    def test_letzte_schichten(self):
        """Beendete Schichten, neueste zuerst; die erste ist die vorige."""
        with um(2026, 12, 23, 2):
            result = python_scripts.run(
                "print([(s['name'], s['datum'][-2:]) for s in letzte_schichten])\n"
                "print(letzte_schichten[0] == vorige_schicht)", self.app)
        self.assertTrue(result.ok, result.error)
        self.assertEqual(result.log, ["[('Spät', '22'), ('Früh', '22'), ('Nacht', '21'), ('Spät', '21'), ('Früh', '21')]",
                                      "True"])
        with um(2026, 12, 23, 14):  # Punkt 14 Uhr ist Früh beendet
            self.assertEqual([s.name for s in schicht.letzte(anzahl=2)], ["Früh", "Nacht"])

    @override_settings(BAUKASTEN_SHIFTS="Früh=06:00-14:00")
    def test_gap_is_none(self):
        with um(2026, 12, 23, 20):
            result = python_scripts.run("print(schicht is None, vorige_schicht['ende'])", self.app)
        self.assertEqual(result.log, ["True 2026-12-23T14:00:00+01:00"])

    def test_automation(self):
        from ..models import Script, ScriptRun
        from ..scripting import automation

        auto = App.objects.create(name="Auto", slug="auto", kind=App.AUTOMATION)
        script = Script.objects.create(app=auto, name="S", language=Script.PYTHON, trigger=Script.MANUAL,
                                       code="print(schicht['name'], vorige_schicht['name'])")
        zeilen = []
        with um(2026, 12, 23, 7):
            outcome = automation.run(script, {}, automation.Control(), zeilen.append)
        self.assertEqual(outcome.status, ScriptRun.OK, (outcome, zeilen))
        self.assertIn("Früh Nacht", zeilen)

    def test_page_script_knows_the_workplace(self):
        from ..kern import geraete
        from ..models import Device, DevicePage, Page, Script

        def zeigt(client, url, params=None):
            antwort = client.get(url, params or {})
            return antwort.json()["html"] if antwort["Content-Type"].startswith("application/json") else antwort.content.decode()

        self.assertEqual(python_scripts.run("print(platz)", self.app).log, ["{'linie': '', 'station': ''}"])
        seite = Page.objects.create(app=self.app, title="Platz", slug="platz", layout=[{**make_block("heading", text="?"), "name": "kopf"}])
        Script.objects.create(app=self.app, name="Kopf", language=Script.PYTHON, trigger=Script.PAGE, page=seite, enabled=True,
                              code="ui.set('kopf', text='Linie ' + (platz['linie'] or 'fehlt'))")
        self.client.force_login(self.user)
        url = reverse("page", args=[self.app.slug, "platz"])
        self.assertIn("Linie fehlt", zeigt(self.client, url, {"linie": "Erfunden"}))  # die Adresse zählt nicht
        request = platz(request_for(self.user), "L-Browser")
        self.client.cookies[kontext.COOKIE] = request.COOKIES[kontext.COOKIE]
        self.assertIn("Linie L-Browser", zeigt(self.client, url))
        # Tafel: die Linie des Geräts, auch wenn der Browser eine andere gemerkt hat
        geraet = Device.objects.create(name="TV", linie="L-Tafel")
        DevicePage.objects.create(device=geraet, page=seite, order=1)
        self.client.post(reverse("tafel"), {"code": geraete.neuer_code(geraet)})
        self.assertIn("Linie L-Tafel", zeigt(self.client, reverse("tafel_naechste")))
