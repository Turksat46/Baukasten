import asyncio
import importlib.util
import json
import re
import sqlite3
import sys
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from baukasten_maschinendaten import quellen
from baukasten_maschinendaten.konfig import Abschnitt, KonfigFehler, QuellenKonfig
from baukasten_maschinendaten.puffer import Puffer
from baukasten_maschinendaten.quellen import aus_json, klasse, lies_zahl, lies_zeit

from .hilfen import BERLIN, OrdnerTest, signal, t


def baue(art, signale, ordner=".", position=None, zone=BERLIN, einmal=True, **angaben):
    """Quelle ohne Gateway; gelieferte Pakete stehen in quelle.pakete."""
    q = klasse(art)(QuellenKonfig("q", art, Abschnitt(angaben, "[[quelle]]", ordner), signale, zone), position)
    q.pakete, q.halt, q.einmal = [], threading.Event(), einmal
    q.ausgabe = q.pakete.append
    return q


def werte(q):
    return [(w.signal, w.zeit, w.wert) for p in q.pakete for w in p.werte]


class LesenTests(unittest.TestCase):
    def test_zahlen(self):
        self.assertEqual([lies_zahl(w) for w in (5, "7", " 12,5 ", "3.0")], [5, 7, 12.5, 3])
        for falsch in (True, None, "", "abc", -1, float("nan"), float("inf")):
            with self.subTest(falsch), self.assertRaises(ValueError):
                lies_zahl(falsch)

    def test_zeiten(self):
        erwartet = t("2026-12-01 06:00")
        for roh in ("2026-12-01T06:00:00", "2026-12-01T05:00:00Z", "2026-12-01T06:00:00+01:00", erwartet, erwartet * 1000, str(int(erwartet))):
            with self.subTest(roh):
                self.assertEqual(lies_zeit(roh, BERLIN), erwartet)
        for falsch in ("gestern", None, True, float("nan")):
            with self.subTest(falsch), self.assertRaises(ValueError):
                lies_zeit(falsch, BERLIN)

    def test_json_pfad(self):
        self.assertEqual(aus_json(b'{"werte": [{"gut": 5}]}', "werte.0.gut"), 5)
        self.assertEqual(aus_json(b' 17 ', ""), "17")
        for falsch in (b"kein json", b"{}", b"[1]"):
            with self.assertRaises(ValueError):
                aus_json(falsch, "werte.gut")

    def test_fehlendes_zusatzpaket(self):
        for art, modul, angaben in (("mqtt", "paho.mqtt.client", {"host": "b"}), ("opcua", "asyncua", {"url": "opc.tcp://x"})):
            with self.subTest(art), mock.patch.dict(sys.modules, {modul: None}), self.assertRaisesRegex(KonfigFehler, "pip install"):
                baue(art, [signal()], **angaben)


class SimulatorTests(unittest.TestCase):
    SIGNALE = [signal(g, a) for a in ("L1", "L2") for g in ("gutteile", "schlechtteile", "zaehler", "stoercode", "betrieb")]
    ANGABEN = {"start": "2026-12-01T06:00:00", "ende": "2026-12-01T10:00:00", "pausen": ["09:00-09:15"], "anlagen": ["L1", "L2"]}

    def lauf(self, position=None, **k):
        q = baue("simulator", self.SIGNALE, position=position, **{**self.ANGABEN, **k})
        q.laufen()
        return q

    def test_gleicher_seed_gleiche_werte(self):
        self.assertEqual(werte(self.lauf()), werte(self.lauf()))
        self.assertNotEqual(werte(self.lauf()), werte(self.lauf(seed=2)))

    def test_neustart_setzt_nahtlos_fort(self):
        ganz = self.lauf()
        q = self.lauf(ende="2026-12-01T08:00:00")
        rest = self.lauf(position=q.pakete[-1].position)
        self.assertEqual(werte(q) + werte(rest), werte(ganz))

    def test_pause_steht_ohne_stoercode(self):
        q = self.lauf(stoerung_alle_min=0)
        steht = {z for s, z, w in werte(q) if s == "L1|betrieb" and not w}
        self.assertEqual((min(steht), max(steht)), (t("2026-12-01 09:00"), t("2026-12-01 09:14") + 50))


class CsvTests(OrdnerTest):
    KOPF = "zeit;linie;gut;code\n"

    def quelle(self, position=None, signale=None, **k):
        signale = signale or [signal(spalte="gut", wo_wert=""), signal("stoercode", spalte="code", wo_wert="")]
        return baue("csv", signale, self.ordner, position, **{"datei": "mes*.csv", "start": "2026-01-01", **k})

    def test_waechst_unvollstaendige_zeile_wartet(self):
        self.schreibe("mes.csv", self.KOPF + "2026-12-01 06:00;L1;10;\n2026-12-01 06:10;L1;2")
        q = self.quelle()
        q.lesen()
        self.assertEqual(werte(q), [("L1|gutteile", t("2026-12-01 06:00"), 10), ("L1|stoercode", t("2026-12-01 06:00"), "")])
        self.schreibe("mes.csv", self.KOPF + "2026-12-01 06:00;L1;10;\n2026-12-01 06:10;L1;20;E1\n")
        q = self.quelle(q.pakete[-1].position)
        q.lesen()
        self.assertEqual([w for *_x, w in werte(q)], [20, "E1"])
        q.pakete.clear()
        q.lesen()
        self.assertEqual(q.pakete, [])

    def test_kaputte_zeilen_und_fremde_anlagen(self):
        self.schreibe("mes.csv", self.KOPF + "quatsch;L1;1;\n\n2026-12-01 06:00;L2;5;\n2026-12-01 06:00;L1;x;\n2026-12-01 06:01;L1;;\n2026-12-01 06:02;L1;7;\n")
        q = self.quelle(signale=[signal(spalte="gut", wo_wert="")], spalte_anlage="linie")
        with self.assertLogs("maschinendaten.q", "WARNING"):
            q.lesen()
        self.assertEqual([w for *_x, w in werte(q)], [7])

    def test_doppelte_stunde_in_ortszeit(self):
        zeiten = ["01:50", "02:10", "02:50", "02:10", "02:50", "03:10"]
        self.schreibe("mes.csv", self.KOPF + "".join(f"2026-10-25 {z};L1;{i};\n" for i, z in enumerate(zeiten)))
        q = self.quelle(signale=[signal(spalte="gut", wo_wert="")])
        q.lesen()
        gelesen = [z for _s, z, _w in werte(q)]
        self.assertEqual([round((z - gelesen[0]) / 60) for z in gelesen], [0, 20, 60, 80, 120, 140])


class CsvMengenTests(OrdnerTest):
    """Zwei gleiche Buchungen in derselben Minute sind zwei. Jede Zeile zählt trotzdem genau einmal, auch nach
    Neustart, über Blockgrenzen hinweg und wenn die Datei noch einmal gelesen wird."""

    KOPF, ZEILE = "zeit;gut\n", "2026-12-01 06:10;5\n"

    def lies(self, position=None):
        q = baue("csv", [signal(art="menge", spalte="gut", wo_wert="")], self.ordner, position=position, datei="*.csv", start="2026-12-01T00:00:00")
        q.laufen()
        return q

    def summe(self, *laeufe):
        puffer = Puffer(":memory:", {"L1|gutteile": signal(art="menge")}, BERLIN)
        self.addCleanup(puffer.schliessen)
        for q in laeufe:
            puffer.aufnehmen(q.pakete, jetzt=t("2026-12-01 07:00"))
        puffer.rechnen()
        return sum(z.inhalt["gutteile"] for z in puffer.offene())

    def test_gleiche_zeilen_zaehlen_jede(self):
        self.schreibe("a.csv", self.KOPF + self.ZEILE * 3)
        self.assertEqual(self.summe(self.lies()), 15)
        self.assertEqual(self.summe(self.lies(), self.lies()), 15)  # ohne Leseposition noch einmal von vorn

    def test_neustart_und_blockgrenze(self):
        self.schreibe("a.csv", self.KOPF + self.ZEILE * 3)
        erster = self.lies()
        with open(self.ordner / "a.csv", "a", encoding="utf-8") as f:
            f.write(self.ZEILE * 2)
        self.assertEqual(self.summe(erster, self.lies(erster.pakete[-1].position)), 25)
        with mock.patch("baukasten_maschinendaten.quellen.zeilen.BLOCK", 2):
            self.assertEqual(self.summe(erster, self.lies()), 25)

    def test_zweite_datei_mit_derselben_zeile_ist_derselbe_export(self):
        self.schreibe("a.csv", self.KOPF + self.ZEILE * 2)
        self.schreibe("b.csv", self.KOPF + self.ZEILE * 2)
        self.assertEqual(self.summe(self.lies()), 10)


class SqlTests(OrdnerTest):
    ABFRAGE = "SELECT id, zeit, linie, gut FROM m WHERE id > :seit ORDER BY id"

    def setUp(self):
        super().setUp()
        self.db = sqlite3.connect(self.ordner / "mes.sqlite3")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE m (id INTEGER PRIMARY KEY, zeit TEXT, linie TEXT, gut INTEGER)")

    def fuege(self, *zeilen):
        self.db.executemany("INSERT INTO m (zeit, linie, gut) VALUES (?, 'L1', ?)", zeilen)
        self.db.commit()

    def quelle(self, position=None, **k):
        return baue("sql", [signal(art=k.pop("art_signal", "menge"), spalte="gut", wo_wert="")], self.ordner, position,
                    **{"url": "sqlite:///mes.sqlite3", "abfrage": self.ABFRAGE, "spalte_id": "id", "start": "2026-01-01", **k})

    def test_liest_weiter_wo_es_aufgehoert_hat(self):
        self.fuege(*[(f"2026-12-01 06:{i % 60:02d}:00", 1) for i in range(4500)])  # mehr als zwei Blöcke
        q = self.quelle()
        q.lesen()
        self.assertEqual(len(werte(q)), 4500)
        self.fuege(("2026-12-01 05:00:00", 3))  # verspätet gebucht, kommt über die Nummer trotzdem
        q = self.quelle(q.pakete[-1].position)
        q.lesen()
        self.assertEqual(werte(q), [("L1|gutteile", t("2026-12-01 05:00"), 3)])

    def test_nur_lesend(self):
        q = self.quelle()
        verbindung, _platzhalter = q.verbinder(q.url, ordner=q.ordner)
        with self.assertRaises(sqlite3.OperationalError):
            verbindung.execute("DELETE FROM m")
        verbindung.close()
        for falsch, meldung in (("DELETE FROM m WHERE id > :seit", "lesende"), ("SELECT 1; DELETE FROM m", "lesende"),
                                ("SELECT 1", "genau einmal")):
            with self.assertRaisesRegex(KonfigFehler, meldung):
                self.quelle(abfrage=falsch)

    def test_mengen_brauchen_eine_nummer_und_passwort_nicht_im_klartext(self):
        with self.assertRaisesRegex(KonfigFehler, "spalte_id"):
            self.quelle(spalte_id="")
        with self.assertRaisesRegex(KonfigFehler, "Passwort"):
            self.quelle(url="postgresql://leser:geheim@db/mes")

    def test_abfrage_ohne_fortschritt_haengt_nicht(self):
        self.fuege(("2026-12-01 06:00:00", 1))
        q = self.quelle(abfrage=self.ABFRAGE.replace("> :seit", ">= :seit"))
        with self.assertLogs("maschinendaten.q", "ERROR"):
            q.lesen()

    def test_nach_zeit_ohne_nummer_ueberspringt_die_zweideutige_stunde(self):
        self.fuege(("2026-10-25 01:50:00", 10), ("2026-10-25 02:10:00", 20), ("2026-10-25 03:10:00", 90))
        q = self.quelle(art_signal="zaehler", spalte_id="", abfrage="SELECT zeit, gut FROM m WHERE zeit > :seit ORDER BY zeit")
        q.lesen()
        self.assertEqual([w for *_x, w in werte(q)], [10, 90])


@unittest.skipUnless(importlib.util.find_spec("paho"), "paho-mqtt fehlt")
class MqttTests(unittest.TestCase):
    def quelle(self):
        return baue("mqtt", [signal(topic="l1/z", feld="gut", zeit_feld="ts"), signal("stoercode", topic="l1/s", feld="", zeit_feld=""),
                             signal("betrieb", topic="l1/z", feld="an", zeit_feld="ts")], host="broker", tls=False)

    def sende(self, q, topic, inhalt, retain=False):
        inhalt = inhalt if isinstance(inhalt, bytes) else json.dumps(inhalt).encode()
        q._nachricht(None, None, SimpleNamespace(topic=topic, payload=inhalt, retain=retain))

    def test_nachrichten_werden_zugeordnet(self):
        q = self.quelle()
        self.sende(q, "l1/z", {"gut": 17, "an": True, "ts": "2026-12-01T06:00:00"})
        self.sende(q, "l1/s", b"0")
        self.sende(q, "l1/s", b"E17")
        self.sende(q, "fremd", b"1")
        zeit = t("2026-12-01 06:00")
        self.assertEqual(werte(q)[:2], [("L1|gutteile", zeit, 17), ("L1|betrieb", zeit, 1)])
        self.assertEqual([w for *_x, w in werte(q)[2:]], ["", "E17"])

    def test_kaputte_nachricht_beendet_den_empfang_nicht(self):
        q = self.quelle()
        with self.assertLogs("maschinendaten.q", "WARNING"):
            for inhalt in (b"\xff\xfe", b"{}", {"gut": "x", "an": 1, "ts": 1}, {"gut": 1, "an": 1, "ts": "x"}):
                self.sende(q, "l1/z", inhalt)
        self.sende(q, "l1/z", {"gut": 18, "an": 0, "ts": "2026-12-01T06:00:00"})
        self.assertEqual(werte(q)[-2][2], 18)

    def test_aufbewahrter_zustand_gilt_ab_jetzt(self):
        q = self.quelle()
        self.sende(q, "l1/z", {"gut": 5, "an": 0, "ts": "2020-01-01T00:00:00"}, retain=True)
        zeiten = {s: z for s, z, _w in werte(q)}
        self.assertAlmostEqual(zeiten["L1|betrieb"], time.time(), delta=5)
        self.assertLess(zeiten["L1|gutteile"], t("2020-01-02 00:00"))

    def test_verbinden_abonniert_und_sendet_nie(self):
        q = self.quelle()
        client = mock.Mock()
        q._verbunden(client, None, None, SimpleNamespace(is_failure=False), None)
        self.assertTrue(q.pakete[0].unterbrochen)
        client.subscribe.assert_called_once_with([("l1/z", 1), ("l1/s", 1)])
        with mock.patch.object(q.mqtt, "Client", return_value=client):
            q.halt.set()
            q.laufen()
        client.publish.assert_not_called()

    def test_platzhalter_im_thema(self):
        with self.assertRaisesRegex(KonfigFehler, "Platzhalter"):
            baue("mqtt", [signal(topic="l1/#", feld="", zeit_feld="")], host="b")


class MengenTests(unittest.TestCase):
    """Mengen aus MQTT und OPC UA: Was der Broker oder Server wiederholt, darf nicht noch einmal zählen. Die
    Zusatzpakete sind hier Attrappen, damit die Tests überall laufen."""

    def mqtt(self, **wo):
        paho = mock.MagicMock()
        module = {"paho": paho, "paho.mqtt": paho.mqtt, "paho.mqtt.client": paho.mqtt.client}
        with mock.patch.dict(sys.modules, module):
            return baue("mqtt", [signal(art="menge", topic="l1/b", feld="gut", **wo)], host="b", tls=False)

    def test_mqtt_menge_braucht_zeit(self):
        with self.assertRaisesRegex(KonfigFehler, "zeit_feld"):
            self.mqtt(zeit_feld="")

    def test_mqtt_wiederholte_buchung_zaehlt_einmal(self):
        q = self.mqtt(zeit_feld="ts")
        for inhalt, retain in (({"gut": 5, "ts": "2026-12-01T06:10:00", "nr": 1}, False), ({"gut": 5, "ts": "2026-12-01T06:10:00", "nr": 1}, False),
                               ({"gut": 5, "ts": "2026-12-01T06:10:00", "nr": 2}, False), ({"gut": 9, "ts": "2026-12-01T06:20:00", "nr": 3}, True)):
            q._nachricht(None, None, SimpleNamespace(topic="l1/b", payload=json.dumps(inhalt).encode(), retain=retain))
        puffer = Puffer(":memory:", {"L1|gutteile": signal(art="menge")}, BERLIN)
        self.addCleanup(puffer.schliessen)
        puffer.aufnehmen(q.pakete, jetzt=t("2026-12-01 07:00"))
        puffer.rechnen()
        self.assertEqual([z.inhalt["gutteile"] for z in puffer.offene()], [10])

    def test_opcua_erster_wert_ohne_zeit_zaehlt_nicht(self):
        ua = mock.MagicMock()
        ua.ua.UaError = type("UaError", (Exception,), {})
        with mock.patch.dict(sys.modules, {"asyncua": ua}):
            q = baue("opcua", [signal(art="menge", node="i=1")], url="opc.tcp://x")

        def melde(wert, zeit=None):
            angabe = SimpleNamespace(SourceTimestamp=zeit, StatusCode=None)
            q.datachange_notification(SimpleNamespace(nodeid=1), wert, SimpleNamespace(monitored_item=SimpleNamespace(Value=angabe)))

        for _verbindung in range(3):
            q.knoten, q.gesehen = {1: q.signale[0]}, set()
            melde(5)
        self.assertEqual(werte(q), [])
        melde(7)
        q.gesehen = set()
        melde(8, datetime(2026, 12, 1, 5, 0))
        self.assertEqual([w for *_x, w in werte(q)], [7, 8])


@unittest.skipUnless(importlib.util.find_spec("asyncua"), "asyncua fehlt")
class OpcUaTests(unittest.TestCase):
    """Gegen einen echten kleinen OPC-UA-Server aus asyncua."""

    def test_abonniert_zaehler_und_stoercode(self):
        asyncio.run(asyncio.wait_for(self._lauf(), 60))

    async def _lauf(self):
        from asyncua import Server, ua
        server = Server()
        await server.init()
        server.set_endpoint("opc.tcp://127.0.0.1:48405")
        server.set_security_policy([ua.SecurityPolicyType.NoSecurity])
        objekt = await server.nodes.objects.add_object(2, "Linie")
        zaehler = await objekt.add_variable(2, "Z", 100)
        stoerung = await objekt.add_variable(2, "S", "")
        q = baue("opcua", [signal("zaehler", node=zaehler.nodeid.to_string()),
                           signal("stoercode", node=stoerung.nodeid.to_string()),
                           signal("gutteile", node="ns=2;s=gibtsnicht")], url="opc.tcp://127.0.0.1:48405", abtastung_ms=100)
        async with server:
            lauf = asyncio.create_task(asyncio.to_thread(q.laufen))
            await self.warte(lambda: len(werte(q)) >= 2, lauf)
            self.assertTrue(q.pakete[0].unterbrochen)
            await zaehler.write_value(105)
            await stoerung.write_value("E9")
            await self.warte(lambda: len(werte(q)) >= 4, lauf)
            await server.write_attribute_value(stoerung.nodeid, ua.DataValue(ua.Variant("E9", ua.VariantType.String), ua.StatusCode(ua.StatusCodes.BadCommunicationError)))
            await self.warte(lambda: len(werte(q)) >= 5, lauf)
            q.halt.set()
            await lauf
        self.assertEqual({(s, w) for s, _z, w in werte(q)},
                         {("L1|zaehler", 100), ("L1|zaehler", 105), ("L1|stoercode", ""), ("L1|stoercode", "E9"), ("L1|stoercode", None)})
        for _s, zeit, _w in werte(q):
            self.assertAlmostEqual(zeit, time.time(), delta=60)

    async def warte(self, fertig, lauf):
        while not fertig():
            if lauf.done():
                lauf.result()
                self.fail("Quelle hat zu früh aufgehört")
            await asyncio.sleep(0.05)

    def test_ungueltige_knotenadresse(self):
        with self.assertRaisesRegex(KonfigFehler, "Knoten-Adresse"):
            baue("opcua", [signal(node="Linie4 Zaehler")], url="opc.tcp://x")

    def test_verbindungsabbruch_wird_gemeldet(self):
        q = baue("opcua", [signal(node="ns=2;s=Z")], url="opc.tcp://127.0.0.1:1")
        with self.assertRaises(Exception):  # noqa: B017 - je nach asyncua-Version OSError oder UaError
            q.laufen()


class NurLesendTests(unittest.TestCase):
    def test_kein_adapter_schreibt_zur_maschine(self):
        """Wächter: In den Adaptern kommt kein Schreib-, Methoden- oder Sendeaufruf vor."""
        verboten = re.compile(r"\.(write_\w+|set_value|set_data_value|write|call_method|call|publish|executemany|commit)\(")
        for datei in Path(quellen.__file__).parent.glob("*.py"):
            self.assertEqual(verboten.findall(datei.read_text(encoding="utf-8")), [], datei.name)
