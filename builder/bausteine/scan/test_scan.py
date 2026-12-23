from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from builder.bausteine.blocks import REGISTRY
from builder.models import App, Entity, Field, Record
from builder.testing import render_baustein


class ScanBlockTests(TestCase):
    def setUp(self):
        self.app = App.objects.create(name="Fahrzeuge", slug="fz", published=True)
        self.fahrzeuge = Entity.objects.create(app=self.app, name="Fahrzeuge", slug="fahrzeuge")
        Field.objects.create(entity=self.fahrzeuge, label="Nummer", key="nummer")
        self.checks = Entity.objects.create(app=self.app, name="Checks", slug="checks")
        Field.objects.create(entity=self.checks, label="Fahrzeug", key="fahrzeug", type=Field.REFERENCE,
                             reference=self.fahrzeuge)
        Field.objects.create(entity=self.checks, label="Datum", key="datum", type=Field.DATE)
        self.stp = Record.objects.create(entity=self.fahrzeuge, data={"nummer": "STP-01"})
        Record.objects.create(entity=self.fahrzeuge, data={"nummer": "STP-02"})
        self.page = self.app.pages.create(title="Check", slug="check")
        self.user = User.objects.create_user("fahrer", password="x")
        self.client.force_login(self.user)

    def scan(self, **params):
        return self.client.get(reverse("scan", args=["fz", params.pop("tabelle", "fahrzeuge")]),
                               {"next": "/a/fz/p/check/", **params})

    def test_registered_from_its_folder(self):
        self.assertEqual(REGISTRY["scan"].template, "scan/baustein.html")

    def test_renders_focused_input_for_hand_scanners(self):
        html = render_baustein(self.app, "scan", user=self.user, entity="checks", field="fahrzeug", mode="new",
                               prefill="datum=heute")
        self.assertIn("autofocus", html)
        self.assertIn('name="code"', html)
        self.assertIn('name="vorbelegung" value="datum=heute"', html)
        self.assertIn(reverse("scan", args=["fz", "checks"]), html)

    def test_needs_a_code_field(self):
        html = render_baustein(self.app, "scan", user=self.user, entity="checks", field="datum")
        self.assertIn("braucht ein Feld", html)

    def test_open_finds_record_case_insensitive(self):
        response = self.scan(feld="nummer", code=" stp-01\x1d")
        self.assertRedirects(response, reverse("record_edit", args=["fz", "fahrzeuge", self.stp.pk])
                             + "?next=%2Fa%2Ffz%2Fp%2Fcheck%2F", fetch_redirect_response=False)

    def test_open_with_target_page(self):
        detail = self.app.pages.create(title="Fahrzeug", slug="fahrzeug")
        response = self.scan(feld="nummer", code="STP-01", seite=detail.slug)
        self.assertRedirects(response, f"/a/fz/p/fahrzeug/?id={self.stp.pk}&code=STP-01", fetch_redirect_response=False)

    def test_unknown_code_opens_target_page_only_when_wanted(self):
        self.app.pages.create(title="Teil", slug="teil")
        self.assertEqual(self.scan(feld="nummer", code="X&id=1", seite="teil")["Location"], "/a/fz/p/check/")
        self.assertEqual(self.scan(feld="nummer", code="X&id=1", seite="teil", leer="1")["Location"],
                         "/a/fz/p/teil/?code=X%26id%3D1")
        self.assertEqual(self.scan(tabelle="checks", feld="fahrzeug", code="NIX", seite="teil", leer="1")["Location"],
                         "/a/fz/p/teil/?code=NIX")
        self.assertEqual(self.scan(feld="nummer", code="X", seite="gibtsnicht", leer="1")["Location"], "/a/fz/p/check/")
        html = render_baustein(self.app, "scan", user=self.user, entity="fahrzeuge", field="nummer", target_page="teil")
        self.assertNotIn('name="leer"', html)
        html = render_baustein(self.app, "scan", user=self.user, entity="fahrzeuge", field="nummer", target_page="teil",
                               open_unknown=True)
        self.assertIn('name="leer"', html)

    def test_unknown_code_goes_back_or_creates(self):
        response = self.scan(feld="nummer", code="XYZ")
        self.assertRedirects(response, "/a/fz/p/check/", fetch_redirect_response=False)
        response = self.scan(feld="nummer", code="XYZ", neu="1")
        target = urlsplit(response["Location"])
        self.assertEqual(target.path, reverse("record_create", args=["fz", "fahrzeuge"]))
        self.assertEqual(parse_qs(target.query)["nummer"], ["XYZ"])

    def test_new_resolves_reference_by_name_and_prefills(self):
        response = self.scan(tabelle="checks", feld="fahrzeug", code="stp-01", modus="new",
                             vorbelegung="datum=heute")
        target = urlsplit(response["Location"])
        self.assertEqual(target.path, reverse("record_create", args=["fz", "checks"]))
        query = parse_qs(target.query)
        self.assertEqual(query["fahrzeug"], [str(self.stp.pk)])
        form = self.client.get(response["Location"])
        self.assertContains(form, f'<option value="{self.stp.pk}" selected>')
        from django.utils import timezone
        self.assertContains(form, f'value="{timezone.localdate().isoformat()}"')

    def test_reference_stored_as_text_is_found(self):
        check = Record.objects.create(entity=self.checks, data={"fahrzeug": str(self.stp.pk)})
        response = self.scan(tabelle="checks", feld="fahrzeug", code="STP-01")
        self.assertTrue(response["Location"].startswith(reverse("record_edit", args=["fz", "checks", check.pk])))

    def test_several_matches_filter_the_list(self):
        Record.objects.create(entity=self.fahrzeuge, data={"nummer": "STP-01"})
        response = self.scan(feld="nummer", code="STP-01")
        self.assertEqual(response["Location"], "/a/fz/p/check/?fahrzeuge.nummer=STP-01")

    def test_unknown_reference_is_reported(self):
        response = self.scan(tabelle="checks", feld="fahrzeug", code="NIX", modus="new")
        self.assertRedirects(response, "/a/fz/p/check/", fetch_redirect_response=False)

    def test_needs_read_permission_and_safe_next(self):
        from django.contrib.auth.models import Group

        group = Group.objects.create(name="Werkstatt")
        self.fahrzeuge.read_groups.add(group)
        self.assertEqual(self.scan(feld="nummer", code="STP-01").status_code, 403)
        self.fahrzeuge.read_groups.clear()
        response = self.client.get(reverse("scan", args=["fz", "fahrzeuge"]),
                                   {"feld": "nummer", "code": "XYZ", "next": "https://boese.example/"})
        self.assertEqual(response["Location"], "/a/fz/")
