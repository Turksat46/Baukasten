"""Der Plugin-Teil im Baukasten: python manage.py test baukasten_maschinendaten"""
import unittest

try:
    from builder.sdk import testing
except ImportError as exc:
    raise unittest.SkipTest("nur im Baukasten (python manage.py test baukasten_maschinendaten)") from exc

import sqlite3

from django.test import SimpleTestCase

from baukasten_maschinendaten.mesdemo import MesDemoDriver
from baukasten_maschinendaten.plugin import plugin


class Konform(testing.PluginContract):
    plugin = plugin


class MesDemoTests(SimpleTestCase):
    def frage(self, sql, url="mesdemo://"):
        conn = MesDemoDriver().connect(url, 5)
        self.addCleanup(conn.close)
        return conn.execute(sql).fetchall()

    def test_reproduzierbar_und_nur_lesend(self):
        alles = "SELECT * FROM prozesse ORDER BY teil_id, station"
        self.assertEqual(self.frage(alles), self.frage(alles))
        self.assertNotEqual(self.frage(alles), self.frage(alles, "mesdemo://?seed=2"))
        with self.assertRaises(sqlite3.OperationalError):
            self.frage("DELETE FROM teile")

    def test_rueckverfolgung_von_charge_zu_teilen(self):
        self.assertEqual(self.frage("SELECT count(*), count(DISTINCT teil_id) FROM teile"), [(500, 500)])
        quoten = self.frage("""SELECT c.charge, avg(p.ergebnis = 'n.i.O.') AS q, count(*) FROM chargen c
                               JOIN prozesse p ON p.teil_id = c.teil_id AND p.schritt = 'Verschraubung'
                               WHERE c.komponente = 'Schraubensatz' GROUP BY c.charge ORDER BY q DESC""")
        self.assertGreater(quoten[0][1], 0.2)   # die auffällige Charge
        self.assertLess(quoten[1][1], 0.05)
        self.assertEqual(quoten[0][2], 80)

    def test_adresse_aus_einstellungen_und_grenzen(self):
        d = MesDemoDriver()
        self.assertEqual(d.build_url({"teile": 10, "seed": "", "stand": None}), "mesdemo://?teile=10")
        self.assertEqual(self.frage("SELECT count(*) FROM teile", d.build_url({"teile": 10})), [(10,)])
        for falsch in ("teile=0", "teile=999999", "stand=gestern", "seed=x"):
            with self.assertRaises(ValueError):
                d.connect(f"mesdemo://?{falsch}", 5)

    def test_ueber_den_baukasten(self):
        from builder.anbindung import datasources, plugins
        plugins.load(extra=[plugin])
        self.addCleanup(plugins.load)
        ergebnis = datasources._run("mesdemo://?teile=20", "SELECT teil_id FROM teile WHERE linie = :linie", {"linie": "L1"}, 100, 5)
        self.assertEqual((ergebnis["columns"], len(ergebnis["rows"])), (["teil_id"], 10))
