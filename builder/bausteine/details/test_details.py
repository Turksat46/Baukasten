from django.contrib.auth.models import User
from django.test import TestCase

from builder.bausteine.blocks import REGISTRY, designer_config
from builder.models import App
from builder.testing import render_baustein


class DetailsBlockTests(TestCase):
    def setUp(self):
        self.app = App.objects.create(name="Fragen", published=True)
        self.user = User.objects.create_user("leser", password="x")

    def test_registered_from_its_folder(self):
        block = REGISTRY["details"]
        self.assertEqual(block.template, "details/baustein.html")
        self.assertTrue(block.svg)

    def test_renders_title_text_and_open_state(self):
        html = render_baustein(self.app, "details", user=self.user, title="Wie?", text="Zeile 1\nZeile 2", open=True)
        self.assertIn("<summary data-slot=\"title\">Wie?</summary>", html)
        self.assertIn("Zeile 1<br>Zeile 2", html)
        self.assertIn(" open>", html)

    def test_text_is_escaped(self):
        html = render_baustein(self.app, "details", user=self.user, title="<b>x</b>")
        self.assertNotIn("<b>x</b>", html)

    def test_designer_gets_the_symbol(self):
        page = self.app.pages.create(title="Start")
        config = designer_config(self.app, page)
        entry = next(b for b in config["blocks"] if b["key"] == "details")
        self.assertEqual(entry["svg"], REGISTRY["details"].svg)
