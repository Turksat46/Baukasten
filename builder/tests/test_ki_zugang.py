"""KI-Modelle je App: Anbieter, verschlüsselter API-Schlüssel, Modelle laden (builder/entwurf/ki_zugang.py)."""
import json
from unittest import mock

from django.contrib.auth.models import Permission, User
from django.test import override_settings
from django.urls import reverse

from ..anbindung import geheim, ki
from ..appformat import versions
from ..bausteine.blocks import designer_config, make_block
from ..models import AppKiZugang, AuditEntry
from .base import Base

# Erfundene Schlüssel mit wenig Zufall, damit Secret-Scanner sie nicht für echte halten
LANG = "test" * 4 + "1234"
ERSTER = "erster" * 3 + "abcd"
ANBIETER = {
    "litellm": {"name": "LiteLLM", "base_url": "https://litellm.example.com/v1", "max_schutzklasse": "SC2",
                "tools": True},
    "modelfarm": {"name": "Bosch Model Farm", "base_url": "", "max_schutzklasse": "SC3", "tools": False},
}


class Antwort:
    def __init__(self, data, status=200):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


@override_settings(BAUKASTEN_KI_ANBIETER=ANBIETER, BAUKASTEN_HTTP_ALLOWED_HOSTS=["litellm.example.com",
                                                                               "farm.example.com"])
class KiZugangTests(Base):
    def setUp(self):
        super().setUp()
        self.owner = User.objects.create_user("eigner", password="x", is_staff=True)
        self.app.created_by = self.owner
        self.app.save(update_fields=["created_by"])
        self.helper = User.objects.create_user("helfer", password="x")
        self.helper.user_permissions.add(Permission.objects.get(codename="design_apps"))
        self.app.editors.add(self.helper)
        self.url = reverse("designer_app", args=[self.app.slug])
        self.models_url = reverse("designer_ki_models", args=[self.app.slug])
        self.client.force_login(self.owner)

    def save(self, **data):
        return self.client.post(self.url, {"kind": "ki", "anbieter": "litellm", **data})

    def test_saves_encrypted_key_and_models(self):
        self.save(api_key=LANG, modell=["gpt-4o", "claude-sonnet"],
                  modelle_frei="gemini-2.5-pro, gpt-4o")
        zugang = AppKiZugang.objects.get(app=self.app)
        self.assertEqual(zugang.modelle, ["gpt-4o", "claude-sonnet", "gemini-2.5-pro"])
        self.assertNotIn("geheim", zugang.api_key)
        self.assertEqual(geheim.entschluesseln(zugang.api_key), LANG)
        self.assertEqual(zugang.api_key_ende, "1234")
        entry = AuditEntry.objects.filter(target_type="ki").latest("pk")
        self.assertNotIn("testtest", json.dumps(entry.changes))

    def test_key_is_never_sent_back(self):
        self.save(api_key=LANG, modell=["gpt-4o"])
        html = self.client.get(self.url).content.decode()
        self.assertIn("KI-Modelle", html)
        self.assertIn("…1234", html)
        self.assertNotIn("testtesttest", html)
        self.assertNotIn(AppKiZugang.objects.get().api_key, html)

    def test_empty_key_keeps_the_stored_one(self):
        self.save(api_key=ERSTER, modell=["gpt-4o"])
        self.save(api_key="", modell=["gpt-4o-mini"])
        zugang = AppKiZugang.objects.get()
        self.assertEqual(geheim.entschluesseln(zugang.api_key), ERSTER)
        self.assertEqual(zugang.modelle, ["gpt-4o-mini"])

    def test_rejects_bad_input(self):
        self.save(api_key="x", modell=[])
        self.save(api_key="x", modelle_frei="rm -rf /")
        self.save(api_key="x", modell=["gpt-4o"], base_url="https://boese.example.com/v1")
        self.client.post(self.url, {"kind": "ki", "anbieter": "openai-direkt", "modell": ["gpt-4o"]})
        self.assertFalse(AppKiZugang.objects.exists())

    def test_only_managers_may_change_or_load(self):
        self.client.force_login(self.helper)
        self.assertEqual(self.save(api_key="x", modell=["gpt-4o"]).status_code, 403)
        response = self.client.post(self.models_url, json.dumps({"anbieter": "litellm"}),
                                    content_type="application/json")
        self.assertEqual(response.status_code, 403)
        html = self.client.get(self.url).content.decode()
        self.assertIn("KI-Modelle", html)
        self.assertNotIn("ki-form", html)

    def test_delete(self):
        self.save(api_key="x", modell=["gpt-4o"])
        self.save(action="delete")
        self.assertFalse(AppKiZugang.objects.exists())

    def test_load_models_with_typed_or_stored_key(self):
        data = {"data": [{"id": "gpt-4o"}, {"id": "claude-sonnet"}, {"id": "gpt-4o"}], "object": "list"}
        with mock.patch("builder.anbindung.ki.http_request", return_value=Antwort(data)) as http:
            response = self.client.post(self.models_url, json.dumps({"anbieter": "litellm", "api_key": "test-neu"}),
                                        content_type="application/json")
        self.assertEqual(response.json(), {"models": ["claude-sonnet", "gpt-4o"]})
        args, kwargs = http.call_args
        self.assertEqual(args[:2], ("GET", "https://litellm.example.com/v1/models"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-neu")

        self.save(api_key="test-gespeichert", modell=["gpt-4o"])
        with mock.patch("builder.anbindung.ki.http_request", return_value=Antwort(data)) as http:
            self.client.post(self.models_url, json.dumps({"anbieter": "litellm"}), content_type="application/json")
        self.assertEqual(http.call_args[1]["headers"]["Authorization"], "Bearer test-gespeichert")

    def test_load_models_error_is_readable(self):
        with mock.patch("builder.anbindung.ki.http_request", return_value=Antwort({}, 401)):
            response = self.client.post(self.models_url, json.dumps({"anbieter": "litellm", "api_key": "falsch"}),
                                        content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Schlüssel", response.json()["error"])
        response = self.client.post(self.models_url, json.dumps({"anbieter": "modelfarm", "api_key": "x"}),
                                    content_type="application/json")
        self.assertIn("keine Adresse", response.json()["error"])

    def test_chat_uses_app_model_with_provider_rules(self):
        self.save(api_key="test-app-schluessel", modell=["gpt-4o"])
        modell = ki.waehlen(self.app, "", "SC2")
        self.assertIsInstance(modell, ki.AppModell)
        self.assertEqual(modell.description, "gpt-4o (LiteLLM)")
        self.assertTrue(ki.kann_werkzeuge(modell))
        with self.assertRaisesMessage(ki.KiError, "SC3"):
            ki.waehlen(self.app, "", "SC3")  # LiteLLM darf hier nur bis SC2
        antwort = Antwort({"choices": [{"message": {"role": "assistant", "content": "Hallo"}}], "usage": {}})
        with mock.patch("builder.anbindung.ki.http_request", return_value=antwort) as http:
            message, _usage = ki.chat(modell, [{"role": "user", "content": "Hi"}])
        self.assertEqual(message["content"], "Hallo")
        args, kwargs = http.call_args
        self.assertEqual(args[1], "https://litellm.example.com/v1/chat/completions")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-app-schluessel")
        self.assertEqual(json.loads(kwargs["data"])["model"], "gpt-4o")

    def test_unreadable_key_asks_to_enter_again(self):
        self.save(api_key="test-app-schluessel", modell=["gpt-4o"])
        with override_settings(BAUKASTEN_KI_SCHLUESSEL_KEY="ein-anderer-schluessel"):
            with self.assertRaisesMessage(ki.KiError, "neu eingeben"):
                ki.chat(ki.waehlen(self.app, "gpt-4o", "SC1"), [{"role": "user", "content": "Hi"}])
            self.assertIn("nicht lesbar", self.client.get(self.url).content.decode())

    def test_designer_offers_app_models_for_chat(self):
        self.save(api_key="x", modell=["gpt-4o", "claude-sonnet"])
        page = self.app.pages.create(title="Chat", slug="chat", layout=[make_block("chat", protection="SC1")])
        names = [m["name"] for m in designer_config(self.app, page)["ki_models"]]
        self.assertEqual(names, ["gpt-4o", "claude-sonnet"])

    def test_not_in_versions_or_copies(self):
        self.save(api_key="test-app-schluessel", modell=["gpt-4o"])
        snap = json.dumps(versions.snapshot(self.app))
        self.assertNotIn("gpt-4o", snap)
        self.assertNotIn(AppKiZugang.objects.get().api_key, snap)
        self.client.post(reverse("designer_app_clone", args=[self.app.slug]))
        self.assertEqual(AppKiZugang.objects.count(), 1)
