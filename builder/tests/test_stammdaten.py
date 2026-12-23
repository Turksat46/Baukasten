"""Gemeinsame Stammdaten (ADR 0018): Tabellen einer anderen App lesen, nie schreiben.

Aufbau: „werk“ pflegt Linien, „tafel“ nutzt sie. „nutzer“ darf nur tafel benutzen, „fremder“ keine von
beiden. Beide Apps haben eine Tabelle „linien“: So fällt auf, wenn sich gleichnamige vermischen."""
import html as html_lib
import json
from datetime import date, timedelta

from django.contrib.auth.models import AnonymousUser, Group, User
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from ..appformat import ai_designer, dsl, versions
from ..bausteine.blocks import REGISTRY, designer_config, make_block, render_block
from ..kern import freigaben, policy
from ..kern.forms import FieldForm, LockedReferenceField, RecordForm
from ..models import ApiKey, App, Attachment, AuditEntry, Entity, Field, Page, Record, Script
from ..scripting import python as python_scripts
from ..scripting.ops import OpsError, TableOps, save_record
from .base import TestCase

REF = "werk:linien"


class StammdatenBase(TestCase):
    def setUp(self):
        self.g_werk, self.g_tafel, self.g_leitung = (Group.objects.create(name=n) for n in ("Werk", "Tafel", "Leitung"))
        self.designer = User.objects.create_user("designer", password="x", is_staff=True)  # Eigentümer beider
        self.anderer = User.objects.create_user("anderer", password="x", is_staff=True)
        self.nutzer = User.objects.create_user("nutzer", password="x")
        self.nutzer.groups.add(self.g_tafel)
        self.fremder = User.objects.create_user("fremder", password="x")
        self.werk = App.objects.create(name="Werk", slug="werk", published=True, created_by=self.designer)
        self.werk.groups.add(self.g_werk)
        self.tafel = App.objects.create(name="Tafel", slug="tafel", published=True, created_by=self.designer)
        self.tafel.groups.add(self.g_tafel)
        self.dritte = App.objects.create(name="Dritte", slug="dritte", published=True, created_by=self.anderer)

        self.linien = Entity.objects.create(app=self.werk, name="Linien", slug="linien")
        for label, kind in (("Name", Field.TEXT), ("Soll", Field.NUMBER), ("Start", Field.DATE), ("Ende", Field.DATE),
                            ("Aktiv", Field.BOOL)):
            Field.objects.create(entity=self.linien, label=label, type=kind)
        Field.objects.create(entity=self.linien, label="Status", type=Field.CHOICE, choices="Läuft\nSteht")
        self.halle = Entity.objects.create(app=self.werk, name="Hallen", slug="hallen")
        Field.objects.create(entity=self.halle, label="Name")
        Field.objects.create(entity=self.linien, label="Halle", type=Field.REFERENCE, reference=self.halle)
        self.h1 = Record.objects.create(entity=self.halle, data={"name": "Halle Geheim"})
        self.l1 = self.linie("Montage Eins", 120)
        self.l2 = self.linie("Montage Zwei", 80)

        self.eigene = Entity.objects.create(app=self.tafel, name="Eigene Linien", slug="linien")
        Field.objects.create(entity=self.eigene, label="Name")
        self.e1 = Record.objects.create(entity=self.eigene, data={"name": "Eigene Linie"})
        self.meldungen = Entity.objects.create(app=self.tafel, name="Meldungen", slug="meldungen")
        Field.objects.create(entity=self.meldungen, label="Text")
        self.verweis = Field.objects.create(entity=self.meldungen, label="Linie", key="linie", type=Field.REFERENCE,
                                            reference=self.linien)
        self.meldung = Record.objects.create(entity=self.meldungen, data={"text": "Band steht", "linie": self.l1.pk})
        self.linien.shared_apps.add(self.tafel)

    def linie(self, name, soll):
        return Record.objects.create(entity=self.linien, data={
            "name": name, "soll": soll, "start": date.today().isoformat(), "ende": (date.today() + timedelta(days=3)).isoformat(), "aktiv": False,
            "status": "Läuft", "halle": self.h1.pk})

    def frisch(self, app=None):
        """Neues App-Objekt, wie es jede Anfrage bekommt (Freigaben sind je Objekt gemerkt)."""
        return App.objects.get(pk=(app or self.tafel).pk)

    def fremd(self, app=None):
        return freigaben.tabelle(self.frisch(app), REF)

    def html(self, block, user=None, query="", app=None):
        app = self.frisch(app)
        request = RequestFactory().get("/a/tafel/" + query)
        request.user = user or self.nutzer
        return html_lib.unescape(render_block(request, app, block))

    def seite(self, *layout, **kwargs):
        return Page.objects.create(app=self.tafel, title="Seite", layout=list(layout), **kwargs)

    def entziehen(self):
        freigaben.setze(self.linien, [])


class AufloesenTests(StammdatenBase):
    def test_address_resolves_only_when_shared(self):
        self.assertEqual(self.fremd(), self.linien)
        self.assertEqual(freigaben.tabelle(self.frisch(), "linien"), self.eigene)
        for app, ref in ((self.dritte, REF), (self.tafel, "werk:hallen"), (self.tafel, "werk:gibtsnicht"),
                         (self.tafel, "nix:linien"), (self.tafel, "tafel:linien"), (self.tafel, ":"),
                         (self.tafel, "werk:"), (self.tafel, ":linien"), (self.tafel, "werk:linien:x"),
                         (self.tafel, ""), (self.tafel, None)):
            for frisch in (False, True):
                self.assertIsNone(freigaben.tabelle(self.frisch(app), ref, frisch=frisch), (app.slug, ref))

    def test_withdrawn_share_is_gone_at_once(self):
        app = self.frisch()
        self.assertTrue(freigaben.tabelle(app, REF))
        self.entziehen()
        self.assertIsNone(freigaben.tabelle(app, REF, frisch=True))
        self.assertIsNone(self.fremd())

    def test_foreign_table_is_read_only_for_everyone(self):
        admin = User.objects.create_superuser("chef", password="x")
        entity = self.fremd()
        for user in (admin, self.designer, self.nutzer):
            self.assertTrue(policy.darf(user, policy.LESEN, entity), user)
            for action in set(policy.TABELLEN_AKTIONEN) - {policy.LESEN}:
                self.assertFalse(policy.darf(user, action, entity), (user, action))
        with self.assertRaises(ValueError):
            policy.darf(admin, "erfunden", entity)
        with self.assertRaises(PermissionDenied):
            entity.save()
        with self.assertRaises(PermissionDenied):
            Record(entity=entity, data={"name": "X"}).save()
        self.linien.refresh_from_db()
        self.assertTrue(self.linien.allow_edit)

    def test_who_may_read(self):
        app, entity = self.frisch(), self.fremd()
        self.assertTrue(policy.darf_lesen_in(self.nutzer, app, entity))
        self.assertTrue(policy.darf_lesen_in(self.nutzer, app, self.linien))  # auch unmarkiert
        self.assertFalse(policy.darf(self.nutzer, policy.LESEN, self.linien))  # in der Quell-App weiter nicht
        for user in (AnonymousUser(), self.fremder, None):
            self.assertFalse(policy.darf_lesen_in(user, self.frisch(), entity), user)
        self.assertFalse(policy.darf_lesen_in(self.designer, self.frisch(self.dritte), self.linien))

    def test_read_groups_of_source_still_count(self):
        self.linien.read_groups.add(self.g_leitung)
        self.assertFalse(policy.darf_lesen_in(self.nutzer, self.frisch(), self.fremd()))
        self.nutzer.groups.add(self.g_leitung)
        nutzer = User.objects.get(pk=self.nutzer.pk)
        self.assertTrue(policy.darf_lesen_in(nutzer, self.frisch(), self.fremd()))


class BausteinTests(StammdatenBase):
    PROPS = {
        "stat": {}, "cards": {}, "table": {}, "timeline": {"field": "start", "date_field": "start"},
        "chart": {"group_by": "status", "field": "status"}, "donut": {"group_by": "status", "field": "status"},
        "line": {"date_field": "start", "field": "soll"}, "progress": {"field": "soll", "target": "500"},
        "pivot": {"row_field": "status"}, "gantt": {"start_field": "start", "end_field": "ende"},
        "calendar": {"date_field": "start"}, "detail": {}, "search": {"field": "name"}, "filter": {"field": "status"},
        "related_list": {"ref_field": "halle"}, "kanban": {"field": "status"}, "checklist": {"field": "aktiv"},
        "sliders": {"field": "soll"}, "stepper": {"field": "status"}, "scatter": {"x_field": "soll", "y_field": "soll"},
        "histogram": {"field": "soll"}, "heatmap": {"mode": "crosstab", "row_field": "status", "col_field": "aktiv"}, "boxplot": {"field": "soll"}, "scan": {"field": "name"},
    }

    def test_stat_and_table_show_foreign_records(self):
        self.assertIn("200", self.html(make_block("stat", entity=REF, aggregate="sum", field="soll", label="Soll")))
        html = self.html(make_block("table", entity=REF))
        self.assertIn("Montage Eins", html)
        self.assertNotIn("Eigene Linie", html)

    def test_condition_applies(self):
        html = self.html(make_block("table", entity=REF, where="Soll > 100"))
        self.assertIn("Montage Eins", html)
        self.assertNotIn("Montage Zwei", html)

    def test_no_block_links_to_writing_or_export(self):
        """Jeder Baustein mit Tabelle: rendert ohne Fehler und ohne Adresse zum Schreiben oder Exportieren,
        auch für jemanden, der in der Quell-App alles darf."""
        for key, block_type in REGISTRY.items():
            entities = [s["key"] for s in block_type.fields if s.get("type") == "entity" and not s.get("own")]
            if not entities:
                continue
            with self.subTest(baustein=key):
                block = make_block(key, **{e: REF for e in entities}, **self.PROPS.get(key, {}))
                # Unterliste: Einträge zur Halle; alle anderen: der Eintrag selbst
                pk = self.h1.pk if key == "related_list" else self.l1.pk
                html = self.html(block, user=self.designer, query=f"?id={pk}")
                for part in ("/neu/", "/loeschen/", "export.csv", "/import/", f"/t/linien/{self.l1.pk}/",
                             f"/t/werk:linien/{self.l1.pk}/", "konnte nicht geladen werden"):
                    self.assertNotIn(part, html)

    def test_writing_blocks_refuse(self):
        for key in ("form", "csv_import", "export"):
            html = self.html(make_block(key, entity=REF), user=self.designer)
            self.assertIn("lässt sich hier nur lesen", html, key)
            self.assertNotIn("<input", html, key)

    def test_guests_see_nothing_on_public_pages(self):
        page = self.seite(make_block("table", entity=REF), make_block("stat", entity=REF, label="Zahl"),
                          make_block("table", entity="meldungen"), public=True)
        for login in (None, self.fremder):
            self.client.logout()
            if login:
                self.client.force_login(login)
            html = self.client.get(reverse("page", args=["tafel", page.slug])).content.decode()
            self.assertIn("Band steht", html)
            self.assertNotIn("Montage", html)
            self.assertIn("Diese Daten sehen nur angemeldete Personen", html)

    def test_locked_by_read_groups_and_after_withdrawal(self):
        block = make_block("table", entity=REF)
        self.linien.read_groups.add(self.g_leitung)
        self.assertIn("fehlt dir die Berechtigung", self.html(block))
        self.linien.read_groups.clear()
        self.assertIn("Montage", self.html(block))
        self.entziehen()
        html = self.html(block)
        self.assertNotIn("Montage", html)
        self.assertIn("nicht (mehr) freigegeben", html)

    def test_same_named_tables_do_not_mix(self):
        eigene, fremde = make_block("table", entity="linien"), make_block("table", entity=REF)
        query = "?werk:linien.name=Montage+Eins"
        self.assertIn("Eigene Linie", self.html(eigene, query=query))
        html = self.html(fremde, query=query)
        self.assertIn("Montage Eins", html)
        self.assertNotIn("Montage Zwei", html)
        self.assertIn("Montage Zwei", self.html(fremde, query="?linien.name=Eigene+Linie"))
        self.assertIn("werk:linien.status", self.html(make_block("filter", entity=REF, field="status")))

    ACTIONS = {
        "kanban": ({"field": "status"}, {"op": "move", "value": "Steht"}),
        "checklist": ({"field": "aktiv"}, {"op": "toggle", "value": True}),
        "sliders": ({"field": "soll"}, {"op": "set", "value": 5}),
        "stepper": ({"field": "status"}, {"op": "step", "value": "Steht"}),
    }

    def act(self, app, page, block, **payload):
        return self.client.post(reverse("block_action", args=[app.slug, page.slug, block["id"]]),
                                json.dumps(payload), content_type="application/json")

    def test_block_actions_do_not_write(self):
        page = self.seite(*[make_block(k, entity=REF, **props) for k, (props, _p) in self.ACTIONS.items()])
        before = {r.pk: r.data for r in Record.objects.all()}
        for user in (self.designer, self.nutzer):
            self.client.force_login(user)
            for block in page.layout:
                payload = self.ACTIONS[block["type"]][1]
                response = self.act(self.tafel, page, block, record=self.l1.pk, **payload)
                self.assertEqual(response.status_code, 400, block["type"])
                self.assertIn("hier nur lesen", response.json()["error"], block["type"])
                # Nummer aus der gleichnamigen eigenen Tabelle: auch die darf sich nicht ändern
                self.assertGreaterEqual(self.act(self.tafel, page, block, record=self.e1.pk, **payload).status_code, 400)
        self.assertEqual(before, {r.pk: r.data for r in Record.objects.all()})
        # Gegenprobe: In der Quell-App sind dieselben Aktionen gültig, die Absage liegt also am Fremden.
        page = Page.objects.create(app=self.werk, title="S", layout=[
            make_block(k, entity="linien", **props) for k, (props, _p) in self.ACTIONS.items()])
        self.client.force_login(self.designer)
        for block in page.layout:
            response = self.act(self.werk, page, block, record=self.l1.pk, **self.ACTIONS[block["type"]][1])
            self.assertEqual(response.status_code, 200, (block["type"], response.content))

    def test_assign_to_foreign_targets_writes_own_links_only(self):
        """Einsatzplanung: Linien aus der anderen App, Zuordnungen in der eigenen."""
        def plan(link):
            return make_block("assign", source="linien", target=REF, link=link, link_source="wer", link_target="linie",
                              priority_check=False)

        links = Entity.objects.create(app=self.tafel, name="Einsätze", slug="einsaetze")
        fremd = Entity.objects.create(app=self.werk, name="Einsätze", slug="einsaetze")
        for entity in (links, fremd):
            Field.objects.create(entity=entity, label="Wer", type=Field.REFERENCE, reference=self.eigene)
            Field.objects.create(entity=entity, label="Linie", type=Field.REFERENCE, reference=self.linien)
        fremd.shared_apps.add(self.tafel)
        page = self.seite(plan("einsaetze"), plan("werk:einsaetze"))
        self.client.force_login(self.nutzer)
        payload = {"op": "assign", "source": self.e1.pk, "target": self.l1.pk}
        response = self.act(self.tafel, page, page.layout[0], **payload)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(links.records.get().data, {"wer": self.e1.pk, "linie": self.l1.pk})
        self.assertEqual(self.act(self.tafel, page, page.layout[1], **payload).status_code, 400)
        self.assertFalse(fremd.records.exists())
        self.assertEqual(links.records.count(), 1)
        self.assertIn("Montage Eins", self.html(page.layout[0]))

    def test_action_of_locked_block_is_refused(self):
        page = self.seite(make_block("kanban", entity=REF, field="status"), public=True)
        self.client.logout()
        response = self.client.post(reverse("block_action", args=["tafel", page.slug, page.layout[0]["id"]]),
                                    "{}", content_type="application/json")
        self.assertIn(response.status_code, (302, 403))
        self.assertNotIn("Montage", response.content.decode())

    def test_names_behind_foreign_references(self):
        """Hallen sind nicht freigegeben: Die Linie zeigt „#id“, auch wenn die Person Hallen lesen dürfte."""
        for user in (self.nutzer, self.designer):
            html = self.html(make_block("table", entity=REF), user=user)
            self.assertNotIn("Halle Geheim", html)
            self.assertIn(f"#{self.h1.pk}", html)
        self.halle.shared_apps.add(self.tafel)
        self.assertIn("Halle Geheim", self.html(make_block("table", entity=REF)))
        self.halle.read_groups.add(self.g_leitung)
        self.assertNotIn("Halle Geheim", self.html(make_block("table", entity=REF)))

    def test_board_queries_do_not_grow_per_block(self):
        def count(n):
            page = self.seite(*[make_block("stat", entity=REF, label=f"Z{i}") for i in range(n)])
            self.client.force_login(self.nutzer)
            url = reverse("page", args=["tafel", page.slug])
            self.client.get(url)
            with CaptureQueriesContext(connection) as ctx:
                self.assertEqual(self.client.get(url).status_code, 200)
            return len(ctx)

        few, many = count(2), count(22)
        self.assertLessEqual(many - few, 20 * 2, f"{few} → {many} Abfragen für 20 weitere Kennzahlen")


class SchreibwegTests(StammdatenBase):
    def test_urls_never_reach_foreign_table(self):
        self.client.force_login(self.designer)
        before = Record.objects.count()
        for slug in (REF, "werk%3Alinien"):
            for path in (f"/a/tafel/t/{slug}/neu/", f"/a/tafel/t/{slug}/{self.l1.pk}/",
                         f"/a/tafel/t/{slug}/{self.l1.pk}/loeschen/", f"/a/tafel/t/{slug}/export.csv",
                         f"/a/tafel/t/{slug}/import/"):
                for method in ("get", "post"):
                    self.assertEqual(getattr(self.client, method)(path, {"name": "X"}).status_code, 404, path)
        # Erratene Nummer eines fremden Eintrags unter der gleichnamigen eigenen Tabelle
        for suffix in ("", "loeschen/"):
            self.assertEqual(self.client.post(f"/a/tafel/t/linien/{self.l1.pk}/{suffix}", {"name": "X"}).status_code, 404)
        self.assertEqual(Record.objects.count(), before)
        self.l1.refresh_from_db()
        self.assertEqual(self.l1.data["name"], "Montage Eins")

    def test_table_ops_read_only(self):
        for user, flags in ((self.nutzer, True), (self.designer, True), (self.designer, False), (None, False)):
            ops = TableOps(self.frisch(), user=user, enforce_flags=flags)
            self.assertEqual(ops.count(REF), 2)
            self.assertEqual(ops.get(REF, self.l1.pk)["name"], "Montage Eins")
            self.assertEqual(ops.aggregate(REF, "sum", "soll"), 200)
            self.assertEqual(ops.count("linien"), 1)
            for op, args in (("create", [{"name": "X"}]), ("update", [self.l1.pk, {"name": "X"}]),
                             ("delete", [self.l1.pk])):
                with self.assertRaisesMessage(OpsError, "nur lesen"):
                    getattr(ops, op)(REF, *args)
        self.assertEqual(self.linien.records.count(), 2)

    def test_table_ops_refusals(self):
        for app, ref in ((self.dritte, REF), (self.tafel, "werk:hallen")):
            with self.assertRaisesMessage(OpsError, "nicht (mehr) freigegeben"):
                TableOps(self.frisch(app), user=None).filter(ref)
        for user, flags in ((AnonymousUser(), True), (AnonymousUser(), False), (self.fremder, False)):
            with self.assertRaises(OpsError):  # Gäste auch nicht über ein Python-Skript
                TableOps(self.frisch(), user=user, enforce_flags=flags).filter(REF)
        self.linien.read_groups.add(self.g_leitung)
        with self.assertRaisesMessage(OpsError, "Berechtigung"):
            TableOps(self.frisch(), user=self.nutzer, enforce_flags=True).filter(REF)
        self.linien.read_groups.clear()
        ops = TableOps(self.frisch(), user=self.nutzer, enforce_flags=True)
        ops.count(REF)
        self.entziehen()  # während das Skript läuft
        with self.assertRaises(OpsError):
            ops.count(REF)

    def test_python_script_and_automation(self):
        code = (f'print(app.table("{REF}").count())\n'
                f'try:\n    app.table("{REF}").create(name="X")\nexcept Exception as e:\n    print("NEIN", e)')
        result = python_scripts.run(code, self.frisch(), user=self.designer, event={"trigger": "button"})
        self.assertTrue(result.ok, result.error_text())
        self.assertIn("2", "\n".join(result.log))
        self.assertIn("NEIN", "\n".join(result.log))
        auto = App.objects.create(name="Auto", slug="auto", kind=App.AUTOMATION, created_by=self.designer)
        with self.assertRaises(OpsError):
            TableOps(auto, user=None).count(REF)
        self.linien.shared_apps.add(auto)
        self.assertEqual(TableOps(self.frisch(auto), user=self.fremder).count(REF), 2)
        self.assertEqual(self.linien.records.count(), 2)

    def test_javascript_bridge_uses_rights_of_person(self):
        def post(op, **args):
            return self.client.post(reverse("script_bridge", args=["tafel"]), json.dumps({"op": op, "args": args}),
                                    content_type="application/json")

        self.client.force_login(self.nutzer)
        self.assertEqual(post("table.count", table=REF).json()["result"], 2)
        self.assertEqual(post("table.update", table=REF, id=self.l1.pk, data={"name": "X"}).status_code, 400)
        self.assertEqual(post("table.delete", table=REF, id=self.l1.pk).status_code, 400)
        self.linien.read_groups.add(self.g_leitung)
        self.assertEqual(post("table.count", table=REF).status_code, 400)
        self.client.force_login(self.fremder)
        self.assertEqual(post("table.count", table=REF).status_code, 403)

    def test_api_and_mcp_do_not_expose_foreign_tables(self):
        self.linien.api_enabled = self.meldungen.api_enabled = True
        self.linien.save()
        self.meldungen.save()
        _key, token = ApiKey.issue(self.tafel, "k", True, self.designer)
        head = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
        described = self.client.get(reverse("api_describe", args=["tafel"]), **head).json()
        self.assertNotIn("Montage", json.dumps(described))
        self.assertIn(f'"references": "{REF}"', json.dumps(described))
        for path in (f"/api/v1/tafel/{REF}/", f"/api/v1/tafel/{REF}/{self.l1.pk}/", f"/api/v1/tafel/linien/{self.l1.pk}/"):
            self.assertEqual(self.client.get(path, **head).status_code, 404, path)
        tools = self.client.post(reverse("mcp", args=["tafel"]), json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}), content_type="application/json", **head).content.decode()
        self.assertIn("meldungen", tools)
        self.assertNotIn("werk", tools.lower().replace("werkzeug", ""))
        self.entziehen()
        described = self.client.get(reverse("api_describe", args=["tafel"]), **head)
        self.assertNotIn(REF, described.content.decode())

    def test_scan_opens_but_never_creates(self):
        self.client.force_login(self.nutzer)
        url = reverse("scan", args=["tafel", REF])
        params = {"next": "/a/tafel/", "feld": "name", "code": "XYZ", "neu": "1"}
        self.assertNotIn("/neu/", self.client.get(url, params)["Location"])
        self.assertNotIn("/neu/", self.client.get(url, {**params, "modus": "new"})["Location"])
        page = self.seite(make_block("detail", entity=REF))
        found = self.client.get(url, {**params, "code": "Montage Eins", "seite": page.slug})
        self.assertIn(f"id={self.l1.pk}", found["Location"])
        self.entziehen()
        self.assertEqual(self.client.get(url, params).status_code, 404)


class VerweisTests(StammdatenBase):
    def form(self, data=None, record=None, leser=None):
        felder = Entity.objects.get(pk=self.meldungen.pk)
        return RecordForm(felder, data, record=record, leser=leser)

    def test_choice_and_label(self):
        form = self.form(leser=self.nutzer)
        self.assertIn(self.l1, form.fields["linie"].queryset)
        self.assertNotIn(self.e1, form.fields["linie"].queryset)
        self.assertIn("Montage Eins", self.html(make_block("table", entity="meldungen")))

    def test_foreign_record_of_other_table_is_no_choice(self):
        for pk in (self.h1.pk, self.e1.pk):
            self.assertFalse(self.form({"text": "x", "linie": pk}, leser=self.nutzer).is_valid())

    def test_without_right_no_names_and_no_new_choice(self):
        self.linien.read_groups.add(self.g_leitung)
        for leser in (self.nutzer, AnonymousUser()):
            form = self.form(record=self.meldung, leser=leser)
            self.assertIsInstance(form.fields["linie"], LockedReferenceField)
            self.assertNotIn("Montage", form.as_p())
            self.assertIn(f"#{self.l1.pk}", form.as_p())
        self.assertNotIn("Montage", self.html(make_block("table", entity="meldungen")))

    def test_withdrawn_share_keeps_value(self):
        self.verweis.required = True
        self.verweis.save()
        self.entziehen()
        html = self.html(make_block("table", entity="meldungen"))
        self.assertIn(f"#{self.l1.pk}", html)
        self.assertNotIn("Montage", html)
        form = self.form({"text": "neu"}, record=self.meldung, leser=self.nutzer)
        self.assertTrue(form.is_valid(), form.errors)
        form.save(self.nutzer)
        self.meldung.refresh_from_db()
        self.assertEqual(self.meldung.data, {"text": "neu", "linie": self.l1.pk})
        self.assertFalse(self.form({"text": "neu", "linie": self.l2.pk}, record=self.meldung).is_valid())
        self.client.force_login(self.nutzer)
        self.assertEqual(self.client.get(reverse("record_edit", args=["tafel", "meldungen", self.meldung.pk])).status_code, 200)

    def test_api_write_after_withdrawal(self):
        entity = Entity.objects.get(pk=self.meldungen.pk)
        save_record(entity, {"text": "a", "linie": self.l1.pk})
        self.entziehen()
        with self.assertRaises(OpsError):
            save_record(Entity.objects.get(pk=entity.pk), {"text": "b", "linie": self.l1.pk})
        save_record(Entity.objects.get(pk=entity.pk), {"text": "c"}, record=self.meldung, partial=True)
        self.assertEqual(Record.objects.get(pk=self.meldung.pk).data["linie"], self.l1.pk)

    def test_field_form_offers_shared_tables_only(self):
        form = FieldForm(app=self.frisch(), entity=self.meldungen)
        choices = dict((str(k), str(v)) for k, v in form.fields["reference"].choices)
        self.assertEqual(choices[str(self.linien.pk)], "Werk › Linien")
        self.assertNotIn(str(self.halle.pk), choices)
        bad = FieldForm({"label": "H", "type": "reference", "reference": self.halle.pk}, app=self.frisch(),
                        entity=self.meldungen)
        self.assertIn("reference", bad.errors)
        self.entziehen()
        form = FieldForm(instance=Field.objects.get(pk=self.verweis.pk), app=self.frisch())
        self.assertIn("nicht mehr freigegeben", dict((str(k), str(v)) for k, v in form.fields["reference"].choices)[str(self.linien.pk)])

    def test_deleting_source_does_not_crash(self):
        page = self.seite(make_block("table", entity=REF), make_block("table", entity="meldungen"))
        self.werk.delete()
        self.verweis.refresh_from_db()
        self.assertEqual((self.verweis.reference_id, self.verweis.reference_offen), (None, REF))
        self.client.force_login(self.designer)
        html = self.client.get(reverse("page", args=["tafel", page.slug])).content.decode()
        self.assertIn("nicht (mehr) freigegeben", html)
        self.assertIn(f"#{self.l1.pk}", html)
        for url in (reverse("record_edit", args=["tafel", "meldungen", self.meldung.pk]),
                    reverse("designer_entity", args=["tafel", self.meldungen.pk]),
                    reverse("designer_field", args=["tafel", self.verweis.pk]),
                    reverse("designer_page", args=["tafel", page.pk]), reverse("designer_app", args=["tafel"])):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_images_of_shared_records(self):
        sha = "a" * 64
        Attachment.objects.create(app=self.werk, sha256=sha, content_type="image/png", data=b"x", size=1)
        other = Attachment.objects.create(app=self.werk, sha256="b" * 64, content_type="image/png", data=b"y", size=1)
        Record.objects.create(entity=self.linien, data={"name": f"/a/werk/bild/{sha}.png"})
        url = reverse("attachment", args=["werk", f"{sha}.png"])
        self.client.force_login(self.nutzer)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(reverse("attachment", args=["werk", f"{other.sha256}.png"])).status_code, 403)
        self.client.force_login(self.fremder)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.nutzer)
        self.entziehen()
        self.assertEqual(self.client.get(url).status_code, 403)


class ChecklisteFremdTests(StammdatenBase):
    """Ein Checklisten-Feld auf eine fremde Tabelle gibt es nicht. Entsteht es doch (/admin/, Datei aus einer
    früheren Fassung), zeigt es niemandem etwas: Prüfpunkte fragen nicht nach Freigabe und Leserechten."""

    def setUp(self):
        super().setUp()
        Field.objects.create(entity=self.meldungen, label="Liste", key="liste", type=Field.CHECKLIST, reference=self.linien)

    def assertKeineNamen(self, user):
        html = self.html(make_block("form", entity="meldungen"), user)
        self.assertIn('-text"', html)
        self.assertNotIn("Montage", html.replace("Montage Eins</option>", "").replace("Montage Zwei</option>", ""))

    def test_no_names_without_right(self):
        self.linien.read_groups.add(self.g_leitung)
        self.assertKeineNamen(self.nutzer)

    def test_no_names_for_guests_and_after_withdrawal(self):
        self.meldungen.allow_create = True
        self.meldungen.save()
        self.seite(make_block("form", entity="meldungen"), public=True)
        self.assertKeineNamen(AnonymousUser())
        self.entziehen()
        self.assertKeineNamen(self.nutzer)


class DesignerTests(StammdatenBase):
    def post(self, *apps):
        return self.client.post(reverse("designer_entity", args=["werk", self.linien.pk]),
                                {"kind": "freigabe", "share_app": [a.pk for a in apps]})

    def test_share_and_withdraw_with_audit(self):
        self.client.force_login(self.designer)
        self.linien.shared_apps.clear()
        AuditEntry.objects.all().delete()
        self.assertEqual(self.post(self.tafel).status_code, 302)
        self.assertEqual(list(self.linien.shared_apps.all()), [self.tafel])
        entry = AuditEntry.objects.get(action="share")
        self.assertEqual(entry.app, self.werk)
        self.assertIn("Tafel", entry.note)
        self.post()
        self.assertFalse(self.linien.shared_apps.exists())
        self.assertIn("entzogen: Tafel", AuditEntry.objects.filter(action="share").order_by("-pk").first().note)
        self.post()  # nichts geändert, kein Eintrag
        self.assertEqual(AuditEntry.objects.filter(action="share").count(), 2)

    def test_only_apps_the_person_edits(self):
        self.client.force_login(self.designer)
        self.assertEqual(self.post(self.dritte).status_code, 403)
        self.assertEqual(self.post(self.werk).status_code, 403)
        self.linien.shared_apps.add(self.dritte)  # schon eingetragen: darf stehen bleiben
        self.assertEqual(self.post(self.tafel, self.dritte).status_code, 302)
        self.assertEqual(self.linien.shared_apps.count(), 2)

    def test_editor_of_using_app_cannot_share(self):
        self.tafel.editors.add(self.anderer)
        for user in (self.anderer, self.nutzer):
            self.client.force_login(user)
            self.linien.shared_apps.clear()
            self.assertIn(self.post(self.tafel).status_code, (302, 403, 404))
            self.assertFalse(self.linien.shared_apps.exists())

    def test_usage_and_delete_hints(self):
        self.seite(make_block("table", entity=REF))
        Script.objects.create(app=self.tafel, name="S", language="python", trigger="button", code=f'app.table("{REF}")')
        self.client.force_login(self.designer)
        row, = freigaben.nutzung([self.linien])
        self.assertEqual((row["app"], row["freigegeben"], row["felder"], row["seiten"], row["skripte"]),
                         (self.tafel, True, 1, 1, 1))
        html = self.client.get(reverse("designer_entity", args=["werk", self.linien.pk])).content.decode()
        self.assertIn("Genutzt von", html)
        self.assertIn("Andere Apps nutzen diese Tabelle", html)
        self.assertIn("Andere Apps nutzen Tabellen dieser App", self.client.get(reverse("designer_app", args=["werk"])).content.decode())
        self.assertNotIn("Andere Apps nutzen", self.client.get(reverse("designer_app", args=["tafel"])).content.decode())

    def test_designer_config_lists_shared_tables(self):
        entities = {e["slug"]: e for e in designer_config(self.frisch(), self.seite())["entities"]}
        self.assertEqual(entities[REF]["name"], "Werk › Linien")
        self.assertTrue(entities[REF]["shared"])
        self.assertFalse(entities["linien"]["shared"])
        self.assertNotIn("werk:hallen", entities)


class FormatTests(StammdatenBase):
    def setUp(self):
        super().setUp()
        self.seite(make_block("table", entity=REF))

    def test_snapshot_dsl_roundtrip_without_shares(self):
        snap = versions.snapshot(self.tafel)
        field = snap["entities"][[e["slug"] for e in snap["entities"]].index("meldungen")]["fields"][1]
        self.assertEqual(field["reference"], REF)
        self.assertNotIn("shared_apps", json.dumps(versions.snapshot(self.werk)))
        text = dsl.dump(snap)
        self.assertIn(f"-> {REF}", text)
        back = dsl.load(text)
        self.assertEqual(dsl.dump(back), text)
        with self.assertRaises(dsl.DslError):
            dsl.load(text.replace(f"-> {REF}", "-> a:b:c"))

    def test_restore_keeps_shares_and_reference(self):
        version = versions.create_version(self.tafel, self.designer)
        versions.restore(version, self.designer)
        self.assertEqual(self.meldungen.fields.get(key="linie").reference, self.linien)
        source = versions.create_version(self.werk, self.designer)
        versions.restore(source, self.designer)
        self.assertEqual(list(self.linien.shared_apps.all()), [self.tafel])

    def test_import_gives_no_rights_and_heals_with_share(self):
        data = versions.snapshot(self.tafel)
        data["entities"][0]["shared_apps"] = ["werk"]
        copy = versions.import_app(data, self.designer, name_override="Kopie")
        self.assertFalse(Entity.objects.filter(app=copy, shared_apps__isnull=False).exists())
        self.assertFalse(self.linien.shared_apps.filter(pk=copy.pk).exists())
        note, = [n for n in copy.import_notes if REF in n]
        self.assertIn("Linie", note)
        self.assertIn("Seite", note)
        field = Field.objects.get(entity__app=copy, key="linie")
        self.assertEqual((field.reference, field.reference_offen), (None, REF))
        self.assertIn(REF, json.dumps(versions.snapshot(copy)))  # auch ein zweiter Export verliert nichts
        freigaben.setze(self.linien, [self.tafel, copy])
        field.refresh_from_db()
        self.assertEqual((field.reference, field.reference_offen), (self.linien, ""))
        self.assertEqual(versions.missing_shares(copy), [])

    def test_clone_warns(self):
        self.client.force_login(self.designer)
        html = self.client.post(reverse("designer_app_clone", args=["tafel"]), follow=True).content.decode()
        self.assertIn("ist für diese App nicht freigegeben", html)

    def test_restore_after_withdrawal_keeps_reference(self):
        version = versions.create_version(self.tafel, self.designer)
        self.entziehen()
        self.client.force_login(self.designer)
        response = self.client.post(reverse("designer_version_restore", args=["tafel", version.pk]), follow=True)
        self.assertIn("nicht freigegeben", response.content.decode())
        field = self.meldungen.fields.get(key="linie")
        self.assertEqual(freigaben.ziel_adresse(field), REF)
        self.assertNotIn("Montage", self.html(make_block("table", entity="meldungen")))

    def test_file_with_checklist_on_foreign_table_is_refused(self):
        data = versions.snapshot(self.tafel)
        meldungen = next(e for e in data["entities"] if e["slug"] == "meldungen")
        meldungen["fields"].append({"key": "liste", "label": "Liste", "type": Field.CHECKLIST, "reference": REF})
        with self.assertRaisesMessage(versions.InvalidSnapshot, "Tabelle dieser App"):
            versions.import_app(data, self.designer, name_override="Kopie")
        with self.assertRaisesMessage(versions.InvalidSnapshot, "Tabelle dieser App"):
            versions.restore_from_file(self.tafel, data, self.designer)
        self.assertFalse(Field.objects.filter(key="liste").exists())

    def test_ai_may_use_but_not_grant(self):
        definition = ai_designer.export(self.frisch())
        self.assertEqual([t["slug"] for t in definition["available_shared_tables"]], [REF])
        ai_designer.update(self.designer, self.frisch(), definition, "ki")
        self.assertEqual(self.meldungen.fields.get(key="linie").reference, self.linien)
        self.assertEqual(list(self.linien.shared_apps.all()), [self.tafel])

        def errors(app=None, **block):
            changed = {**definition, "pages": [{"title": "P", "layout": [{"type": block.pop("type", "table"), "props": block}]}]}
            with self.assertRaises(ai_designer.Invalid) as ctx:
                ai_designer.normalize(changed, app=app or self.frisch())
            return " ".join(ctx.exception.errors)

        self.assertIn("werk:hallen", errors(entity="werk:hallen"))
        self.assertIn("nur lesen", errors(type="form", entity=REF))
        self.assertIn(REF, errors(app=self.frisch(self.dritte), entity=REF))
        with self.assertRaises(ai_designer.Invalid):
            ai_designer.normalize(definition)  # neue App: nichts freigegeben
        self.entziehen()
        _snap, warnings = ai_designer.normalize(definition, app=self.frisch())
        self.assertTrue([w for w in warnings if REF in w])


class NamenErratenTests(TestCase):
    """Schichtkontext und Stammdaten zusammen: Vorbelegung, Scan und Bedingung verraten keine fremden Namen."""

    def setUp(self):
        from django.contrib.auth.models import Group, User

        self.quelle = App.objects.create(name="Werk", slug="werk-x", published=True)
        self.linien = Entity.objects.create(app=self.quelle, name="Linien", slug="linien")
        Field.objects.create(entity=self.linien, key="name", label="Name", type=Field.TEXT)
        self.linie = Record.objects.create(entity=self.linien, data={"name": "Geheim 7"})
        self.app = App.objects.create(name="Nutzer", slug="nutzer-x", published=True)
        self.tabelle = Entity.objects.create(app=self.app, name="Meldungen", slug="meldungen")
        self.feld = Field.objects.create(entity=self.tabelle, key="linie", label="Linie", type=Field.REFERENCE,
                                         reference=self.linien, default="Geheim 7")
        self.linien.shared_apps.add(self.app)
        self.gruppe = Group.objects.create(name="Nur Werk")
        self.linien.read_groups.add(self.gruppe)
        self.user = User.objects.create_user("probe", password="x")

    def _ergebnis(self):
        from django.contrib.auth.models import User
        from django.test import RequestFactory

        from builder.bausteine import conditions
        from builder.kern import kontext

        request = RequestFactory().get("/")
        request.user = User.objects.get(pk=self.user.pk)
        tabelle = Entity.objects.get(pk=self.tabelle.pk)
        return kontext.vorbelegung(request, tabelle), conditions.parse("Linie = Geheim 7", tabelle, request)[0][2]

    def test_ohne_lesegruppe_kein_treffer(self):
        start, bedingung = self._ergebnis()
        self.assertEqual(start, {})
        self.assertEqual(bedingung[0], "never")

    def test_mit_lesegruppe_treffer(self):
        self.user.groups.add(self.gruppe)
        start, bedingung = self._ergebnis()
        self.assertEqual(start, {"linie": self.linie.pk})
        self.assertEqual(bedingung, ("value", [self.linie.pk]))
