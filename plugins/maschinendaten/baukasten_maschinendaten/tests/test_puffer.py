import random

from baukasten_maschinendaten.puffer import Messwert, Paket, Puffer, PufferFehler
from baukasten_maschinendaten.verdichten import MENGE

from .hilfen import BERLIN, OrdnerTest, signal, t

SPAETER = t("2026-12-31 00:00")


class PufferTest(OrdnerTest):
    def puffer(self, *signale, name="p.sqlite3", **k):
        signale = signale or (signal(),)
        p = Puffer(self.ordner / name, {s.name: s for s in signale}, BERLIN, **k)
        self.addCleanup(p.schliessen)
        return p

    def gib(self, p, *punkte, groesse="gutteile", stand=None, **k):
        p.aufnehmen([Paket("q", [Messwert(f"L1|{groesse}", t(z) if isinstance(z, str) else z, w) for z, w in punkte],
                           t(stand) if stand else None, **k)], jetzt=SPAETER)

    def werte(self, p, feld="gutteile"):
        p.rechnen()
        return {z.schluessel.split("|", 1)[1]: z.inhalt[feld] for z in p.offene(SPAETER, 10_000)}


class PunkteTests(PufferTest):
    def test_gleiche_nachricht_mehrfach_zaehlt_einmal(self):
        p = self.puffer()
        for _ in range(3):
            self.gib(p, ("2026-12-01 06:00", 0), ("2026-12-01 06:10", 10), ("2026-12-01 06:20", 25))
        self.assertEqual(self.werte(p), {"2026-12-01|06": 25})

    def test_neustart_ohne_doppelzaehlung(self):
        p = self.puffer()
        self.gib(p, ("2026-12-01 06:00", 0), ("2026-12-01 06:10", 10))
        p.rechnen()
        p.schliessen()
        p = self.puffer()
        self.gib(p, ("2026-12-01 06:10", 10), ("2026-12-01 06:50", 40), ("2026-12-01 07:05", 45))
        self.assertEqual(self.werte(p), {"2026-12-01|06": 40, "2026-12-01|07": 5})

    def test_verspaeteter_wert_wandert_in_seine_stunde(self):
        p = self.puffer()
        self.gib(p, ("2026-12-01 06:00", 0), ("2026-12-01 07:30", 90))
        self.assertEqual(self.werte(p), {"2026-12-01|06": 0, "2026-12-01|07": 90})
        self.gib(p, ("2026-12-01 06:55", 55))
        self.assertEqual(self.werte(p), {"2026-12-01|06": 55, "2026-12-01|07": 35})

    def test_zu_spaete_und_kuenftige_werte_werden_verworfen(self):
        p = self.puffer(nachlauf_h=2)
        self.gib(p, ("2026-12-01 06:00", 0), ("2026-12-01 12:00", 100))
        self.werte(p)
        with self.assertLogs("maschinendaten.puffer", "WARNING"):
            self.gib(p, ("2026-12-01 07:00", 50), (SPAETER + 3600, 999))
        self.assertEqual(p.verworfen, 2)
        self.assertEqual(sum(self.werte(p).values()), 100)

    def test_reihenfolge_und_verdichtung_aendern_das_ergebnis_nicht(self):
        """Zufällige Zähler mit Rücksetzungen: jede Lieferreihenfolge ergibt dieselben Stunden, und die
        Summe stimmt mit der wirklichen Produktion überein."""
        for seed in range(15):
            zufall = random.Random(seed)
            zeit, stand, gesamt, punkte = t("2026-12-01 05:00"), 0, 0, [(t("2026-12-01 05:00"), 0)]
            for _ in range(1500):
                zeit += zufall.choice((1, 3, 7, 40))
                if zufall.random() < 0.01:
                    stand = 0
                neu = zufall.choice((0, 1, 1, 2))
                stand, gesamt = stand + neu, gesamt + neu
                punkte.append((zeit, stand))
            geordnet = self.puffer(name=f"a{seed}")
            for i in range(0, len(punkte), 100):
                self.gib(geordnet, *punkte[i:i + 100])
                geordnet.rechnen()
            gemischt = self.puffer(name=f"b{seed}")
            durcheinander = punkte + zufall.sample(punkte, 200)
            zufall.shuffle(durcheinander)
            for i in range(0, len(durcheinander), 100):
                self.gib(gemischt, *durcheinander[i:i + 100])
                gemischt.rechnen()
            a, b = self.werte(geordnet), self.werte(gemischt)
            self.assertEqual(a, b)
            # Eine Rücksetzung kurz nach einer anderen (kleiner Zähler) kann als Korrektur gelten; sonst exakt.
            self.assertAlmostEqual(sum(a.values()), gesamt, delta=3)

    def test_schnelle_werte_bleiben_klein_gespeichert(self):
        p = self.puffer()
        beginn = t("2026-12-01 06:00")
        self.gib(p, *[(beginn + i * 0.1, i) for i in range(36_001)])
        self.assertLessEqual(p.db.execute("SELECT count(*) FROM punkte").fetchone()[0], 125)
        self.assertEqual(self.werte(p), {"2026-12-01|06": 36_000})

    def test_alte_punkte_werden_geloescht_anker_bleibt(self):
        p = self.puffer(nachlauf_h=1)
        beginn = t("2026-12-01 00:00")
        for h in range(48):
            self.gib(p, *[(beginn + h * 3600 + i * 60, h * 60 + i) for i in range(60)])
            p.rechnen()
        self.assertLess(p.db.execute("SELECT count(*) FROM punkte").fetchone()[0], 200)
        self.assertEqual(sum(self.werte(p).values()), 48 * 60 - 1)

    def test_mengen_mit_gleicher_zeit_und_kennung(self):
        p = self.puffer(signal(art=MENGE))
        zeit = t("2026-12-01 06:10")
        werte = [Messwert("L1|gutteile", zeit, 5, "1"), Messwert("L1|gutteile", zeit, 5, "2")]
        for _ in range(2):
            p.aufnehmen([Paket("q", werte)], jetzt=SPAETER)
        self.assertEqual(self.werte(p), {"2026-12-01|06": 10})

    def test_paket_wird_ganz_oder_gar_nicht_gespeichert(self):
        p = self.puffer()
        with self.assertRaises(TypeError):
            self.gib(p, ("2026-12-01 06:00", 0), position={"x": object()})
        self.assertEqual(p.db.execute("SELECT count(*) FROM punkte").fetchone()[0], 0)
        self.gib(p, ("2026-12-01 06:00", 0), position={"bis": 7})
        self.assertEqual(p.position("q"), {"bis": 7})


class ZustandTests(PufferTest):
    def test_neustart_waehrend_einer_stoerung(self):
        """06:00–06:20 gestört, Gateway aus bis 06:50, danach weiter gestört: 20 + 5 min, eine Störung."""
        p = self.puffer(signal("stoercode"))
        self.gib(p, ("2026-12-01 06:00", "E1"), groesse="stoercode", stand="2026-12-01 06:20")
        p.rechnen()
        p.schliessen()
        p = self.puffer(signal("stoercode"))
        self.gib(p, unterbrochen=True)
        self.gib(p, ("2026-12-01 06:50", "E1"), groesse="stoercode", stand="2026-12-01 06:55")
        self.assertEqual(self.werte(p, "stillstand_min"), {"2026-12-01|06": 25})
        self.assertEqual(self.werte(p, "stoerungen"), {"2026-12-01|06": 1})

    def test_stoerung_ueber_die_stundengrenze_zaehlt_nicht_neu(self):
        p = self.puffer(signal("stoercode"))
        beginn = t("2026-12-01 05:30")
        for i in range(0, 5400, 10):  # alle 10 s derselbe Zustand, auch genau um 06:00
            self.gib(p, (beginn + i, "E1"), groesse="stoercode")
            if i % 600 == 0:
                p.rechnen()
        self.assertEqual(self.werte(p, "stoerungen"), {"2026-12-01|05": 1, "2026-12-01|06": 0})

    def test_lebenszeichen_fuehrt_die_laufende_stunde_fort(self):
        p = self.puffer(signal("stoercode"))
        self.gib(p, ("2026-12-01 06:00", "E1"), groesse="stoercode")
        for stand, erwartet in (("06:10", 10), ("06:40", 40)):
            self.gib(p, stand=f"2026-12-01 {stand}")
            self.assertEqual(self.werte(p, "stillstand_min"), {"2026-12-01|06": erwartet})


class DateiTests(PufferTest):
    def test_zweites_gateway_auf_demselben_puffer_wird_abgewiesen(self):
        self.puffer()
        with self.assertRaisesRegex(PufferFehler, "in Benutzung"):
            self.puffer()

    def test_beschaedigter_puffer(self):
        self.schreibe("p.sqlite3", "das ist keine Datenbank" * 100)
        with self.assertRaisesRegex(PufferFehler, "beschädigt"):
            self.puffer()
