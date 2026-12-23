"""Werks-Apps der Welle 2 als Ablauf: Schichtstart mit Freigabe, Prozessabweichungen, Linien-TV am gekoppelten Bildschirm.

Die Uhr steht (Nachtschicht vom 22.12., kurz nach Mitternacht): Der ungünstigste Fall für „heute“ und „diese Schicht“.
"""
import io
import json
import re
from datetime import datetime
from datetime import timezone as dt_timezone
from unittest import mock
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.core.management import CommandError, call_command
from django.test import Client
from django.urls import reverse

from ..kern import geraete, kontext
from ..models import App, Device, Record, RecordApproval
from .base import TestCase

APPS = ("gmd-stammdaten,gmd-andon,gmd-stundentafel,gmd-fehlerteile,gmd-sicherheit,gmd-sfm,gmd-schichtstart,gmd-abweichung,"
        "gmd-linien-tv,gmd-lpa,gmd-fahrzeugcheck")
EPS, LG = "EPS-3 Servoeinheit", "LG-2 Lenkgetriebe"


def um(*zeit):
    wann = datetime(*zeit, tzinfo=ZoneInfo("Europe/Berlin")).astimezone(dt_timezone.utc)
    return mock.patch("django.utils.timezone.now", return_value=wann)


def laden(nur=APPS, **options):
    ausgabe = io.StringIO()
    call_command("beispiel_werk", nur=nur, stdout=ausgabe, **options)
    return ausgabe.getvalue()


class Welle2Base(TestCase):
    UHR = (2026, 12, 23, 0, 20)

    @classmethod
    def setUpClass(cls):
        uhr = um(*cls.UHR)
        uhr.start()
        cls.addClassCleanup(uhr.stop)
        super().setUpClass()

    @classmethod
    def setUpTestData(cls):
        cls.chef = User.objects.create_superuser("chef", password="x")
        cls.ausgabe = laden(tafel=[EPS, LG])
        # Verwaltet alles, steht aber in keiner der Gruppen (wer die Apps lädt, wird Mitglied der angelegten Teams)
        cls.admin = User.objects.create_superuser("admin", password="x")
        cls.werker = User.objects.create_user("werker", password="x", first_name="Wera", last_name="Werk")
        cls.einrichter = cls.person("einrichter", "Einrichter", "Enno", "Richter")
        cls.qualitaet = cls.person("qs", "Qualität", "Petra", "Prüf")

    @classmethod
    def person(cls, name, gruppe, vor, nach):
        user = User.objects.create_user(name, password="x", first_name=vor, last_name=nach)
        user.groups.add(Group.objects.get(name=gruppe))
        return user

    def eintraege(self, app, tabelle):
        return Record.objects.filter(entity__app__slug=app, entity__slug=tabelle)

    def nummer(self, tabelle, name):
        return self.eintraege("gmd-stammdaten", tabelle).get(data__name=name).pk

    def seite(self, app, seite, **params):
        response = self.client.get(reverse("page", args=[app, seite]), params)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "block-error")
        return response

    def setze_status(self, app, seite, record, wert):
        """Status-Leiste der Detailseite, wie widgets.js sie bedient."""
        stepper = next(b for b in App.objects.get(slug=app).pages.get(slug=seite).layout if b["type"] == "stepper")
        return self.client.post(reverse("block_action", args=[app, seite, stepper["id"]]),
                                json.dumps({"op": "step", "record": record.pk, "value": wert}), content_type="application/json")

    def abgelehnt(self, app, seite, record, wert):
        vorher = dict(record.data)
        self.assertGreaterEqual(self.setze_status(app, seite, record, wert).status_code, 400)
        record.refresh_from_db()
        self.assertEqual(record.data, vorher)
        self.assertFalse(RecordApproval.objects.filter(record=record).exists())

    @staticmethod
    def pruefliste(punkte, nio=None, feld="pruefung"):
        """Formulardaten der Checkliste: alles i. O., nur der Punkt, der nio enthält, nicht."""
        data = {f"{feld}-anzahl": len(punkte)}
        for i, punkt in enumerate(punkte):
            schlecht = bool(nio) and nio in punkt
            data.update({f"{feld}-{i}-punkt": punkt, f"{feld}-{i}-ergebnis": "nio" if schlecht else "io",
                         f"{feld}-{i}-bemerkung": "Riss" if schlecht else ""})
        return data


class LadenTests(Welle2Base):
    def test_no_warnings(self):
        for zeile in self.ausgabe.splitlines():
            self.assertRegex(zeile, r"^(gmd-|Tafel „)")

    def test_nothing_is_public(self):
        for slug in ("gmd-linien-tv", "gmd-schichtstart", "gmd-abweichung"):
            self.assertFalse(App.objects.get(slug=slug).pages.filter(public=True).exists())
            self.assertEqual(Client().get(reverse("page", args=[slug])).status_code, 302)

    def test_unknown_line_for_board(self):
        with self.assertRaisesMessage(CommandError, "gibt es nicht"):
            laden("keine", tafel=["XY-9"])
        self.assertEqual(Device.objects.count(), 2)

    def test_again_reuses_board(self):
        self.assertIn("eingeben (15 Minuten", laden("keine", tafel=[EPS]))
        geraet = Device.objects.get(linie=EPS)
        self.assertEqual(list(geraet.releases.order_by("order").values_list("page__slug", flat=True)),
                         ["jetzt", "schicht", "freigaben", "werk"])


class SchichtstartTests(Welle2Base):
    STATION = "LG-2 St. 40 Fetten"  # hat in den Beispieldaten in dieser Schicht keinen Eintrag

    def formular(self):
        """Station scannen und dem Weg ins Formular folgen: (Adresse, HTML)."""
        self.client.force_login(self.werker)
        response = self.client.get(reverse("scan", args=["gmd-schichtstart", "freigaben"]),
                                   {"code": self.STATION, "feld": "station", "modus": "new"})
        self.assertEqual(response.status_code, 302)
        html = self.client.get(response["Location"]).content.decode()
        return response["Location"], html

    def punkte(self, html):
        import html as h

        return [h.unescape(p) for p in re.findall(r'name="pruefung-\d+-punkt" value="([^"]*)"', html)]

    def absenden(self, nio=None, linie=EPS, **extra):
        url, html = self.formular()
        data = {"station": self.nummer("stationen", self.STATION), "linie": self.nummer("linien", linie), "datum": "2026-12-22",
                "schicht": "Nacht", "status": "Zur Freigabe", **self.pruefliste(self.punkte(html), nio), **extra}
        return self.client.post(url, data)

    def neu(self, **kwargs):
        self.assertEqual(self.absenden(**kwargs).status_code, 302)
        return self.eintraege("gmd-schichtstart", "freigaben").latest("id")

    def test_scan_opens_form_with_points_of_this_station(self):
        _url, html = self.formular()
        punkte = self.punkte(html)
        self.assertEqual(len(punkte), 5)
        self.assertIn("Erstteil: Fettmenge 8,0 ±0,5 g", punkte)
        self.assertIn("Not-Halt und Schutztür geprüft", punkte)  # ohne Station: gilt überall
        self.assertNotIn("Presskraft", html)
        self.assertIn('value="2026-12-22"', html)  # Schichttag, nicht der Kalendertag
        self.assertRegex(html, r'<option value="Nacht" selected')

    def test_line_comes_from_station_not_from_the_pc(self):
        record = self.neu(linie=EPS)
        self.assertEqual(record.data["linie"], self.nummer("linien", LG))
        self.assertEqual((record.created_by, str(record)), (self.werker, self.STATION))

    def test_points_of_another_station_are_refused(self):
        response = self.absenden(**{"pruefung-0-punkt": "Erstteil: Presskraft 18,0 ±1,5 kN"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.eintraege("gmd-schichtstart", "freigaben").filter(created_by=self.werker).exists())

    def test_release_needs_role_and_second_person(self):
        self.assertEqual(self.absenden(status="Freigegeben").status_code, 200)  # nicht gleich beim Anlegen
        record = self.neu()
        for user in (self.werker, self.admin, self.qualitaet):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.abgelehnt("gmd-schichtstart", "freigabe", record, "Freigegeben")
        self.werker.groups.add(Group.objects.get(name="Einrichter"))
        self.client.force_login(self.werker)
        self.abgelehnt("gmd-schichtstart", "freigabe", record, "Freigegeben")  # eigener Eintrag
        self.client.force_login(self.einrichter)
        self.assertEqual(self.setze_status("gmd-schichtstart", "freigabe", record, "Freigegeben").status_code, 200)
        nachweis = RecordApproval.objects.get(record=record)
        self.assertEqual((nachweis.user, nachweis.created_at.isoformat()), (self.einrichter, "2026-12-22T23:20:00+00:00"))
        self.assertContains(self.seite("gmd-schichtstart", "freigabe", id=record.pk), "Enno Richter")
        # Danach gesperrt: ändern und löschen geht für niemanden ohne die Rolle
        self.client.force_login(self.admin)
        self.client.post(reverse("record_delete", args=["gmd-schichtstart", "freigaben", record.pk]))
        self.assertGreaterEqual(self.setze_status("gmd-schichtstart", "freigabe", record, "Offen").status_code, 400)
        record.refresh_from_db()
        self.assertEqual(record.data["status"], "Freigegeben")

    def test_overview_is_red_without_entry_and_green_only_after_release(self):
        self.client.force_login(self.werker)
        html = self.seite("gmd-schichtstart", "uebersicht").content.decode()
        self.assertIn("🔴 St. 40 Fetten – Kein Schichtstart", html)
        self.assertIn("🔴 St. 20 Einpressen – Wartet auf Freigabe", html)
        self.assertIn("🔴 St. 20 Verschrauben – Gesperrt", html)
        self.assertIn("🔴 St. 30 Richten – Prüfung offen", html)
        self.assertIn("11 von 18", html)
        self.assertEqual(html.count("🟢"), 11)
        record = self.neu()
        self.assertIn("St. 40 Fetten – Wartet auf Freigabe", self.seite("gmd-schichtstart", "uebersicht").content.decode())
        self.client.force_login(self.einrichter)
        self.setze_status("gmd-schichtstart", "freigabe", record, "Freigegeben")
        html = self.seite("gmd-schichtstart", "uebersicht").content.decode()
        self.assertIn("🟢 St. 40 Fetten", html)
        # Ein neuer, noch nicht freigegebener Eintrag macht die Station wieder rot
        self.neu(nio="Fettmenge")
        self.assertIn("🔴 St. 40 Fetten – Wartet auf Freigabe", self.seite("gmd-schichtstart", "uebersicht").content.decode())

    def test_release_with_open_point_is_yellow(self):
        """Trotz „n. i. O.“ freigegeben: frei, aber nie grün."""
        self.client.force_login(self.werker)
        record = self.neu(nio="Fettmenge")
        self.client.force_login(self.einrichter)
        self.setze_status("gmd-schichtstart", "freigabe", record, "Freigegeben")
        html = self.seite("gmd-schichtstart", "uebersicht").content.decode()
        self.assertIn("🟡 St. 40 Fetten – Frei, Auflage beachten", html)

    def test_next_shift_starts_red(self):
        self.client.force_login(self.werker)
        with um(2026, 12, 23, 6, 1):
            html = self.seite("gmd-schichtstart", "uebersicht").content.decode()
        self.assertIn("0 von 18", html)
        self.assertNotIn("🟢", html)


class AbweichungTests(Welle2Base):
    def antrag(self, status="Beantragt", **werte):
        self.client.force_login(self.werker)
        data = {"titel": "Testabweichung", "art": "Prozess", "linie": self.nummer("linien", LG), "anlass": "a", "begruendung": "b",
                "risiko": "c", "bewertung": "2 Mittel", "absicherung": "d", "von": "2026-12-23", "bis": "2026-12-23",
                "status": status, **werte}
        return self.client.post(reverse("record_create", args=["gmd-abweichung", "abweichungen"]), data)

    def neu(self, **werte):
        self.assertEqual(self.antrag(**werte).status_code, 302)
        return self.eintraege("gmd-abweichung", "abweichungen").latest("id")

    def test_only_quality_releases_and_never_the_own_request(self):
        self.assertEqual(self.antrag(status="Freigegeben").status_code, 200)
        self.assertEqual(self.antrag(bis="").status_code, 200)  # ohne Ende gibt es keine Abweichung
        record = self.neu()
        self.assertEqual(record.data["nummer"], f"AB-{record.pk:04d}")
        for user in (self.werker, self.admin, self.einrichter):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.abgelehnt("gmd-abweichung", "abweichung", record, "Freigegeben")
        self.werker.groups.add(Group.objects.get(name="Qualität"))
        self.client.force_login(self.werker)
        self.abgelehnt("gmd-abweichung", "abweichung", record, "Freigegeben")
        self.client.force_login(self.qualitaet)
        self.assertEqual(self.setze_status("gmd-abweichung", "abweichung", record, "Freigegeben").status_code, 200)
        self.assertContains(self.seite("gmd-abweichung", "abweichung", id=record.pk), "Petra Prüf")
        # Verlängern geht nicht am freigegebenen Eintrag vorbei
        self.client.force_login(self.werker)
        self.client.post(reverse("record_edit", args=["gmd-abweichung", "abweichungen", record.pk]), {"bis": "2027-12-31"})
        record.refresh_from_db()
        self.assertEqual(record.data["bis"], "2026-12-23")

    def aktiv(self):
        """Titel in den Listen „An meiner Linie“ und „Alle Linien“, ohne die abgelaufenen darunter."""
        return self.seite("gmd-abweichung", "aktiv").content.decode().split("Abgelaufen: gilt nicht mehr")[0]

    def test_active_ends_by_itself(self):
        record = self.neu()
        self.assertNotIn("Testabweichung", self.aktiv())  # beantragt ist nicht freigegeben
        self.client.force_login(self.qualitaet)
        self.setze_status("gmd-abweichung", "abweichung", record, "Freigegeben")
        self.assertIn("Testabweichung", self.aktiv())  # am letzten Tag gilt sie noch
        self.assertNotIn("Härten mit Rezept 12b", self.aktiv())  # freigegeben, gestern abgelaufen
        with um(2026, 12, 24, 0, 1):
            self.assertNotIn("Testabweichung", self.aktiv())
            self.assertContains(self.seite("gmd-abweichung", "aktiv"), "Testabweichung")  # steht unter „Abgelaufen“

    def test_my_line(self):
        self.client.force_login(self.werker)
        antwort = mock.Mock()
        kontext.merke_arbeitsplatz(antwort, LG, "")
        self.client.cookies[kontext.COOKIE] = antwort.set_cookie.call_args.args[1]
        meine = self.aktiv().split("Alle Linien")[0]
        self.assertIn("Drehmoment 24 statt 25 Nm", meine)
        self.assertNotIn("Ersatzfett", meine)


class LinienTvTests(Welle2Base):
    def tafel(self, linie, seiten=None):
        """Bildschirm koppeln und alle freigegebenen Seiten holen: {Titel: Text}."""
        geraet = Device.objects.get(linie=linie)
        if seiten:
            geraet.releases.exclude(page__slug__in=seiten).delete()
        tv = Client()
        self.assertEqual(tv.post(reverse("tafel"), {"code": geraete.neuer_code(geraet)}).status_code, 302)
        result, nach = {}, ""
        for _i in range(geraet.releases.count()):
            data = tv.get(reverse("tafel_naechste"), {"nach": nach}).json()
            nach = data["seite"]
            self.assertNotIn("block-error", data["html"])
            self.assertNotIn("konnte auf der Tafel nicht laufen", data["html"])
            result[data["titel"]] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", data["html"]))
        return result

    def test_each_board_shows_its_own_line(self):
        eps, lg = self.tafel(EPS), self.tafel(LG)
        self.assertEqual(list(eps), ["Jetzt an der Linie", "Diese Schicht", "Freigaben", "Sicherheit und Werk"])
        for texte, linie, da, nicht in ((eps, EPS, "Ersatzfett Typ B", "Drehmoment 24"), (lg, LG, "Drehmoment 24", "Ersatzfett Typ B")):
            for titel in ("Jetzt an der Linie", "Diese Schicht", "Freigaben"):
                self.assertIn(linie, texte[titel])
            self.assertIn(da, texte["Jetzt an der Linie"])
            self.assertNotIn(nicht, texte["Jetzt an der Linie"])
        self.assertIn("St. 30 Stecker und Kabel 🔴 Kein Schichtstart", eps["Freigaben"])
        self.assertIn("1 von 3", eps["Freigaben"])
        self.assertIn("St. 40 Fetten 🔴 Kein Schichtstart", lg["Freigaben"])
        self.assertIn("2 von 4", lg["Freigaben"])

    def test_target_actual_of_this_shift(self):
        texte = self.tafel(EPS)
        zeilen = [r.data for r in self.eintraege("gmd-stundentafel", "stundenwerte").filter(
            data__linie=EPS, data__datum="2026-12-22", data__schicht="Nacht").order_by("id")]
        self.assertEqual([z["stunde"] for z in zeilen], ["22:00", "23:00", "00:00"])  # nur begonnene Stunden
        soll, ist = sum(z["soll"] for z in zeilen), sum(z["ist"] for z in zeilen)
        self.assertIn(f"Soll bis jetzt {soll} Stk. Ist {ist} Stk. Erfüllung {round(ist / soll * 100)} %", texte["Jetzt an der Linie"])
        schicht = texte["Diese Schicht"]
        self.assertLess(schicht.index("22:00"), schicht.index("23:00"))
        self.assertLess(schicht.index("23:00"), schicht.index("00:00"))

    def test_each_page_is_right_on_its_own(self):
        """Eine einzeln freigegebene Seite darf nichts verschweigen: Der Bildschirm liest nur Tabellen, die sie zeigt."""
        self.assertIn("Abweichungen aktiv 2", self.tafel(EPS, ["jetzt"])["Jetzt an der Linie"])
        self.assertIn("2 von 4", self.tafel(LG, ["freigaben"])["Freigaben"])

    def test_no_names(self):
        namen = {"Beispiel Person", "werk-beispiel"}
        for app, tabelle, felder in (("gmd-andon", "stoerungen", ("melder", "techniker", "bearbeiter")),
                                     ("gmd-sfm", "themen", ("verantwortlich",)), ("gmd-fehlerteile", "sperrungen", ("verantwortlich",)),
                                     ("gmd-sicherheit", "meldungen", ("melder", "verantwortlich"))):
            for record in self.eintraege(app, tabelle):
                namen |= {str(record.data[f]) for f in felder if record.data.get(f)}
        self.assertGreater(len(namen), 5)
        for texte in (self.tafel(EPS), self.tafel(LG)):
            for titel, text in texte.items():
                for name in namen:
                    self.assertNotIn(name, text, titel)

    def test_board_reads_nothing_else(self):
        """Mit dem Cookie der Tafel kommt man weder in die Apps noch an Einträge."""
        tv = Client()
        tv.post(reverse("tafel"), {"code": geraete.neuer_code(Device.objects.get(linie=EPS))})
        for url in (reverse("page", args=["gmd-linien-tv", "jetzt"]), reverse("page", args=["gmd-schichtstart"]),
                    reverse("entity_export", args=["gmd-andon", "stoerungen"])):
            self.assertEqual(tv.get(url).status_code, 302, url)

    def test_browser_without_line_says_so(self):
        self.client.force_login(self.werker)
        self.assertContains(self.seite("gmd-linien-tv", "freigaben"), "Für diesen Bildschirm ist keine Linie eingestellt")


class VorhandeneAppsTests(Welle2Base):
    """Checkliste und Freigabe-Regeln in LPA, Fahrzeugcheck und Fehlerteile."""

    def punkte(self, app, tabelle, **params):
        import html as h

        html = self.client.get(reverse("record_create", args=[app, tabelle]), params).content.decode()
        return [(feld, h.unescape(p)) for feld, p in re.findall(r'name="(\w+)-\d+-punkt" value="([^"]*)"', html)]

    def check(self, nio):
        self.client.force_login(self.werker)
        fahrzeug = self.eintraege("gmd-fahrzeugcheck", "fahrzeuge").exclude(data__status="Gesperrt").first()
        punkte = [p for _f, p in self.punkte("gmd-fahrzeugcheck", "checks", fahrzeug=fahrzeug.pk)]
        self.assertTrue(punkte)
        response = self.client.post(reverse("record_create", args=["gmd-fahrzeugcheck", "checks"]), {
            "fahrzeug": fahrzeug.pk, "datum": "2026-12-23", "schicht": "Nacht", "ergebnis": "In Ordnung", **self.pruefliste(punkte, nio)})
        self.assertEqual(response.status_code, 302)
        fahrzeug.refresh_from_db()
        return self.eintraege("gmd-fahrzeugcheck", "checks").latest("id").data, fahrzeug.data

    def test_bad_brake_locks_vehicle(self):
        check, fahrzeug = self.check("Bremse")
        self.assertEqual((check["ergebnis"], check["mangel"], fahrzeug["status"]), ("Mangel – gesperrt", "Riss", "Gesperrt"))

    def test_good_check_locks_nothing(self):
        check, fahrzeug = self.check(None)
        self.assertEqual(check["ergebnis"], "In Ordnung")
        self.assertNotEqual(fahrzeug["status"], "Gesperrt")

    def test_lpa_counts_answers_and_opens_deviation(self):
        self.client.force_login(self.werker)
        punkte = [p for _f, p in self.punkte("gmd-lpa", "audits", ebene="Meister (täglich)")]
        self.assertGreater(len(punkte), 3)
        self.assertEqual(self.client.post(reverse("record_create", args=["gmd-lpa", "audits"]), {
            "datum": "2026-12-23", "ebene": "Meister (täglich)", "linie": LG,
            **self.pruefliste(punkte, punkte[0], "fragen")}).status_code, 302)
        audit = self.eintraege("gmd-lpa", "audits").latest("id")
        self.assertEqual((audit.data["ok"], audit.data["nok"]), (len(punkte) - 1, 1))
        abweichung = self.eintraege("gmd-lpa", "abweichungen").latest("id")
        self.assertEqual((abweichung.data["audit"], abweichung.data["text"]), (audit.pk, punkte[0] + ": Riss"))

    def test_concession_and_unlocking_only_by_quality(self):
        teil = self.eintraege("gmd-fehlerteile", "fehlerteile").filter(data__status="Gesperrt").first()
        los = self.eintraege("gmd-fehlerteile", "sperrungen").filter(data__status="Gesperrt").first()
        for record, seite, wert in ((teil, "teil", "Sonderfreigabe"), (los, "sperrung", "Freigegeben")):
            with self.subTest(seite=seite):
                Record.objects.filter(pk=record.pk).update(created_by=self.qualitaet)
                for user in (self.werker, self.admin, self.qualitaet):  # Qualität: selbst gemeldet
                    self.client.force_login(user)
                    self.abgelehnt("gmd-fehlerteile", seite, record, wert)
                Record.objects.filter(pk=record.pk).update(created_by=self.werker)
                self.client.force_login(self.qualitaet)
                self.assertEqual(self.setze_status("gmd-fehlerteile", seite, record, wert).status_code, 200)


class UhrzeitTests(TestCase):
    """Die Vorführung sieht zu jeder Tageszeit nach laufender Schicht aus, auch kurz nach deren Beginn."""

    def test_every_time_of_day(self):
        User.objects.create_superuser("chef", password="x")
        for zeit, schicht, tag, stunden in (((2026, 12, 23, 0, 1), "Nacht", "2026-12-22", 3), ((2026, 12, 23, 6, 1), "Früh", "2026-12-23", 1),
                                            ((2026, 12, 23, 13, 59), "Früh", "2026-12-23", 8), ((2026, 12, 23, 22, 0), "Nacht", "2026-12-23", 1)):
            with self.subTest(zeit=zeit), um(*zeit):
                laden("gmd-stammdaten,gmd-stundentafel,gmd-schichtstart", neu=True)
                werte = Record.objects.filter(entity__slug="stundenwerte", data__datum=tag, data__schicht=schicht)
                self.assertEqual(werte.filter(data__linie=EPS).count(), stunden)
                self.assertEqual(werte.count(), stunden * 6)
                frei = Record.objects.filter(entity__slug="freigaben", data__datum=tag, data__schicht=schicht)
                self.assertEqual(frei.filter(data__status="Freigegeben").count(), 11)
