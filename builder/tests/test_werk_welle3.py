"""Werks-Apps der Welle 3 als Ablauf: Rückverfolgbarkeit, Werkzeug-Standzeiten, Störungswissen, Schichtbericht.

Alle Skripte laufen wirklich im Kindprozess, ausgelöst wie im Betrieb: Seite öffnen, Formular absenden, Button, Zeitplan.
"""
import re
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from unittest import mock
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone

from ..models import App, Entity, Record, Script
from ..scripting import triggers
from .base import TestCase
from .test_werk_welle2 import laden, um

RV, WZ, SW, SB, FT = "gmd-rueckverfolgung", "gmd-werkzeuge", "gmd-stoerwissen", "gmd-schichtbericht", "gmd-fehlerteile"


class Welle3Base(TestCase):
    APPS = ""

    @classmethod
    def setUpTestData(cls):
        cls.chef = User.objects.create_superuser("chef", password="x")
        cls.ausgabe = laden(cls.APPS)
        cls.werker = User.objects.create_user("werker", password="x", first_name="Wera", last_name="Werk")

    def setUp(self):
        self.client.force_login(self.werker)

    def test_loads_without_warnings(self):
        for zeile in self.ausgabe.splitlines():
            self.assertRegex(zeile, "^gmd-")

    def eintraege(self, app, tabelle, **data):
        return Record.objects.filter(entity__app__slug=app, entity__slug=tabelle, **{f"data__{k}": v for k, v in data.items()})

    def neu(self, app, tabelle, **data):
        return Record.objects.create(entity=Entity.objects.get(app__slug=app, slug=tabelle), data=data)

    def seite(self, app, seite, **params):
        response = self.client.get(reverse("page", args=[app, seite]), params)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "block-error")
        return response.content.decode()

    def hinweis(self, html):
        """(Farbe, Text) des ersten Hinweis-Bausteins."""
        treffer = re.search(r'class="[^"]*notice-(\w+)[^"]*"(.*?)</(?:section|div|aside)>', html, re.S)
        return treffer[1], re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", treffer[0]))

    def entziehe(self, quelle, tabelle, app):
        Entity.objects.get(app__slug=quelle, slug=tabelle).shared_apps.remove(App.objects.get(slug=app))

    def button(self, app, name, **params):
        """Drückt einen Skript-Button und gibt die Meldungen zurück."""
        url = reverse("run_script", args=[app, name])
        response = self.client.post(url, params, follow=True)
        self.assertEqual(response.status_code, 200)
        return " ".join(str(m) for m in response.context["messages"])

    def zeitplan(self, app):
        script = Script.objects.get(app__slug=app, trigger=Script.SCHEDULE)
        result = triggers.execute(script, Script.SCHEDULE)
        self.assertTrue(result.ok, result.error)
        return result

    def nicht_schreibbar(self, app, tabelle):
        record = self.eintraege(app, tabelle).first()
        anzahl, vorher = self.eintraege(app, tabelle).count(), dict(record.data)
        for user in (self.werker, self.chef):
            self.client.force_login(user)
            self.assertGreaterEqual(self.client.post(reverse("record_create", args=[app, tabelle]), {}).status_code, 400)
            for name in ("record_edit", "record_delete"):
                self.assertGreaterEqual(self.client.post(reverse(name, args=[app, tabelle, record.pk]), {}).status_code, 400)
        record.refresh_from_db()
        self.assertEqual((self.eintraege(app, tabelle).count(), record.data), (anzahl, vorher))


class RueckverfolgungTests(Welle3Base):
    APPS = "gmd-fehlerteile,gmd-rueckverfolgung"

    def teil(self, dmc="TEST-1", charge="C-GUT", ergebnis="i. O."):
        self.neu(RV, "teile", dmc=dmc, teil="Lenkgetriebe", ergebnis=ergebnis, standort="Versandlager")
        self.neu(RV, "prozessschritte", dmc=dmc, nr=1, schritt="Verschraubung", merkmal="Drehmoment", wert=21.4, ergebnis=ergebnis)
        self.neu(RV, "komponenten", dmc=dmc, komponente="Gehäuse", charge=charge, standort="Versandlager")

    def lebenslauf(self, code):
        """Wie am Scanner: scannen, der Weiterleitung folgen."""
        response = self.client.get(reverse("scan", args=[RV, "teile"]),
                                   {"code": code, "feld": "dmc", "seite": "lebenslauf", "leer": "1"})
        self.assertEqual(response.status_code, 302)
        response = self.client.get(response["Location"])
        self.assertNotContains(response, "block-error")
        return response.content.decode()

    def test_good_part_is_green(self):
        self.teil()
        html = self.lebenslauf("TEST-1")
        self.assertEqual(self.hinweis(html)[0], "success")
        self.assertIn("C-GUT", html)
        self.assertIn("21,4", html)

    def test_lower_case_scan_shows_the_same_part_and_its_block(self):
        self.teil(charge="C-SPERR")
        self.neu(FT, "sperrungen", nummer="SP-X", los="C-SPERR", grund="Lunker", status="Gesperrt")
        farbe, text = self.hinweis(self.lebenslauf("test-1"))
        self.assertEqual(farbe, "danger")
        self.assertIn("SP-X", text)

    def test_every_reason_turns_red(self):
        for i, (status, farbe) in enumerate([("Gesperrt", "danger"), ("In Klärung", "danger"), (None, "danger"), ("Freigegeben", "success")]):
            with self.subTest(sperrung=status):
                self.teil(f"S-{i}", charge=f"C-{i}")
                self.neu(FT, "sperrungen", nummer=f"SP-{i}", los=f"C-{i}", grund="x", status=status)
                self.assertEqual(self.hinweis(self.lebenslauf(f"S-{i}"))[0], farbe)
        for i, (status, farbe) in enumerate([("Offen", "danger"), (None, "danger"), ("Verschrottet", "danger"), ("Sonderfreigabe", "success")]):
            with self.subTest(fehlerteil=status):
                self.teil(f"F-{i}")
                self.neu(FT, "fehlerteile", dmc=f"F-{i}", status=status)
                self.assertEqual(self.hinweis(self.lebenslauf(f"F-{i}"))[0], farbe)
        self.teil("P-1", ergebnis="n. i. O.")
        farbe, text = self.hinweis(self.lebenslauf("P-1"))
        self.assertEqual(farbe, "danger")
        self.assertIn("Verschraubung Drehmoment", text)

    def test_only_a_clear_ok_from_the_source_is_green(self):
        """Ein anderes MES schreibt „n.i.O.“, „NOK“ oder gar nichts."""
        for i, (ergebnis, farbe) in enumerate([("i.O.", "success"), ("IO", "success"), ("n.i.O.", "danger"), ("NOK", "danger"), (None, "danger"), ("", "danger")]):
            with self.subTest(ergebnis=ergebnis):
                self.teil(f"E-{i}", ergebnis=ergebnis)
                self.assertEqual(self.hinweis(self.lebenslauf(f"E-{i}"))[0], farbe)
        self.neu(RV, "teile", dmc="OHNE-SCHRITTE", ergebnis="i. O.")
        self.assertEqual(self.hinweis(self.lebenslauf("OHNE-SCHRITTE"))[0], "warning")
        self.teil("SCHRITT-NOK")
        self.neu(RV, "prozessschritte", dmc="SCHRITT-NOK", schritt="Endprüfung", merkmal="Lenkmoment", ergebnis="n.i.O.")
        self.assertEqual(self.hinweis(self.lebenslauf("SCHRITT-NOK"))[0], "danger")

    def test_unknown_part_is_never_green(self):
        farbe, text = self.hinweis(self.lebenslauf("GIBTS-NICHT"))
        self.assertEqual(farbe, "warning")
        self.assertIn("nicht gefunden", text)
        self.neu(FT, "fehlerteile", dmc="NUR-FEHLER", status="Offen")  # gemeldet, aber nicht gespiegelt
        self.assertEqual(self.hinweis(self.lebenslauf("NUR-FEHLER"))[0], "danger")
        self.assertEqual(self.hinweis(self.seite(RV, "lebenslauf"))[0], "info")
        self.assertNotIn("<script>alert", self.lebenslauf("<script>alert(1)</script>"))

    def test_without_share_it_says_unchecked_instead_of_green(self):
        self.teil()
        self.entziehe(FT, "sperrungen", RV)
        response = self.client.get(reverse("page", args=[RV, "lebenslauf"]), {"code": "TEST-1"})
        farbe, text = self.hinweis(response.content.decode())
        self.assertEqual(farbe, "warning")
        self.assertIn("nicht vollständig geprüft", text)
        self.assertIn("Sperrungen", text)
        farbe, text = self.hinweis(self.client.get(reverse("page", args=[RV, "charge"]), {"code": "C-GUT"}).content.decode())
        self.assertIn("nicht prüfen", text)

    def test_batch_finds_all_parts(self):
        for i in range(3):
            self.teil(f"T-{i}", charge="C-9")
        self.eintraege(RV, "komponenten", dmc="T-2").update(data={"dmc": "T-2", "charge": "C-9", "standort": "Ausgeliefert"})
        html = self.seite(RV, "charge", code="C-9")
        farbe, text = self.hinweis(html)
        self.assertEqual(farbe, "info")
        self.assertIn("C-9: 3 Teile betroffen", text)
        self.assertIn("2 Versandlager, 1 Ausgeliefert", text)
        for i in range(3):
            self.assertIn(f"T-{i}", html)
        self.neu(FT, "sperrungen", nummer="SP-9", los="C-9", grund="Riss", status="Gesperrt")
        self.assertEqual(self.hinweis(self.seite(RV, "charge", code="C-9"))[0], "danger")
        self.assertEqual(self.hinweis(self.seite(RV, "charge", code="C-LEER"))[0], "warning")
        self.seite(RV, "charge")

    def test_mirrored_tables_are_read_only(self):
        for tabelle in ("teile", "prozessschritte", "komponenten", "chargen"):
            with self.subTest(tabelle=tabelle):
                self.nicht_schreibbar(RV, tabelle)

    def test_empty_app(self):
        Record.objects.all().delete()
        for seite in ("scannen", "charge", "quelle"):
            self.seite(RV, seite)
        self.assertEqual(self.hinweis(self.lebenslauf("TEST-1"))[0], "warning")


class WerkzeugTests(Welle3Base):
    APPS = "gmd-stammdaten,gmd-werkzeuge"

    def setUp(self):
        super().setUp()
        self.eintraege(WZ, "werkzeuge").delete()
        self.eintraege(WZ, "wechsel").delete()
        self.eintraege("gmd-stammdaten", "maschinenstunden").delete()
        self.anlagen = {r.data["kurzname"]: r.pk for r in self.eintraege("gmd-stammdaten", "anlagen")}

    def stunde(self, stunde, zaehler, gut=0, tage=1, anlage="LG-SCHRAUB-1"):
        datum = (timezone.localdate() - timedelta(days=tage)).isoformat()
        return self.neu("gmd-stammdaten", "maschinenstunden", anlage=anlage, datum=datum, stunde=f"{stunde:02d}:00", zaehler=zaehler,
                        gutteile=gut, schlechtteile=0)

    def werkzeug(self, **extra):
        response = self.client.post(reverse("record_create", args=[WZ, "werkzeuge"]), {
            "nummer": "WZ-T", "bezeichnung": "Nuss", "typ": "Schraubernuss", "anlage": self.anlagen["LG-SCHRAUB-1"], "standmenge": 1000, **extra})
        self.assertEqual(response.status_code, 302)
        return self.eintraege(WZ, "werkzeuge").latest("id")

    def wechsel(self, werkzeug, **extra):
        """Werkzeug scannen, im vorbelegten Formular den Grund wählen, speichern."""
        response = self.client.get(reverse("scan", args=[WZ, "wechsel"]), {"code": werkzeug.data["nummer"], "feld": "werkzeug", "modus": "new",
                                                                           "vorbelegung": "datum=heute; schicht=aktuelle-schicht"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(f'value="{werkzeug.pk}" selected', self.client.get(response["Location"]).content.decode())
        response = self.client.post(response["Location"], {"werkzeug": werkzeug.pk, "datum": timezone.localdate().isoformat(), "grund": "Bruch", **extra})
        self.assertEqual(response.status_code, 302)
        return self.eintraege(WZ, "wechsel").latest("id")

    def bearbeite(self, record, **daten):
        felder = {k: v for k, v in record.data.items() if k in ("werkzeug", "datum", "schicht", "grund") and v}
        response = self.client.post(reverse("record_edit", args=[WZ, "wechsel", record.pk]), {**felder, **daten})
        self.assertEqual(response.status_code, 302)
        record.refresh_from_db()

    def stand(self, werkzeug):
        werkzeug.refresh_from_db()
        return werkzeug.data.get("stueck"), werkzeug.data["ampel"][2:]

    def test_schedule_counts_and_sets_traffic_light(self):
        self.stunde(6, 5000)
        w = self.werkzeug()
        self.assertEqual(self.stand(w), (0, "Im Soll"))  # beginnt beim jetzigen Zählerstand
        for stunde, zaehler, soll in [(7, 5799, (799, "Im Soll")), (8, 5800, (800, "Bald fällig")), (9, 6000, (1000, "Fällig"))]:
            self.stunde(stunde, zaehler)
            self.zeitplan(WZ)
            self.assertEqual(self.stand(w), soll)
        self.assertEqual((w.data["auslastung"], w.data["rest"]), (100, 0))
        self.zeitplan(WZ)
        self.assertEqual(self.stand(w), (1000, "Fällig"))
        self.assertIn("WZ-T", self.seite(WZ, "faellig"))

    def test_runs_in_the_background_command(self):
        self.stunde(6, 100)
        w = self.werkzeug()
        self.stunde(7, 350)
        Script.objects.update(last_run_at=None)
        self.assertEqual(triggers.run_due(), 1)
        self.assertEqual(self.stand(w)[0], 250)
        self.assertEqual(triggers.run_due(), 0)  # erst nach 15 Minuten wieder

    def test_counter_reset_keeps_what_was_counted(self):
        self.stunde(6, 900_000)
        w = self.werkzeug()
        self.stunde(7, 900_300, gut=300)
        self.zeitplan(WZ)
        self.stunde(8, 120, gut=120)  # Steuerung getauscht: Zähler beginnt bei 0
        self.stunde(9, 200, gut=80)
        self.zeitplan(WZ)
        self.assertEqual(self.stand(w), (500, "Im Soll"))
        self.zeitplan(WZ)
        self.assertEqual(self.stand(w)[0], 500)
        self.assertEqual(self.wechsel(w).data["stueck"], 500)
        self.assertEqual(self.stand(w)[0], 0)

    def test_counter_reset_and_other_hours_in_one_run(self):
        self.stunde(6, 1000)
        w = self.werkzeug()
        for stunde, zaehler, gut in [(7, 1100, 100), (8, 50, 50), (9, 90, 40), (10, 30, 30)]:  # zweimal genullt
            self.stunde(stunde, zaehler, gut)
        self.zeitplan(WZ)
        self.assertEqual(self.stand(w)[0], 220)

    def test_without_counter_data(self):
        w = self.werkzeug()
        self.assertEqual(self.stand(w), (None, "Kein Zähler"))
        self.zeitplan(WZ)
        self.assertEqual(self.stand(w), (None, "Kein Zähler"))
        self.assertEqual(self.wechsel(w).data["stueck"], 0)
        self.eintraege(WZ, "werkzeuge").delete()
        self.eintraege(WZ, "wechsel").delete()
        self.zeitplan(WZ)
        for seite in ("faellig", "wechsel", "auswertung", "werkzeuge"):
            self.seite(WZ, seite)

    def test_change_sets_zero_and_editing_does_not_book_again(self):
        self.stunde(6, 100)
        w = self.werkzeug()
        self.stunde(7, 700)  # noch nicht übernommen: Der Wechsel holt es selbst
        r = self.wechsel(w)
        self.assertEqual((r.data["stueck"], r.data["soll"], r.data["erreicht"], r.data["typ"]), (600, 1000, 60, "Schraubernuss"))
        self.assertEqual(self.stand(w), (0, "Im Soll"))
        self.stunde(8, 750)
        self.zeitplan(WZ)
        self.bearbeite(r, grund="Verschleiß", bemerkung="Nachtrag")
        self.assertEqual((r.data["grund"], r.data["stueck"]), ("Verschleiß", 600))
        self.assertEqual(self.stand(w)[0], 50)
        self.assertIn("Verschleiß (1×)", self.seite(WZ, "auswertung"))

    def test_tool_of_a_booked_change_stays(self):
        self.stunde(6, 100)
        w, anderes = self.werkzeug(), self.werkzeug(nummer="WZ-U")
        self.stunde(7, 300)
        self.zeitplan(WZ)
        r = self.wechsel(w)
        self.bearbeite(r, werkzeug=anderes.pk)
        self.assertEqual(r.data["werkzeug"], w.pk)
        self.assertEqual(self.stand(anderes)[0], 200)

    def test_cancel_counts_on_once_and_only_the_last_change(self):
        self.stunde(6, 100)
        w = self.werkzeug()
        self.stunde(7, 700)
        erster = self.wechsel(w)
        self.stunde(8, 750)
        self.zeitplan(WZ)
        zweiter = self.wechsel(w)
        self.bearbeite(erster, storniert="on")
        self.assertFalse(erster.data["storniert"])  # danach wurde schon wieder gewechselt
        self.stunde(9, 760)
        self.zeitplan(WZ)
        self.bearbeite(zweiter, storniert="on")
        self.assertEqual(self.stand(w)[0], 60)  # 50 vor dem Wechsel, 10 danach
        self.bearbeite(zweiter, storniert="on", bemerkung="x")
        self.assertEqual(self.stand(w)[0], 60)
        self.bearbeite(zweiter)  # Haken weg: Storno bleibt
        self.assertTrue(zweiter.data["storniert"])
        self.bearbeite(erster, storniert="on")
        self.assertEqual(self.stand(w)[0], 660)

    def test_other_machine_keeps_pieces(self):
        self.stunde(6, 100)
        self.stunde(6, 5000, anlage="EPS-SCHRAUB-1")
        w = self.werkzeug()
        self.stunde(7, 300)
        self.zeitplan(WZ)
        self.client.post(reverse("record_edit", args=[WZ, "werkzeuge", w.pk]), {
            "nummer": "WZ-T", "bezeichnung": "Nuss", "typ": "Schraubernuss", "anlage": self.anlagen["EPS-SCHRAUB-1"], "standmenge": 1000})
        self.assertEqual(self.stand(w)[0], 200)
        self.stunde(7, 5040, anlage="EPS-SCHRAUB-1")
        self.zeitplan(WZ)
        self.assertEqual(self.stand(w)[0], 240)

    def test_without_share(self):
        self.stunde(6, 100)
        w = self.werkzeug()
        self.stunde(7, 700)
        self.zeitplan(WZ)
        self.entziehe("gmd-stammdaten", "maschinenstunden", WZ)
        result = triggers.execute(Script.objects.get(app__slug=WZ, trigger=Script.SCHEDULE), Script.SCHEDULE)
        self.assertFalse(result.ok)  # der Betrieb wird benachrichtigt, der Stand bleibt
        self.assertEqual(self.stand(w)[0], 600)
        self.assertEqual(self.wechsel(w).data["stueck"], 600)  # Wechsel gehen weiter, mit dem letzten Stand
        self.assertEqual(self.stand(w)[0], 0)

    def test_changes_cannot_be_deleted(self):
        w = self.werkzeug()
        r = self.wechsel(w)
        self.client.force_login(self.chef)
        self.assertGreaterEqual(self.client.post(reverse("record_delete", args=[WZ, "wechsel", r.pk])).status_code, 400)
        self.assertTrue(Record.objects.filter(pk=r.pk).exists())


class StoerwissenTests(Welle3Base):
    APPS = "gmd-stammdaten,gmd-andon,gmd-stoerwissen"

    def loesung(self, titel, **data):
        return self.neu(SW, "loesungen", titel=titel, **{"gefahr": "Keine besondere Gefahr", "schritte": "1. x", "geholfen": 0, "nicht_geholfen": 0, **data})

    def test_ranking_prefers_many_confirmations(self):
        code = self.eintraege(SW, "stoercodes", code="E205").get().pk
        self.eintraege(SW, "loesungen").delete()
        for titel, ja, nein in [("Einmal gut", 1, 0), ("Oft gut", 14, 1), ("Selten gut", 1, 4), ("Neu", 0, 0)]:
            self.loesung(titel, geholfen=ja, nicht_geholfen=nein, stoercode=code)
        html = self.seite(SW, "treffer", code="e205")
        self.assertEqual(re.findall(r'data-label="Lösung"><a [^>]*>([^<]+)', html), ["Oft gut", "Einmal gut", "Neu", "Selten gut"])
        self.assertIn("4 Lösungen", html)

    def test_feedback_counts_once_per_device(self):
        w = self.loesung("Nuss tauschen")
        self.assertIn("Danke", self.button(SW, "hat-geholfen", id=w.pk))
        for name in ("hat-geholfen", "hat-nicht-geholfen"):
            self.assertIn("schon gezählt", self.button(SW, name, id=w.pk))
        w.refresh_from_db()
        self.assertEqual((w.data["geholfen"], w.data["nicht_geholfen"], w.data["bewaehrung"]), (1, 0, 67))
        andere = self.client_class()
        andere.force_login(self.chef)
        andere.post(reverse("run_script", args=[SW, "hat-nicht-geholfen"]), {"id": w.pk})
        w.refresh_from_db()
        self.assertEqual((w.data["geholfen"], w.data["nicht_geholfen"], w.data["bewaehrung"]), (1, 1, 50))
        beleg = self.eintraege(SW, "belege", loesung=w.pk).first()
        self.assertEqual(set(beleg.data) - {"loesung", "ergebnis", "datum", "schicht"}, set())  # keine Person

    def test_feedback_without_solution_changes_nothing(self):
        anzahl = self.eintraege(SW, "belege").count()
        for nummer in ("", "abc", "999999999"):
            self.assertIn("fehlgeschlagen", self.button(SW, "hat-geholfen", id=nummer))
        self.assertEqual(self.eintraege(SW, "belege").count(), anzahl)

    def test_feedback_cannot_be_forged_in_the_table(self):
        self.nicht_schreibbar(SW, "belege")
        self.client.force_login(self.werker)
        self.client.post(reverse("record_create", args=[SW, "loesungen"]), {
            "titel": "Meine", "gefahr": "Keine besondere Gefahr", "schritte": "x", "geholfen": 99, "nicht_geholfen": 0})
        self.assertEqual(self.eintraege(SW, "loesungen", titel="Meine").get().data["geholfen"], 0)

    def test_danger_comes_first(self):
        for gefahr, farbe, text in [("Absperren und sichern (LOTO)", "danger", "absperren"), ("Anlage anhalten, Schutzbereich beachten", "warning", "anhalten"),
                                    ("Keine besondere Gefahr", "success", "Keine besondere")]:
            html = self.seite(SW, "loesung", id=self.loesung("X", gefahr=gefahr, gefahr_hinweis="Heiß").pk)
            self.assertEqual(self.hinweis(html)[0], farbe)
            self.assertIn(text, self.hinweis(html)[1])
            self.assertIn("Heiß", self.hinweis(html)[1])
            self.assertLess(html.index(f"notice-{farbe}"), html.index("detail-block"))
        response = self.client.post(reverse("record_create", args=[SW, "loesungen"]), {"titel": "Ohne Gefahr", "schritte": "x"})
        self.assertEqual(response.status_code, 200)  # Pflichtfeld
        self.assertFalse(self.eintraege(SW, "loesungen", titel="Ohne Gefahr").exists())

    def test_from_open_fault_to_solution(self):
        s = self.neu("gmd-andon", "stoerungen", titel="Greifer klemmt", linie="LG-2 Lenkgetriebe", status="Offen", gemeldet=timezone.localdate().isoformat(),
                     gemeldet_von="Wera Werk")
        html = self.seite(SW, "offen")
        self.assertNotIn("Gemeldet von", html)
        ziel = re.search(rf'href="([^"]*stoerung/\?id={s.pk}[^"]*)"', html)[1].replace("&amp;", "&")
        self.assertIn("Greiferbacken reinigen", self.client.get(ziel).content.decode())
        fremd = self.neu("gmd-andon", "stoerungen", titel="Ganz neu", status="Offen")
        farbe, text = self.hinweis(self.seite(SW, "stoerung", id=fremd.pk, code="Ganz neu"))
        self.assertEqual(farbe, "warning")
        self.assertIn("noch keine Lösung", text)

    def test_unknown_code_and_empty_app(self):
        self.assertIn("noch keine Lösung", self.hinweis(self.seite(SW, "treffer", code="E999"))[1])
        Record.objects.all().delete()
        for seite in ("suche", "offen", "erfassen", "bad-actors", "info", "treffer", "anlage", "stoerung", "loesung"):
            with self.subTest(seite=seite):
                self.seite(SW, seite)

    def test_gaps_name_machine_and_code(self):
        self.eintraege("gmd-stammdaten", "maschinenstunden").delete()
        for anlage, code, minuten in [("LG-SCHRAUB-1", "E205 Drehmoment nicht erreicht", 50), ("LG-SCHRAUB-1", "E412 Werkzeugbruch", 33)]:
            self.neu("gmd-stammdaten", "maschinenstunden", anlage=anlage, stoercode=code, stillstand_min=minuten, datum=timezone.localdate().isoformat(), stunde="06:00")
        html = self.seite(SW, "bad-actors")
        luecken = html[html.index("Wissenslücken"):][:1500]
        self.assertIn("E412", luecken)
        self.assertNotIn("E205", luecken)  # dafür gibt es an dieser Anlage eine Lösung


class SchichtberichtTests(Welle3Base):
    """Uhr: Dienstag, 10.03.2026, 06:20. Die Nachtschicht vom 9.3. ist seit 20 Minuten zu Ende."""
    APPS = "gmd-stammdaten,gmd-andon,gmd-stundentafel,gmd-fehlerteile,gmd-schichtbuch,gmd-schichtbericht"
    LINIE = "LG-2 Lenkgetriebe"

    @classmethod
    def setUpClass(cls):
        uhr = um(2026, 3, 10, 6, 20)
        uhr.start()
        cls.addClassCleanup(uhr.stop)
        super().setUpClass()

    def leeren(self, *ausser):
        Record.objects.exclude(entity__slug__in=("fehlerarten", *ausser)).delete()

    def berichte(self):
        return list(self.eintraege(SB, "berichte").order_by("data__ende", "id"))

    def bericht(self, schluessel="2026-03-09|Nacht"):
        return self.eintraege(SB, "berichte", schluessel=schluessel).get()

    def stunden(self, quote=1.0, stunden=8, datum="2026-03-09", schicht="Nacht", beginn=22, **extra):
        for i in range(stunden):
            self.neu("gmd-stundentafel", "stundenwerte", linie=self.LINIE, datum=datum, schicht=schicht, stunde=f"{(beginn + i) % 24:02d}:00", soll=1000,
                     ist=int(1000 * quote), **extra)

    def test_demo_has_six_dated_reports(self):
        self.assertEqual([b.data["schluessel"] for b in self.berichte()],
                         ["2026-03-08|Früh", "2026-03-08|Spät", "2026-03-08|Nacht", "2026-03-09|Früh", "2026-03-09|Spät", "2026-03-09|Nacht"])
        nacht = self.berichte()[-1]
        self.assertEqual(nacht.created_at, datetime(2026, 3, 10, 6, tzinfo=ZoneInfo("Europe/Berlin")))
        self.assertGreater(nacht.data["soll"], 0)
        html = self.seite(SB, "berichte")
        self.assertIn("Nacht · Mo, 09.03.2026", html)
        self.assertEqual(html.count("block-error"), 0)
        for seite in ("verlauf", "info"):
            self.seite(SB, seite)
        self.assertIn("Stückzahl", self.seite(SB, "bericht", code="Nacht · Mo, 09.03.2026"))

    def test_one_report_per_shift_even_after_many_runs(self):
        vorher = [(b.pk, b.data["inhalt"]) for b in self.berichte()]
        self.zeitplan(SB)
        self.zeitplan(SB)
        self.assertEqual([(b.pk, b.data["inhalt"]) for b in self.berichte()], vorher)

    def test_waits_a_quarter_hour_and_catches_up(self):
        # Die Wartezeit rechnet mit der Uhr des Kindprozesses, darum hier mit der echten Zeit.
        self.leeren()
        jetzt = datetime.now(dt_timezone.utc)
        for minuten, erwartet in ((5, 0), (16, 1)):
            ende = jetzt - timedelta(minutes=minuten)
            s = {"name": "Früh", "datum": "2026-03-09", "beginn": (ende - timedelta(hours=8)).isoformat(), "ende": ende.isoformat()}
            with mock.patch("builder.kern.schicht.fuer_skripte", return_value={"schicht": None, "vorige_schicht": s, "letzte_schichten": [s]}):
                self.zeitplan(SB)
            self.assertEqual(len(self.berichte()), erwartet)
        self.eintraege(SB, "berichte").delete()
        self.zeitplan(SB)  # nach langem Stillstand: die letzten 6 Schichten, ältester zuerst angelegt
        self.assertEqual([b.data["schicht"] for b in self.eintraege(SB, "berichte").order_by("id")], ["Früh", "Spät", "Nacht"] * 2)
        self.eintraege(SB, "berichte", schluessel="2026-03-09|Früh").delete()
        self.zeitplan(SB)
        self.assertEqual(len(self.berichte()), 6)

    def test_numbers_and_outliers_first(self):
        self.leeren()
        self.stunden(0.8, grund="Material fehlt")
        for tag, stunde, minuten in [("2026-03-09", "21:00", 500), ("2026-03-09", "23:00", 40), ("2026-03-10", "05:00", 25.5), ("2026-03-10", "06:00", 500)]:
            self.neu("gmd-stammdaten", "maschinenstunden", anlage="LG-PRESS-1", datum=tag, stunde=stunde, stillstand_min=minuten, stoercode="E101 Teil fehlt")
        for i in range(4):
            self.neu("gmd-andon", "stoerungen", titel=f"Störung {i}", linie=self.LINIE, gemeldet="2026-03-09", dauer_min=10 * i, status="Behoben", prioritaet="Hoch")
        self.zeitplan(SB)
        b = self.bericht()
        self.assertEqual((b.data["soll"], b.data["ist"], b.data["erfuellung"], b.data["stillstand"]), (8000, 6400, 80, 65.5))
        inhalt = b.data["inhalt"]
        self.assertTrue(b.data["lage"].startswith("🔴"))
        self.assertIn("6.400 von 8.000 Stück (80,0 %)", inhalt)
        self.assertIn("80,0 % vom Soll, 1.600 Stück fehlen (vor allem Material fehlt)", inhalt)
        self.assertLess(inhalt.index("🔴"), inhalt.index("<h4>"))
        self.assertEqual([t for t in ("Störung 3", "Störung 2", "Störung 1", "Störung 0") if t in inhalt], ["Störung 3", "Störung 2", "Störung 1"])

    def test_night_counts_defects_after_midnight_once(self):
        self.leeren()
        art = self.eintraege(FT, "fehlerarten").first().pk
        for gefunden, schicht, erfasst in [("2026-03-09", "Nacht", (9, 23)), ("2026-03-10", "Nacht", (10, 3)), ("2026-03-09", "Nacht", (9, 2)),
                                           ("2026-03-09", "Spät", (9, 20))]:
            r = self.neu(FT, "fehlerteile", dmc="X", fehlerart=art, menge=1, gefunden=gefunden, schicht=schicht, status="Offen")
            Record.objects.filter(pk=r.pk).update(created_at=datetime(2026, 3, *erfasst, tzinfo=ZoneInfo("Europe/Berlin")))
        self.zeitplan(SB)
        self.assertEqual(self.bericht().data["fehlerteile"], 2)
        self.assertEqual(self.bericht("2026-03-08|Nacht").data["fehlerteile"], 1)
        self.assertEqual(self.bericht("2026-03-09|Spät").data["fehlerteile"], 1)

    def test_no_data_is_said_not_praised(self):
        Record.objects.all().delete()
        self.zeitplan(SB)
        for b in self.berichte():
            self.assertEqual(b.data["lage"], "⚪ Keine Daten")
            self.assertIn("weder Stundenwerte noch Maschinenstunden", b.data["inhalt"])
            self.assertIsNone(b.data["ist"])
        self.seite(SB, "berichte")
        self.seite(SB, "verlauf")

    def test_good_shift_is_green(self):
        self.leeren()
        self.stunden()
        self.zeitplan(SB)
        self.assertTrue(self.bericht().data["lage"].startswith("🟢"))
        self.assertIn("Keine Auffälligkeiten", self.bericht().data["inhalt"])

    def test_missing_share_is_named(self):
        self.leeren()
        self.stunden()
        self.entziehe(FT, "sperrungen", SB)
        self.entziehe("gmd-andon", "stoerungen", SB)
        self.zeitplan(SB)
        b = self.bericht()
        self.assertTrue(b.data["lage"].startswith("🟡"))  # nie grün, wenn etwas fehlt
        self.assertIn("Nicht enthalten", b.data["inhalt"])
        for name in ("Andon", "Sperrungen"):
            self.assertIn(name, b.data["inhalt"])
        self.entziehe("gmd-stundentafel", "stundenwerte", SB)
        self.assertIn("erneuert", self.button(SB, "bericht-jetzt-erstellen"))
        self.assertIn("Stunden-Tafel", self.bericht().data["inhalt"])

    def test_button_renews_and_removes_duplicates(self):
        self.leeren()
        self.zeitplan(SB)
        b = self.bericht()
        self.neu(SB, "berichte", **{k: v for k, v in b.data.items() if k != "erfuellung"})
        self.stunden(0.9)
        self.assertIn("erneuert", self.button(SB, "bericht-jetzt-erstellen"))
        b = self.bericht()  # genau einer
        self.assertEqual(b.data["ist"], 7200)
        self.assertEqual(len(self.berichte()), 6)
        self.eintraege(SB, "berichte").delete()
        self.assertIn("erstellt", self.button(SB, "bericht-jetzt-erstellen"))
        self.assertEqual(len(self.berichte()), 1)

    def test_no_names_and_no_foreign_markup(self):
        self.leeren()
        self.neu("gmd-andon", "stoerungen", titel="<img src=x onerror=alert(1)> klemmt", linie=self.LINIE, gemeldet="2026-03-09", dauer_min=30, status="Offen",
                 prioritaet="Hoch", gemeldet_von="Wera Werk")
        self.neu(FT, "sperrungen", nummer="SP-1", los="L1", menge=1200, grund="Riss", status="Gesperrt", gesperrt_am="2026-03-01", verantwortlich="Wera Werk")
        self.neu("gmd-schichtbuch", "uebergabe", punkt="Filter <b>tauschen</b>", linie=self.LINIE, erledigt=False)
        self.neu("gmd-schichtbuch", "uebergabe", punkt="Schon erledigt", linie=self.LINIE, erledigt=True)
        self.stunden()
        self.zeitplan(SB)
        inhalt = self.bericht().data["inhalt"]
        self.assertNotIn("Wera", inhalt)
        self.assertNotIn("<img", inhalt)
        self.assertNotIn("<b>", inhalt)
        self.assertIn("&lt;b&gt;tauschen", inhalt)
        self.assertNotIn("Schon erledigt", inhalt)
        self.assertIn("1 offene Sperrung mit 1.200 Teilen, älteste seit 8 Tagen", inhalt)
        self.assertNotIn("<img src=x", self.seite(SB, "berichte"))

    def test_reports_are_read_only(self):
        self.nicht_schreibbar(SB, "berichte")
