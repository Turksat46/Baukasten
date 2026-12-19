"""Schutzklasse und Data Owner an App und Verbindung (Rechtekonzept Schritt 2, noch ohne Regeln)."""
from django.contrib.auth.models import User
from django.db.models import NOT_PROVIDED
from django.urls import reverse

from ..anbindung import ki
from ..appformat import dsl, versions
from ..kern import policy
from ..models import (SC1, SC2, SC3, SCHUTZKLASSEN, App, AuditEntry, Connection, DataQuery, Script,
                      hoechste_schutzklasse, schutzklasse_rang)
from .base import TestCase


class SchutzklasseTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("eigentuemerin", password="x", is_staff=True)
        self.editor = User.objects.create_user("mitbearbeiter", password="x", is_staff=True)
        self.fach = User.objects.create_user("fachbereich", password="x", first_name="Frieda", last_name="Fach")
        self.admin = User.objects.create_superuser("admin", password="x")
        self.app = App.objects.create(name="Lager", slug="lager", created_by=self.owner)
        self.app.editors.add(self.editor)

    def _einstufen(self, user, follow=False, **data):
        self.client.force_login(user)
        return self.client.post(reverse("designer_app_einstufung", args=[self.app.slug]),
                                {"data_owner": "", "begruendung": "", **data}, follow=follow)

    # ---------- Konstanten und wirksame Schutzklasse ----------

    def test_rang_and_maximum(self):
        self.assertEqual([schutzklasse_rang(s) for s in ("sc1", "SC2", " SC3 ", "", None, "SC4")], [1, 2, 3, 0, 0, 0])
        self.assertEqual(hoechste_schutzklasse("SC1", "SC3", "SC2"), SC3)
        self.assertEqual(hoechste_schutzklasse(), SC1)
        # der KI-Chat nutzt weiter ki.rang und ki.SCHUTZKLASSEN; beides sind jetzt die gemeinsamen
        self.assertIs(ki.SCHUTZKLASSEN, SCHUTZKLASSEN)
        self.assertEqual(ki.rang("SC2"), 2)

    def test_existing_apps_are_sc1_and_not_classified(self):
        self.assertEqual((self.app.schutzklasse, self.app.eingestuft, self.app.data_owner), (SC1, False, None))
        for field in ("schutzklasse", "eingestuft"):  # alte Pods legen Apps ohne diese Spalten an
            self.assertIsNot(App._meta.get_field(field).db_default, NOT_PROVIDED)
        self.client.force_login(self.owner)
        response = self.client.get(reverse("designer_app", args=[self.app.slug]))
        self.assertContains(response, "Bitte einstufen")
        self.assertContains(response, reverse("designer_app_einstufung", args=[self.app.slug]))

    def test_used_datasources_raise_the_effective_class(self):
        Connection.objects.create(name="maschinen", kind=Connection.DATASOURCE, type="csv", schutzklasse=SC2)
        Connection.objects.create(name="geheim", kind=Connection.DATASOURCE, type="csv", schutzklasse=SC3)  # ungenutzt
        Connection.objects.create(name="modell", kind=Connection.KI, type="openai", schutzklasse=SC3)
        self.assertEqual(self.app.wirksame_schutzklasse, SC1)
        DataQuery.objects.create(app=self.app, name="Takt", source="maschinen", sql="SELECT 1")
        DataQuery.objects.create(app=self.app, name="Modell", source="modell", sql="SELECT 1")  # keine Datenquelle
        self.assertEqual(self.app.wirksame_schutzklasse, SC2)
        self.app.schutzklasse = SC3
        self.assertEqual(self.app.wirksame_schutzklasse, SC3)  # eigene Einstufung höher als die Quelle
        self.app.schutzklasse = SC1
        self.client.force_login(self.owner)
        response = self.client.get(reverse("designer_app", args=[self.app.slug]))
        self.assertContains(response, "erhöht die Schutzklasse")
        self.assertNotContains(response, "Datenquelle geheim")

    def test_datasources_used_in_scripts_raise_the_effective_class(self):
        Connection.objects.create(name="maschinen", kind=Connection.DATASOURCE, type="csv", schutzklasse=SC2)
        Connection.objects.create(name="geheim", kind=Connection.DATASOURCE, type="csv", schutzklasse=SC3)
        Script.objects.create(app=self.app, name="Takt", code='rows = db.query("maschinen", "SELECT 1")\n'
                              "# geheimnisvoll, aber keine Quelle")
        self.assertEqual(list(self.app.genutzte_datenquellen().values_list("name", flat=True)), ["maschinen"])
        self.assertEqual(self.app.wirksame_schutzklasse, SC2)
        Script.objects.create(app=self.app, name="Nacht", code="db.query('geheim', 'SELECT 1')")
        self.assertEqual(self.app.wirksame_schutzklasse, SC3)

    # ---------- Neue Apps ----------

    def test_new_app_requires_class_and_preselects_sc2(self):
        self.client.force_login(self.owner)
        home = self.client.get(reverse("designer_home"))
        self.assertContains(home, 'value="SC2" required id="id_schutzklasse_1" checked', html=False)
        self.assertNotContains(home, 'value="SC3"')  # SC3 stellt ein Admin ein
        self.client.post(reverse("designer_home"), {"name": "Ohne", "icon": "📦", "description": ""})
        self.assertFalse(App.objects.filter(name="Ohne").exists())
        self.client.post(reverse("designer_home"), {"name": "Geheim", "icon": "📦", "schutzklasse": "SC3"})
        self.assertFalse(App.objects.filter(name="Geheim").exists())
        self.client.post(reverse("designer_home"), {"name": "Maschinen", "icon": "📦", "schutzklasse": "SC2"})
        app = App.objects.get(name="Maschinen")
        self.assertEqual((app.schutzklasse, app.eingestuft), (SC2, True))

    def test_new_app_dialog_on_home_page_has_the_class(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("home"))
        self.assertContains(response, 'name="schutzklasse"')
        self.assertContains(response, 'value="SC2" required id="id_schutzklasse_1" checked', html=False)

    def test_admin_may_create_sc3_app(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("designer_home"), {"name": "Personal", "icon": "📦", "schutzklasse": "SC3"})
        self.assertEqual(App.objects.get(name="Personal").schutzklasse, SC3)

    # ---------- Einstufen im Designer ----------

    def test_owner_classifies_and_sets_data_owner(self):
        response = self._einstufen(self.owner, schutzklasse="SC2", data_owner="fachbereich")
        self.assertRedirects(response, reverse("designer_app", args=[self.app.slug]) + "#schutzklasse",
                             fetch_redirect_response=False)
        self.app.refresh_from_db()
        self.assertEqual((self.app.schutzklasse, self.app.eingestuft, self.app.data_owner), (SC2, True, self.fach))
        entry = AuditEntry.objects.filter(app=self.app, target_type="app").latest("pk")
        self.assertEqual(entry.changes["schutzklasse"], ["SC1", "SC2"])
        self.assertEqual(entry.changes["data_owner"], [None, "fachbereich"])
        page = self.client.get(reverse("designer_app", args=[self.app.slug]))
        self.assertNotContains(page, "Bitte einstufen")
        self.assertContains(page, "Frieda Fach")

    def test_confirming_sc1_counts_as_classified(self):
        self._einstufen(self.owner, schutzklasse="SC1")
        self.app.refresh_from_db()
        self.assertTrue(self.app.eingestuft)

    def test_unknown_data_owner_is_rejected(self):
        response = self._einstufen(self.owner, schutzklasse="SC2", data_owner="gibtsnicht", follow=True)
        self.assertContains(response, "Es gibt kein aktives Konto")
        self.app.refresh_from_db()
        self.assertFalse(self.app.eingestuft)

    def test_co_editor_sees_but_cannot_classify(self):
        self.client.force_login(self.editor)
        page = self.client.get(reverse("designer_app", args=[self.app.slug]))
        self.assertContains(page, "Das übernimmt die Eigentümerin der App.")
        self.assertNotContains(page, reverse("designer_app_einstufung", args=[self.app.slug]))
        self.assertEqual(self._einstufen(self.editor, schutzklasse="SC2").status_code, 403)
        self.app.refresh_from_db()
        self.assertFalse(self.app.eingestuft)

    def test_only_admins_raise_to_sc3(self):
        response = self._einstufen(self.owner, schutzklasse="SC3", follow=True)
        self.assertContains(response, "Auf SC3 stufen nur Admins hoch")
        self.app.refresh_from_db()
        self.assertEqual(self.app.schutzklasse, SC1)
        self._einstufen(self.admin, schutzklasse="SC3")
        self.app.refresh_from_db()
        self.assertEqual(self.app.schutzklasse, SC3)
        # bleibt SC3 erlaubt, wenn die Eigentümerin nur den Data Owner ändert
        self._einstufen(self.owner, schutzklasse="SC3", data_owner="fachbereich")
        self.app.refresh_from_db()
        self.assertEqual((self.app.schutzklasse, self.app.data_owner), (SC3, self.fach))

    def test_downgrade_needs_a_reason_and_is_logged(self):
        self._einstufen(self.owner, schutzklasse="SC2")
        response = self._einstufen(self.owner, schutzklasse="SC1", follow=True)
        self.assertContains(response, "bitte eine Begründung angeben")
        self.app.refresh_from_db()
        self.assertEqual(self.app.schutzklasse, SC2)
        self._einstufen(self.owner, schutzklasse="SC1", begruendung="Nur Testdaten, keine Maschinendaten")
        self.app.refresh_from_db()
        self.assertEqual(self.app.schutzklasse, SC1)
        entry = AuditEntry.objects.filter(app=self.app, target_type="app").latest("pk")
        self.assertEqual(entry.changes["schutzklasse"], ["SC2", "SC1"])
        self.assertIn("Nur Testdaten", entry.note)
        self.assertEqual(entry.user, self.owner)

    def test_admin_changes_are_in_the_audit_log(self):
        self.client.force_login(self.admin)
        self.app.schutzklasse = SC2
        self.app.save()
        entry = AuditEntry.objects.filter(app=self.app, target_type="app").latest("pk")
        self.assertEqual(entry.changes["schutzklasse"], ["SC1", "SC2"])

    def test_policy(self):
        self.assertTrue(policy.darf(self.owner, policy.EINSTUFEN, self.app))
        self.assertFalse(policy.darf(self.editor, policy.EINSTUFEN, self.app))
        self.assertFalse(policy.darf(self.owner, policy.SC3_EINSTUFEN, self.app))
        self.assertTrue(policy.darf(self.admin, policy.SC3_EINSTUFEN, App()))  # auch für neue, ungespeicherte Apps

    # ---------- Versionen, Export, Import, Duplikat ----------

    def test_versions_and_export_carry_the_class_but_restore_keeps_it(self):
        self._einstufen(self.owner, schutzklasse="SC2", data_owner="fachbereich")
        self.app.refresh_from_db()
        snap = versions.snapshot(self.app)
        self.assertEqual(snap["app"]["schutzklasse"], "SC2")
        self.assertNotIn("data_owner", snap["app"])
        old = {**snap, "app": {**snap["app"], "schutzklasse": "SC1"}}
        versions.apply(self.app, old)
        self.app.refresh_from_db()
        self.assertEqual(self.app.schutzklasse, SC2)  # Wiederherstellen stuft nicht herab

    def test_import_takes_the_class_and_asks_to_classify(self):
        self.app.schutzklasse = SC3
        self.app.save()
        snap = versions.snapshot(self.app)
        imported = versions.import_app(snap, self.owner, name_override="Kopie")
        self.assertEqual((imported.schutzklasse, imported.eingestuft, imported.data_owner), (SC3, False, None))
        older = {**snap, "app": {k: v for k, v in snap["app"].items() if k != "schutzklasse"}}
        self.assertEqual(versions.import_app(older, self.owner).schutzklasse, SC1)
        broken = {**snap, "app": {**snap["app"], "schutzklasse": "geheim"}}
        self.assertEqual(versions.import_app(broken, self.owner).schutzklasse, SC1)

    def test_text_form_roundtrip(self):
        self.app.schutzklasse = SC2
        self.app.save()
        snap = versions.snapshot(self.app)
        text = dsl.dump(snap)
        self.assertIn("  schutzklasse: SC2\n", text)
        self.assertEqual(dsl.parse(text)["app"]["schutzklasse"], "SC2")
        self.assertEqual(dsl.parse(text.replace("schutzklasse: SC2", "schutzklasse: sc3"))["app"]["schutzklasse"], "SC3")
        self.assertNotIn("schutzklasse", dsl.parse('app "Alt"\n')["app"])
        with self.assertRaises(dsl.DslError):
            dsl.parse(text.replace("schutzklasse: SC2", "schutzklasse: SC9"))

    def test_clone_keeps_classification_and_data_owner(self):
        self._einstufen(self.owner, schutzklasse="SC2", data_owner="fachbereich")
        self.client.post(reverse("designer_app_clone", args=[self.app.slug]))
        clone = App.objects.exclude(pk=self.app.pk).get()
        self.assertEqual((clone.schutzklasse, clone.eingestuft, clone.data_owner), (SC2, True, self.fach))
