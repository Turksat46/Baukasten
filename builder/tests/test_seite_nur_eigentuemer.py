"""Seiten „Nur Eigentümer“: nur Eigentümerin der App und Verwalter sehen sie, auch keine Mitbearbeiter."""

import json

from django.contrib.auth.models import Group, Permission, User
from django.db import connection
from django.urls import reverse

from ..appformat import ai_designer, dsl, versions
from ..bausteine.blocks import make_block
from ..kern import policy
from ..models import App, AuditEntry, Page, PlatformSettings
from .base import TestCase


class NurEigentuemerTests(TestCase):
    def setUp(self):
        self.team = Group.objects.create(name="Team")
        self.owner = User.objects.create_user("kerem", password="x", is_staff=True)
        self.app = App.objects.create(name="Host-Freigaben", slug="hosts", published=True, created_by=self.owner)
        self.start = Page.objects.create(app=self.app, title="Start", slug="start", order=1,
                                         layout=[make_block("text", text="Willkommen"), make_block("pagelinks")])
        self.pruefen = Page.objects.create(app=self.app, title="Prüfen", slug="pruefen", order=2, owner_only=True,
                                           layout=[make_block("text", text="Geheime Prüfung")])
        self.pruefen.groups.add(self.team)  # Gruppen gelten bei „Nur Eigentümer“ nicht
        self.nutzer = User.objects.create_user("nutzer", password="x")
        self.nutzer.groups.add(self.team)
        self.kollegin = User.objects.create_user("kollegin", password="x")
        self.kollegin.user_permissions.add(Permission.objects.get(codename="design_apps"))
        self.app.editors.add(self.kollegin)
        self.admin = User.objects.create_superuser("admin", password="x")

    def _status(self, user, slug):
        self.client.force_login(user)
        return self.client.get(reverse("page", args=["hosts", slug])).status_code

    def test_only_owner_and_admins_see_the_page(self):
        self.assertEqual(self._status(self.owner, "pruefen"), 200)
        self.assertEqual(self._status(self.admin, "pruefen"), 200)
        self.assertEqual(self._status(self.nutzer, "pruefen"), 403)  # trotz passender Gruppe
        self.assertEqual(self._status(self.kollegin, "pruefen"), 403)  # Mitbearbeiterin
        self.assertEqual(self.client.get(reverse("page", args=["hosts", "start"])).status_code, 200)

    def test_menu_links_and_page_list_hide_the_page(self):
        url = reverse("page", args=["hosts", "pruefen"])
        for user in (self.nutzer, self.kollegin):
            self.client.force_login(user)
            self.assertNotContains(self.client.get(reverse("page", args=["hosts", "start"])), url)
            self.assertNotIn(self.pruefen, policy.sichtbare_seiten(user, self.app))
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse("page", args=["hosts", "start"])), url)
        self.assertIn(self.pruefen, policy.sichtbare_seiten(self.owner, self.app))

    def test_never_public(self):
        self.pruefen.public = True
        self.pruefen.save()
        self.pruefen.refresh_from_db()
        self.assertFalse(self.pruefen.public)
        self.client.logout()
        self.assertNotEqual(self.client.get(reverse("page", args=["hosts", "pruefen"])).status_code, 200)

    def test_designer_blocks_co_editors(self):
        self.client.force_login(self.kollegin)
        page_url = reverse("designer_page", args=["hosts", self.pruefen.pk])
        self.assertEqual(self.client.get(page_url).status_code, 403)
        self.assertEqual(self.client.post(reverse("designer_page_preview", args=["hosts", self.pruefen.pk]),
                                          json.dumps({"layout": []}), content_type="application/json").status_code, 403)
        self.assertEqual(self.client.get(reverse("designer_page_draft", args=["hosts", self.pruefen.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("designer_page_delete", args=["hosts", self.pruefen.pk])).status_code, 403)
        self.assertTrue(Page.objects.filter(pk=self.pruefen.pk).exists())
        overview = self.client.get(reverse("designer_app", args=["hosts"]))
        self.assertNotContains(overview, page_url)
        self.assertContains(overview, "nur Eigentümer")
        # Seitenwechsel im Designer bietet die Seite nicht an
        start = self.client.get(reverse("designer_page", args=["hosts", self.start.pk]))
        self.assertNotContains(start, f'<option value="{self.pruefen.pk}"')

    def test_only_owner_can_switch_it(self):
        url = reverse("designer_page", args=["hosts", self.start.pk])
        self.client.force_login(self.kollegin)
        response = self.client.post(url, json.dumps({"title": "Start", "layout": self.start.layout, "owner_only": True}),
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.start.refresh_from_db()
        self.assertFalse(self.start.owner_only)
        self.assertContains(self.client.get(url), 'id="page-owner-only" disabled')

        self.client.force_login(self.owner)
        self.client.post(url, json.dumps({"title": "Start", "layout": self.start.layout, "owner_only": True,
                                          "public": True}), content_type="application/json")
        self.start.refresh_from_db()
        self.assertTrue(self.start.owner_only)
        self.assertFalse(self.start.public)
        entry = AuditEntry.objects.filter(target_type="page", target_id=str(self.start.pk)).latest("pk")
        self.assertEqual(entry.changes["owner_only"], [False, True])

    def test_page_switcher_lists_pages(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("designer_page", args=["hosts", self.start.pk]))
        self.assertContains(response, 'id="page-switch"')
        self.assertContains(response, f'<option value="{self.pruefen.pk}">')

    def test_versions_and_textform_keep_the_flag(self):
        snapshot = versions.snapshot(self.app)
        self.assertTrue(next(p for p in snapshot["pages"] if p["slug"] == "pruefen")["owner_only"])
        changed = json.loads(json.dumps(snapshot))
        next(p for p in changed["pages"] if p["slug"] == "pruefen")["owner_only"] = False
        self.assertTrue(versions.diff(snapshot, changed))
        versions.apply(self.app, snapshot)
        self.assertTrue(self.app.pages.get(slug="pruefen").owner_only)
        text = dsl.dump(snapshot)
        self.assertIn("nur-eigentümer: ja", text)
        parsed = dsl.parse(text)
        self.assertTrue(next(p for p in parsed["pages"] if p["slug"] == "pruefen")["owner_only"])
        self.assertTrue(next(p for p in dsl.parse(text.replace("nur-eigentümer", "nur-eigentuemer"))["pages"]
                             if p["slug"] == "pruefen")["owner_only"])

    def test_co_editor_cannot_remove_it_by_restoring(self):
        changed = json.loads(json.dumps(versions.snapshot(self.app)))
        next(p for p in changed["pages"] if p["slug"] == "pruefen")["owner_only"] = False
        versions.restore_from_file(self.app, changed, self.kollegin, "alt.json")
        self.assertTrue(self.app.pages.get(slug="pruefen").owner_only)
        versions.restore_from_file(self.app, changed, self.owner, "alt.json")
        self.assertFalse(self.app.pages.get(slug="pruefen").owner_only)

    def test_ai_update_keeps_page_rights(self):
        definition = ai_designer.export(self.app)
        for page in definition["pages"]:
            page.pop("owner_only", None)
            page.pop("groups", None)
        ai_designer.update(self.owner, self.app, definition, "Test")
        pruefen = self.app.pages.get(slug="pruefen")
        self.assertTrue(pruefen.owner_only)
        self.assertEqual(list(pruefen.groups.values_list("name", flat=True)), ["Team"])

    def test_old_pod_can_still_create_pages(self):
        # Rolling Update: Ein Pod aus 1.0.0 kennt display und owner_only nicht und lässt die Spalten
        # beim INSERT weg. Der Standardwert in der Datenbank (Migration 0034) füllt sie.
        table = connection.ops.quote_name(Page._meta.db_table)
        cols = ["app_id", "title", "slug", "show_in_nav", "order", "layout", "public", "version"]
        with connection.cursor() as cursor:
            cursor.execute(
                f"INSERT INTO {table} ({', '.join(connection.ops.quote_name(c) for c in cols)}) "
                f"VALUES ({', '.join(['%s'] * len(cols))})",
                [self.app.pk, "Alt", "alt", True, 9, "[]", False, 1],
            )
        page = Page.objects.get(app=self.app, slug="alt")
        self.assertFalse(page.owner_only)
        self.assertEqual(page.display, Page.STANDARD)

    def test_old_pod_can_still_create_platform_settings(self):
        # 1.0.0 legt die Einstellungen unter /admin/ per get_or_create an und kennt read_only_text
        # (0030) nicht. Der Standardwert in der Datenbank (Migration 0034) füllt die Spalte.
        PlatformSettings.objects.all().delete()
        table = connection.ops.quote_name(PlatformSettings._meta.db_table)
        cols = ["id", "updated_at", "alert_channel", "alert_target", "alert_auth_header"]
        with connection.cursor() as cursor:
            cursor.execute(
                f"INSERT INTO {table} ({', '.join(connection.ops.quote_name(c) for c in cols)}) "
                f"VALUES ({', '.join(['%s'] * len(cols))})",
                [1, "2026-12-19 12:00:00", "", "", ""],
            )
        self.assertEqual(PlatformSettings.objects.get(pk=1).read_only_text, "")
