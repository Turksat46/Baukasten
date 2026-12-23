import contextlib
import io
import json
import logging
import os
import subprocess
import sys
import threading
import time
from unittest import mock

from baukasten_maschinendaten.gateway import Gateway, main
from baukasten_maschinendaten.konfig import lade

from .hilfen import Attrappe, OrdnerTest

KONFIG = """
[gateway]
senden_alle_s = 1
[baukasten]
url = "{url}"
app = "werk"
schluessel_env = "TEST_SCHLUESSEL"
[[quelle]]
name = "sim"
art = "simulator"
anlagen = ["L1", "L2"]
start = "2026-12-01T06:00:00"
ende = "2026-12-01T14:00:00"
"""


class GatewayTests(OrdnerTest):
    def setUp(self):
        super().setUp()
        umgebung = mock.patch.dict(os.environ, {"TEST_SCHLUESSEL": "bk_geheim"})
        umgebung.start()
        self.addCleanup(umgebung.stop)
        self.api = Attrappe()
        self.addCleanup(lambda: self.api.stoppen())
        self.config = self.schreibe("gateway.toml", KONFIG.format(url=self.api.url))

    def main(self, *argumente):
        aus = io.StringIO()
        try:
            with contextlib.redirect_stdout(aus), contextlib.redirect_stderr(aus):
                return main(["--config", str(self.config), *argumente]), aus.getvalue()
        finally:
            logging.getLogger().handlers[:] = []

    def ohne_id(self):
        return {k: {f: w for f, w in z.items() if f != "id"} for k, z in self.api.nach_schluessel().items()}

    def test_zweimal_und_mit_leerem_puffer_dieselben_zeilen(self):
        code, ausgabe = self.main("--einmal")
        self.assertEqual(code, 0, ausgabe)
        erste = self.ohne_id()
        self.assertEqual((len(self.api.zeilen), len(erste)), (16, 16))
        self.assertGreater(sum(z["gutteile"] for z in erste.values()), 1500)
        anfragen = len(self.api.anfragen)
        self.assertEqual(self.main("--einmal")[0], 0)
        self.assertEqual((self.ohne_id(), len(self.api.anfragen)), (erste, anfragen))  # nichts Neues, keine Anfrage
        for datei in self.ordner.glob("puffer*"):
            datei.unlink()
        self.assertEqual(self.main("--einmal")[0], 0)
        self.assertEqual((self.ohne_id(), len(self.api.zeilen)), (erste, 16))

    def test_ausfall_mit_neustart(self):
        self.api.stoerung = lambda *a: (503, {})
        code, ausgabe = self.main("--einmal")
        self.assertEqual((code, self.api.zeilen), (1, {}))
        self.assertIn("16 Stunden bleiben im Puffer", ausgabe)
        self.assertNotIn("bk_geheim", ausgabe)
        self.api.stoerung = None
        self.assertEqual(self.main("--einmal")[0], 0)
        self.assertEqual(len(self.api.zeilen), 16)

    def test_dauerbetrieb_beendet_sauber_und_meldet_status(self):
        gateways, codes = [], []

        def lauf():  # im Betrieb der Hauptthread; SQLite gehört dem Thread, der es öffnet
            gateways.append(Gateway(lade(self.config)))
            codes.append(gateways[0].laufen())

        thread = threading.Thread(target=lauf)
        thread.start()
        frist = time.monotonic() + 20
        while len(self.api.zeilen) < 16 and time.monotonic() < frist:
            time.sleep(0.05)
        time.sleep(1.5)  # nächste Runde schreibt den Status
        code, ausgabe = self.main("--status")
        self.assertEqual((code, json.loads(ausgabe)["fehler"]), (0, ""))
        gateways[0].beenden()
        thread.join(20)
        self.assertEqual((codes, len(self.api.zeilen)), ([0], 16))
        self.assertEqual(self.main("--status")[0], 1)

    def test_kaputte_quelle_haelt_andere_nicht_auf(self):
        self.schreibe("gateway.toml", self.config.read_text(encoding="utf-8") + """
[[quelle]]
name = "mes"
art = "sql"
url = "sqlite:///fehlt.sqlite3"
abfrage = "SELECT * FROM m WHERE id > :seit"
spalte_id = "id"
[[quelle.signal]]
anlage = "L9"
groesse = "gutteile"
spalte = "gut"
""")
        code, ausgabe = self.main("--einmal")
        self.assertEqual((code, len(self.api.zeilen)), (1, 16))
        self.assertIn("Quelle mes", ausgabe)

    def test_pruefen_und_fehler(self):
        self.assertEqual(self.main("--pruefen")[0], 0)
        self.assertEqual(self.api.zeilen, {})
        self.api.darf_schreiben = False
        self.assertEqual(self.main("--pruefen")[0], 1)
        self.schreibe("gateway.toml", "[")
        self.assertEqual(self.main()[0], 2)

    def test_laeuft_ohne_django(self):
        code = ("import sys; sys.modules['django'] = None; sys.modules['builder'] = None\n"
                f"from baukasten_maschinendaten.gateway import main; sys.exit(main(['--config', {str(self.config)!r}, '--einmal']))")
        lauf = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, env={**os.environ})
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertEqual(len(self.api.zeilen), 16)
