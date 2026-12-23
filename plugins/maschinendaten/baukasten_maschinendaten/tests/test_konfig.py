import logging
import os
import shutil
import ssl
import subprocess
import sys
from pathlib import Path
from unittest import mock

from baukasten_maschinendaten import konfig, protokoll
from baukasten_maschinendaten.baukasten import ApiFehler, Tabelle
from baukasten_maschinendaten.konfig import KonfigFehler, lade
from baukasten_maschinendaten.quellen import klasse

from .hilfen import Attrappe, OrdnerTest

KOPF = """
[baukasten]
url = "https://baukasten.example.com"
app = "werk"
schluessel_env = "TEST_SCHLUESSEL"
"""
SIM = """
[[quelle]]
name = "sim"
art = "simulator"
"""
CSV = """
[[quelle]]
name = "mes"
art = "csv"
datei = "x.csv"
"""


class KonfigTests(OrdnerTest):
    def setUp(self):
        super().setUp()
        umgebung = mock.patch.dict(os.environ, {"TEST_SCHLUESSEL": "bk_sehrgeheim"})
        umgebung.start()
        self.addCleanup(umgebung.stop)

    def lade(self, text):
        return lade(self.schreibe("gateway.toml", text))

    def test_beispielkonfiguration_ist_gueltig(self):
        datei = Path(__file__).resolve().parents[2] / "gateway.beispiel.toml"
        if not datei.exists():
            self.skipTest("installiertes Paket ohne Beispieldatei")
        with mock.patch.dict(os.environ, {"BAUKASTEN_API_KEY": "x1"}):
            k = lade(datei)
        self.assertEqual((k.tabelle, len(k.signale)), ("maschinenstunden", 10))

    def test_standardwerte(self):
        k = self.lade(KOPF + SIM)
        self.assertEqual((k.tabelle, str(k.zone), k.puffer), ("maschinenstunden", "Europe/Berlin", self.ordner / "puffer.sqlite3"))

    def test_verstaendliche_fehler(self):
        for text, meldung in (
                (KOPF.replace("https", "http") + SIM, "https"),
                (KOPF.replace("schluessel_env", "schluessel") + SIM, "gehört nicht in die Konfiguration"),
                (KOPF.replace("TEST_SCHLUESSEL", "FEHLT") + SIM, "FEHLT ist nicht gesetzt"),
                (KOPF + "tls_pruefen = false\n" + SIM, "unbekannte Angabe: tls_pruefen"),
                (KOPF, "„quelle“ fehlt"),
                (KOPF + SIM + SIM, "Quelle doppelt"),
                (KOPF + SIM + 'takt = 3\n', "unbekannte Angabe: takt"),
                (KOPF + SIM.replace("simulator", "s7"), "muss eines davon sein"),
                (KOPF + SIM + 'anlagen = ["A|B"]\n', "Trennzeichen"),
                (KOPF + CSV + '[[quelle.signal]]\nanlage = "L1"\ngroesse = "gut"\nspalte = "g"\n', "muss eines davon sein"),
                (KOPF + CSV + '[[quelle.signal]]\nanlage = "L1"\ngroesse = "zaehler"\nart = "menge"\nspalte = "g"\n', "keine Menge"),
                ("[gateway]\nzeitzone = 'Mars/Nord'\n" + KOPF + SIM, "Zeitzone")):
            with self.subTest(meldung):
                with self.assertRaisesRegex(KonfigFehler, meldung):
                    k = self.lade(text)
                    klasse(k.quellen[0].art)(k.quellen[0])  # die eigenen Angaben prüft jede Quelle selbst

    def test_schluessel_aus_datei_mit_zeilenende(self):
        self.schreibe("schluessel.txt", "bk_datei\n")
        k = self.lade(KOPF.replace('schluessel_env = "TEST_SCHLUESSEL"', 'schluessel_datei = "schluessel.txt"') + SIM)
        self.assertEqual(k.schluessel, "bk_datei")

    def test_protokoll_ohne_geheimnisse_auch_im_traceback(self):
        self.lade(KOPF + SIM)
        self.assertIn("bk_sehrgeheim", konfig.GEHEIMNISSE)
        try:
            raise ValueError("Kopf: Bearer bk_sehrgeheim")
        except ValueError:
            satz = logging.LogRecord("x", logging.ERROR, "", 0, "Fehler mit %s", ("bk_sehrgeheim",), sys.exc_info())
        text = protokoll.OhneGeheimnisse("%(message)s").format(satz)
        self.assertNotIn("bk_sehrgeheim", text)
        self.assertIn("ValueError: Kopf: Bearer ***", text)


class TlsTests(OrdnerTest):
    def test_zertifikat_wird_immer_geprueft(self):
        if not shutil.which("openssl"):
            self.skipTest("openssl fehlt")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "k.pem", "-out", "c.pem",
                        "-days", "2", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost",
                        "-addext", "keyUsage=critical,digitalSignature,keyCertSign"],
                       cwd=self.ordner, check=True, capture_output=True)
        api = Attrappe()
        self.addCleanup(api.stoppen)
        kontext = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        kontext.load_cert_chain(self.ordner / "c.pem", self.ordner / "k.pem")
        api.handle_error = lambda *a: None  # der abgebrochene Handshake ist gewollt
        api.socket = kontext.wrap_socket(api.socket, server_side=True)

        def tabelle(host, ca=None):
            return Tabelle(f"https://{host}:{api.server_port}", "werk", "maschinenstunden", "bk_geheim", ca, 5)

        with mock.patch.dict(os.environ, {"no_proxy": "*", "NO_PROXY": "*"}):
            with self.assertRaisesRegex(ApiFehler, "(?i)certificate"):
                tabelle("localhost").pruefen()
            with self.assertRaisesRegex(ApiFehler, "(?i)certificate"):
                tabelle("127.0.0.1", self.ordner / "c.pem").pruefen()   # falscher Hostname
            self.assertEqual(tabelle("localhost", self.ordner / "c.pem").pruefen(), [])
