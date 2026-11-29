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
