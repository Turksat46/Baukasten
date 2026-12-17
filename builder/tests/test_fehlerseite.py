"""Eigene Fehlerseite 403: sagt, was fehlt, wer helfen kann, und führt zurück."""

import re
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.test import override_settings
from django.test import RequestFactory
from django.urls import path, reverse

from ..anbindung.alerts import melde_link
from ..models import App, Page
from ..laufzeit.views import permission_denied
from .base import TestCase


class FehlerseiteTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("eigentuemer", password="x", first_name="Petra", last_name="Planer",
                                              is_staff=True)
        self.app = App.objects.create(name="Werk", slug="werk", published=True, created_by=self.owner)
        Page.objects.create(app=self.app, title="Start", slug="start", order=1)
        kosten = Page.objects.create(app=self.app, title="Kosten", slug="kosten", order=2)
        kosten.groups.add(Group.objects.create(name="Controlling"))
        self.werker = User.objects.create_user("werker", password="x")

    def test_page_names_app_owner_and_way_back(self):
        self.client.force_login(self.werker)
        response = self.client.get(reverse("page", args=["werk", "kosten"]))
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, "403.html")
        self.assertContains(response, "Dafür fehlt dir die Berechtigung", status_code=403)
        self.assertContains(response, "Petra Planer", status_code=403)
        self.assertContains(response, f'href="{reverse("page", args=["werk"])}"', status_code=403)

    def test_no_link_to_app_without_app_access(self):
        self.app.groups.add(Group.objects.create(name="Werksleitung"))
        self.client.force_login(self.werker)
        response = self.client.get(reverse("page", args=["werk", "start"]))
        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, f'href="{reverse("page", args=["werk"])}"', status_code=403)
        self.assertContains(response, reverse("home"), status_code=403)

    def test_without_app(self):
        request = RequestFactory().get("/irgendwo/")
        request.user = self.werker
        response = permission_denied(request)
        self.assertEqual(response.status_code, 403)
        self.assertIn("Frag deine Verwaltung", response.content.decode())


def _kaputt(request):
    raise RuntimeError("absichtlich kaputt")


urlpatterns = [path("kaputt/", _kaputt)]
handler500 = "builder.anbindung.alerts.server_error"


@override_settings(ROOT_URLCONF=__name__, BAUKASTEN_PROBLEM_MELDEN_URL="https://github.com/o/r/issues/new?template=fehler.yml")
class Fehler500Tests(TestCase):
    """Fehler 500: Seite mit Fehlerkennung, dieselbe Kennung im Alarm, Link „Problem melden“."""

    def test_page_shows_id_and_alarm_carries_it(self):
        self.client.raise_request_exception = False
        with patch("builder.anbindung.alerts.notify_failure") as alarm, self.assertLogs("builder.anbindung.alerts", "ERROR") as logs:
            response = self.client.get("/kaputt/")
        self.assertEqual(response.status_code, 500)
        html = response.content.decode()
        kennung = re.search(r"Fehlerkennung <strong>([0-9a-f]{8})</strong>", html).group(1)
        self.assertIn(kennung, logs.output[0])
        self.assertIn("seite=%2Fkaputt%2F", html)
        self.assertIn(f"kennung={kennung}", html)
        source, title, details = alarm.call_args.args
        self.assertEqual((source, title), ("web", "Fehler 500 auf /kaputt/"))
        self.assertIn(kennung, details)
        self.assertIn("absichtlich kaputt", details)

    def test_melde_link_mailto_and_off(self):
        with override_settings(BAUKASTEN_PROBLEM_MELDEN_URL="mailto:it@example.com"):
            link = melde_link(seite="/x/", kennung="abc")
        self.assertTrue(link.startswith("mailto:it@example.com?subject=Problem%20im%20Baukasten&body="))
        self.assertIn("kennung%3A%20abc", link)
        with override_settings(BAUKASTEN_PROBLEM_MELDEN_URL=""):
            self.assertEqual(melde_link(seite="/x/"), "")


class NichtGefundenTests(TestCase):
    @override_settings(DEBUG=False)
    def test_404_im_baukasten_design(self):
        r = self.client.get("/gibt-es-nicht/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "error-code", status_code=404)
        self.assertContains(r, "theme.css", status_code=404)

    def test_verwaltung_fuehrt_zur_verwaltung(self):
        self.assertRedirects(self.client.get("/verwaltung/"), "/admin/", fetch_redirect_response=False)
