"""Startseite: Suche, Favoriten, zuletzt geöffnet, Feldtyp „Person“, „Für mich zu tun“, Nur-lesen-Modus."""
import json
from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.urls import reverse
from django.utils import timezone

from ..kern import platform
from ..kern.forms import RecordForm
from ..laufzeit import meldungen
from ..laufzeit.startseite import NEU_TAGE
from ..models import App, AppUsage, Field, Page, PlatformSettings, Record
from ..scripting.worker import background_once
from .base import Base


def nur_lesen(an=True, text=""):
    PlatformSettings.objects.update_or_create(pk=1, defaults={"read_only": an, "read_only_text": text})
    platform.forget()


class SucheUndFavoritenTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def test_suchindex_mit_apps_und_seiten(self):
        home = self.client.get(reverse("home"))
        self.assertContains(home, 'id="app-search"')
        self.assertContains(home, 'id="home-search-index"')
        index = json.loads(home.content.decode().split('id="home-search-index" type="application/json">')[1].split("</script>")[0])
        titles = {(i["k"], i["t"]) for i in index}
        self.assertIn(("app", "Inventar"), titles)
        self.assertIn(("seite", "Geräte"), titles)
        self.assertTrue(all(i["u"].startswith("/a/inventar/") for i in index))

    def test_suchindex_nur_sichtbare_apps(self):
        geheim = App.objects.create(name="Geheim", slug="geheim", published=True)
        geheim.groups.add(Group.objects.create(name="nur-chefs"))
        self.assertNotContains(self.client.get(reverse("home")), "Geheim")

    def test_favorit_umschalten_und_vorne(self):
        App.objects.create(name="Aaa zuerst", slug="aaa", published=True)
        url = reverse("app_favorite", args=["inventar"])
        r = self.client.post(url, HTTP_ACCEPT="application/json")
        self.assertEqual(r.json(), {"favorite": True})
        html = self.client.get(reverse("home")).content.decode()
        self.assertLess(html.index('href="/a/inventar/"'), html.index('href="/a/aaa/"'))
        self.assertIn("tile-fav is-fav", html)
        self.assertRedirects(self.client.post(url, {"next": "https://boese.example/"}), reverse("home"))
        self.assertFalse(AppUsage.objects.get(user=self.user, app=self.app).favorite)

    def test_favorit_nur_fuer_freigegebene_apps(self):
        geheim = App.objects.create(name="Geheim", slug="geheim", published=True)
        geheim.groups.add(Group.objects.create(name="nur-chefs"))
        self.assertEqual(self.client.post(reverse("app_favorite", args=["geheim"])).status_code, 403)
        self.assertFalse(AppUsage.objects.exists())

    def test_zuletzt_geoeffnet(self):
        self.client.get(reverse("page", args=["inventar", "gerate"]))
        usage = AppUsage.objects.get(user=self.user, app=self.app)
        self.assertEqual(usage.last_page.slug, "gerate")
        home = self.client.get(reverse("home"))
        self.assertContains(home, "Zuletzt geöffnet")
        self.assertContains(home, 'class="recent" href="/a/inventar/p/gerate/"')

    def test_ohne_besuche_kein_abschnitt(self):
        self.assertNotContains(self.client.get(reverse("home")), "Zuletzt geöffnet")


class PersonFeldTests(Base):
    def setUp(self):
        super().setUp()
        self.anna = User.objects.create_user("anna.mueller", email="anna@example.org", first_name="Anna",
                                             last_name="Müller", password="x")
        self.feld = Field.objects.create(entity=self.entity, label="Zuständig", type=Field.PERSON)

    def test_formular_speichert_benutzernamen(self):
        form = RecordForm(self.entity, data={"bezeichnung": "Beamer", "kategorie": "IT", self.feld.key: "ANNA@example.org"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.json_data()[self.feld.key], "anna.mueller")

    def test_unbekannte_person_abgelehnt(self):
        form = RecordForm(self.entity, data={"bezeichnung": "Beamer", "kategorie": "IT", self.feld.key: "niemand"})
        self.assertFalse(form.is_valid())
        self.assertIn(self.feld.key, form.errors)

    def test_anzeige_mit_vollem_namen(self):
        from ..bausteine.blocks import display_value

        self.assertEqual(display_value(self.feld, "anna.mueller"), "Anna Müller")
        self.assertEqual(display_value(self.feld, "weg"), "weg")

    def test_formular_hat_personensuche(self):
        self.client.force_login(self.user)
        html = self.client.get(reverse("record_create", args=["inventar", self.entity.slug])).content.decode()
        self.assertIn('data-person-search="/a/inventar/personen.json"', html)
        self.assertIn("personenwahl.js", html)

    def test_personensuche(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("app_people_search", args=["inventar"]), {"q": "anna mü"})
        self.assertEqual(r.json(), {"results": [{"username": "anna.mueller", "name": "Anna Müller"}]})
        self.assertEqual(self.client.get(reverse("app_people_search", args=["inventar"]), {"q": "a"}).json(),
                         {"results": []})

    def test_personensuche_nur_mit_zugriff(self):
        geheim = App.objects.create(name="Geheim", slug="geheim", published=True)
        geheim.groups.add(Group.objects.create(name="nur-chefs"))
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("app_people_search", args=["geheim"]), {"q": "anna"}).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("app_people_search", args=["inventar"]), {"q": "anna"}).status_code, 302)

    def test_textform_kennt_person(self):
        from ..appformat.dsl.syntax import FIELD_TYPES

        self.assertEqual(FIELD_TYPES["person"], "person")


class FuerMichTests(Base):
    def setUp(self):
        super().setUp()
        self.feld = Field.objects.create(entity=self.entity, label="Zuständig", type=Field.PERSON)
        self.status = Field.objects.create(entity=self.entity, label="Status", type=Field.CHOICE,
                                           choices="offen\nin Arbeit\nerledigt")
        self.client.force_login(self.user)

    def eintrag(self, name, person, status=""):
        return Record.objects.create(entity=self.entity, data={"bezeichnung": name, "kategorie": "IT",
                                                               self.feld.key: person, self.status.key: status})

    def test_offene_eintraege_fuer_mich(self):
        self.eintrag("Beamer prüfen", "nutzer", "in Arbeit")
        self.eintrag("Alter Kram", "nutzer", "erledigt")
        self.eintrag("Nicht meins", "designer", "offen")
        home = self.client.get(reverse("home"))
        self.assertContains(home, "Für mich zu tun")
        self.assertContains(home, "Beamer prüfen")
        self.assertContains(home, "in Arbeit")
        self.assertNotContains(home, "Alter Kram")
        self.assertNotContains(home, "Nicht meins")

    def test_ohne_aufgaben_kein_abschnitt(self):
        self.assertNotContains(self.client.get(reverse("home")), "Für mich zu tun")

    def test_nur_lesbare_tabellen(self):
        self.eintrag("Vertraulich", "nutzer")
        self.entity.read_groups.add(Group.objects.create(name="lager"))
        self.assertNotContains(self.client.get(reverse("home")), "Vertraulich")


class NurLesenTests(Base):
    def setUp(self):
        super().setUp()
        self.url = reverse("record_create", args=["inventar", self.entity.slug])

    def test_aus_aendert_nichts(self):
        self.client.force_login(self.user)
        r = self.client.post(self.url, {"bezeichnung": "Lötstation", "kategorie": "Werkstatt"})
        self.assertEqual(r.status_code, 302)

    def test_speichern_gesperrt(self):
        nur_lesen(text="Großes Update bis 19 Uhr")
        self.client.force_login(self.user)
        count = Record.objects.count()
        r = self.client.post(self.url, {"bezeichnung": "Lötstation", "kategorie": "Werkstatt"})
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r["Retry-After"], "300")
        self.assertContains(r, "Gerade nur ansehen, nicht speichern", status_code=503)
        self.assertEqual(Record.objects.count(), count)
        # Ansehen geht, mit Wartungs-Band
        home = self.client.get(reverse("home"))
        self.assertContains(home, "Großes Update bis 19 Uhr")
        self.assertContains(home, "sysmeldung-wartung")
        self.assertNotContains(home, "data-sysmeldung-close")

    def test_api_antwortet_json(self):
        nur_lesen()
        r = self.client.post("/api/v1/inventar/gerate/", data="{}", content_type="application/json")
        self.assertEqual(r.status_code, 503)
        self.assertTrue(r.json()["read_only"])

    def test_anmelden_und_superuser_gehen(self):
        nur_lesen()
        r = self.client.post("/login/", {"username": "nutzer", "password": "x"})
        self.assertEqual(r.status_code, 302)
        chef = User.objects.create_superuser("chef", password="x")
        self.client.force_login(chef)
        r = self.client.post(self.url, {"bezeichnung": "Lötstation", "kategorie": "Werkstatt"})
        self.assertEqual(r.status_code, 302)

    def test_band_mit_standardtext(self):
        nur_lesen()
        self.assertEqual(meldungen.sichtbare()[0]["key"], "nur-lesen")
        self.assertIn("nichts speichern", meldungen.sichtbare()[0]["text"])

    def test_hintergrund_startet_nichts(self):
        nur_lesen()
        self.assertEqual(background_once(), (0, 0, 0))

    def test_keine_besuche_gemerkt(self):
        nur_lesen()
        self.client.force_login(self.user)
        self.client.get(reverse("page", args=["inventar"]))
        self.assertFalse(AppUsage.objects.exists())


class NeuBadgeTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def neu(self):
        """Kurznamen der Apps mit Badge „Neu“ auf der Startseite."""
        return {a.slug for a in self.client.get(reverse("home")).context["apps"] if a.is_new}

    def app_dazu(self, slug="frisch", **kwargs):
        return App.objects.create(name=slug.title(), slug=slug, **{"published": True, **kwargs})

    def test_erster_besuch_nichts_neu(self):
        self.assertEqual(self.neu(), set())
        self.assertEqual(self.neu(), set())
        self.assertNotContains(self.client.get(reverse("home")), "badge-new")

    def test_alte_nutzung_vor_dem_update_nicht_neu(self):
        AppUsage.objects.create(user=self.user, app=self.app, favorite=True)
        self.app_dazu("alt")
        self.assertEqual(self.neu(), set())
        self.assertEqual(self.neu(), set())

    def test_neue_app_bis_zum_oeffnen(self):
        self.neu()
        app = self.app_dazu()
        Page.objects.create(app=app, title="Start", slug="start")
        self.assertEqual(self.neu(), {"frisch"})
        self.assertContains(self.client.get(reverse("home")), "badge-new", count=1)  # bleibt beim Neuladen
        self.client.get(reverse("page", args=["frisch"]))
        self.assertEqual(self.neu(), set())

    def test_favorit_laesst_badge_stehen(self):
        self.neu()
        self.app_dazu()
        self.neu()
        self.client.post(reverse("app_favorite", args=["frisch"]))
        self.assertEqual(self.neu(), {"frisch"})

    def test_verschwindet_nach_frist(self):
        self.neu()
        self.app_dazu()
        self.neu()
        for tage, erwartet in ((NEU_TAGE - 1, {"frisch"}), (NEU_TAGE, set())):
            jetzt = timezone.now()
            AppUsage.objects.filter(app=self.app).update(first_seen_at=jetzt - timedelta(days=60))
            AppUsage.objects.filter(app__slug="frisch").update(first_seen_at=jetzt - timedelta(days=tage))
            self.assertEqual(self.neu(), erwartet)

    def test_freigabe_und_veroeffentlichen_zaehlen(self):
        gruppe = Group.objects.create(name="montage")
        geheim, entwurf = self.app_dazu("geheim"), self.app_dazu("entwurf", published=False)
        geheim.groups.add(gruppe)
        self.assertEqual(self.neu(), set())
        self.user.groups.add(gruppe)
        entwurf.published = True
        entwurf.save()
        self.assertEqual(self.neu(), {"geheim", "entwurf"})

    def test_je_person(self):
        self.neu()
        self.app_dazu()
        self.assertEqual(self.neu(), {"frisch"})
        self.client.force_login(User.objects.create_user("spaeter", password="x"))
        self.assertEqual(self.neu(), set())  # neues Konto: alles Vorhandene gilt als bekannt

    def test_nur_lesen_schreibt_nichts(self):
        self.neu()
        self.app_dazu()
        nur_lesen()
        self.assertEqual(self.neu(), {"frisch"})
        self.assertFalse(AppUsage.objects.filter(app__slug="frisch").exists())
