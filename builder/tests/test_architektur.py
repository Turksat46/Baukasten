"""Ordnung in builder/: Bereiche, Modulkarte und alte Importpfade (docs/MODULKARTE.md)."""
import importlib
import subprocess
import sys
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from ..alte_pfade import UMZUG

ROOT = Path(__file__).resolve().parents[2]


class AltePfadeTests(SimpleTestCase):
    def test_old_path_is_the_same_module(self):
        """Plugins, extensions/ und offene Branches importieren noch über die alten Namen."""
        for old, new in UMZUG.items():
            with self.subTest(old=old):
                self.assertIs(importlib.import_module(old), importlib.import_module(new))

    def test_from_import_and_attribute(self):
        import builder
        from builder import blocks
        from builder.blocks import register

        from ..bausteine import blocks as neu

        self.assertIs(blocks, neu)
        self.assertIs(register, neu.register)
        self.assertIs(builder.blocks, neu)

    def test_patch_over_old_path_reaches_new_module(self):
        from ..anbindung import datasources

        with mock.patch("builder.datasources.run_saved") as fake:
            self.assertIs(datasources.run_saved, fake)

    def test_fresh_interpreter(self):
        """Auch ohne vorher geladenes Modul (z. B. ein Plugin, das als Erstes importiert)."""
        code = ("import builder.services as alt, builder.anbindung.services as neu, sys; "
                "assert alt is neu and sys.modules['builder.services'] is neu; print('ok')")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "ok")


class ArchitekturTests(SimpleTestCase):
    def test_module_map_and_layers(self):
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            import architektur_pruefen
        finally:
            sys.path.remove(str(ROOT / "tools"))
        self.assertEqual(architektur_pruefen.pruefen(), [])
