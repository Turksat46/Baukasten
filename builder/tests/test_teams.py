"""Teams: Gruppen, die der Baukasten pflegt und die beim Login erhalten bleiben (Rechtekonzept §2.3)."""
from django.contrib.auth.models import Group, User
from django.test import override_settings
from django.urls import reverse

from ..models import App, AuditEntry, GroupInfo
from .base import TestCase

OIDC = dict(OIDC_GROUPS_CLAIM="groups", OIDC_DESIGNER_ROLE="baukasten-designer", OIDC_OP_TOKEN_ENDPOINT="x",
            OIDC_OP_USER_ENDPOINT="x", OIDC_RP_CLIENT_ID="x", OIDC_RP_CLIENT_SECRET="x", OIDC_RP_SIGN_ALGO="RS256",
            OIDC_OP_JWKS_ENDPOINT="x")


def team(name, owner=None, deputy=None):
    return GroupInfo.objects.create(group=Group.objects.create(name=name), origin=GroupInfo.TEAM, owner=owner,
                                    deputy=deputy)


@override_settings(**OIDC)
class LoginKeepsTeamsTests(TestCase):
    def backend(self):
        from ..kern.auth import KeycloakBackend
        return KeycloakBackend()

    def claims(self, groups):
        return {"preferred_username": "mmuster", "groups": groups}

    def test_team_bleibt_nach_update_user_erhalten(self):
        backend = self.backend()
        user = backend.create_user(self.claims(["/Labor"]))
        linie = team("Linie 3")
        user.groups.add(linie.group)
        backend.update_user(user, self.claims(["Einkauf"]))
        self.assertEqual(sorted(user.groups.values_list("name", flat=True)), ["Einkauf", "Linie 3", "Viewer"])
        backend.update_user(user, self.claims([]))
        self.assertEqual(sorted(user.groups.values_list("name", flat=True)), ["Linie 3", "Viewer"])

    def test_idp_gruppe_mit_teamnamen_bringt_niemanden_ins_team(self):
        linie = team("Linie 3")
        user = self.backend().create_user(self.claims(["/Linie 3", "Labor"]))
        self.assertFalse(user.groups.filter(pk=linie.group_id).exists())
        self.assertEqual(sorted(user.groups.values_list("name", flat=True)), ["Labor", "Viewer"])
        self.assertEqual(Group.objects.filter(name="Linie 3").count(), 1)

    def test_team_mit_namen_einer_sondergruppe_bekommt_keine_rechte(self):
        """Gibt es „Baukasten-Designer“ oder eine Standardgruppe noch nicht (frische Installation) und
        heißt ein Team so (z. B. über /admin/), darf es weder das Designer-Recht bekommen noch beim
        Login alle Personen aufnehmen."""
        Group.objects.filter(name="Viewer").delete()
        designer = team("Baukasten-Designer")
        viewer = team("Viewer")
        user = self.backend().create_user({**self.claims(["Labor"]), "roles": ["baukasten-designer"]})
        self.assertFalse(designer.group.permissions.filter(codename="design_apps").exists())
        self.assertFalse(user.groups.filter(pk__in=[designer.group_id, viewer.group_id]).exists())
        self.assertFalse(User.objects.get(pk=user.pk).has_perm("builder.design_apps"))

    def test_bestehende_gruppen_gelten_als_idp(self):
        """Ohne GroupInfo (alles von vor dieser Funktion) und mit Herkunft IdP: wie bisher ersetzt."""
        alt = Group.objects.create(name="Alt")
        idp = Group.objects.create(name="Explizit IdP")
        GroupInfo.objects.create(group=idp, origin=GroupInfo.IDP)
        backend = self.backend()
        user = backend.create_user(self.claims(["Labor"]))
        user.groups.add(alt, idp)
        backend.update_user(user, self.claims(["Labor"]))
        self.assertEqual(sorted(user.groups.values_list("name", flat=True)), ["Labor", "Viewer"])


class TeamPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("chefin", password="x", first_name="Clara")
        cls.deputy = User.objects.create_user("vertreter", password="x")
        cls.member = User.objects.create_user("werker", password="x", first_name="Willi", last_name="Werk")
        cls.other = User.objects.create_user("fremd", password="x")
        cls.designer = User.objects.create_user("designer", password="x", is_staff=True)
        cls.info = team("Linie 3", owner=cls.owner, deputy=cls.deputy)

    def url(self):
        return reverse("team", args=[self.info.pk])

    def entries(self):
        return AuditEntry.objects.filter(target_type="team", target_id=str(self.info.group_id), action="share")

    def test_owner_adds_and_removes_members_with_audit(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(self.url()), "Linie 3")
        self.client.post(self.url(), {"action": "add_member", "username": "werker"})
        self.assertTrue(self.member.groups.filter(pk=self.info.group_id).exists())
        self.assertEqual(self.client.post(self.url(), {"action": "remove_member", "user": "x"}).status_code, 302)
        self.client.post(self.url(), {"action": "remove_member", "user": self.member.pk})
        self.assertFalse(self.member.groups.filter(pk=self.info.group_id).exists())
        notes = list(self.entries().order_by("id").values_list("note", flat=True))
        self.assertEqual(notes, ["Mitglied hinzugefügt: werker", "Mitglied entfernt: werker"])
        self.assertEqual(self.entries().first().username, "chefin")

    def test_deputy_maintains_members_but_cannot_hand_over(self):
        self.client.force_login(self.deputy)
        self.client.post(self.url(), {"action": "add_member", "username": "werker"})
        self.assertTrue(self.member.groups.filter(pk=self.info.group_id).exists())
        response = self.client.post(self.url(), {"action": "settings", "name": "Linie 3", "owner": "vertreter"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.post(self.url(), {"action": "delete"}).status_code, 403)
        self.assertEqual(GroupInfo.objects.get(pk=self.info.pk).owner, self.owner)

    def test_others_and_idp_groups_are_closed(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url()).status_code, 403)
        self.assertEqual(self.client.post(self.url(), {"action": "add_member", "username": "fremd"}).status_code, 403)
        self.assertFalse(self.other.groups.filter(pk=self.info.group_id).exists())
        idp = GroupInfo.objects.create(group=Group.objects.create(name="Labor"), origin=GroupInfo.IDP, owner=self.other)
        self.assertEqual(self.client.get(reverse("team", args=[idp.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("team_people_search"), {"q": "we"}).status_code, 403)

    def test_owner_hands_over_and_audit_shows_change(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.url(), {"action": "settings", "name": "Linie 3 Nord", "owner": "werker",
                                                 "deputy": "chefin"})
        self.assertRedirects(response, self.url())  # als Vertretung weiter erreichbar
        info = GroupInfo.objects.get(pk=self.info.pk)
        self.assertEqual((info.group.name, info.owner, info.deputy), ("Linie 3 Nord", self.member, self.owner))
        entry = self.entries().get()
        self.assertEqual(entry.changes["owner"], ["chefin", "werker"])
        self.assertEqual(entry.changes["name"], ["Linie 3", "Linie 3 Nord"])

    def test_owner_and_deputy_must_differ_and_owner_is_required(self):
        self.client.force_login(self.owner)
        self.client.post(self.url(), {"action": "settings", "name": "Linie 3", "owner": "chefin", "deputy": "chefin"})
        self.client.post(self.url(), {"action": "settings", "name": "Linie 3", "owner": ""})
        info = GroupInfo.objects.get(pk=self.info.pk)
        self.assertEqual((info.owner, info.deputy), (self.owner, self.deputy))

    def test_designer_creates_team_but_not_with_existing_group_name(self):
        Group.objects.create(name="Labor")
        self.client.force_login(self.designer)
        self.client.post(reverse("teams"), {"name": "labor"})
        self.assertFalse(GroupInfo.objects.filter(group__name__iexact="labor").exists())
        response = self.client.post(reverse("teams"), {"name": "Schicht B"})
        created = GroupInfo.objects.get(group__name="Schicht B")
        self.assertRedirects(response, reverse("team", args=[created.pk]))
        self.assertEqual((created.origin, created.owner), (GroupInfo.TEAM, self.designer))
        self.assertTrue(AuditEntry.objects.filter(target_type="team", target_id=str(created.group_id),
                                                  note="Team angelegt").exists())
        for reserved in ("Baukasten-Designer", "automatisierer", "Viewer"):
            Group.objects.filter(name__iexact=reserved).delete()  # auch wenn es die Gruppe noch nicht gibt
            self.client.post(reverse("teams"), {"name": reserved})
            self.assertFalse(GroupInfo.objects.filter(group__name__iexact=reserved).exists(), reserved)
        self.client.force_login(self.owner)
        self.client.post(self.url(), {"action": "settings", "name": "Baukasten-Designer", "owner": "chefin"})
        self.assertEqual(Group.objects.get(pk=self.info.group_id).name, "Linie 3")
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(reverse("teams"), {"name": "Heimlich"}).status_code, 403)

    def test_team_in_use_cannot_be_deleted(self):
        app = App.objects.create(name="Linie", published=True)
        app.groups.add(self.info.group)
        self.client.force_login(self.owner)
        self.client.post(self.url(), {"action": "delete"})
        self.assertTrue(Group.objects.filter(pk=self.info.group_id).exists())
        app.groups.clear()
        self.assertRedirects(self.client.post(self.url(), {"action": "delete"}), reverse("teams"))
        self.assertFalse(Group.objects.filter(pk=self.info.group_id).exists())
        self.assertTrue(AuditEntry.objects.filter(target_type="team", note__startswith="Team gelöscht").exists())

    def test_team_grants_app_access_and_is_selectable(self):
        app = App.objects.create(name="Linie", published=True, created_by=self.designer)
        self.client.force_login(self.designer)
        self.assertContains(self.client.get(reverse("designer_app", args=[app.slug])), "Linie 3")
        app.groups.add(self.info.group)
        self.assertFalse(app.user_can_use(self.member))
        self.member.groups.add(self.info.group)
        self.assertTrue(App.objects.get(pk=app.pk).user_can_use(User.objects.get(pk=self.member.pk)))

    def test_people_search_and_lists(self):
        self.client.force_login(self.owner)
        results = self.client.get(reverse("team_people_search"), {"q": "willi"}).json()["results"]
        self.assertEqual([r["username"] for r in results], ["werker"])
        self.assertNotIn("email", results[0])
        self.assertContains(self.client.get(reverse("teams")), "Linie 3")
        self.assertContains(self.client.get(reverse("profile")), reverse("teams"))
