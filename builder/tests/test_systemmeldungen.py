"""Systemmeldungen: Band unter der Kopfzeile für alle Nutzer (Modell Announcement)."""
import datetime

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone

from ..laufzeit import meldungen
from ..models import Announcement
from .base import Base


class SystemmeldungTests(Base):
    def test_ohne_meldung_kein_band(self):
        self.client.force_login(self.user)
        html = self.client.get("/").content.decode()
        self.assertNotIn("sysmeldung", html)
        self.assertNotIn("systemmeldung.js", html)

    def test_aktive_meldung_auf_startseite_und_in_apps(self):
        Announcement.objects.create(text="Update heute 18 Uhr, kurze Unterbrechung", kind="wartung")
        self.client.force_login(self.user)
        for url in ["/", "/a/inventar/", "/profil/"]:
            html = self.client.get(url, follow=True).content.decode()
            self.assertIn("Update heute 18 Uhr, kurze Unterbrechung", html, url)
            self.assertIn("sysmeldung-wartung", html, url)
            self.assertIn('role="alert"', html, url)

    def test_zeitfenster(self):
        now = timezone.now()
        Announcement.objects.create(text="geplant", starts_at=now + datetime.timedelta(hours=1))
        Announcement.objects.create(text="vorbei", ends_at=now - datetime.timedelta(minutes=1))
        Announcement.objects.create(text="laeuft", starts_at=now - datetime.timedelta(hours=1),
                                    ends_at=now + datetime.timedelta(hours=1))
        Announcement.objects.create(text="aus", active=False)
        self.assertEqual([m["text"] for m in meldungen.sichtbare()], ["laeuft"])
        # Zeitgrenzen gelten auch, wenn die Liste schon im Cache liegt
        later = now + datetime.timedelta(hours=2)
        self.assertEqual([m["text"] for m in meldungen.sichtbare(now=later)], ["geplant"])

    def test_aenderung_gilt_sofort(self):
        a = Announcement.objects.create(text="alt")
        self.assertEqual(meldungen.sichtbare()[0]["text"], "alt")
        a.text = "neu"
        a.save()
        self.assertEqual(meldungen.sichtbare()[0]["text"], "neu")
        a.delete()
        self.assertEqual(meldungen.sichtbare(), [])

    def test_reihenfolge_wartung_zuerst(self):
        Announcement.objects.create(text="info", kind="info")
        Announcement.objects.create(text="wartung", kind="wartung")
        Announcement.objects.create(text="warnung", kind="warnung")
        self.assertEqual([m["kind"] for m in meldungen.sichtbare()], ["wartung", "warnung", "info"])

    def test_wegklickbar_nur_wenn_erlaubt(self):
        Announcement.objects.create(text="fest", dismissible=False)
        self.client.force_login(self.user)
        html = self.client.get("/").content.decode()
        self.assertIn("fest", html)
        self.assertNotIn("data-sysmeldung-close", html)

    def test_anmeldeseite(self):
        Announcement.objects.create(text="fuer alle", on_login=True)
        Announcement.objects.create(text="nur angemeldet", on_login=False)
        html = self.client.get("/login/").content.decode()
        self.assertIn("fuer alle", html)
        self.assertNotIn("nur angemeldet", html)

    def test_nicht_im_admin(self):
        Announcement.objects.create(text="Band-Text")
        admin = User.objects.create_superuser("chef", password="x")
        self.client.force_login(admin)
        self.assertNotIn("sysmeldung-info", self.client.get("/admin/").content.decode())

    def test_text_wird_escaped(self):
        Announcement.objects.create(text="<script>alert(1)</script>")
        self.client.force_login(self.user)
        html = self.client.get("/").content.decode()
        self.assertNotIn("<script>alert(1)</script>", html)

    def test_ende_vor_anfang_ungueltig(self):
        now = timezone.now()
        a = Announcement(text="x", starts_at=now, ends_at=now - datetime.timedelta(minutes=5))
        with self.assertRaises(ValidationError):
            a.full_clean()

    def test_admin_anlegen_und_ausschalten(self):
        admin = User.objects.create_superuser("chef", password="x")
        self.client.force_login(admin)
        self.assertContains(self.client.get("/admin/"), "Systemmeldung für alle Nutzer anlegen")
        r = self.client.post("/admin/builder/announcement/add/", {
            "text": "Wartung am Samstag", "kind": "wartung", "link": "", "active": "on",
            "starts_at_0": "", "starts_at_1": "", "ends_at_0": "", "ends_at_1": "", "dismissible": "on",
            "on_login": "on"})
        self.assertEqual(r.status_code, 302)
        a = Announcement.objects.get()
        self.assertEqual(a.created_by, admin)
        self.assertEqual(len(meldungen.sichtbare()), 1)
        self.assertContains(self.client.get("/admin/builder/announcement/"), "sichtbar")
        self.client.post("/admin/builder/announcement/", {"action": "ausschalten", "_selected_action": [a.pk]})
        self.assertEqual(meldungen.sichtbare(), [])

    def test_normale_nutzer_kommen_nicht_in_die_pflege(self):
        self.client.force_login(self.user)
        r = self.client.get("/admin/builder/announcement/add/")
        self.assertEqual(r.status_code, 302)
