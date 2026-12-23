import logging

from baukasten_maschinendaten.baukasten import ApiFehler, Sender, Tabelle
from baukasten_maschinendaten.puffer import Messwert, Paket, Puffer

from .hilfen import BERLIN, Attrappe, OrdnerTest, signal, t


class SenderTest(OrdnerTest):
    def setUp(self):
        super().setUp()
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.api = self.starte()
        self.jetzt = t("2026-12-31 00:00")
        self.neu("p")

    def starte(self, **k):
        api = Attrappe(**k)
        self.addCleanup(api.stoppen)
        return api

    def neu(self, name):
        """Neuer Puffer (Gateway neu aufgesetzt)."""
        s = signal()
        self.puffer = Puffer(self.ordner / name, {s.name: s}, BERLIN)
        self.addCleanup(self.puffer.schliessen)
        self.sender = Sender(self.puffer, Tabelle(self.api.url, "werk", "maschinenstunden", "bk_geheim", zeitlimit=5),
                             uhr=lambda: self.jetzt, zufall=lambda: 0.5)

    def gib(self, *punkte):
        self.puffer.aufnehmen([Paket("q", [Messwert("L1|gutteile", t(f"2026-12-01 {z}"), w) for z, w in punkte])], jetzt=self.jetzt)
        self.puffer.rechnen()

    def gut(self):
        return {k.rsplit("|", 1)[1]: z["gutteile"] for k, z in self.api.nach_schluessel().items()}

    def test_laufende_stunde_wird_geaendert_statt_doppelt_angelegt(self):
        self.gib(("06:00", 0), ("06:10", 10))
        self.sender.senden()
        self.gib(("06:20", 20), ("07:10", 25))
        self.sender.senden()
        self.sender.senden()
        self.assertEqual((len(self.api.zeilen), self.gut()), (2, {"06": 20, "07": 5}))
        self.assertEqual([m for m, _p in self.api.anfragen], ["GET", "GET", "POST", "PATCH", "GET", "POST"])

    def test_antwort_geht_verloren_keine_zweite_zeile(self):
        self.gib(("06:00", 0), ("06:10", 10))
        self.api.stoerung = lambda m, pfad, daten: "abbruch" if m == "POST" else None
        self.sender.senden()
        self.assertEqual((len(self.api.zeilen), self.puffer.anzahl_offen()), (1, 1))
        self.api.stoerung = None
        self.jetzt += 60
        self.sender.senden()
        self.assertEqual((len(self.api.zeilen), self.puffer.anzahl_offen()), (1, 0))

    def test_ausfall_puffern_warten_nachholen(self):
        port = self.api.server_port
        self.api.stoppen()
        pausen = []
        self.gib(("06:00", 0), ("06:10", 10), ("07:10", 20), ("08:10", 30))
        for _ in range(9):
            self.sender.senden()
            pausen.append(round(self.sender.naechster - self.jetzt))
            self.jetzt = self.sender.naechster
        self.assertEqual(pausen, [5, 10, 20, 40, 80, 160, 300, 300, 300])
        self.assertEqual(self.puffer.anzahl_offen(), 3)
        self.api = self.starte(port=port)
        self.sender.senden()
        self.assertEqual((self.gut(), self.puffer.anzahl_offen()), ({"06": 10, "07": 10, "08": 10}, 0))

    def test_retry_after_wird_beachtet(self):
        self.gib(("06:00", 0), ("06:10", 10))
        self.api.stoerung = lambda *a: (429, {"Retry-After": "60"})
        self.sender.senden()
        self.assertTrue(self.sender.gedrosselt)
        self.assertEqual(self.sender.naechster - self.jetzt, 60)
        anfragen = len(self.api.anfragen)
        self.sender.senden()
        self.assertEqual(len(self.api.anfragen), anfragen)

    def test_abgelehnte_zeile_haelt_andere_nicht_auf(self):
        self.gib(("06:00", 0), ("06:10", 10), ("07:10", 20))
        self.api.stoerung = lambda m, p, d: (400, {}) if m == "POST" and d["stunde"] == "06:00" else None
        self.sender.senden()
        self.assertEqual(self.gut(), {"07": 10})
        self.api.stoerung = None
        self.jetzt += 3601
        self.sender.senden()
        self.assertEqual(self.gut(), {"06": 10, "07": 10})

    def test_im_baukasten_geloeschte_zeile_entsteht_neu(self):
        self.gib(("06:00", 0), ("06:10", 10))
        self.sender.senden()
        self.api.zeilen.clear()
        self.gib(("06:20", 20))
        self.sender.senden()
        self.assertEqual(self.gut(), {"06": 20})

    def test_verlorener_puffer_macht_vorhandene_werte_nicht_kleiner(self):
        self.gib(("06:00", 0), ("06:40", 40))
        self.sender.senden()
        self.neu("neu")                          # Puffer weg, Gateway zählt erst ab 06:50
        self.gib(("06:50", 50), ("06:55", 55))
        self.sender.senden()
        self.assertEqual((len(self.api.zeilen), self.gut()), (1, {"06": 40}))
        self.gib(("06:59", 59), ("07:30", 90))
        self.sender.senden()
        self.assertEqual(self.gut(), {"06": 40, "07": 31})

    def test_fehlendes_feld_schreibt_nichts(self):
        """Den Filter auf ein unbekanntes Feld ignoriert die API: ohne Prüfung träfe es fremde Zeilen."""
        self.api = self.starte(felder={"anlage": "text", "gutteile": "text"})
        self.api.zeilen[1] = {"id": 1, "anlage": "fremd", "gutteile": 7}
        self.neu("q")
        self.gib(("06:00", 0), ("06:10", 10))
        self.sender.senden()
        self.assertEqual(self.api.zeilen, {1: {"id": 1, "anlage": "fremd", "gutteile": 7}})
        self.assertIn("schluessel", self.sender.fehler)
        with self.assertRaises(ApiFehler):
            self.sender.tabelle.suchen("L1|2026-12-01|06")

    def test_pruefen_meldet_rechte_felder_und_typen(self):
        self.assertEqual(self.sender.tabelle.pruefen(), [])
        self.api.darf_schreiben = False
        self.api.felder = {**self.api.felder, "gutteile": "text"}
        del self.api.felder["stoercode"]
        self.assertEqual(len(self.sender.tabelle.pruefen()), 3)

    def test_umleitung_wird_nicht_verfolgt(self):
        ziel = self.starte()
        self.api.stoerung = lambda *a: (302, {"Location": ziel.url + "/api/v1/werk/"})
        with self.assertRaisesRegex(ApiFehler, "leitet um"):
            self.sender.tabelle.pruefen()
        self.assertEqual(ziel.anfragen, [])

    def test_falscher_schluessel(self):
        self.api.schluessel = "anderer"
        with self.assertRaisesRegex(ApiFehler, "API-Schlüssel") as fehler:
            self.sender.tabelle.pruefen()
        self.assertNotIn("bk_geheim", str(fehler.exception))
