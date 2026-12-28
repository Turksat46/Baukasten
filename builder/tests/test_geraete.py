"""Geräte-Zugang („Tafeln“, ADR 0019): koppeln, nur lesen, nur freigegebene Seiten, entziehen."""
import json
from datetime import timedelta
from unittest import mock

import requests
from django.contrib.auth.models import AnonymousUser, Group, User
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from ..anbindung.einbettung import einbettbar
from ..appformat import versions
from ..bausteine.blocks import all_types, make_block
from ..entwurf import geraete as geraete_view
from ..kern import geraete, policy
from ..kern.rich import store_image
from ..laufzeit import tafel as tafel_view
from ..models import ApiKey, App, AuditEntry, Device, DevicePage, Entity, Field, Page, PlatformSettings, Record, Script, ScriptRun
from .base import TestCase

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


class GeraeteBase(TestCase):
    def setUp(self):
        self.designer = User.objects.create_user("designer", password="x", is_staff=True)
        self.kollege = User.objects.create_user("kollege", password="x", is_staff=True)
        self.werker = User.objects.create_user("werker", password="x")
        self.admin = User.objects.create_superuser("admin", password="x")
        self.gruppe = Group.objects.create(name="Controlling")
        self.app = App.objects.create(name="Montage", slug="montage", published=True, created_by=self.designer)
        for slug in ("stoerungen", "kosten", "geheim"):
            entity = Entity.objects.create(app=self.app, name=slug.title(), slug=slug)
            Field.objects.create(entity=entity, label="Text", key="text", type=Field.TEXT, order=1)
            Record.objects.create(entity=entity, data={"text": f"Inhalt-{slug}"})
        self.stoerungen = self.app.entities.get(slug="stoerungen")
        self.kosten = self.app.entities.get(slug="kosten")
        self.kosten.read_groups.add(self.gruppe)
        self.linie = self.seite("Linie", [make_block("table", entity="stoerungen")])
        self.zahlen = self.seite("Zahlen", [make_block("text", text="Zweite Seite")])
        self.intern = self.seite("Intern", [make_block("table", entity="geheim")])
        self.device = Device.objects.create(name="Tafel 3", linie="M3", created_by=self.designer)
        DevicePage.objects.create(device=self.device, page=self.linie, order=1)
        DevicePage.objects.create(device=self.device, page=self.zahlen, order=2)
        self.tv = Client()

    def seite(self, title, layout, **kwargs):
        return Page.objects.create(app=self.app, title=title, slug=title.lower(), layout=layout, **kwargs)

    def koppeln(self, client=None):
        client = client or self.tv
        response = client.post(reverse("tafel"), {"code": geraete.neuer_code(self.device)})
        self.device.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        return client

    def naechste(self, nach="", client=None):
        response = (client or self.tv).get(reverse("tafel_naechste"), {"nach": nach})
        self.assertEqual(response.status_code, 200)
        return response.json()


class KopplungTests(GeraeteBase):
    def test_koppeln_setzt_sicheres_cookie_und_speichert_nur_hashes(self):
        code = geraete.neuer_code(self.device)
        self.assertRegex(code, r"^[A-Z2-9]{4}-[A-Z2-9]{4}$")
        self.assertNotIn(code.replace("-", ""), str(Device.objects.values().get()))
        self.tv.post(reverse("tafel"), {"code": code.lower().replace("-", " ")})
        cookie = self.tv.cookies[geraete.COOKIE]
        self.assertTrue(cookie["httponly"])
        self.assertEqual((cookie["path"], cookie["samesite"]), ("/tafel/", "Lax"))
        self.assertNotIn(cookie.value, str(Device.objects.values().get()))
        self.assertContains(self.tv.get(reverse("tafel")), "data-naechste")
        with override_settings(SESSION_COOKIE_SECURE=True):
            self.assertTrue(self.tv.get(reverse("tafel")).cookies[geraete.COOKIE]["secure"])

    def test_code_gilt_einmal_und_nur_eine_viertelstunde(self):
        code = geraete.neuer_code(self.device)
        self.tv.post(reverse("tafel"), {"code": code})
        self.assertEqual(Client().post(reverse("tafel"), {"code": code}).status_code, 400)
        code = geraete.neuer_code(self.device)
        self.assertLessEqual(self.device.code_expires, timezone.now() + timedelta(minutes=15))
        Device.objects.update(code_expires=timezone.now() - timedelta(seconds=1))
        self.assertEqual(Client().post(reverse("tafel"), {"code": code}).status_code, 400)

    def test_leerer_oder_falscher_code_koppelt_nichts(self):
        for code in ("", " ", "----", "AAAA-AAAA", "x" * 500):
            with self.subTest(code=code):
                client = Client()
                self.assertEqual(client.post(reverse("tafel"), {"code": code}).status_code, 400)
                self.assertNotIn(geraete.COOKIE, client.cookies)
                self.assertEqual(client.get(reverse("tafel_puls")).status_code, 401)

    def test_leeres_oder_fremdes_token_passt_auf_kein_gerat(self):
        for token in ("", "bkg_", "bkg_falsch", "x" * 5000):
            client = Client()
            client.cookies[geraete.COOKIE] = token
            with self.subTest(token=token[:12]):
                self.assertEqual(client.get(reverse("tafel_naechste")).status_code, 401)

    @override_settings(BAUKASTEN_LOGIN_MAX_FAILURES=3)
    def test_raten_wird_gedrosselt_ohne_die_anmeldung_zu_sperren(self):
        for _i in range(3):
            self.tv.post(reverse("tafel"), {"code": "AAAA-AAAA"})
        response = self.tv.post(reverse("tafel"), {"code": geraete.neuer_code(self.device)})
        self.assertEqual(response.status_code, 429)
        self.assertNotIn(geraete.COOKIE, self.tv.cookies)
        login = self.tv.post(reverse("login"), {"username": "werker", "password": "x"})
        self.assertEqual(login.status_code, 302)

    def test_koppeln_braucht_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse("tafel"), {"code": geraete.neuer_code(self.device)}).status_code, 403)

    def test_neu_koppeln_macht_altes_token_ungueltig_aber_erst_dann(self):
        alt = self.koppeln()
        code = geraete.neuer_code(self.device)
        self.assertEqual(alt.get(reverse("tafel_puls")).status_code, 204)
        neu = Client()
        neu.post(reverse("tafel"), {"code": code})
        self.assertEqual(neu.get(reverse("tafel_puls")).status_code, 204)
        self.assertEqual(alt.get(reverse("tafel_puls")).status_code, 401)

    def test_entziehen_pausieren_und_loeschen_wirken_sofort(self):
        self.koppeln()
        Device.objects.update(active=False)
        self.assertEqual(self.tv.get(reverse("tafel_naechste")).status_code, 401)
        self.assertContains(self.tv.get(reverse("tafel")), "pausiert")
        Device.objects.update(active=True)
        self.assertEqual(self.tv.get(reverse("tafel_naechste")).status_code, 200)
        self.client.force_login(self.designer)
        self.client.post(reverse("device", args=[self.device.pk]), {"action": "revoke"})
        for name in ("tafel_naechste", "tafel_puls"):
            self.assertEqual(self.tv.get(reverse(name)).status_code, 401)
        self.assertContains(self.tv.get(reverse("tafel")), "keinen Zugang mehr")
        self.koppeln()
        self.client.post(reverse("device", args=[self.device.pk]), {"action": "delete"})
        self.assertEqual(self.tv.get(reverse("tafel_puls")).status_code, 401)

    def test_alte_antwort_ueberschreibt_neue_kopplung_nicht(self):
        """Während eine Seite noch rechnet, wird derselbe Bildschirm neu gekoppelt."""
        self.koppeln()
        echt = tafel_view.render_layout

        def langsam(*args, **kwargs):
            self.koppeln(Client())
            return echt(*args, **kwargs)

        self.assertIn(geraete.COOKIE, self.tv.get(reverse("tafel_naechste")).cookies)
        with mock.patch.object(tafel_view, "render_layout", langsam):
            self.assertNotIn(geraete.COOKIE, self.tv.get(reverse("tafel_naechste")).cookies)

    def test_speichern_belebt_entzogenen_zugang_nicht(self):
        """Zwei Fenster: Eines speichert den Namen, das andere entzieht gerade den Zugang."""
        self.koppeln()
        self.client.force_login(self.designer)
        pruefen = geraete_view.DeviceForm.is_valid

        def is_valid(form):
            geraete.entziehen(Device.objects.get(pk=self.device.pk))
            return pruefen(form)

        AuditEntry.objects.all().delete()
        with mock.patch.object(geraete_view.DeviceForm, "is_valid", is_valid):
            self.client.post(reverse("device", args=[self.device.pk]), {
                "name": "Neuer Name", "rotation_seconds": 30, "theme": "auto", "active": "on"})
        self.device.refresh_from_db()
        self.assertEqual((self.device.name, self.device.token_hash), ("Neuer Name", ""))
        self.assertEqual(self.tv.get(reverse("tafel_puls")).status_code, 401)
        self.assertTrue(AuditEntry.objects.filter(action="update", target_type="device", changes__has_key="name").exists())

    def test_entziehen_verwirft_auch_offenen_code(self):
        code = geraete.neuer_code(self.device)
        geraete.entziehen(self.device)
        self.assertEqual(self.tv.post(reverse("tafel"), {"code": code}).status_code, 400)

    def test_last_seen_hoechstens_einmal_je_minute_und_nie_bei_nur_lesen(self):
        self.koppeln()
        erst = self.device.last_seen
        self.tv.get(reverse("tafel_puls"))
        self.assertEqual(Device.objects.get().last_seen, erst)
        alt = timezone.now() - timedelta(minutes=5)
        Device.objects.update(last_seen=alt)
        PlatformSettings.objects.update_or_create(pk=1, defaults={"read_only": True})
        from django.core.cache import cache
        cache.clear()
        self.assertEqual(self.tv.get(reverse("tafel_naechste")).status_code, 200)  # Tafeln laufen in der Wartung weiter
        self.assertEqual(Device.objects.get().last_seen, alt)
        self.assertEqual(Client().post(reverse("tafel"), {"code": "AAAA-AAAA"}).status_code, 503)
        PlatformSettings.objects.update(read_only=False)
        cache.clear()
        self.tv.get(reverse("tafel_puls"))
        self.assertGreater(Device.objects.get().last_seen, alt)


class AnzeigeTests(GeraeteBase):
    def setUp(self):
        super().setUp()
        self.koppeln()

    def test_seiten_reihum_in_der_reihenfolge(self):
        first = self.naechste()
        self.assertEqual((first["seite"], first["anzahl"], first["position"], first["dauer"]), (self.linie.pk, 2, 1, 30))
        self.assertIn("Inhalt-stoerungen", first["html"])
        self.assertEqual(self.naechste(first["seite"])["seite"], self.zahlen.pk)
        self.assertEqual(self.naechste(self.zahlen.pk)["seite"], self.linie.pk)
        self.assertEqual(self.naechste("quatsch")["seite"], self.linie.pk)
        DevicePage.objects.filter(page=self.linie).update(order=9)
        self.assertEqual(self.naechste()["seite"], self.zahlen.pk)

    def test_logo_auf_der_tafel_beim_koppeln_und_in_der_pause(self):
        logo = '<img src="/static/builder/logo.svg" alt="">'
        self.assertContains(self.tv.get(reverse("tafel")), logo, html=True)
        self.assertContains(Client().get(reverse("tafel")), logo, html=True)
        Device.objects.filter(pk=self.device.pk).update(active=False)
        self.assertContains(self.tv.get(reverse("tafel")), logo, html=True)

    def test_zeigt_nie_nicht_freigegebenes(self):
        for page in (self.intern,):
            self.assertEqual(self.tv.get(reverse("tafel_baustein", args=[page.pk, page.layout[0]["id"]])).status_code, 404)
        Page.objects.filter(pk=self.linie.pk).update(owner_only=True)  # nachträglich „Nur Eigentümer“
        self.assertEqual(self.naechste()["seite"], self.zahlen.pk)
        self.assertEqual(self.tv.get(reverse("tafel_baustein", args=[self.linie.pk, self.linie.layout[0]["id"]])).status_code, 404)
        App.objects.update(published=False)
        self.assertEqual(self.naechste()["anzahl"], 0)
        self.assertEqual(self.naechste()["html"], "")

    def test_nichts_zum_bedienen_im_html(self):
        script = Script.objects.create(app=self.app, name="Knopf", slug="knopf", trigger=Script.BUTTON, code="pass")
        Page.objects.filter(pk=self.linie.pk).update(layout=[
            make_block("table", entity="stoerungen"), make_block("form", entity="stoerungen"),
            make_block("button", label="Los", target="script", script=script.slug), make_block("cards", entity="stoerungen"),
            make_block("export", entity="stoerungen"), make_block("filter", entity="stoerungen"),
            make_block("scan", entity="stoerungen", field="text"), make_block("pagelinks")])
        html = self.naechste()["html"]
        self.assertIn("Inhalt-stoerungen", html)
        for text in ("/neu/", "/loeschen/", "/skript/", "export.csv", "/import", "/scan/", 'method="post"', "/a/montage/"):
            self.assertNotIn(text, html, text)

    def test_parameter_der_adresse_zaehlen_nicht(self):
        block = make_block("detail", entity="stoerungen")
        Page.objects.filter(pk=self.linie.pk).update(layout=[block])
        record = self.stoerungen.records.get()
        url = reverse("tafel_baustein", args=[self.linie.pk, block["id"]])
        self.assertNotContains(self.tv.get(url, {"id": record.pk}), "Inhalt-stoerungen")
        self.assertNotIn("Inhalt-stoerungen", self.tv.get(reverse("tafel_naechste"), {"id": record.pk}).json()["html"])

    def test_tabelle_mit_lesegruppen_bleibt_gesperrt(self):
        Page.objects.filter(pk=self.linie.pk).update(layout=[make_block("table", entity="kosten")])
        html = self.naechste()["html"]
        self.assertNotIn("Inhalt-kosten", html)
        self.assertIn("block-locked", html)

    def test_kein_baustein_stuerzt_ab(self):
        """Jeder mitgelieferte Baustein, mit Tabelle und ohne: nie „konnte nicht geladen werden“."""
        layout = []
        for key, block_type in all_types().items():
            props = {s["key"]: "stoerungen" for s in block_type.fields if s.get("type") == "entity"}
            layout += [make_block(key), make_block(key, **props)]
        Page.objects.filter(pk=self.linie.pk).update(layout=layout)
        with self.assertNoLogs("builder.bausteine.blocks", "ERROR"):
            html = self.naechste()["html"]
        self.assertNotIn("konnte nicht geladen werden", html)
        for block in layout:
            response = self.tv.get(reverse("tafel_baustein", args=[self.linie.pk, block["id"]]))
            self.assertIn(response.status_code, (200, 404), block["type"])
            self.assertNotContains(response, "konnte nicht geladen werden", status_code=response.status_code)

    def test_begruessung_ohne_namen_auch_fuer_gaeste(self):
        self.seite("Offen", [make_block("greeting", text="Willkommen im Werk")], public=True)
        self.assertContains(Client().get("/a/montage/p/offen/"), "Willkommen im Werk")

    def test_bilder_nur_mit_signatur_des_gerats(self):
        Field.objects.create(entity=self.stoerungen, label="Foto", key="foto", type=Field.PHOTO, order=2)
        url = store_image(self.app, PNG)
        self.stoerungen.records.update(data={"text": "A", "foto": url})
        Page.objects.filter(pk=self.linie.pk).update(layout=[make_block("cards", entity="stoerungen")])
        html = self.naechste()["html"]
        name = url.rsplit("/", 1)[1]
        self.assertNotIn(url, html)
        eigene = html.split('src="')[1].split('"')[0]
        self.assertTrue(eigene.startswith(f"/tafel/bild/montage/{name}?s="))
        self.assertEqual(self.tv.get(eigene).status_code, 200)
        self.assertEqual(self.tv.get(eigene.split("?")[0]).status_code, 404)
        self.assertEqual(self.tv.get(url).status_code, 302)  # die normale Adresse kennt das Gerät nicht
        self.assertEqual(Client().get(eigene).status_code, 401)
        other = Device.objects.create(name="Andere", created_by=self.designer)
        DevicePage.objects.create(device=other, page=self.linie)
        client = Client()
        client.post(reverse("tafel"), {"code": geraete.neuer_code(other)})
        self.assertEqual(client.get(eigene).status_code, 404)
        self.device.releases.all().delete()
        self.assertEqual(self.tv.get(eigene).status_code, 404)

    def test_antworten_werden_nicht_zwischengespeichert(self):
        for url in (reverse("tafel"), reverse("tafel_naechste"), reverse("tafel_puls")):
            self.assertIn("no-store", self.tv.get(url)["Cache-Control"])


class CookieGrenzenTests(GeraeteBase):
    """Der Testclient schickt Cookies auf jeder Adresse mit, anders als ein Browser: gerade recht."""

    def setUp(self):
        super().setUp()
        self.koppeln()

    def test_cookie_wirkt_auf_keiner_anderen_adresse(self):
        a, e, pk = "montage", "stoerungen", self.stoerungen.records.get().pk
        block = self.linie.layout[0]["id"]
        gets = ["/", f"/a/{a}/", f"/a/{a}/p/linie/", f"/a/{a}/p/linie/b/{block}/", f"/a/{a}/t/{e}/neu/", f"/a/{a}/t/{e}/{pk}/",
                f"/a/{a}/t/{e}/export.csv", f"/a/{a}/personen.json?q=we", f"/a/{a}/t/{e}/scan/?code=x", f"/a/{a}/api-doku/",
                "/designer/", "/geraete/", f"/geraete/{self.device.pk}/", "/teams/", "/profil/", "/admin/"]
        for url in gets:
            with self.subTest(url=url):
                response = self.tv.get(url)
                self.assertEqual(response.status_code, 302, url)
                self.assertIn("login", response["Location"])
        posts = [f"/a/{a}/t/{e}/neu/", f"/a/{a}/t/{e}/{pk}/loeschen/", f"/a/{a}/skript-bruecke/",
                 f"/a/{a}/p/linie/b/{block}/aktion/", f"/geraete/{self.device.pk}/"]
        for url in posts:
            with self.subTest(url=url):
                self.assertIn("login", self.tv.post(url, {"text": "neu"})["Location"])
        self.assertEqual(self.stoerungen.records.count(), 1)
        self.assertIn(self.tv.get(f"/api/v1/{a}/{e}/").status_code, (401, 403, 404))

    def test_nur_get_unter_tafel(self):
        for url in (reverse("tafel_naechste"), reverse("tafel_puls"),
                    reverse("tafel_baustein", args=[self.linie.pk, self.linie.layout[0]["id"]])):
            self.assertEqual(self.tv.post(url).status_code, 405)

    def test_angemeldete_person_behaelt_ihre_rechte_und_das_gerat_bekommt_keine(self):
        self.tv.force_login(self.admin)
        self.assertEqual(self.tv.get("/a/montage/p/intern/").status_code, 200)
        self.assertEqual(self.tv.get(reverse("tafel_baustein", args=[self.intern.pk, self.intern.layout[0]["id"]])).status_code, 404)
        html = self.naechste()["html"]
        self.assertNotIn("Bearbeiten", html)
        self.assertEqual(self.tv.get("/geraete/").status_code, 200)

    def test_ohne_kopplung_hilft_die_anmeldung_nicht(self):
        client = Client()
        client.force_login(self.admin)
        self.assertEqual(client.get(reverse("tafel_naechste")).status_code, 401)


class PolicyTests(GeraeteBase):
    def setUp(self):
        super().setUp()
        self.nutzer = geraete.GeraeteNutzer(self.device)

    def test_matrix_gerat(self):
        script = Script.objects.create(app=self.app, name="S", slug="s", trigger=Script.BUTTON, code="pass")
        oeffentlich = self.seite("Offen", [make_block("form", entity="geheim"),
                                           make_block("button", target="script", script="s")], public=True)
        actions = {v for k, v in vars(policy).items() if k.isupper() and isinstance(v, str)}
        objekte = [None, self.app, self.linie, self.intern, oeffentlich, self.stoerungen, self.kosten,
                   self.app.entities.get(slug="geheim"), script, self.device]
        erlaubt = {(policy.SEHEN, self.linie), (policy.LESEN, self.stoerungen)}
        for obj in objekte:
            for action in actions:
                with self.subTest(aktion=action, objekt=str(obj)):
                    self.assertEqual(policy.darf(self.nutzer, action, obj), (action, obj) in erlaubt)

    def test_nutzer_ist_nicht_angemeldet(self):
        self.assertFalse(self.nutzer.is_authenticated)
        self.assertTrue(self.nutzer.is_anonymous)
        self.assertNotEqual(self.nutzer, AnonymousUser())
        self.assertFalse(self.nutzer.has_perm("builder.design_apps"))

    def test_gleiche_tabelle_einer_anderen_app_bleibt_zu(self):
        other = App.objects.create(name="Andere", slug="andere", published=True)
        entity = Entity.objects.create(app=other, name="Stoerungen", slug="stoerungen")
        self.assertFalse(policy.darf(self.nutzer, policy.LESEN, entity))

    def test_formular_auf_der_seite_oeffnet_die_tabelle_nicht(self):
        Page.objects.filter(pk=self.linie.pk).update(layout=[make_block("form", entity="geheim")])
        self.assertFalse(policy.darf(self.nutzer, policy.LESEN, self.app.entities.get(slug="geheim")))

    def test_sichtbare_seiten_und_listen_folgen_der_regel(self):
        self.assertEqual(set(policy.sichtbare_seiten(self.nutzer, self.app)), {self.linie, self.zahlen})
        Page.objects.filter(pk=self.intern.pk).update(owner_only=True)
        for user in (self.designer, self.kollege, self.werker, self.admin, AnonymousUser()):
            with self.subTest(user=str(user)):
                self.assertEqual(set(policy.freigebbare_seiten(user)),
                                 {p for p in Page.objects.all() if policy.darf(user, policy.TAFEL_FREIGEBEN, p)})
                self.assertEqual(set(policy.verwaltbare_geraete(user)),
                                 {d for d in Device.objects.all() if policy.darf(user, policy.GERAET_VERWALTEN, d)})

    def test_alle_tabellen_einstellungen_der_bausteine_sind_bekannt(self):
        for key, block_type in all_types().items():
            if key in policy.NUR_BEDIENUNG or key.startswith("x-"):
                continue
            keys = {s["key"] for s in block_type.fields if s.get("type") == "entity"}
            self.assertLessEqual(keys, policy.TABELLEN_EINSTELLUNGEN.get(key, {"entity"}), key)


class SkriptTests(GeraeteBase):
    def setUp(self):
        super().setUp()
        self.koppeln()
        Page.objects.filter(pk=self.linie.pk).update(layout=[
            {**make_block("output", label="Wert"), "name": "wert"}, make_block("table", entity="stoerungen")])

    def skript(self, code, **kwargs):
        return Script.objects.create(app=self.app, name="Seite", slug="seite", trigger=Script.PAGE, code=code, **kwargs)

    def test_skript_liest_und_fuellt(self):
        self.skript('ui.set("wert", value=app.table("stoerungen").count() + 41)')
        self.assertIn(">42<", self.naechste()["html"])

    def test_skript_schreibt_nicht(self):
        pk = self.stoerungen.records.get().pk
        for code in ('app.table("stoerungen").create(text="neu")', f'app.table("stoerungen").update({pk}, text="neu")',
                     f'app.table("stoerungen").delete({pk})', 'http.post_json("https://example.com", {})', 'plugin("x")'):
            with self.subTest(code=code):
                Script.objects.all().delete()
                self.skript(code)
                self.assertIn("nur lesen", self.naechste()["html"])
                self.assertIn("nur lesen", ScriptRun.objects.latest("pk").error)
                self.assertEqual([r.data["text"] for r in self.stoerungen.records.all()], ["Inhalt-stoerungen"])
        # Gegenprobe: Für Personen darf dasselbe Skript weiterhin schreiben
        Script.objects.all().delete()
        self.skript('app.table("stoerungen").create(text="neu")')
        self.client.force_login(self.werker)
        self.client.get("/a/montage/p/linie/")
        self.assertEqual(self.stoerungen.records.count(), 2)

    def test_skript_liest_keine_andere_tabelle(self):
        self.skript('ui.set("wert", text=str(app.table("geheim").filter()))')
        self.assertNotIn("Inhalt-geheim", self.naechste()["html"])

    def test_javascript_wird_nicht_ausgeliefert(self):
        self.skript('ui.set("wert", {text: "GEHEIMER-CODE"})', language=Script.JAVASCRIPT)
        self.assertNotIn("GEHEIMER-CODE", json.dumps(self.naechste()))


class VerwaltungTests(GeraeteBase):
    def setUp(self):
        super().setUp()
        self.url = reverse("device", args=[self.device.pk])
        self.daten = {"action": "save", "name": "Tafel 3", "linie": "M3", "station": "", "rotation_seconds": "30",
                      "theme": "auto", "active": "on"}

    def seiten(self):
        return set(self.device.pages.values_list("slug", flat=True))

    def test_nur_ersteller_und_verwalter(self):
        for user, status in ((self.werker, 403), (self.kollege, 403), (self.designer, 200), (self.admin, 200)):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.get(self.url).status_code, status)
                self.assertEqual(self.client.get(reverse("devices")).status_code, 403 if user == self.werker else 200)
        self.client.force_login(self.kollege)
        for action in ("code", "revoke", "delete", "save"):
            self.assertEqual(self.client.post(self.url, {**self.daten, "action": action}).status_code, 403)
        self.client.force_login(self.werker)
        self.assertEqual(self.client.post(reverse("devices"), self.daten).status_code, 403)
        self.assertEqual(Device.objects.count(), 1)

    def test_anlegen_und_code_nur_einmal_sichtbar(self):
        self.client.force_login(self.kollege)
        self.client.post(reverse("devices"), {**self.daten, "name": "Neu"})
        device = Device.objects.get(name="Neu")
        self.assertEqual(device.created_by, self.kollege)
        url = reverse("device", args=[device.pk])
        first = self.client.post(url, {"action": "code"}, follow=True)
        code = first.context["code"]
        self.assertContains(first, code)
        self.assertNotContains(self.client.get(url), code)
        self.assertEqual(self.tv.post(reverse("tafel"), {"code": code}).status_code, 302)

    def test_freigeben_nur_seiten_eigener_apps(self):
        fremd = App.objects.create(name="Fremd", slug="fremd", published=True, created_by=self.kollege)
        seite = Page.objects.create(app=fremd, title="Fremde Seite")
        eigentuemer = self.seite("Pruefung", [], owner_only=True)
        self.client.force_login(self.designer)
        self.assertNotContains(self.client.get(self.url), "Fremde Seite")
        for page in (seite, eigentuemer):
            response = self.client.post(self.url, {**self.daten, "name": "X", "seiten": [self.linie.pk, page.pk]})
            self.assertEqual(response.status_code, 403)
            self.device.refresh_from_db()
            self.assertEqual((self.seiten(), self.device.name), ({"linie", "zahlen"}, "Tafel 3"))
        self.assertEqual(self.client.post(self.url, {**self.daten, "seiten": ["999999"]}).status_code, 403)
        self.client.post(self.url, {**self.daten, "seiten": [self.intern.pk, self.linie.pk], f"position_{self.intern.pk}": "1",
                                    f"position_{self.linie.pk}": "2"})
        self.assertEqual([p.slug for p in policy.geraete_seiten(self.device)], ["intern", "linie"])
        self.assertFalse(Page.objects.filter(public=True).exists())

    def test_reihenfolge_ohne_zahl_kommt_ans_ende(self):
        self.client.force_login(self.designer)
        self.client.post(self.url, {**self.daten, "seiten": [self.linie.pk, self.zahlen.pk, self.intern.pk, "²"],
                                    f"position_{self.intern.pk}": "7", f"position_{self.linie.pk}": "²"})
        self.assertEqual([(r.page.slug, r.order) for r in self.device.releases.order_by("order")],
                         [("intern", 1), ("linie", 2), ("zahlen", 3)])

    def test_app_bearbeiter_nimmt_fremde_freigabe_zurueck(self):
        self.app.editors.add(self.kollege)
        url = reverse("device_release_withdraw", args=[self.device.pk, self.linie.pk])
        self.client.force_login(User.objects.create_user("dritter", password="x", is_staff=True))
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.kollege)
        self.assertContains(self.client.get(reverse("devices")), "Tafel 3")
        self.client.post(url)
        self.assertEqual(self.seiten(), {"zahlen"})

    def test_freigabe_bleibt_ohne_recht_und_laesst_sich_abwaehlen(self):
        App.objects.filter(pk=self.app.pk).update(created_by=self.kollege)
        self.client.force_login(self.designer)
        self.assertEqual(self.client.post(self.url, {**self.daten, "seiten": [self.linie.pk]}).status_code, 302)
        self.assertEqual(self.seiten(), {"linie"})
        self.assertEqual(self.client.post(self.url, {**self.daten, "seiten": [self.linie.pk, self.zahlen.pk]}).status_code, 403)

    def test_ungueltige_werte(self):
        self.client.force_login(self.designer)
        for seconds in ("4", "3601", "", "-1"):
            self.assertEqual(self.client.post(self.url, {**self.daten, "rotation_seconds": seconds,
                                                         "seiten": [self.intern.pk]}).status_code, 200)
        self.assertEqual(self.seiten(), {"linie", "zahlen"})

    def test_hinweise(self):
        Page.objects.filter(pk=self.linie.pk).update(layout=[make_block("table", entity="kosten"), make_block("button")])
        Script.objects.create(app=self.app, name="J", slug="j", trigger=Script.PAGE, language=Script.JAVASCRIPT, code="")
        self.client.force_login(self.designer)
        response = self.client.get(self.url)
        for text in ("auf der Tafel gesperrt: Kosten.", "JavaScript-Skripte laufen", "Buttons, Formulare und Filter",
                     "Nie die Leistung einzelner Personen"):
            self.assertContains(response, text)

    def test_protokoll(self):
        self.client.force_login(self.designer)
        self.client.post(self.url, {**self.daten, "station": "OP 10", "seiten": [self.linie.pk, self.intern.pk]})
        code = self.client.post(self.url, {"action": "code"}, follow=True).context["code"]
        self.tv.post(reverse("tafel"), {"code": code})
        self.client.post(self.url, {"action": "revoke"})
        self.client.post(self.url, {"action": "delete"})
        eintraege = AuditEntry.objects.filter(target_type="device").order_by("pk")
        self.assertEqual([e.action for e in eintraege], ["create", "update", "update", "pair", "revoke", "delete"])
        self.assertEqual(eintraege[1].changes, {"station": ["", "OP 10"]})
        gekoppelt = eintraege[3]
        self.assertEqual((gekoppelt.user, gekoppelt.actor), (None, "Gerät Tafel 3"))
        self.assertNotIn(code, str(list(eintraege.values())))
        freigaben = AuditEntry.objects.filter(app=self.app, action="share", target_type="page").order_by("pk")
        self.assertEqual([(e.target_label, e.note.split(" ")[0], e.user) for e in freigaben],
                         [("Intern", "Für", self.designer), ("Zahlen", "Nicht", self.designer),
                          ("Linie", "Nicht", self.designer), ("Intern", "Nicht", self.designer)])

    def test_version_wiederherstellen_behaelt_freigaben(self):
        version = versions.create_version(self.app, self.designer, "Stand")
        versions.restore(version, self.designer)
        self.assertEqual([(r.page.slug, r.order) for r in self.device.releases.all()], [("linie", 1), ("zahlen", 2)])


class PersonenAnsichtTests(GeraeteBase):
    def test_tafel_modus(self):
        self.client.force_login(self.werker)
        self.assertNotContains(self.client.get("/a/montage/p/linie/"), 'class="tafel-ansicht"')
        self.assertContains(self.client.get("/a/montage/p/linie/"), "data-tafel-an")
        self.assertContains(self.client.get("/a/montage/p/linie/?ansicht=tafel"), 'class="tafel-ansicht"')
        self.assertEqual(self.client.get("/a/montage/p/linie/?ansicht=tafel").status_code, 200)
        self.assertEqual(Client().get("/a/montage/p/linie/?ansicht=tafel").status_code, 302)

    def test_kamera_ist_fuer_die_eigene_seite_erlaubt(self):
        """camera=() sperrte die Kamera auch für den eigenen Baustein „Scannen“."""
        header = self.client.get(reverse("login"))["Permissions-Policy"]
        self.assertIn("camera=(self)", header)
        self.assertIn("microphone=()", header)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("admin:builder_device_changelist")), "Tafel 3")

    def test_api_schluessel_bleiben_unberuehrt(self):
        self.stoerungen.api_enabled = True
        self.stoerungen.save()
        _obj, key = ApiKey.issue(self.app, "X")
        self.koppeln()
        response = self.tv.get("/api/v1/montage/stoerungen/", HTTP_AUTHORIZATION=f"Bearer {key}")
        self.assertEqual(response.status_code, 200)


class FremdeTabellenTests(GeraeteBase):
    """Gemeinsame Stammdaten (ADR 0018) auf Tafeln: nur freigegeben, nur auf der Seite, nie mit Lesegruppen."""

    def setUp(self):
        super().setUp()
        self.quelle = App.objects.create(name="Werk", slug="werk", published=True, created_by=self.admin)
        self.linien = Entity.objects.create(app=self.quelle, name="Linien", slug="linien")
        Field.objects.create(entity=self.linien, label="Name", key="name", type=Field.TEXT, order=1)
        self.eintrag = Record.objects.create(entity=self.linien, data={"name": "Lenkgetriebe-Nord"})
        self.koppeln()

    def html(self):
        return self.naechste(str(self.zahlen.pk))["html"]

    def zeige(self):
        self.linie.layout = [make_block("table", entity="werk:linien")]
        self.linie.save()

    def test_nur_mit_freigabe(self):
        self.zeige()
        self.assertNotIn("Lenkgetriebe-Nord", self.html())
        self.linien.shared_apps.add(self.app)
        self.assertIn("Lenkgetriebe-Nord", self.html())

    def test_lesegruppen_der_quelle_sperren(self):
        self.zeige()
        self.linien.shared_apps.add(self.app)
        self.linien.read_groups.add(self.gruppe)
        self.assertNotIn("Lenkgetriebe-Nord", self.html())

    def test_nicht_gezeigte_tabelle_bleibt_zu(self):
        self.linien.shared_apps.add(self.app)
        nutzer = geraete.GeraeteNutzer(self.device)
        self.assertFalse(policy.darf_lesen_in(nutzer, self.app, self.linien))
        self.assertFalse(policy.darf_lesen_in(nutzer, self.quelle, self.linien))

    def test_verweis_zeigt_den_namen_nur_mit_freigabe(self):
        Field.objects.create(entity=self.stoerungen, label="Linie", key="linie", type=Field.REFERENCE,
                             reference=self.linien, order=2)
        Record.objects.create(entity=self.stoerungen, data={"text": "Band steht", "linie": self.eintrag.pk})
        self.assertNotIn("Lenkgetriebe-Nord", self.html())
        self.linien.shared_apps.add(self.app)
        self.assertIn("Lenkgetriebe-Nord", self.html())

    def kette(self):
        """stationen (fremd) verweist auf linien (fremd); beide freigegeben, die Seite zeigt nur stationen."""
        self.linien.shared_apps.add(self.app)
        stationen = Entity.objects.create(app=self.quelle, name="Stationen", slug="stationen")
        Field.objects.create(entity=stationen, label="Station", key="station", order=1)
        Field.objects.create(entity=stationen, label="Linie", key="linie", type=Field.REFERENCE, reference=self.linien, order=2)
        zweite = Record.objects.create(entity=self.linien, data={"name": "Achse-Sued"})
        for name, linie in (("S-10", self.eintrag), ("S-20", zweite), ("S-30", zweite)):
            Record.objects.create(entity=stationen, data={"station": name, "linie": linie.pk})
        stationen.shared_apps.add(self.app)
        self.linie.layout = [make_block("table", entity="werk:stationen")]
        self.linie.save()

    def test_verweis_einer_fremden_auf_eine_zweite_fremde_tabelle(self):
        self.kette()
        self.assertIn("Lenkgetriebe-Nord", self.html())
        self.linien.read_groups.add(self.gruppe)
        self.assertNotIn("Lenkgetriebe-Nord", self.html())
        self.linien.read_groups.clear()
        self.linien.shared_apps.clear()
        html = self.html()
        self.assertIn("S-10", html)
        self.assertNotIn("Lenkgetriebe-Nord", html)

    def test_eigene_linie_filtert_ueber_den_verweis(self):
        self.kette()
        self.device.linie = "Lenkgetriebe-Nord"
        self.device.save()
        for vergleich, da, weg in (("=", ["S-10"], ["S-20", "S-30"]), ("!=", ["S-20", "S-30"], ["S-10"])):
            with self.subTest(vergleich=vergleich):
                self.linie.layout = [make_block("table", entity="werk:stationen", where=f"Linie {vergleich} meine-linie")]
                self.linie.save()
                html = self.html()
                for name in da:
                    self.assertIn(name, html)
                for name in weg:
                    self.assertNotIn(name, html)

    def test_fotos_nur_aus_gezeigten_tabellen(self):
        Field.objects.create(entity=self.linien, label="Foto", key="foto", type=Field.PHOTO, order=2)
        url, anderes = store_image(self.quelle, PNG), store_image(self.quelle, PNG + b"1")
        self.eintrag.data["foto"] = url
        self.eintrag.save()
        geheim = Entity.objects.create(app=self.quelle, name="Intern", slug="intern")
        Field.objects.create(entity=geheim, label="Foto", key="foto", type=Field.PHOTO)
        Record.objects.create(entity=geheim, data={"foto": anderes})
        self.linien.shared_apps.add(self.app)
        self.linie.layout = [make_block("cards", entity="werk:linien")]
        self.linie.save()
        html = self.html()
        self.assertNotIn(url, html)
        gezeigt = html.split('src="')[1].split('"')[0]
        self.assertTrue(gezeigt.startswith("/tafel/bild/werk/"))
        self.assertEqual(self.tv.get(gezeigt).status_code, 200)
        self.assertEqual(self.tv.get(gezeigt.split("?")[0]).status_code, 404)
        self.assertEqual(self.tv.get(url).status_code, 302)
        # Ein anderes Bild der Quell-App bleibt zu, selbst mit gültiger Signatur.
        name = anderes.rsplit("/", 1)[1]
        signiert = f"/tafel/bild/werk/{name}?s={geraete.bild_signatur(self.device, 'werk', name)}"
        self.assertEqual(self.tv.get(signiert).status_code, 404)
        self.assertEqual(self.tv.get(anderes).status_code, 302)
        # Lesegruppen, andere Seite, Rücknahme der Freigabe: sofort zu
        self.linien.read_groups.add(self.gruppe)
        self.assertEqual(self.tv.get(gezeigt).status_code, 404)
        self.linien.read_groups.clear()
        self.assertEqual(self.tv.get(gezeigt).status_code, 200)
        layout, self.linie.layout = self.linie.layout, [make_block("text", text="leer")]
        self.linie.save()
        self.assertEqual(self.tv.get(gezeigt).status_code, 404)
        self.linie.layout = layout
        self.linie.save()
        self.linien.shared_apps.clear()
        self.assertEqual(self.tv.get(gezeigt).status_code, 404)


def _antwort(status=200, **headers):
    response = mock.MagicMock(status_code=status, headers={k.replace("_", "-"): v for k, v in headers.items()})
    response.__enter__.return_value = response
    return response


@override_settings(BAUKASTEN_EMBED_HOSTS=["extern.example.com", "www.extern.example.com"])
class WebseiteTests(GeraeteBase):
    """Baustein „Einbettung“ auf der Tafel: nur ansehen, und ein Grund statt einer leeren Fläche."""

    def setUp(self):
        super().setUp()
        cache.clear()
        self.wetter = self.seite("Wetter", [make_block("embed", url="https://extern.example.com/karte")])
        self.device.releases.all().delete()
        DevicePage.objects.create(device=self.device, page=self.wetter, order=1)
        self.koppeln()

    def zeige(self, *antworten):
        with mock.patch("builder.anbindung.einbettung.requests.get", side_effect=antworten) as get:
            return self.naechste()["html"], get

    def test_nur_ansehen(self):
        html, _get = self.zeige(_antwort())
        self.assertIn('src="https://extern.example.com/karte"', html)
        self.assertIn('sandbox="allow-scripts allow-same-origin"', html)
        self.assertNotIn("<a ", html)

    def test_verbotene_einbettung_nennt_den_grund_und_fragt_nur_einmal(self):
        html, _get = self.zeige(_antwort(X_Frame_Options="SAMEORIGIN"))
        self.assertNotIn("<iframe", html)
        self.assertIn("extern.example.com verbietet", html)
        html, get = self.zeige()
        self.assertIn("extern.example.com verbietet", html)
        get.assert_not_called()

    def test_weiterleitung_nur_zu_freigegebenen_hosts(self):
        html, get = self.zeige(_antwort(301, Location="https://www.extern.example.com/"),
                               _antwort(302, Location="https://login.example.org/"))
        self.assertIn("login.example.org", html)
        self.assertNotIn("<iframe", html)
        self.assertEqual([c.args[0] for c in get.call_args_list],
                         ["https://extern.example.com/karte", "https://www.extern.example.com/"])

    def test_neuer_host_laedt_die_laufende_tafel_neu(self):
        """Der Browser behält die Content-Security-Policy der Hülle: Ein später freigegebener Host bliebe blockiert."""
        with override_settings(BAUKASTEN_EMBED_HOSTS=[]):
            geladen = self.naechste()["version"]
            self.assertEqual(self.naechste()["version"], geladen)  # sonst lädt sich die Tafel ständig neu
            self.assertContains(self.tv.get(reverse("tafel")), geladen)
        with mock.patch("builder.anbindung.einbettung.requests.get", return_value=_antwort()):
            self.assertNotEqual(self.naechste()["version"], geladen)

    def test_unklar_heisst_anzeigen(self):
        """Der Server erreicht die Seite nicht oder bekommt nur eine Bot-Abwehr: Der Bildschirm versucht es selbst."""
        for antwort in (requests.ConnectionError(), _antwort(403, X_Frame_Options="DENY")):
            cache.clear()
            self.assertIn("<iframe", self.zeige(antwort)[0])

    def test_regeln_fuer_das_einbetten(self):
        url, seite = "https://extern.example.com/", "https://baukasten.werk.example"
        for regel, erlaubt in (("frame-ancestors 'none'", False), ("frame-ancestors 'self'", False),
                                ("default-src 'self'", True), ("frame-ancestors *", True),
                                ("frame-ancestors https:", True), ("frame-ancestors", False),
                                ("img-src *; frame-ancestors 'self' https://*.werk.example", True),
                                ("frame-ancestors baukasten.werk.example", True),
                                ("frame-ancestors baukasten.werk.example:8443", False),
                                ("frame-ancestors *, frame-ancestors 'none'", False)):
            with self.subTest(regel):
                self.assertEqual(einbettbar({"Content-Security-Policy": regel}, url, seite), erlaubt)
        self.assertTrue(einbettbar({"X-Frame-Options": "DENY", "Content-Security-Policy": "frame-ancestors *"}, url, seite))
        self.assertFalse(einbettbar({"X-Frame-Options": "deny"}, url, seite))
        self.assertTrue(einbettbar({"X-Frame-Options": "SAMEORIGIN"}, url, "https://extern.example.com"))

    def test_hinweis_beim_freigeben_und_warnung_nach_dem_speichern(self):
        self.assertIn("Externe Webseite", " ".join(geraete_view.hinweise(self.wetter)))
        falsch = self.seite("Falsch", [make_block("embed", url="https://anderswo.example.org/")])
        self.assertIn("EMBED_HOSTS", " ".join(geraete_view.hinweise(falsch)))
        self.client.force_login(self.designer)
        with mock.patch("builder.anbindung.einbettung.requests.get", return_value=_antwort(X_Frame_Options="DENY")):
            response = self.client.post(reverse("device", args=[self.device.pk]), {
                "action": "save", "name": "Tafel 3", "rotation_seconds": 30, "theme": "auto", "active": "on",
                "seiten": [self.wetter.pk]}, follow=True)
        self.assertContains(response, "extern.example.com verbietet")

    def test_normale_seite_fragt_nicht_nach(self):
        self.client.force_login(self.designer)
        with mock.patch("builder.anbindung.einbettung.requests.get") as get:
            response = self.client.get(reverse("page", args=[self.app.slug, self.wetter.slug]))
        self.assertContains(response, "allow-forms")
        get.assert_not_called()

