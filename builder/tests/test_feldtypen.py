"""Ein neuer Feldtyp braucht mehr als einen Eintrag in Field.TYPES. Diese Tests melden die Stellen,
die sonst still auf einen Standard zurückfallen. Anleitung: docs/anleitungen/feldtyp.md."""
from django.test import SimpleTestCase

from ..appformat.dsl import syntax
from ..models import Field
from ..schnittstellen import openapi

TYPES = [key for key, _label in Field.TYPES]


class FeldtypVollstaendigTests(SimpleTestCase):
    def test_textform_has_a_german_name(self):
        # Ohne Eintrag schreibt die Textform (.baukasten) den englischen Schlüssel.
        fehlt = [t for t in TYPES if t not in syntax.FIELD_TYPE_NAMES]
        self.assertEqual(fehlt, [], "Feldtyp fehlt in FIELD_TYPES in builder/appformat/dsl/syntax.py")

    def test_openapi_has_a_schema(self):
        # Ohne Eintrag beschreibt die API das Feld nur als „string“.
        fehlt = [t for t in TYPES if t not in openapi.TYPE_SCHEMAS]
        self.assertEqual(fehlt, [], "Feldtyp fehlt in TYPE_SCHEMAS in builder/schnittstellen/openapi.py")

    def test_key_fits_the_column(self):
        laenge = Field._meta.get_field("type").max_length
        self.assertEqual([t for t in TYPES if len(t) > laenge], [], f"Schlüssel länger als {laenge} Zeichen")
