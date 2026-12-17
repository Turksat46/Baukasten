"""Mitbearbeiter einladen: Personensuche für die Auswahlliste (builder/entwurf/personen.py)."""

from django.contrib.auth.models import Group, Permission, User
from django.urls import reverse

from ..models import App
from .base import Base


class PersonSearchTests(Base):
    def setUp(self):
        super().setUp()
        self.owner = User.objects.create_user("eigner", password="x", is_staff=True)
        self.app.created_by = self.owner
        self.app.save(update_fields=["created_by"])
        designer_perm = Permission.objects.get(codename="design_apps")
        self.designers = Group.objects.create(name="Designer-Test")
        self.designers.permissions.add(designer_perm)
        self.anna = User.objects.create_user("amueller", password="x", first_name="Anna", last_name="Müller",
                                             email="anna.mueller@firma.example")
        self.anna.groups.add(self.designers)
        self.ben = User.objects.create_user("bschmidt", password="x", first_name="Ben", last_name="Schmidt",
                                            email="ben@firma.example")
        self.ben.user_permissions.add(designer_perm)
        User.objects.create_user("amaier", password="x", first_name="Anton", last_name="Maier")  # kein Designer
        User.objects.create_user("aweg", password="x", first_name="Anke", is_staff=True, is_active=False)
        self.url = reverse("designer_people_search", args=[self.app.slug])

    def search(self, text, who=None):
        self.client.force_login(who or self.owner)
        return self.client.get(self.url, {"q": text})

    def names(self, response):
        self.assertEqual(response.status_code, 200)
        return [r["username"] for r in response.json()["results"]]

    def test_finds_by_name_username_and_email(self):
        self.assertEqual(self.names(self.search("müll")), ["amueller"])
        self.assertEqual(self.names(self.search("bschm")), ["bschmidt"])
        self.assertEqual(self.names(self.search("anna.mueller@")), ["amueller"])
        self.assertEqual(self.names(self.search("anna mül")), ["amueller"])   # jedes Wort muss passen
        self.assertEqual(self.names(self.search("anna schmidt")), [])
        first = self.search("anna").json()["results"][0]
        self.assertEqual(first, {"username": "amueller", "name": "Anna Müller", "email": "anna.mueller@firma.example"})

    def test_only_people_who_can_be_invited(self):
        found = self.names(self.search("a"))           # zu kurz
        self.assertEqual(found, [])
        found = self.names(self.search("firma"))
        self.assertEqual(sorted(found), ["amueller", "bschmidt"])
        self.assertNotIn("amaier", self.names(self.search("anton")))   # ohne Designer-Recht
        self.assertEqual(self.names(self.search("anke")), [])           # deaktiviert
        self.assertEqual(self.names(self.search("eigner")), [])         # schon Eigentümerin
        self.app.editors.add(self.anna)
        self.assertEqual(self.names(self.search("anna")), [])           # schon Mitbearbeiterin

    def test_automation_needs_automator(self):
        auto = App.objects.create(name="Nachtlauf", kind=App.AUTOMATION, created_by=self.owner)
        self.owner.is_superuser = True
        self.owner.save()
        url = reverse("designer_people_search", args=[auto.slug])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(url, {"q": "anna"}).json()["results"], [])
        self.anna.user_permissions.add(Permission.objects.get(codename="automate_apps"))
        self.assertEqual([r["username"] for r in self.client.get(url, {"q": "anna"}).json()["results"]], ["amueller"])

    def test_no_list_for_people_who_cannot_manage(self):
        self.assertEqual(self.search("anna", who=self.user).status_code, 403)       # kein Designer
        self.assertEqual(self.search("anna", who=self.designer).status_code, 403)   # Designer, nicht Eigentümer
        self.app.editors.add(self.ben)
        self.assertEqual(self.search("anna", who=self.ben).status_code, 403)        # Mitbearbeiter darf nicht einladen
        self.client.logout()
        self.assertNotEqual(self.client.get(self.url, {"q": "anna"}).status_code, 200)

    def test_result_count_is_limited(self):
        for i in range(15):
            User.objects.create_user(f"team{i:02}", password="x", first_name="Team", is_staff=True)
        self.assertEqual(len(self.names(self.search("team"))), 10)

    def test_designer_page_shows_picker_and_free_text_still_works(self):
        self.client.force_login(self.owner)
        page = self.client.get(reverse("designer_app", args=[self.app.slug]))
        self.assertContains(page, 'data-person-search="%s"' % self.url)
        self.assertContains(page, 'name="username"')
        self.assertContains(page, "personenwahl.js")
        self.client.post(reverse("designer_app", args=[self.app.slug]),
                         {"kind": "share", "action": "add_user", "username": "bschmidt"})
        self.assertIn(self.ben, self.app.editors.all())

    def test_login_hint_only_with_oidc(self):
        self.client.force_login(self.owner)
        hint = "erscheint erst nach der ersten Anmeldung"
        self.assertNotContains(self.client.get(reverse("designer_app", args=[self.app.slug])), hint)
        with self.settings(OIDC_ENABLED=True):
            self.assertContains(self.client.get(reverse("designer_app", args=[self.app.slug])), hint)
