import unittest

from baukasten_maschinendaten.verdichten import (MENGE, ZUSTAND, Signal, differenz, stundenbeginn, verdichte,
                                                 zeitangaben)

from .hilfen import BERLIN, t


def rechne(*signale, ab="2026-12-01 00:00"):
    zeilen = verdichte("L1", signale, t(ab), BERLIN)
    return {z["schluessel"].split("|", 1)[1]: z for z in zeilen.values()}


def gut(*punkte, **k):
    return Signal("gutteile", punkte=[(t(z) if isinstance(z, str) else z, w) for z, w in punkte], **k)


def stoerung(*punkte, bis, groesse="stoercode", **k):
    return Signal(groesse, ZUSTAND, [(t(z), w) for z, w in punkte], t(bis), **k)


class ZaehlerTests(unittest.TestCase):
    def test_differenz_je_stunde_und_format(self):
        z = rechne(gut(("2026-12-01 06:00", 100), ("2026-12-01 06:30", 130), ("2026-12-01 07:10", 150)))
        self.assertEqual(z["2026-12-01|06"], {
            "schluessel": "L1|2026-12-01|06", "anlage": "L1", "datum": "2026-12-01", "stunde": "06:00", "gutteile": 30,
            "schlechtteile": None, "zaehler": 130, "stillstand_min": None, "stoercode": None, "stoerungen": None})
        self.assertEqual((z["2026-12-01|07"]["gutteile"], z["2026-12-01|07"]["zaehler"]), (20, 150))

    def test_punkt_zur_vollen_stunde_gehoert_zur_stunde_davor(self):
        z = rechne(gut(("2026-12-01 06:00", 0), ("2026-12-01 07:00", 60)))
        self.assertEqual({k: v["gutteile"] for k, v in z.items()}, {"2026-12-01|06": 60})

    def test_ruecksetzung_ueberlauf_korrektur(self):
        self.assertEqual(differenz(500, 12), (12, "ruecksetzung"))
        self.assertEqual(differenz(65530, 4, 65535), (10, "ueberlauf"))  # 65531 … 65535, 0 … 4
        self.assertEqual(differenz(30000, 4, 65535), (4, "ruecksetzung"))
        self.assertEqual(differenz(1000, 995), (0, "korrektur"))
        z = rechne(gut(("2026-12-01 06:00", 480), ("2026-12-01 06:20", 500), ("2026-12-01 06:40", 5), ("2026-12-01 06:50", 9)))
        self.assertEqual((z["2026-12-01|06"]["gutteile"], z["2026-12-01|06"]["zaehler"]), (29, 9))

    def test_luecke_ueber_stunden_verliert_nichts(self):
        z = rechne(gut(("2026-12-01 06:10", 0), ("2026-12-01 06:50", 40), ("2026-12-01 09:05", 200)))
        self.assertEqual({k: v["gutteile"] for k, v in z.items()}, {"2026-12-01|06": 40, "2026-12-01|09": 160})

    def test_gutteile_aus_gesamt_minus_schlecht(self):
        gesamt = gut(("2026-12-01 06:00", 1000), ("2026-12-01 06:59", 1100))
        gesamt.groesse = "zaehler"
        schlecht = gut(("2026-12-01 06:00", 10), ("2026-12-01 06:59", 13))
        schlecht.groesse = "schlechtteile"
        z = rechne(gesamt, schlecht)["2026-12-01|06"]
        self.assertEqual((z["gutteile"], z["schlechtteile"], z["zaehler"]), (97, 3, 1100))

    def test_mengen_werden_addiert(self):
        z = rechne(gut(("2026-12-01 06:00", 5), ("2026-12-01 06:59", 7), ("2026-12-01 07:00", 2), art=MENGE))
        self.assertEqual({k: (v["gutteile"], v["zaehler"]) for k, v in z.items()},
                         {"2026-12-01|06": (12, None), "2026-12-01|07": (2, None)})


class ZeitumstellungTests(unittest.TestCase):
    def test_herbst_zwei_zeilen_mit_eindeutigem_schluessel(self):
        start = t("2026-10-25 01:00")
        punkte = [(start + 600 * i, 10 * i) for i in range(5 * 6 + 1)]  # 5 Stunden, 60 Teile je Stunde
        z = rechne(gut(*punkte), ab="2026-10-25 00:00")
        self.assertEqual({k: v["gutteile"] for k, v in z.items()}, {
            "2026-10-25|01": 60, "2026-10-25|02": 60, "2026-10-25|02B": 60, "2026-10-25|03": 60, "2026-10-25|04": 60})
        self.assertEqual({v["stunde"] for k, v in z.items() if "|02" in k}, {"02:00"})

    def test_fruehjahr_laesst_eine_stunde_aus(self):
        start = t("2026-03-29 01:00")
        z = rechne(gut(*[(start + 600 * i, 10 * i) for i in range(13)]), ab="2026-03-29 00:00")
        self.assertEqual({k: v["gutteile"] for k, v in z.items()}, {"2026-03-29|01": 60, "2026-03-29|03": 60})

    def test_stoerung_ueber_die_doppelte_stunde(self):
        s = Signal("stoercode", ZUSTAND, [(t("2026-10-25 01:30"), "E1")], t("2026-10-25 03:30"))
        z = rechne(s, ab="2026-10-25 00:00")
        self.assertEqual([v["stillstand_min"] for v in z.values()], [30, 60, 60, 30])
        self.assertEqual([v["stoerungen"] for v in z.values()], [1, 0, 0, 0])

    def test_zone_mit_halber_stunde(self):
        from zoneinfo import ZoneInfo
        kolkata = ZoneInfo("Asia/Kolkata")
        beginn = stundenbeginn(t("2026-12-01 06:10"), kolkata)  # 10:40 in Kolkata
        self.assertEqual(zeitangaben("L1", beginn, kolkata)["schluessel"], "L1|2026-12-01|10")


class StoerungTests(unittest.TestCase):
    def test_stoerung_wird_auf_stunden_verteilt_und_laengster_code_gewinnt(self):
        z = rechne(stoerung(("2026-12-01 06:00", ""), ("2026-12-01 06:10", "E1"), ("2026-12-01 06:12", ""),
                            ("2026-12-01 06:20", "E1"), ("2026-12-01 06:22", ""), ("2026-12-01 06:50", "E2"),
                            ("2026-12-01 07:15", ""), bis="2026-12-01 07:30"))
        sechs, sieben = z["2026-12-01|06"], z["2026-12-01|07"]
        self.assertEqual((sechs["stillstand_min"], sechs["stoercode"], sechs["stoerungen"]), (14, "E2", 3))
        self.assertEqual((sieben["stillstand_min"], sieben["stoercode"], sieben["stoerungen"]), (15, "E2", 0))

    def test_laufende_stoerung_zaehlt_bis_zum_letzten_lebenszeichen(self):
        z = rechne(stoerung(("2026-12-01 06:30", "E1"), bis="2026-12-01 08:06"))
        self.assertEqual([v["stillstand_min"] for v in z.values()], [30, 60, 6])

    def test_unbekannte_zeit_ist_kein_stillstand_und_keine_neue_stoerung(self):
        z = rechne(stoerung(("2026-12-01 06:00", "E1"), ("2026-12-01 06:10", None), ("2026-12-01 06:40", "E1"),
                            bis="2026-12-01 06:45"))["2026-12-01|06"]
        self.assertEqual((z["stillstand_min"], z["stoerungen"]), (15, 1))

    def test_stoerung_und_steht_ueberlappen_ohne_doppelt_zu_zaehlen(self):
        z = rechne(stoerung(("2026-12-01 06:10", "E1"), ("2026-12-01 06:20", ""), bis="2026-12-01 06:59"),
                   stoerung(("2026-12-01 06:00", 1), ("2026-12-01 06:15", 0), ("2026-12-01 06:30", 1),
                            bis="2026-12-01 06:59", groesse="betrieb"))["2026-12-01|06"]
        self.assertEqual((z["stillstand_min"], z["stoercode"], z["stoerungen"]), (20, "E1", 1))

    def test_gueltigkeit_begrenzt_einen_haengenden_zustand(self):
        z = rechne(stoerung(("2026-12-01 06:00", "E1"), bis="2026-12-01 06:50", gueltig=600))
        self.assertEqual(z["2026-12-01|06"]["stillstand_min"], 10)
