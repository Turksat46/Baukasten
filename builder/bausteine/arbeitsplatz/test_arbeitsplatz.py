from types import SimpleNamespace

from django.contrib.auth.models import AnonymousUser, Group, User
from django.test import TestCase
from django.urls import reverse

from builder.bausteine.blocks import REGISTRY, make_block, render_block
from builder.kern import kontext
from builder.models import App, Entity, Field, Record
from builder.testing import render_baustein, request_for


class ArbeitsplatzTests(TestCase):
    def setUp(self):
        self.app = App.objects.create(name="Montage", slug="montage", published=True)
        self.linien = Entity.objects.create(app=self.app, name="Linien", slug="linien")
        Field.objects.create(entity=self.linien, label="Name", key="name")
        for name in ("Linie 2", "Linie 1", ""):
            Record.objects.create(entity=self.linien, data={"name": name})
        self.entity = Entity.objects.create(app=self.app, name="Meldungen", slug="meldungen")
        Field.objects.create(entity=self.entity, label="Linie", key="linie", type=Field.REFERENCE, reference=self.linien)
        Field.objects.create(entity=self.entity, label="Station", key="station", type=Field.CHOICE, choices="S10\nS20")
        Field.objects.create(entity=self.entity, label="Text", key="text")
        self.props = {"entity": "meldungen", "line_field": "linie", "station_field": "station"}
        self.block = make_block("arbeitsplatz", **self.props)
        self.page = self.app.pages.create(title="Start", slug="start", layout=[self.block])
        self.user = User.objects.create_user("werker", password="x")
        self.client.force_login(self.user)
        self.url = reverse("workplace_set", args=["montage", self.block["id"]])

    def setze(self, linie, station="", **extra):
        return self.client.post(self.url, {"linie": linie, "station": station, "next": "/a/montage/p/start/", **extra})

    def platz(self):
        request = request_for(self.user)
        request.COOKIES = {k: m.value for k, m in self.client.cookies.items() if m.value}
        return kontext.arbeitsplatz(request)

    def test_renders_choices(self):
        self.assertEqual(REGISTRY["arbeitsplatz"].template, "arbeitsplatz/baustein.html")
        html = render_baustein(self.app, "arbeitsplatz", user=self.user, **self.props)
        self.assertIn("noch nicht eingestellt", html)
        self.assertLess(html.index('value="Linie 1"'), html.index('value="Linie 2"'))
        self.assertIn('value="S20"', html)

    def test_needs_a_suitable_field(self):
        html = render_baustein(self.app, "arbeitsplatz", user=self.user, entity="meldungen", line_field="text")
        self.assertIn("braucht ein Feld mit den Linien", html)

    def test_saves_per_browser_not_per_person(self):
        response = self.setze("Linie 1", "S20")
        self.assertRedirects(response, "/a/montage/p/start/", fetch_redirect_response=False)
        cookie = response.cookies[kontext.COOKIE]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertGreater(cookie["max-age"], 300 * 24 * 3600)
        self.assertNotIn("werker", cookie.value)
        self.assertEqual(self.platz(), {"linie": "Linie 1", "station": "S20"})
        page = self.client.get("/a/montage/p/start/")
        self.assertContains(page, "<strong>Linie 1 · Station S20</strong>")
        self.client.force_login(User.objects.create_user("spaetschicht", password="x"))  # gleicher Browser
        self.assertContains(self.client.get("/a/montage/p/start/"), "Linie 1 · Station S20")
        self.setze("", "")
        self.assertEqual(self.platz(), {"linie": "", "station": ""})

    def test_only_offered_values(self):
        for linie, station in (("Erfunden", ""), ("Linie 1", "S99"), ("Linie 1, Linie 2", "")):
            self.assertNotIn(kontext.COOKIE, self.setze(linie, station).cookies)
        self.assertEqual(self.setze("Linie 1", next="https://boese.example/")["Location"], "/a/montage/")

    def test_tampered_cookie_is_ignored(self):
        self.setze("Linie 1")
        wert = self.client.cookies[kontext.COOKIE].value
        for boese in ("Linie 2", wert[:-2] + "xx", "x" + wert, ""):
            self.client.cookies[kontext.COOKIE] = boese
            self.assertEqual(self.platz(), {"linie": "", "station": ""})

    def test_rights(self):
        self.client.logout()
        self.assertEqual(self.setze("Linie 1").status_code, 302)
        self.assertNotIn(kontext.COOKIE, self.client.cookies)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(reverse("workplace_set", args=["montage", "gibtsnicht"])).status_code, 404)
        gruppe = Group.objects.create(name="Leitung")
        self.linien.read_groups.add(gruppe)  # Namen der Linien nicht lesbar: nicht anzeigen, nicht annehmen
        self.assertNotIn("Linie 2", render_baustein(self.app, "arbeitsplatz", user=self.user, **self.props))
        self.assertNotIn(kontext.COOKIE, self.setze("Linie 1").cookies)
        self.linien.read_groups.clear()
        self.page.groups.add(gruppe)  # Seite nicht sichtbar
        self.assertEqual(self.setze("Linie 1").status_code, 404)

    def test_guests_and_devices_only_see_it(self):
        self.assertNotIn("<form", render_baustein(self.app, "arbeitsplatz", user=AnonymousUser(), **self.props))
        request = request_for(self.user)
        self.setze("Linie 1")
        request.COOKIES = {kontext.COOKIE: self.client.cookies[kontext.COOKIE].value}
        request.geraet = SimpleNamespace(linie="Linie 2", station="S10")
        html = render_block(request, self.app, self.block)
        self.assertIn("Linie 2 · Station S10", html)  # Gerät geht vor
        self.assertNotIn("<form", html)
