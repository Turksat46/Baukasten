"""Die Doku passt zum Code (builder/doku.py, python manage.py doku pruefen).

Schlägt fehl, wenn eine neue Einstellung, Kennzahl oder ein neuer Baustein nicht dokumentiert
ist, das deutsche und das englische Handbuch auseinanderlaufen, ein Verweis ins Leere geht oder
ein erzeugter Abschnitt veraltet ist. Die Meldung sagt, was zu tun ist."""
import io

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase
from django.utils import translation

from .. import doku


class DocumentationTests(SimpleTestCase):
    def test_documentation_matches_code(self):
        with translation.override("de"):
            problems = doku.check()
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    def test_settings_are_found_without_running_them(self):
        names = doku.env_names()
        self.assertIn("SECRET_KEY", names)
        self.assertIn("OIDC_VERIFY_SSL", names)
        self.assertIn("ALLOWED_HOSTS", names)

    def test_outline_sees_missing_section_even_if_another_compensates(self):
        de = "## A\n\n| x |\n\n## B\n\n```\ncode\n```\n"
        en = "## A\n\n```\ncode\n```\n\n## B\n\n| x |\n"
        self.assertNotEqual(doku._outline(de)[0][:3], doku._outline(en)[0][:3])

    def test_broken_anchor_is_reported(self):
        problems = doku._check_links(doku.DE, "## Da\n\n[hin](#da) [weg](#nirgends)\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("#nirgends", problems[0])

    def test_command_fails_on_problems(self):
        from unittest import mock

        with mock.patch.object(doku, "check", return_value=["etwas fehlt"]):
            with self.assertRaises(CommandError):
                call_command("doku", "pruefen", stdout=io.StringIO())
