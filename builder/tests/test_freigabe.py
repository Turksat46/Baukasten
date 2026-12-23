"""Freigabe mit Rolle (Field.approvals, ADR 0020): Jeder Weg, auf dem Einträge geschrieben oder gelöscht
werden, muss die Regeln durchsetzen. Je Weg gibt es deshalb einen Negativtest."""
import json
from unittest import mock

from django.contrib.auth.models import AnonymousUser, Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from ..appformat import ai_designer, dsl, versions
from ..bausteine.blocks import make_block
from ..kern import audit, freigabe, policy
from ..kern.forms import RecordForm
from ..models import (ApiKey, App, AuditEntry, DataQuery, DesignerToken, Entity, Field, GroupInfo, Page, Record, RecordApproval, Script)
from ..scripting.ops import OpsError, TableOps
from ..testing import render_baustein
from .base import TestCase

REGEL = {"value": "Freigegeben", "groups": ["Qualität"], "four_eyes": True, "lock": True}


class FreigabeBase(TestCase):
    """Prüfberichte: „Freigegeben“ setzt nur die Gruppe Qualität, nie wer den Bericht angelegt hat; danach gesperrt."""

    @classmethod
    def setUpTestData(cls):
        cls.qs = Group.objects.create(name="Qualität")
        cls.werker = User.objects.create_user("werker", password="x", first_name="Wera", last_name="Werk")
        cls.pruefer = User.objects.create_user("pruefer", password="x", first_name="Petra", last_name="Prüf")
        cls.pruefer.groups.add(cls.qs)
        cls.designer = User.objects.create_user("designer", password="x", is_staff=True)
        cls.admin = User.objects.create_superuser("chef", password="x")
        cls.app = App.objects.create(name="Prüfung", slug="pruefung", published=True, created_by=cls.designer)
        cls.entity = Entity.objects.create(app=cls.app, name="Berichte", slug="berichte", api_enabled=True)
        Field.objects.create(entity=cls.entity, label="Titel", key="titel", order=1)
        cls.status = Field.objects.create(entity=cls.entity, label="Status", key="status", type=Field.CHOICE, order=2,
                                          choices="Offen\nIn Prüfung\nFreigegeben", approvals=[REGEL])
        cls.stepper = make_block("stepper", entity="berichte", field="status")
        cls.kanban = make_block("kanban", entity="berichte", field="status")
        cls.page = Page.objects.create(app=cls.app, title="Start", slug="start", layout=[cls.stepper, cls.kanban])

    def setUp(self):
        self.record = self.neu("Offen")
        self.client.force_login(self.werker)

    def neu(self, status, von=None, titel="Teil 1"):
        return Record.objects.create(entity=self.entity, created_by=von or self.werker,
                                     data={"titel": titel, "status": status})

    def stand(self, record=None):
        return Record.objects.get(pk=(record or self.record).pk).data

    def assertOffen(self):
        self.assertEqual(self.stand(), {"titel": "Teil 1", "status": "Offen"})
        self.assertFalse(RecordApproval.objects.filter(record=self.record).exists())

    def json(self, url, data, method="post", **extra):
        return getattr(self.client, method)(url, json.dumps(data), content_type="application/json", **extra)


class FormularTests(FreigabeBase):
    def url(self, record=None, name="record_edit"):
        return reverse(name, args=["pruefung", "berichte", (record or self.record).pk])

    def test_edit_needs_group(self):
        for user in (self.werker, self.designer, self.admin):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                response = self.client.post(self.url(), {"titel": "Teil 1", "status": "Freigegeben"})
                self.assertContains(response, "nur Qualität")
                self.assertOffen()

    def test_create_with_protected_value(self):
        url = reverse("record_create", args=["pruefung", "berichte"])
        for user in (self.werker, self.pruefer):  # „Vier Augen“: auch die Qualität nicht gleich beim Anlegen
            self.client.force_login(user)
            self.client.post(url, {"titel": "Neu", "status": "Freigegeben"})
        self.assertFalse(self.entity.records.filter(data__titel="Neu").exists())

    def test_guest_on_public_page(self):
        Page.objects.create(app=self.app, title="Melden", slug="melden", public=True,
                            layout=[make_block("form", entity="berichte")])
        Field.objects.filter(pk=self.status.pk).update(approvals=[{**REGEL, "groups": [], "four_eyes": False}])
        self.client.logout()
        url = reverse("record_create", args=["pruefung", "berichte"])
        self.client.post(url, {"titel": "Gast", "status": "Freigegeben"})
        self.assertFalse(self.entity.records.filter(data__titel="Gast").exists())
        self.client.post(url, {"titel": "Gast", "status": "Offen"})
        self.assertTrue(self.entity.records.filter(data__titel="Gast").exists())

    def test_group_approves_with_evidence(self):
        self.client.force_login(self.pruefer)
        self.client.post(self.url(), {"titel": "Teil 1", "status": "Freigegeben"})
        self.assertEqual(self.stand()["status"], "Freigegeben")
        nachweis = RecordApproval.objects.get()
        self.assertEqual((nachweis.record_id, nachweis.field_key, nachweis.value, nachweis.user, nachweis.username, nachweis.name),
                         (self.record.pk, "status", "Freigegeben", self.pruefer, "pruefer", "Petra Prüf"))
        self.assertContains(self.client.get(self.url()), "gesetzt durch Petra Prüf")

    def test_four_eyes(self):
        eigener = self.neu("Offen", von=self.pruefer)
        self.client.force_login(self.pruefer)
        response = self.client.post(self.url(eigener), {"titel": "Teil 1", "status": "Freigegeben"})
        self.assertContains(response, "nicht durch die Person, die den Eintrag angelegt hat")
        self.assertEqual(self.stand(eigener)["status"], "Offen")

    def test_locked_record_cannot_be_changed_or_reset(self):
        frei = self.neu("Freigegeben")
        page = self.client.get(self.url(frei))
        self.assertContains(page, "Dieser Eintrag ist gesperrt")
        self.assertContains(page, "<fieldset class=\"form-gesperrt\" disabled>")
        self.assertNotContains(page, ">Speichern</button>")
        for data in ({"titel": "Anders", "status": "Freigegeben"}, {"titel": "Teil 1", "status": "Offen"}):
            self.client.post(self.url(frei), data)
            self.assertEqual(self.stand(frei), {"titel": "Teil 1", "status": "Freigegeben"})
        self.client.force_login(self.pruefer)
        self.client.post(self.url(frei), {"titel": "Teil 1", "status": "Offen"})
        self.assertEqual(self.stand(frei)["status"], "Offen")

    def test_old_form_does_not_take_back_approval(self):
        """Das Formular war offen, während jemand freigab: Nur den Titel zu ändern nimmt nichts zurück."""
        self.client.force_login(self.pruefer)
        self.assertContains(self.client.get(self.url()), '<input type="hidden" name="status-vorher" value="Offen">', html=True)
        Record.objects.filter(pk=self.record.pk).update(data={"titel": "Teil 1", "status": "Freigegeben"})
        response = self.client.post(self.url(), {"titel": "Teil 2", "status": "Offen", "status-vorher": "Offen"}, follow=True)
        self.assertEqual(self.stand(), {"titel": "Teil 2", "status": "Freigegeben"})
        self.assertContains(response, "bleibt auf „Freigegeben“")
        # Umgekehrt entsteht aus einem alten Formular keine neue Freigabe.
        Record.objects.filter(pk=self.record.pk).update(data={"titel": "Teil 1", "status": "Offen"})
        self.client.post(self.url(), {"titel": "Teil 2", "status": "Freigegeben", "status-vorher": "Freigegeben"})
        self.assertEqual(self.stand()["status"], "Offen")
        self.assertFalse(RecordApproval.objects.exists())

    def test_old_form_with_intended_change_still_works(self):
        self.client.force_login(self.pruefer)
        Record.objects.filter(pk=self.record.pk).update(data={"titel": "Teil 1", "status": "Freigegeben"})
        self.client.post(self.url(), {"titel": "Teil 1", "status": "In Prüfung", "status-vorher": "Offen"})
        self.assertEqual(self.stand()["status"], "In Prüfung")

    def test_value_at_opening_survives_an_error(self):
        """Nach einem Eingabefehler zählt weiter der Stand vom ersten Öffnen, auch mit Präfix eines Bausteins."""
        Field.objects.filter(entity=self.entity, key="titel").update(required=True)
        self.client.force_login(self.pruefer)
        Record.objects.filter(pk=self.record.pk).update(data={"titel": "Teil 1", "status": "Freigegeben"})
        response = self.client.post(self.url(), {"form_prefix": "b1", "b1-titel": "", "b1-status": "In Prüfung",
                                                 "b1-status-vorher": "Offen"})
        self.assertContains(response, '<input type="hidden" name="b1-status-vorher" value="Offen">', html=True)
        self.client.post(self.url(), {"form_prefix": "b1", "b1-titel": "X", "b1-status": "Offen", "b1-status-vorher": "Offen"})
        self.assertEqual(self.stand()["status"], "Freigegeben")

    def test_create_form_and_shopfloor_page(self):
        """Anlegen kennt keinen früheren Wert. Das Formular einer Shopfloor-Seite ist dasselbe wie sonst."""
        self.assertNotContains(self.client.get(reverse("record_create", args=["pruefung", "berichte"])), "-vorher")
        self.assertNotIn("-vorher", render_baustein(self.app, "form", user=self.werker, entity="berichte"))
        Page.objects.filter(pk=self.page.pk).update(display=Page.SHOPFLOOR)
        response = self.client.get(self.url(), {"next": reverse("page", args=["pruefung", "start"])})
        self.assertContains(response, "container shopfloor")
        self.assertContains(response, 'name="status-vorher"')

    def test_locked_record_cannot_be_deleted(self):
        frei = self.neu("Freigegeben")
        for user in (self.werker, self.designer, self.admin):
            self.client.force_login(user)
            self.assertContains(self.client.post(self.url(frei, "record_delete"), follow=True), "gesperrt")
            self.assertTrue(Record.objects.filter(pk=frei.pk).exists())
        self.client.force_login(self.pruefer)
        self.client.post(self.url(frei, "record_delete"))
        self.assertFalse(Record.objects.filter(pk=frei.pk).exists())

    def test_blocks_ask_for_groups_once(self):
        def abfragen(typ, **props):
            with CaptureQueriesContext(connection) as ctx:
                render_baustein(self.app, typ, user=self.pruefer, entity="berichte", **props)
            return sum('FROM "auth_group" INNER JOIN "auth_user_groups"' in q["sql"] for q in ctx.captured_queries)

        for typ, props in (("table", {}), ("kanban", {"field": "status"})):
            with self.subTest(typ=typ):
                self.entity.records.all().delete()
                self.neu("Freigegeben")
                wenige = abfragen(typ, **props)
                for _i in range(8):
                    self.neu("Freigegeben")
                self.assertEqual(abfragen(typ, **props), wenige)

    def test_forbidden_options_are_disabled(self):
        self.assertContains(self.client.get(self.url()), "Freigegeben (nur Qualität)</option>")
        self.client.force_login(self.pruefer)
        self.assertNotContains(self.client.get(self.url()), "Freigegeben (nur")

    def test_approval_between_opening_and_saving_wins(self):
        """Wer ein altes Formular abschickt, überschreibt keine Freigabe, die inzwischen erteilt wurde."""
        form = RecordForm(self.entity, {"titel": "Alt", "status": "Offen"}, record=Record.objects.get(pk=self.record.pk),
                          user=self.werker)
        self.assertTrue(form.is_valid(), form.errors)
        Record.objects.filter(pk=self.record.pk).update(data={"titel": "Teil 1", "status": "Freigegeben"})
        with self.assertRaises(freigabe.Verweigert):
            form.save(self.werker)
        self.assertEqual(self.stand(), {"titel": "Teil 1", "status": "Freigegeben"})

    def test_missing_group_authorizes_nobody(self):
        Field.objects.filter(pk=self.status.pk).update(approvals=[{**REGEL, "groups": ["Gibt es nicht"]}])
        for user in (self.pruefer, self.admin):
            self.client.force_login(user)
            self.client.post(self.url(), {"titel": "Teil 1", "status": "Freigegeben"})
        self.assertOffen()

    def test_without_groups_everyone_with_write_access(self):
        Field.objects.filter(pk=self.status.pk).update(approvals=[{**REGEL, "groups": []}])
        self.client.post(self.url(), {"titel": "Teil 1", "status": "Freigegeben"})  # hat ihn selbst angelegt
        self.assertOffen()
        self.client.force_login(self.designer)
        self.client.post(self.url(), {"titel": "Teil 1", "status": "Freigegeben"})
        self.assertEqual(self.stand()["status"], "Freigegeben")

    def test_group_without_write_access_to_table(self):
        self.entity.write_groups.add(Group.objects.create(name="Schreiber"))
        self.client.force_login(self.pruefer)
        self.client.post(self.url(), {"titel": "Teil 1", "status": "Freigegeben"})
        self.assertOffen()


class BausteinTests(FreigabeBase):
    def aktion(self, block, **payload):
        return self.json(reverse("block_action", args=["pruefung", "start", block["id"]]), payload)

    def test_stepper(self):
        self.assertGreaterEqual(self.aktion(self.stepper, op="step", record=self.record.pk, value="Freigegeben").status_code, 400)
        self.assertOffen()
        frei = self.neu("Freigegeben")
        self.aktion(self.stepper, op="step", record=frei.pk, value="Offen")
        self.assertEqual(self.stand(frei)["status"], "Freigegeben")
        self.client.force_login(self.pruefer)
        self.assertEqual(self.aktion(self.stepper, op="step", record=self.record.pk, value="Freigegeben").status_code, 200)
        self.assertEqual(RecordApproval.objects.get(record=self.record).user, self.pruefer)

    def test_stepper_shows_reason_and_evidence(self):
        params = {"id": str(self.record.pk)}
        html = render_baustein(self.app, "stepper", user=self.werker, params=params, entity="berichte", field="status")
        self.assertIn("nur Qualität", html)
        self.assertNotIn('data-step="Freigegeben"', html)
        self.assertIn('data-step="In Prüfung"', html)
        self.assertContains(self.client.get(reverse("page", args=["pruefung"]) + f"?id={self.record.pk}"),  # so sucht widgets.js
                            'data-widget="stepper" data-csrf="', count=1)
        url = reverse("block_action", args=["pruefung", "start", self.stepper["id"]])
        self.assertContains(self.client.get(reverse("page", args=["pruefung"]) + f"?id={self.record.pk}"), f'data-action-url="{url}"')
        TableOps(self.app, user=self.pruefer, enforce_flags=True).update("berichte", self.record.pk, {"status": "Freigegeben"})
        html = render_baustein(self.app, "stepper", user=self.werker, params=params, entity="berichte", field="status")
        self.assertNotIn("data-step", html)
        self.assertIn("gesetzt durch Petra Prüf", html)
        html = render_baustein(self.app, "detail", user=self.werker, params=params, entity="berichte")
        self.assertIn("gesetzt durch Petra Prüf", html)
        self.assertNotIn(reverse("record_edit", args=["pruefung", "berichte", self.record.pk]), html)

    def test_kanban(self):
        self.assertGreaterEqual(self.aktion(self.kanban, op="move", record=self.record.pk, value="Freigegeben").status_code, 400)
        self.assertGreaterEqual(self.aktion(self.kanban, op="move", record=self.record.pk, value="Freigegeben", force=True).status_code, 400)
        self.assertOffen()
        html = render_baustein(self.app, "kanban", user=self.werker, entity="berichte", field="status")
        self.assertIn("nur Qualität", html)

    def test_kanban_locked_card_is_not_draggable(self):
        from ..bausteine.planning import prep_kanban
        from ..testing import request_for
        self.neu("Freigegeben")
        ctx = prep_kanban(request_for(self.werker), self.app, self.kanban)
        frei = next(c for c in ctx["columns"] if c["value"] == "Freigegeben")
        self.assertTrue(frei["cards"][0]["gesperrt"])
        self.assertTrue(frei["grund"])
        ctx = prep_kanban(request_for(self.pruefer), self.app, self.kanban)
        self.assertFalse(any(c["grund"] for c in ctx["columns"]))

    def test_table_hides_delete_for_locked_records(self):
        frei = self.neu("Freigegeben")
        html = render_baustein(self.app, "table", user=self.werker, entity="berichte")
        self.assertIn(reverse("record_delete", args=["pruefung", "berichte", self.record.pk]), html)
        self.assertNotIn(reverse("record_delete", args=["pruefung", "berichte", frei.pk]), html)

    def test_other_widgets_respect_lock(self):
        """Checkliste-Baustein und Schieberegler ändern andere Felder; bei gesperrten Einträgen geht auch das nicht."""
        Field.objects.create(entity=self.entity, label="Erledigt", key="erledigt", type=Field.BOOL, order=3)
        Field.objects.create(entity=self.entity, label="Menge", key="menge", type=Field.NUMBER, order=4)
        haken = make_block("checklist", entity="berichte", done_field="erledigt")
        regler = make_block("sliders", entity="berichte", value_field="menge")
        self.page.layout = [haken, regler]
        self.page.save()
        frei = self.neu("Freigegeben")
        self.assertGreaterEqual(self.aktion(haken, op="toggle", record=frei.pk, value=True).status_code, 400)
        self.assertGreaterEqual(self.aktion(regler, op="set", record=frei.pk, value=5).status_code, 400)
        self.assertEqual(self.stand(frei), {"titel": "Teil 1", "status": "Freigegeben"})

    def test_script_bridge(self):
        url = reverse("script_bridge", args=["pruefung"])
        frei = self.neu("Freigegeben")
        for op, args in (("create", {"data": {"titel": "Neu", "status": "Freigegeben"}}),
                         ("update", {"id": self.record.pk, "data": {"status": "Freigegeben"}}),
                         ("update", {"id": frei.pk, "data": {"titel": "Anders"}}), ("delete", {"id": frei.pk})):
            with self.subTest(op=op):
                response = self.json(url, {"op": f"table.{op}", "args": {"table": "berichte", **args}})
                self.assertEqual(response.status_code, 400)
                self.assertRegex(response.json()["error"], "Qualität|angelegt")
        self.assertOffen()
        self.assertEqual(self.stand(frei)["titel"], "Teil 1")
        self.assertEqual(self.entity.records.count(), 2)

    def test_chat_proposal_and_confirmation(self):
        from ..bausteine import chat
        vorschlaege = []
        antwort = chat._vorschlagen(self.app, self.werker, self.entity, self.record, {"status": "Freigegeben"}, vorschlaege)
        self.assertIn("nur Qualität", antwort["error"])
        self.assertEqual(vorschlaege, [])
        # Ein Vorschlag, der trotzdem entstanden ist (z. B. Regel kam danach dazu), scheitert beim Bestätigen.
        block = make_block("chat", write_data=True)
        karte = chat._karte(self.app, block, self.werker, {
            "entity": self.entity, "record": self.record, "data": {"status": "Freigegeben"}, "rows": []})
        with self.assertRaises(OpsError):
            chat.bestaetigen(self.app, block, {"token": karte["token"]}, self.werker)
        self.assertOffen()


class SchluesselTests(FreigabeBase):
    """API und MCP: Ein Schlüssel ist keine Person. Geschützte Werte und gesperrte Einträge sind tabu."""

    def setUp(self):
        super().setUp()
        self.client.logout()
        _obj, key = ApiKey.issue(self.app, "Schreiben", can_write=True)
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {key}"}
        self.frei = self.neu("Freigegeben")

    def test_api(self):
        url = "/api/v1/pruefung/berichte/"
        self.assertEqual(self.json(url, {"titel": "Neu", "status": "Freigegeben"}, **self.auth).status_code, 400)
        for method in ("patch", "put"):
            data = {"titel": "Teil 1", "status": "Freigegeben"}
            self.assertEqual(self.json(f"{url}{self.record.pk}/", data, method, **self.auth).status_code, 400)
            self.assertEqual(self.json(f"{url}{self.frei.pk}/", {**data, "titel": "X"}, method, **self.auth).status_code, 400)
        self.assertEqual(self.client.delete(f"{url}{self.frei.pk}/", **self.auth).status_code, 403)
        self.assertOffen()
        self.assertEqual(self.stand(self.frei)["titel"], "Teil 1")
        self.assertEqual(self.entity.records.count(), 2)
        self.assertEqual(self.json(f"{url}{self.record.pk}/", {"titel": "Y"}, "patch", **self.auth).status_code, 200)
        self.assertEqual(self.client.delete(f"{url}{self.record.pk}/", **self.auth).status_code, 204)

    def test_inbox(self):
        Field.objects.create(entity=self.entity, label="Inhalt", key="inhalt", type=Field.HTML, order=3)
        bericht = {"title": "Bericht", "text": "Hallo", "status": "Freigegeben"}
        url = "/api/v1/pruefung/berichte/eingang/"
        self.assertEqual(self.json(url, bericht, **self.auth).status_code, 400)
        self.assertEqual(self.json(url, {**bericht, "status": "Offen"}, **self.auth).status_code, 201)

    def test_api_with_login_of_an_approver_still_refuses(self):
        """Auch wenn neben dem Schlüssel eine Sitzung mitkommt, gibt nur die Oberfläche frei."""
        self.client.force_login(self.pruefer)
        self.json(f"/api/v1/pruefung/berichte/{self.record.pk}/", {"status": "Freigegeben"}, "patch", **self.auth)
        self.assertOffen()

    def test_mcp(self):
        def call(name, args):
            return self.json(reverse("mcp", args=["pruefung"]), {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
                "name": name, "arguments": args}}, **self.auth).json()["result"]

        self.assertTrue(call("create_berichte", {"titel": "Neu", "status": "Freigegeben"})["isError"])
        self.assertTrue(call("update_berichte", {"id": self.record.pk, "status": "Freigegeben"})["isError"])
        self.assertTrue(call("update_berichte", {"id": self.frei.pk, "titel": "X"})["isError"])
        self.assertTrue(call("delete_berichte", {"id": self.frei.pk})["isError"])
        self.assertOffen()
        self.assertEqual(self.stand(self.frei)["titel"], "Teil 1")
        self.assertFalse(call("delete_berichte", {"id": self.record.pk}).get("isError"))


class MassenwegeTests(FreigabeBase):
    """CSV-Import, „Daten“ im Designer, Tabelle löschen, Verwaltung, Datenquellen."""

    def _import(self, **extra):
        url = reverse("entity_import", args=["pruefung", "berichte"])
        csv = SimpleUploadedFile("d.csv", "Titel;Status\nA;Offen\nB;Freigegeben\n".encode(), content_type="text/csv")
        self.client.post(url, {"step": "upload", "file": csv})
        return self.client.post(url, {"step": "import", "col_0": "titel", "col_1": "status", **extra})

    def test_csv_import(self):
        self.assertContains(self._import(), "nur Qualität")
        self.assertFalse(self.entity.records.filter(data__status="Freigegeben").exists())

    def test_csv_import_by_approver_leaves_evidence(self):
        Field.objects.filter(pk=self.status.pk).update(approvals=[{**REGEL, "four_eyes": False}])
        self.client.force_login(self.pruefer)
        self.assertEqual(self._import().status_code, 302)
        self.assertEqual(RecordApproval.objects.get().user, self.pruefer)

    def test_designer_data(self):
        self.client.force_login(self.designer)
        frei = self.neu("Freigegeben")
        self.client.post(reverse("designer_data_delete", args=["pruefung", "berichte"]), {"ids": [self.record.pk, frei.pk]})
        self.client.post(reverse("designer_data_clear", args=["pruefung", "berichte"]), {"name": "Berichte", "confirm": "Berichte", "bestaetigung": "Berichte"})
        self.client.post(reverse("designer_entity_delete", args=["pruefung", self.entity.pk]))
        self.assertEqual(self.entity.records.count(), 2)
        frei.delete()
        self.client.post(reverse("designer_entity_delete", args=["pruefung", self.entity.pk]))
        self.assertFalse(Entity.objects.filter(pk=self.entity.pk).exists())

    def test_admin(self):
        self.client.force_login(self.admin)
        url = reverse("admin:builder_record_change", args=[self.record.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {"entity": self.entity.pk, "data": json.dumps({"titel": "Teil 1", "status": "Freigegeben"})})
        self.assertContains(response, "nur Qualität")
        self.client.post(reverse("admin:builder_record_add"), {
            "entity": self.entity.pk, "data": json.dumps({"titel": "Neu", "status": "Freigegeben"})})
        self.assertOffen()
        self.assertEqual(self.entity.records.count(), 1)
        frei = self.neu("Freigegeben")
        self.client.post(reverse("admin:builder_record_change", args=[frei.pk]),
                         {"entity": self.entity.pk, "data": json.dumps({"titel": "Teil 1", "status": "Offen"})})
        self.assertEqual(self.stand(frei)["status"], "Freigegeben")
        self.client.post(reverse("admin:builder_record_delete", args=[frei.pk]), {"post": "yes"})
        self.client.post(reverse("admin:builder_record_changelist"), {
            "action": "delete_selected", "_selected_action": [frei.pk, self.record.pk], "post": "yes"})
        self.assertEqual(self.entity.records.count(), 2)

    def test_admin_other_spelling_is_no_way_around(self):
        self.client.force_login(self.admin)
        url = reverse("admin:builder_record_change", args=[self.record.pk])
        for wert in ("freigegeben", "FREIGEGEBEN", " Freigegeben ", ["Freigegeben"], "Erfunden"):
            with self.subTest(wert=wert):
                response = self.client.post(url, {"entity": self.entity.pk, "data": json.dumps({"titel": "Teil 1", "status": wert})})
                self.assertEqual(response.status_code, 200)
                self.assertOffen()
        self.assertEqual(self.client.post(url, {"entity": self.entity.pk, "data": json.dumps(
            {"titel": "Teil 1", "status": "In Prüfung"})}).status_code, 302)

    def test_other_spelling_counts_as_protected_value(self):
        """Steht der Wert doch einmal anders geschrieben da (Import vor den Regeln), sperrt er wie der Auswahlwert."""
        for wert in ("freigegeben", "FREIGEGEBEN "):
            with self.subTest(wert=wert):
                alt = self.neu(wert)
                self.assertIsNotNone(policy.sperre(self.werker, alt))
                self.assertEqual(freigabe.gesperrte(self.werker, self.entity.records.all(), list(self.entity.fields.all())), [alt])
                alt.delete()
        # Gibt es beide Schreibweisen als eigene Auswahlwerte, gilt die Regel nur für ihren Wert.
        self.status.choices += "\nfreigegeben"
        self.assertEqual(policy.regeln(self.status, "freigegeben"), [])
        self.assertEqual(policy.regeln(self.status, "Freigegeben"), [REGEL])

    def test_locked_search_skips_records_without_value(self):
        self.neu(None)
        self.neu("")
        Record.objects.create(entity=self.entity, data={"titel": "ohne"})
        felder = list(self.entity.fields.all())
        with self.assertNumQueries(2):  # Gruppen der Person, Einträge
            self.assertEqual(freigabe.gesperrte(self.werker, self.entity.records.all(), felder), [])

    def test_admin_keeps_choices_and_type_of_protected_field(self):
        self.client.force_login(self.admin)
        url = reverse("admin:builder_field_change", args=[self.status.pk])
        self.client.post(url, {"entity": self.entity.pk, "label": "Zustand", "type": "text", "choices": "Offen", "order": 2})
        feld = Field.objects.get(pk=self.status.pk)
        self.assertEqual((feld.label, feld.type), ("Zustand", "choice"))
        self.assertIn("Freigegeben", feld.choices)

    def test_admin_cannot_move_locked_record_to_other_table(self):
        self.client.force_login(self.admin)
        andere = Entity.objects.create(app=self.app, name="Andere", slug="andere")
        frei = self.neu("Freigegeben")
        self.client.post(reverse("admin:builder_record_change", args=[frei.pk]), {"entity": andere.pk, "data": "{}"})
        self.assertEqual(Record.objects.get(pk=frei.pk).entity_id, self.entity.pk)

    def test_data_source_sync_refuses_table_with_rules(self):
        from ..anbindung import datasources
        query = DataQuery.objects.create(app=self.app, name="Q", source="x", sql="SELECT 1", sync_entity=self.entity)
        with mock.patch.object(datasources, "run", return_value={"columns": ["status"], "rows": [["Freigegeben"]], "truncated": False}):
            self.assertFalse(datasources.sync_and_record(query))
        self.assertIn("Freigabe-Regeln", query.last_sync_message)
        self.assertOffen()


class SkriptUndNachweisTests(FreigabeBase):
    def test_python_script_may_approve_and_evidence_names_it(self):
        Script.objects.create(app=self.app, name="Auto", slug="auto", language=Script.PYTHON, trigger=Script.BUTTON,
                              code=f'app.table("berichte").update({self.record.pk}, status="Freigegeben")')
        from ..scripting.triggers import execute
        result = execute(Script.objects.get(slug="auto"), Script.BUTTON, user=self.werker)
        self.assertTrue(result.ok, result.error_text())
        self.assertEqual(self.stand()["status"], "Freigegeben")
        self.assertIn("ausgelöst von Wera Werk", RecordApproval.objects.get().name)

    def test_save_script_keeps_approval_given_meanwhile(self):
        """Ein Speichern-Skript schreibt nur seine Werte, nicht den alten Stand des ganzen Eintrags."""
        from ..scripting import triggers
        Script.objects.create(app=self.app, name="S", slug="s", language=Script.PYTHON, trigger=Script.SAVE, code="x")
        alt = Record.objects.get(pk=self.record.pk)

        def lauf(*args, record, **kwargs):
            Record.objects.filter(pk=alt.pk).update(data={"titel": "Teil 1", "status": "Freigegeben"})
            return mock.Mock(ok=True, record={**record, "titel": "Vom Skript"})

        with mock.patch.object(triggers, "execute", side_effect=lauf):
            triggers.on_save(alt, False, self.werker)
        self.assertEqual(self.stand(), {"titel": "Vom Skript", "status": "Freigegeben"})

    def test_evidence_cannot_be_changed(self):
        TableOps(self.app, user=self.pruefer, enforce_flags=True).update("berichte", self.record.pk, {"status": "Freigegeben"})
        nachweis = RecordApproval.objects.get()
        nachweis.name = "Jemand anders"
        for call in (nachweis.save, nachweis.delete, lambda: RecordApproval.objects.update(name="x"),
                     RecordApproval.objects.all().delete):
            with self.assertRaises(TypeError):
                call()
        self.assertEqual(RecordApproval.objects.get().name, "Petra Prüf")
        self.pruefer.delete()  # Konto weg: Der Name im Nachweis bleibt
        nachweis = RecordApproval.objects.get()
        self.assertEqual((nachweis.user, nachweis.name), (None, "Petra Prüf"))

    def test_each_approval_once_and_audit_stays(self):
        ops = TableOps(self.app, user=self.pruefer, enforce_flags=True)
        ops.update("berichte", self.record.pk, {"status": "Freigegeben"})
        ops.update("berichte", self.record.pk, {"titel": "Neu"})
        self.assertEqual(RecordApproval.objects.count(), 1)
        ops.update("berichte", self.record.pk, {"status": "Offen"})
        self.assertEqual(freigabe.nachweise(Record.objects.get(pk=self.record.pk), [self.status]), [])
        ops.update("berichte", self.record.pk, {"status": "Freigegeben"})
        self.assertEqual(RecordApproval.objects.count(), 2)
        self.assertTrue(AuditEntry.objects.filter(target_type="record", action="update").exists())

    def test_evidence_even_when_audit_is_quiet(self):
        with audit.quiet():
            TableOps(self.app, user=self.pruefer, enforce_flags=True).update("berichte", self.record.pk, {"status": "Freigegeben"})
        self.assertEqual(RecordApproval.objects.count(), 1)

    def test_nobody(self):
        for user in (None, AnonymousUser()):
            with self.assertRaises(OpsError):
                TableOps(self.app, user=user, enforce_flags=True).update("berichte", self.record.pk, {"status": "Freigegeben"})
        self.assertOffen()


class RegelnPflegenTests(FreigabeBase):
    """Designer, Teams, Versionen, Textform, KI-Zugang."""

    def setUp(self):
        super().setUp()
        self.client.force_login(self.designer)
        self.url = reverse("designer_field", args=["pruefung", self.status.pk])
        self.formular = {"label": "Status", "type": "choice", "choices": "Offen\nIn Prüfung\nFreigegeben", "show_in_list": "on",
                         "show_in_form": "on"}

    def regeln(self):
        return Field.objects.get(pk=self.status.pk).approvals

    def test_designer_form(self):
        page = self.client.get(self.url)
        self.assertContains(page, "Wer darf welchen Wert setzen?")
        response = self.client.post(self.url, {
            **self.formular, "freigabe-anzahl": "3", "freigabe-0-wert": "Offen", "freigabe-1-wert": "In Prüfung",
            "freigabe-1-an": "on", "freigabe-1-gruppen": ["Qualität"], "freigabe-2-wert": "Freigegeben"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.regeln(), [{"value": "In Prüfung", "groups": ["Qualität"], "four_eyes": False, "lock": False}])
        self.assertTrue(AuditEntry.objects.filter(target_type="field", changes__has_key="approvals").exists())

    def test_form_without_section_keeps_rules(self):
        self.client.post(self.url, self.formular)
        self.assertEqual(self.regeln(), [REGEL])

    def test_protected_value_and_type_cannot_vanish_silently(self):
        zeile = {"freigabe-anzahl": "1", "freigabe-0-wert": "Freigegeben", "freigabe-0-an": "on",
                 "freigabe-0-gruppen": ["Qualität"], "freigabe-0-vier-augen": "on", "freigabe-0-sperre": "on"}
        for extra in ({}, zeile):
            for changed in ({"choices": "Offen"}, {"type": "text"}):
                response = self.client.post(self.url, {**self.formular, **extra, **changed})
                self.assertEqual(response.status_code, 200)
        self.assertEqual(self.regeln(), [REGEL])
        self.assertEqual(Field.objects.get(pk=self.status.pk).type, "choice")

    def test_unknown_group_is_refused(self):
        response = self.client.post(self.url, {**self.formular, "freigabe-anzahl": "1", "freigabe-0-wert": "Freigegeben",
                                               "freigabe-0-an": "on", "freigabe-0-gruppen": ["Erfunden"]})
        self.assertContains(response, "Diese Gruppe gibt es nicht")
        self.assertEqual(self.regeln(), [REGEL])

    def test_team_rename_takes_rules_along(self):
        group = Group.objects.create(name="Linie 3")
        info = GroupInfo.objects.create(group=group, origin=GroupInfo.TEAM, owner=self.designer)
        Field.objects.filter(pk=self.status.pk).update(approvals=[{**REGEL, "groups": ["Linie 3", "Qualität"]}])
        url = reverse("team", args=[info.pk])
        self.client.post(url, {"action": "settings", "name": "Linie 4", "owner": "designer", "deputy": ""})
        self.assertEqual(self.regeln()[0]["groups"], ["Linie 4", "Qualität"])
        self.client.post(url, {"action": "delete"})
        self.assertTrue(Group.objects.filter(name="Linie 4").exists())  # wird in Regeln verwendet

    def test_team_cannot_take_a_name_that_rules_wait_for(self):
        """Eine Regel nennt eine Gruppe, die es (noch) nicht gibt: Wer ein Team so nennt, bekäme das Freigaberecht."""
        Field.objects.filter(pk=self.status.pk).update(approvals=[{**REGEL, "groups": ["Werksleitung"]}])
        self.client.post(reverse("teams"), {"name": "werksleitung"})
        self.assertFalse(Group.objects.filter(name__iexact="werksleitung").exists())

    def test_versions(self):
        data = versions.snapshot(self.app)
        neu = App.objects.create(name="Kopie", slug="kopie")
        versions.apply(neu, data)
        self.assertEqual(Field.objects.get(entity__app=neu, key="status").approvals, [REGEL])
        self.assertEqual(versions.upgrade(data)[1], [])
        self.qs.delete()
        self.assertIn("Qualität", " ".join(versions.upgrade(data)[1]))

    def version(self, **aendern):
        """Stand der App, in dem das Feld „status“ anders ist; None: Das Feld gibt es darin nicht."""
        stand = versions.create_version(self.app, self.designer)
        felder = stand.snapshot["entities"][0]["fields"]
        if aendern:
            felder[1].update(aendern)
        else:
            del felder[1]
        stand.save()
        return stand

    UMGEHUNGEN = [{}, {"type": "text"}, {"choices": "Offen"}, {"approvals": [{**REGEL, "groups": []}]}]

    def test_restore_tells_people_about_changed_rules(self):
        for aendern in self.UMGEHUNGEN:
            with self.subTest(aendern=aendern):
                vorher = versions.create_version(self.app, self.designer)
                stand = self.version(**aendern)
                AuditEntry.objects.all().delete()
                response = self.client.post(reverse("designer_version_restore", args=["pruefung", stand.pk]), follow=True)
                self.assertContains(response, "Freigabe-Regeln")
                self.assertContains(response, "wiederhergestellt")
                eintrag = AuditEntry.objects.get(target_type="field")
                self.assertEqual(eintrag.changes["approvals"][0], [REGEL])
                self.assertIn("Freigabe-Regeln", eintrag.note)
                versions.restore(vorher, self.designer)
        data = json.loads(json.dumps(versions.snapshot(self.app)))
        del data["entities"][0]["fields"][1]
        self.assertIn("Freigabe-Regeln", " ".join(versions.restore_from_file(self.app, data, self.designer)[2]))

    def test_restore_without_rule_changes_is_quiet(self):
        stand = versions.create_version(self.app, self.designer)
        AuditEntry.objects.all().delete()
        response = self.client.post(reverse("designer_version_restore", args=["pruefung", stand.pk]), follow=True)
        self.assertNotContains(response, "Freigabe-Regeln")
        self.assertFalse(AuditEntry.objects.filter(target_type="field").exists())

    def ki(self, tool, **args):
        _obj, key = DesignerToken.issue(self.designer, "KI")
        response = self.client.post("/mcp/designer/", json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}}),
            content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {key}",
            HTTP_ACCEPT="application/json, text/event-stream")
        result = response.json()["result"]
        return result.get("isError", False), result["content"][0]["text"]

    def test_ai_may_not_restore_versions_that_change_rules(self):
        for aendern in self.UMGEHUNGEN:
            with self.subTest(aendern=aendern):
                stand = self.version(**aendern)
                fehler, text = self.ki("restore_version", app="pruefung", number=stand.number)
                self.assertTrue(fehler)
                self.assertIn("Freigabe-Regeln", text)
                self.assertEqual((self.regeln(), self.status.type), ([REGEL], "choice"))
        stand = versions.create_version(self.app, self.designer)
        self.assertFalse(self.ki("restore_version", app="pruefung", number=stand.number)[0])
        # Regeln, die ein Mensch inzwischen entfernt hat, holt die KI auch nicht zurück
        Field.objects.filter(entity=self.entity, key="status").update(approvals=[])
        self.assertTrue(self.ki("restore_version", app="pruefung", number=stand.number)[0])

    def test_field_with_rules_cannot_be_deleted(self):
        url = reverse("designer_field_delete", args=["pruefung", self.status.pk])
        self.assertContains(self.client.post(url, follow=True), "zuerst die Regeln")
        self.assertEqual(self.regeln(), [REGEL])
        Field.objects.filter(pk=self.status.pk).update(approvals=[])
        self.client.post(url)
        self.assertFalse(Field.objects.filter(pk=self.status.pk).exists())

    def test_older_versions_keep_rules(self):
        data = versions.snapshot(self.app)
        for f in data["entities"][0]["fields"]:
            f.pop("approvals", None)
        versions.apply(self.app, data)
        self.assertEqual(self.regeln(), [REGEL])

    def test_broken_rules_are_refused(self):
        for bad in ("x", [{"value": ""}], [{"value": "a", "groups": "Qualität"}], [{"value": "a", "lock": "nein"}],
                    [{"value": "a"}, {"value": "a"}], [{"value": "a", "extra": 1}], [1]):
            data = versions.snapshot(self.app)
            data["entities"][0]["fields"][1]["approvals"] = bad
            with self.subTest(bad=bad), self.assertRaises(versions.InvalidSnapshot):
                versions.apply(self.app, data)
        self.assertEqual(self.regeln(), [REGEL])

    def test_text_form_roundtrip(self):
        Field.objects.filter(pk=self.status.pk).update(approvals=[
            REGEL, {"value": 'In "Prüfung", neu', "groups": ["A, B", "Linie 3"], "four_eyes": False, "lock": False}])
        data = versions.snapshot(self.app)
        text = dsl.dump(data)
        self.assertIn('    freigabe "Freigegeben" gruppen=[Qualität] vier-augen sperre', text)
        again = dsl.parse(text)
        self.assertEqual(again["entities"][0]["fields"][1]["approvals"], data["entities"][0]["fields"][1]["approvals"])
        self.assertEqual(dsl.dump(again), text)

    def test_ai_may_not_touch_existing_rules(self):
        definition = ai_designer.export(self.app)
        feld = definition["entities"][0]["fields"][1]
        feld["approvals"] = [{**REGEL, "groups": [], "four_eyes": False, "lock": False}]
        ai_designer.update(self.designer, self.app, definition, "KI")
        self.assertEqual(self.regeln(), [REGEL])
        feld.pop("approvals")
        ai_designer.update(self.designer, self.app, definition, "KI")
        self.assertEqual(self.regeln(), [REGEL])
        for changed in ({"choices": ["Offen", "Erledigt"]}, {"type": "text"}, {"key": "anders"}):
            with self.subTest(changed=changed), self.assertRaises(ai_designer.Invalid):
                kaputt = json.loads(json.dumps(definition))
                kaputt["entities"][0]["fields"][1].update(changed)
                ai_designer.update(self.designer, self.app, kaputt, "KI")
        self.assertEqual(self.regeln(), [REGEL])

    def test_ai_may_not_add_rules_to_existing_fields(self):
        Field.objects.filter(pk=self.status.pk).update(approvals=[])
        definition = ai_designer.export(self.app)
        definition["entities"][0]["fields"][1]["approvals"] = [{"value": "Offen", "groups": ["Erfunden"], "lock": True}]
        _before, _kept, warnings = ai_designer.update(self.designer, self.app, definition, "KI")
        self.assertEqual(self.regeln(), [])
        self.assertIn("nur ein Mensch", " ".join(warnings))

    def test_ai_may_propose_rules_for_new_fields(self):
        definition = ai_designer.export(self.app)
        definition["entities"][0]["fields"].append({"label": "Stufe", "type": "choice", "choices": ["1", "2"],
                                                    "approvals": [{"value": "2", "groups": ["Qualität"]}]})
        ai_designer.update(self.designer, self.app, definition, "KI")
        self.assertEqual(Field.objects.get(entity=self.entity, key="stufe").approvals[0]["value"], "2")
