"""Shopfloor: Feldtyp Foto und Seiten-Darstellung „Shopfloor“ (Scannen: builder/bausteine/scan/)."""
import base64
from pathlib import Path

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from .base import TestCase
from ..appformat import ai_designer, dsl, versions
from ..kern.forms import RecordForm
from ..models import App, Attachment, Entity, Field, Page, Record

BILD = (Path(__file__).resolve().parents[2] / "beispiele" / "werk" / "bilder" / "zahnstange-riss.jpg").read_bytes()


class PhotoFieldTests(TestCase):
    def setUp(self):
        self.app = App.objects.create(name="Fehler", slug="fehler", published=True)
        self.entity = Entity.objects.create(app=self.app, name="Teile", slug="teile")
        Field.objects.create(entity=self.entity, label="Teil", key="teil", required=True)
        self.foto = Field.objects.create(entity=self.entity, label="Foto", key="foto", type=Field.PHOTO)
        self.user = User.objects.create_user("werker", password="x")
        self.client.force_login(self.user)

    def upload(self, data=BILD, name="riss.jpg"):
        return SimpleUploadedFile(name, data, content_type="image/jpeg")

    def test_upload_stores_attachment_and_url(self):
        response = self.client.post(reverse("record_create", args=["fehler", "teile"]),
                                    {"teil": "Zahnstange", "foto": self.upload()})
        self.assertEqual(response.status_code, 302)
        record = Record.objects.get()
        self.assertRegex(record.data["foto"], r"^/a/fehler/bild/[0-9a-f]{64}\.jpg$")
        self.assertEqual(Attachment.objects.get().size, len(BILD))
        self.assertEqual(self.client.get(record.data["foto"]).content, BILD)

    def test_form_is_multipart_and_opens_camera(self):
        html = self.client.get(reverse("record_create", args=["fehler", "teile"])).content.decode()
        self.assertIn('enctype="multipart/form-data"', html)
        self.assertIn('capture="environment"', html)
        self.assertIn('accept="image/*"', html)

    def test_rejects_non_images(self):
        form = RecordForm(self.entity, {"teil": "x"}, {"foto": self.upload(b"<svg onload=alert(1)>", "x.svg")})
        self.assertFalse(form.is_valid())
        self.assertIn("foto", form.errors)

    def test_edit_keeps_or_removes_photo(self):
        form = RecordForm(self.entity, {"teil": "x"}, {"foto": self.upload()})
        self.assertTrue(form.is_valid(), form.errors)
        record = form.save(self.user)
        url = record.data["foto"]
        page = self.client.get(reverse("record_edit", args=["fehler", "teile", record.pk]))
        self.assertContains(page, f'src="{url}"')
        self.assertContains(page, "Foto entfernen")
        form = RecordForm(self.entity, {"teil": "y"}, {}, record=record)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save(self.user).data["foto"], url)  # nichts hochgeladen: bleibt
        form = RecordForm(self.entity, {"teil": "y", "foto-entfernen": "on"}, {}, record=record)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIsNone(form.save(self.user).data["foto"])

    def test_required_photo(self):
        self.foto.required = True
        self.foto.save()
        self.assertFalse(RecordForm(self.entity, {"teil": "x"}, {}).is_valid())
        self.assertTrue(RecordForm(self.entity, {"teil": "x"}, {"foto": self.upload()}).is_valid())

    def test_api_and_scripts_send_data_uri_or_own_url(self):
        data_uri = "data:image/jpeg;base64," + base64.b64encode(BILD).decode()
        form = RecordForm(self.entity, {"teil": "x", "foto": data_uri})
        self.assertTrue(form.is_valid(), form.errors)
        url = form.cleaned_data["foto"]
        self.assertTrue(url.startswith("/a/fehler/bild/"))
        self.assertTrue(RecordForm(self.entity, {"teil": "x", "foto": url}).is_valid())
        for bad in ("https://example.com/x.jpg", "javascript:alert(1)", "/a/andere-app/bild/" + "0" * 64 + ".jpg"):
            self.assertFalse(RecordForm(self.entity, {"teil": "x", "foto": bad}).is_valid(), bad)

    def test_list_links_detail_shows_and_cards_show_photo(self):
        from ..bausteine.blocks import display_value, link_target, rich_value

        url = "/a/fehler/bild/" + "a" * 64 + ".jpg"
        self.assertEqual(link_target(self.foto, url), url)
        self.assertEqual(link_target(self.foto, "javascript:alert(1)"), "")
        self.assertIn("Foto", display_value(self.foto, url))
        self.assertIn(f'<img class="photo-view" src="{url}"', str(rich_value(self.foto, url)))
        self.assertNotIn("<img", str(rich_value(self.foto, "https://example.com/x.jpg")))


class ShopfloorDisplayTests(TestCase):
    def setUp(self):
        self.app = App.objects.create(name="Linie", slug="linie", published=True)
        self.entity = Entity.objects.create(app=self.app, name="Werte", slug="werte")
        Field.objects.create(entity=self.entity, label="Ist", key="ist", type=Field.NUMBER)
        self.page = Page.objects.create(app=self.app, title="Tafel", slug="tafel", display=Page.SHOPFLOOR)
        self.buero = Page.objects.create(app=self.app, title="Büro", slug="buero")
        self.client.force_login(User.objects.create_user("werker", password="x"))

    def test_page_and_form_behind_it_get_the_large_display(self):
        self.assertContains(self.client.get(reverse("page", args=["linie", "tafel"])), 'class="container shopfloor"')
        self.assertNotContains(self.client.get(reverse("page", args=["linie", "buero"])), "shopfloor\"")
        form = reverse("record_create", args=["linie", "werte"])
        self.assertContains(self.client.get(form + "?next=/a/linie/p/tafel/"), 'class="container shopfloor"')
        self.assertNotContains(self.client.get(form + "?next=/a/linie/p/buero/"), 'class="container shopfloor"')
        self.assertNotContains(self.client.get(form + "?next=/a/andere/p/tafel/"), 'class="container shopfloor"')

    def test_display_survives_versions_text_form_and_ai_designer(self):
        snapshot = versions.snapshot(self.app)
        self.assertEqual(next(p for p in snapshot["pages"] if p["slug"] == "tafel")["display"], "shopfloor")
        text = dsl.dump(snapshot)
        self.assertIn("darstellung: shopfloor", text)
        self.assertEqual(next(p for p in dsl.parse(text)["pages"] if p["slug"] == "tafel")["display"], "shopfloor")
        normalized, _warnings = ai_designer.normalize({"name": "X", "entities": [], "pages": [
            {"title": "A", "display": "shopfloor", "layout": []}, {"title": "B", "display": "quatsch", "layout": []}]})
        self.assertEqual([p["display"] for p in normalized["pages"]], ["shopfloor", "standard"])

    def test_old_snapshots_without_display_stay_standard(self):
        snapshot = versions.snapshot(self.app)
        for p in snapshot["pages"]:
            p.pop("display")
        versions.apply(self.app, snapshot)
        self.assertEqual(set(self.app.pages.values_list("display", flat=True)), {"standard"})

    def test_designer_saves_display(self):
        import json

        self.client.force_login(User.objects.create_superuser("designer", password="x"))
        url = reverse("designer_page", args=["linie", self.buero.pk])
        response = self.client.post(url, json.dumps({"layout": [], "title": "Büro", "display": "shopfloor"}),
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        self.buero.refresh_from_db()
        self.assertEqual(self.buero.display, Page.SHOPFLOOR)
