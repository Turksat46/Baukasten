"""Rechte-Matrix: jede Rolle gegen jeden Zugriffsweg (ADR 0012).

Für jede Zelle gilt dreierlei zugleich: die erwartete Antwort aus der Tabelle unten, die Antwort von
policy.darf() und das, was der echte Zugriffsweg (HTTP) tut. So fällt auf, wenn eine Ansicht an der
Policy vorbei prüft oder die Policy etwas anderes sagt als die Oberfläche.

Neue Zugriffswege: Aktion in builder/kern/policy.py, Zeile in ERWARTET und ein Eintrag in _http().
"""
import json

from django.contrib.auth.models import AnonymousUser, Group, User
from django.urls import reverse

from ..kern import policy
from ..bausteine.blocks import make_block
from ..models import App, Device, DevicePage, Entity, Field, GroupInfo, Page, Record, Script
from .base import TestCase

ROLLEN = ["gast", "fremd", "werker", "controller", "leitung", "designer"]

# (Aktion, Objekt): erlaubte Rollen
ERWARTET = {
    (policy.SEHEN, "seite_start"): {"werker", "controller", "leitung", "designer"},
    (policy.SEHEN, "seite_kosten"): {"controller", "designer"},
    (policy.SEHEN, "seite_oeffentlich"): set(ROLLEN),
    # Geräte (ADR 0019): „designer“ hat App und Gerät angelegt; das Gerät selbst prüft tests/test_geraete.py
    (policy.TAFEL_FREIGEBEN, "seite_kosten"): {"designer"},
    (policy.GERAET_ANLEGEN, None): {"designer"},
    (policy.GERAET_VERWALTEN, "geraet"): {"designer"},
    (policy.LESEN, "kosten"): {"controller", "leitung", "designer"},
    (policy.ANLEGEN, "kosten"): {"controller", "designer"},
    (policy.AENDERN, "kosten"): {"controller", "designer"},
    (policy.LOESCHEN, "kosten"): {"controller", "designer"},
    (policy.EXPORTIEREN, "kosten"): {"controller", "leitung", "designer"},
    (policy.IMPORTIEREN, "kosten"): {"controller", "designer"},
    (policy.LESEN, "meldungen"): {"controller", "designer"},
    (policy.ANLEGEN, "meldungen"): set(ROLLEN),  # Formular auf öffentlicher Seite: auch Gäste
    (policy.AENDERN, "meldungen"): {"controller", "designer"},
    (policy.EXPORTIEREN, "meldungen"): {"controller", "designer"},
    (policy.BENUTZEN, "app"): {"werker", "controller", "leitung", "designer"},
    (policy.BEARBEITEN, "app"): {"designer"},
    # Einstufung (Rechtekonzept Schritt 2): wer die App verwaltet; SC3 nur Superuser (test_admin_stuft_auf_sc3)
    (policy.EINSTUFEN, "app"): {"designer"},
    (policy.SC3_EINSTUFEN, "app"): set(),
    (policy.AUSFUEHREN, "skript_oeffentlich"): set(ROLLEN),
    (policy.AUSFUEHREN, "skript_intern"): {"werker", "controller", "leitung", "designer"},
    # Teams (Rechtekonzept §2.3): anlegen dürfen Designer, pflegen Verantwortliche (hier „leitung“),
    # Vertretung („werker“) und Verwalter (test_admin_pflegt_teams); Gruppen aus dem IdP niemand.
    (policy.TEAM_ANLEGEN, None): {"designer"},
    (policy.MITGLIEDER_PFLEGEN, "team"): {"leitung", "werker"},
    (policy.TEAM_VERWALTEN, "team"): {"leitung"},
    (policy.MITGLIEDER_PFLEGEN, "gruppe_idp"): set(),
    (policy.TEAM_VERWALTEN, "gruppe_idp"): set(),
    # Freigaben (ADR 0020): nur die Gruppe der Regel, auch nicht der Designer der App. „freigabe_offen“ ist
    # ein offener Prüfbericht, „bericht_gesperrt“ ein freigegebener mit Sperre.
    (policy.FREIGEBEN, "freigabe_offen"): {"controller"},
    (policy.AENDERN, "bericht_gesperrt"): {"controller"},
    (policy.LOESCHEN, "bericht_gesperrt"): {"controller"},
}


class RechteMatrixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        werk = Group.objects.create(name="Werk")
        controlling = Group.objects.create(name="Controlling")
        leitung = Group.objects.create(name="Werksleitung")
        cls.users = {"gast": AnonymousUser()}
        for name, groups in (("fremd", []), ("werker", [werk]), ("controller", [werk, controlling]),
                             ("leitung", [werk, leitung])):
            user = User.objects.create_user(name, password="x")
            user.groups.set(groups)
            cls.users[name] = user
        cls.users["designer"] = User.objects.create_user("designer", password="x", is_staff=True)

        app = App.objects.create(name="Werk", slug="werk", published=True, created_by=cls.users["designer"])
        app.groups.add(werk)
        kosten = Entity.objects.create(app=app, name="Kosten", slug="kosten")
        meldungen = Entity.objects.create(app=app, name="Meldungen", slug="meldungen")
        for entity in (kosten, meldungen):
            Field.objects.create(entity=entity, label="Text", key="text", type=Field.TEXT, order=1)
        kosten.read_groups.set([controlling, leitung])
        kosten.write_groups.set([controlling])
        meldungen.read_groups.set([controlling])
        start = Page.objects.create(app=app, title="Start", slug="start", order=1, layout=[make_block("text", text="Hallo")])
        seite_kosten = Page.objects.create(app=app, title="Kosten", slug="kosten", order=2,
                                           layout=[make_block("table", entity="kosten")])
        seite_kosten.groups.add(controlling)
        oeffentlich = Page.objects.create(app=app, title="Melden", slug="melden", order=3, public=True, layout=[
            make_block("form", entity="meldungen"),
            make_block("button", label="Danke", target="script", script="danke")])
        berichte = Entity.objects.create(app=app, name="Prüfberichte", slug="berichte")
        status = Field.objects.create(entity=berichte, label="Status", key="status", type=Field.CHOICE, order=1,
                                      choices="offen\nfreigegeben", approvals=[
                                          {"value": "freigegeben", "groups": ["Controlling"], "four_eyes": False, "lock": True}])
        offen = Record.objects.create(entity=berichte, data={"status": "offen"})
        team = GroupInfo.objects.create(group=Group.objects.create(name="Linie 3"), origin=GroupInfo.TEAM,
                                        owner=cls.users["leitung"], deputy=cls.users["werker"])
        cls.objects = {
            "geraet": Device.objects.create(name="Tafel", created_by=cls.users["designer"]),
            "freigabe_offen": policy.Statuswechsel(status, "freigegeben", offen),
            "bericht_gesperrt": Record.objects.create(entity=berichte, data={"status": "freigegeben"}),
            "team": team, "gruppe_idp": GroupInfo.objects.create(group=werk, origin=GroupInfo.IDP),
            "app": app, "kosten": kosten, "meldungen": meldungen, "seite_start": start,
            "seite_kosten": seite_kosten, "seite_oeffentlich": oeffentlich,
            "skript_oeffentlich": Script.objects.create(app=app, name="Danke", slug="danke", language=Script.PYTHON,
                                                       trigger=Script.BUTTON, code="pass"),
            "skript_intern": Script.objects.create(app=app, name="Intern", slug="intern", language=Script.PYTHON,
                                                  trigger=Script.BUTTON, code="pass"),
        }

    def _login(self, rolle):
        self.client.logout()
        if rolle != "gast":
            self.client.force_login(self.users[rolle])

    def _obj(self, key):
        # frisch laden: Rechte werden je Objekt zwischengespeichert
        if key is None:
            return None
        obj = self.objects[key]
        if isinstance(obj, policy.Statuswechsel):
            return policy.Statuswechsel(Field.objects.get(pk=obj.field.pk), obj.value, Record.objects.get(pk=obj.record.pk))
        return type(obj).objects.get(pk=obj.pk)

    def _http_eintrag(self, action, obj):
        # eigener Eintrag je Versuch, damit die Rollen sich nicht beeinflussen
        stand = obj.record if isinstance(obj, policy.Statuswechsel) else obj
        record = Record.objects.create(entity=stand.entity, data=stand.data)
        if action == policy.LOESCHEN:
            self.client.post(reverse("record_delete", args=["werk", "berichte", record.pk]))
            return not Record.objects.filter(pk=record.pk).exists()
        wert = "freigegeben" if action == policy.FREIGEBEN else "offen"
        self.client.post(reverse("record_edit", args=["werk", "berichte", record.pk]), {"status": wert})
        record.refresh_from_db()
        return record.data["status"] == wert

    def _http(self, action, key):
        """Ergebnis des echten Zugriffswegs: True (erlaubt), False (abgelehnt) oder None (kein Weg)."""
        if action == policy.TEAM_ANLEGEN:  # leerer Name: legt nichts an, zeigt nur den Hinweis
            return self._ok(self.client.post(reverse("teams"), {"name": ""}))
        if action in (policy.GERAET_ANLEGEN, policy.GERAET_VERWALTEN, policy.TAFEL_FREIGEBEN):
            return self._http_geraet(action, key)
        obj = self.objects[key]
        if isinstance(obj, policy.Statuswechsel) or isinstance(obj, Record):
            return self._http_eintrag(action, obj)
        if isinstance(obj, GroupInfo):
            url = reverse("team", args=[obj.pk])
            if action == policy.MITGLIEDER_PFLEGEN:
                response = self.client.get(url)
            else:  # unveränderte Einstellungen speichern: ändert nichts, prüft aber das Recht
                obj = self._obj(key)
                response = self.client.post(url, {"action": "settings", "name": obj.group.name,
                                                  "owner": obj.owner.username if obj.owner else "",
                                                  "deputy": obj.deputy.username if obj.deputy else ""})
                if response.status_code == 302 and "/login/" not in response["Location"]:
                    return True
            return False if response.status_code == 404 else self._ok(response)
        if action == policy.SEHEN:
            return self._ok(self.client.get(reverse("page", args=["werk", obj.slug])))
        if isinstance(obj, Entity):
            if action == policy.LESEN:
                if self.client.session.get("_auth_user_id") is None:
                    return None  # Skript-Brücke nur für Angemeldete; Gäste lesen nur über Bausteine
                response = self.client.post(reverse("script_bridge", args=["werk"]), json.dumps(
                    {"op": "table.filter", "args": {"table": obj.slug}}), content_type="application/json")
                return response.status_code == 200 if response.status_code in (200, 400) else self._ok(response)
            if action == policy.ANLEGEN:
                return self._ok(self.client.get(reverse("record_create", args=["werk", obj.slug])))
            if action == policy.AENDERN:
                record = Record.objects.create(entity=obj, data={"text": "a"})
                return self._ok(self.client.get(reverse("record_edit", args=["werk", obj.slug, record.pk])))
            if action == policy.LOESCHEN:
                record = Record.objects.create(entity=obj, data={"text": "a"})
                self.client.post(reverse("record_delete", args=["werk", obj.slug, record.pk]))
                return not Record.objects.filter(pk=record.pk).exists()
            if action == policy.EXPORTIEREN:
                return self._ok(self.client.get(reverse("entity_export", args=["werk", obj.slug])))
            if action == policy.IMPORTIEREN:
                return self._ok(self.client.get(reverse("entity_import", args=["werk", obj.slug])))
        if action == policy.BENUTZEN:
            return self._ok(self.client.get(reverse("api_docs", args=["werk"])))
        if action == policy.BEARBEITEN:
            return self._ok(self.client.get(reverse("designer_app", args=["werk"])))
        if action in (policy.EINSTUFEN, policy.SC3_EINSTUFEN):
            wanted = "SC3" if action == policy.SC3_EINSTUFEN else obj.schutzklasse
            response = self.client.post(reverse("designer_app_einstufung", args=["werk"]),
                                        {"schutzklasse": wanted, "data_owner": ""})
            if response.status_code == 403 or (response.status_code == 302 and "/login/" in response["Location"]):
                return False
            # erlaubt heißt: gespeichert; ein abgelehnter Wert führt mit Fehlermeldung zurück, ohne zu speichern
            return response.status_code == 302 and App.objects.get(pk=obj.pk).schutzklasse == wanted
        return None  # Skripte: Ausführen startet einen Kindprozess, hier nur die Policy

    def _http_geraet(self, action, key):
        if action == policy.GERAET_ANLEGEN:  # leerer Name: legt nichts an, zeigt nur den Fehler
            return self._ok(self.client.post(reverse("devices"), {"name": ""}))
        device = self.objects["geraet"]
        if action == policy.GERAET_VERWALTEN:
            return self._ok(self.client.get(reverse("device", args=[device.pk])))
        page = self.objects[key]
        DevicePage.objects.get_or_create(device=device, page=page)
        self.client.post(reverse("device_release_withdraw", args=[device.pk, page.pk]))
        return not DevicePage.objects.filter(page=page).exists()

    @staticmethod
    def _ok(response):
        if response.status_code == 200:
            return True
        if response.status_code == 403 or (response.status_code == 302 and "/login/" in response["Location"]):
            return False
        raise AssertionError(f"Unerwartete Antwort {response.status_code}")

    def test_matrix(self):
        for (action, key), allowed in ERWARTET.items():
            for rolle in ROLLEN:
                with self.subTest(rolle=rolle, aktion=action, objekt=key):
                    expected = rolle in allowed
                    self.assertEqual(policy.darf(self.users[rolle], action, self._obj(key)), expected, "policy")
                    self._login(rolle)
                    http = self._http(action, key)
                    if http is not None:
                        self.assertEqual(http, expected, "HTTP")

    def test_page_lists_follow_policy(self):
        app = self.objects["app"]
        for rolle in ROLLEN:
            with self.subTest(rolle=rolle):
                listed = set(policy.sichtbare_seiten(self.users[rolle], self._obj("app")).values_list("slug", flat=True))
                visible = {p.slug for p in app.pages.all() if policy.darf(self.users[rolle], policy.SEHEN, p)}
                self.assertEqual(listed, visible)

    def test_admin_pflegt_teams(self):
        admin = User.objects.create_superuser("verwalter", password="x")
        self.assertTrue(policy.darf(admin, policy.MITGLIEDER_PFLEGEN, self._obj("team")))
        self.assertTrue(policy.darf(admin, policy.TEAM_VERWALTEN, self._obj("team")))
        self.assertFalse(policy.darf(admin, policy.MITGLIEDER_PFLEGEN, self._obj("gruppe_idp")))
        self.assertIn(self.objects["team"], policy.pflegbare_teams(admin))

    def test_admin_stuft_auf_sc3(self):
        admin = User.objects.create_superuser("verwalter", password="x")
        self.assertTrue(policy.darf(admin, policy.EINSTUFEN, self._obj("app")))
        self.assertTrue(policy.darf(admin, policy.SC3_EINSTUFEN, self._obj("app")))

    def test_team_lists_follow_policy(self):
        for rolle in ROLLEN:
            with self.subTest(rolle=rolle):
                listed = set(policy.pflegbare_teams(self.users[rolle]).values_list("pk", flat=True))
                allowed = {info.pk for info in GroupInfo.objects.all()
                           if policy.darf(self.users[rolle], policy.MITGLIEDER_PFLEGEN, info)}
                self.assertEqual(listed, allowed)

    def test_unknown_combinations_are_errors(self):
        with self.assertRaises(ValueError):
            policy.darf(self.users["werker"], policy.LESEN, self.objects["app"])
        with self.assertRaises(ValueError):
            policy.darf(self.users["werker"], policy.LESEN)
        with self.assertRaises(ValueError):
            policy.darf(self.users["werker"], policy.LESEN, object())
        with self.assertRaises(ValueError):
            policy.darf(self.users["werker"], policy.LESEN, self.objects["team"])

    def test_flags_override_groups(self):
        kosten = self._obj("kosten")
        kosten.allow_create = kosten.allow_edit = kosten.allow_delete = False
        kosten.save()
        for action in (policy.ANLEGEN, policy.AENDERN, policy.LOESCHEN, policy.IMPORTIEREN):
            with self.subTest(aktion=action):
                self.assertFalse(policy.darf(self.users["controller"], action, self._obj("kosten")))
        self.assertTrue(policy.darf(self.users["controller"], policy.SCHREIBEN, self._obj("kosten")))
