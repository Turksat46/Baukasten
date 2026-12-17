"""Werkzeuge für Baustein-Entwickler: Test-Hilfe, Generator, Galerie."""
from builder.testing import render_baustein

from .base import Base


class RenderHelperTests(Base):
    def test_renders_a_core_block_with_rights_of_the_user(self):
        html = render_baustein(self.app, "stat", user=self.designer, entity=self.entity.slug, label="Anzahl")
        self.assertIn("Anzahl", html)

    def test_anonymous_without_rights_gets_quiet_notice_not_data(self):
        self.entity.read_groups.create(name="Nur Lager")
        html = render_baustein(self.app, "table", user=self.user, entity=self.entity.slug)
        self.assertIn("Berechtigung", html)


class GeneratorTests(Base):
    def _run(self, *args):
        import io
        import tempfile
        from pathlib import Path

        from django.core.management import call_command

        folder = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, folder)
        call_command("baustein_neu", *args, "--ordner", str(folder), stdout=io.StringIO())
        return folder

    def test_creates_folder_with_code_template_and_test(self):
        folder = self._run("kpi_ampel", "--label", "KPI-Ampel", "--gruppe", "Auswertung",
                           "--einstellungen", "entity,field,grenze:number")
        files = sorted(p.name for p in (folder / "kpi_ampel").iterdir())
        self.assertEqual(files, ["__init__.py", "baustein.html", "test_kpi_ampel.py"])
        code = (folder / "kpi_ampel" / "__init__.py").read_text(encoding="utf-8")
        compile(code, "__init__.py", "exec")
        compile((folder / "kpi_ampel" / "test_kpi_ampel.py").read_text(encoding="utf-8"), "t.py", "exec")
        for part in ('"kpi_ampel"', '"type": "entity"', '"key": "grenze"', '"type": "number"',
                     'category="Auswertung"', 'template="kpi_ampel/baustein.html"', "filtered(request, entity)"):
            self.assertIn(part, code)

    def test_rejects_existing_and_invalid_names(self):
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            self._run("details")
        with self.assertRaises(CommandError):
            self._run("Böse-Name")
        with self.assertRaises(CommandError):
            self._run("ok_name", "--einstellungen", "x:unbekannt")


class GalleryTests(Base):
    def test_shows_every_block_without_errors_and_saves_nothing(self):
        from builder.bausteine.blocks import all_types
        from builder.models import App

        apps_before = App.objects.count()
        self.client.force_login(self.designer)
        response = self.client.get("/designer/bausteine/galerie/")
        self.assertEqual(response.status_code, 200)
        shown = [b for group in response.context["groups"] for b in group["blocks"]]
        self.assertEqual({b["key"] for b in shown}, set(all_types()))
        self.assertEqual([b["key"] for b in shown if b["error"]], [])
        self.assertEqual(App.objects.count(), apps_before)
        self.assertContains(response, 'data-block="galerie-details"')

    def test_only_for_designers(self):
        self.client.force_login(self.user)
        self.assertIn(self.client.get("/designer/bausteine/galerie/").status_code, (302, 403))
