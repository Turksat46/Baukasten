"""Plugins: Lader, SDK-Versionen, Register und die einzelnen Schnittstellen."""
import sys
from pathlib import Path
from unittest import mock

from django.core.cache import cache
from django.test import override_settings

from ..anbindung import alerts, plugins
from ..sdk import NotificationChannel, Plugin
from .base import TestCase

BEISPIEL = Path(__file__).resolve().parents[2] / "plugins" / "beispiel"


def beispiel_plugin():
    sys.path.insert(0, str(BEISPIEL))
    try:
        import baukasten_beispiel
    finally:
        sys.path.remove(str(BEISPIEL))
    return baukasten_beispiel.plugin


class PluginTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(plugins.load)


class LoaderTests(PluginTestCase):
    def test_builtin_channels_are_plugins(self):
        plugins.load()
        self.assertEqual(plugins.LOADED[0].name, "baukasten")
        self.assertEqual(set(plugins.CHANNELS), {"teams", "email", "api"})

    def test_sdk_version_check(self):
        self.assertTrue(plugins.sdk_compatible(">=1.0,<2", "1.0"))
        self.assertTrue(plugins.sdk_compatible(">=1.0,<2", "1.7"))
        self.assertFalse(plugins.sdk_compatible(">=1.0,<2", "2.0"))
        self.assertFalse(plugins.sdk_compatible(">=1.3", "1.2"))
        self.assertFalse(plugins.sdk_compatible("ungültig", "1.0"))

    def test_incompatible_plugin_is_skipped_with_reason(self):
        class Neu(NotificationChannel):
            key = "neu"
        plugins.load(extra=[Plugin(name="zukunft", sdk=">=3", channels=[Neu()])])
        entry = next(p for p in plugins.LOADED if p.name == "zukunft")
        self.assertIn("verlangt SDK", entry.error)
        self.assertNotIn("neu", plugins.CHANNELS)

    def test_broken_entry_point_does_not_stop_start(self):
        broken = mock.Mock()
        broken.name, broken.value, broken.dist = "kaputt", "kaputt:plugin", None
        broken.load.side_effect = ImportError("fehlt")
        with mock.patch.object(plugins, "_entry_points", return_value=[broken]):
            plugins.load()
        entry = next(p for p in plugins.LOADED if p.name == "kaputt")
        self.assertIn("ImportError", entry.error)
        self.assertIn("teams", plugins.CHANNELS)

    def test_entry_point_plugin_is_loaded(self):
        ep = mock.Mock()
        ep.name, ep.value = "beispiel", "baukasten_beispiel:plugin"
        ep.dist.name = "baukasten-beispiel"
        ep.load.return_value = beispiel_plugin()
        with mock.patch.object(plugins, "_entry_points", return_value=[ep]):
            plugins.load()
        self.assertIn("protokoll", plugins.CHANNELS)
        entry = next(p for p in plugins.LOADED if p.name == "beispiel")
        self.assertEqual(entry.source, "Paket baukasten-beispiel")


class ChannelTests(PluginTestCase):
    @override_settings(BAUKASTEN_ALERT_CHANNEL="protokoll", BAUKASTEN_ALERT_TARGET="log",
                       BAUKASTEN_ALERT_REPEAT_MINUTES=0)
    def test_alert_goes_to_plugin_channel(self):
        plugins.load(extra=[beispiel_plugin()])
        with self.assertLogs("baukasten.beispiel", "WARNING") as logs:
            self.assertTrue(alerts.notify_failure("automation", "Lauf kaputt", "Traceback …"))
        self.assertIn("Lauf kaputt", logs.output[0])

    @override_settings(BAUKASTEN_ALERT_CHANNEL="gibtsnicht", BAUKASTEN_ALERT_TARGET="x",
                       BAUKASTEN_ALERT_REPEAT_MINUTES=0)
    def test_unknown_channel_is_ignored(self):
        plugins.load()
        self.assertFalse(alerts.notify_failure("automation", "x", "y"))

    @override_settings(BAUKASTEN_ALERT_CHANNEL="api", BAUKASTEN_ALERT_TARGET="https://alarm.example.com/hook",
                       BAUKASTEN_ALERT_AUTH_HEADER="Bearer t", BAUKASTEN_ALERT_REPEAT_MINUTES=0)
    def test_builtin_api_channel_still_posts_same_payload(self):
        plugins.load()
        with mock.patch("builder.sdk.builtin.requests.post") as post:
            self.assertTrue(alerts.notify_failure("sync", "Abgleich", "Fehler"))
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["event"], "baukasten.failure")
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer t")


class OverviewTests(PluginTestCase):
    def test_only_superusers(self):
        from django.contrib.auth.models import User

        User.objects.create_user("normal", password="x")
        self.client.login(username="normal", password="x")
        self.assertEqual(self.client.get("/verwaltung/plugins/").status_code, 403)
        User.objects.create_superuser("chef", password="x")
        self.client.login(username="chef", password="x")
        response = self.client.get("/verwaltung/plugins/")
        self.assertContains(response, "baukasten")
        self.assertContains(response, "teams")

    def test_admin_offers_plugin_channels(self):
        from django.contrib.auth.models import User

        plugins.load(extra=[beispiel_plugin()])
        User.objects.create_superuser("chef", password="x")
        self.client.login(username="chef", password="x")
        response = self.client.get("/admin/builder/platformsettings/", follow=True)
        self.assertContains(response, 'value="protokoll"')


class DriverTests(PluginTestCase):
    def test_builtin_drivers_registered(self):
        plugins.load()
        for scheme in ("sqlite", "postgresql", "postgres", "mysql", "mariadb", "mssql", "databricks"):
            self.assertIn(scheme, plugins.DRIVERS)
        # MariaDB nutzt denselben Treiber wie MySQL; pymysql ist im Image (requirements.in)
        self.assertIs(plugins.DRIVERS["mariadb"], plugins.DRIVERS["mysql"])
        import pymysql  # noqa: F401

    def test_mysql_driver_limits_query_time_on_server(self):
        """Zeitlimit auch auf dem Server, sonst läuft eine abgebrochene Abfrage dort weiter."""
        plugins.load()
        for server, expected in (("11.4.14-MariaDB-ubu2404", ("SET SESSION max_statement_time = %s", (25.0,))),
                                 ("8.4.3", ("SET SESSION max_execution_time = %s", (25000,)))):
            with self.subTest(server=server), mock.patch("pymysql.connect") as connect:
                conn = connect.return_value
                conn.get_server_info.return_value = server
                plugins.DRIVERS["mariadb"].connect("mariadb://leser:x@db:3306/werk", 25)
                cur = conn.cursor.return_value.__enter__.return_value
                cur.execute.assert_any_call("SET SESSION TRANSACTION READ ONLY")
                cur.execute.assert_any_call(*expected)

    def test_unknown_scheme_is_a_clear_error(self):
        from ..anbindung import datasources

        plugins.load()
        with self.assertRaisesMessage(datasources.QueryError, "Unbekannte Art von Datenquelle: snowflake"):
            datasources._connect("snowflake://x", 5)

    def test_plugin_driver_serves_queries_read_only(self):
        import tempfile

        from ..anbindung import datasources

        folder = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, folder)
        (folder / "teile.csv").write_text("nr;name;bestand\nA1;Schraube;120\nB7;Welle;4\n", encoding="utf-8")
        plugins.load(extra=[beispiel_plugin()])
        with self.settings(BAUKASTEN_DATASOURCES={"listen": f"csv://{folder.as_posix()}"}):
            result = datasources.run("listen", "SELECT name, bestand FROM teile WHERE nr = :nr", {"nr": "B7"})
            self.assertEqual([list(r.values()) if isinstance(r, dict) else list(r) for r in result["rows"]],
                             [["Welle", "4"]])
            with self.assertRaises(datasources.QueryError):
                datasources.run("listen", "DELETE FROM teile")
            kinds = {s["name"]: s["kind"] for s in datasources.describe_sources()}
            self.assertEqual(kinds["listen"], "CSV-Ordner (Beispiel-Plugin)")


class ConnectionTests(PluginTestCase):
    def setUp(self):
        super().setUp()
        import tempfile

        from django.contrib.auth.models import User

        from ..models import App, Connection

        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, self.folder)
        (self.folder / "teile.csv").write_text("nr,name\nA1,Schraube\n", encoding="utf-8")
        plugins.load(extra=[beispiel_plugin()])
        self.lager = App.objects.create(name="Lager", published=True)
        self.andere = App.objects.create(name="Andere", published=True)
        self.conn = Connection.objects.create(name="listen", type="csv", settings={"ordner": str(self.folder)})
        self.chef = User.objects.create_superuser("chef", password="x")

    def test_connection_is_a_datasource_for_all_apps(self):
        from ..anbindung import datasources

        self.assertIn("listen", datasources.sources(self.andere))
        rows = datasources.run("listen", "SELECT name FROM teile", app=self.lager)["rows"]
        self.assertEqual(len(rows), 1)

    def test_restricted_to_selected_apps(self):
        from ..anbindung import datasources
        from ..models import DataQuery

        self.conn.apps.add(self.lager)
        self.assertIn("listen", datasources.sources(self.lager))
        self.assertNotIn("listen", datasources.sources(self.andere))
        with self.assertRaises(datasources.QueryError):
            datasources.run("listen", "SELECT 1", app=self.andere)
        query = DataQuery.objects.create(app=self.andere, name="Teile", source="listen", sql="SELECT * FROM teile")
        with self.assertRaisesMessage(datasources.QueryError, "für diese App nicht eingerichtet"):
            datasources.run_saved(query)
        names = [s["name"] for s in datasources.describe_sources(self.andere)]
        self.assertNotIn("listen", names)

    def test_secrets_come_from_environment_and_never_show(self):
        from ..anbindung import connections

        self.conn.settings = {"ordner": str(self.folder) + "{secret:SUFFIX}"}
        self.conn.save()
        with mock.patch.dict("os.environ", {"CONNECTION_SECRET_SUFFIX": "/gibtsnicht-geheim"}):
            self.assertFalse(connections.check(self.conn))
            self.assertNotIn("geheim", self.conn.last_check_message)
        with self.assertRaisesMessage(connections.ConnectionError, "CONNECTION_SECRET_SUFFIX"):
            connections.url_of(self.conn)

    def test_check_records_result_and_metrics(self):
        from ..anbindung import connections
        from .. import metrics

        self.assertTrue(connections.check(self.conn))
        self.conn.refresh_from_db()
        self.assertTrue(self.conn.last_check_ok)
        self.assertIn('baukasten_connection_up{name="listen"} 1', metrics.collect())

    def test_worker_checks_and_alerts(self):
        from ..models import Connection
        from ..scripting import worker

        Connection.objects.create(name="kaputt", type="csv", settings={"ordner": "/gibt/es/nicht"})
        with mock.patch("builder.anbindung.alerts.notify_failure") as notify:
            worker._check_connections()
        self.assertEqual(notify.call_count, 1)
        self.assertEqual(notify.call_args.kwargs["source"], "connection")

    def test_admin_form_comes_from_driver_schema(self):
        self.client.force_login(self.chef)
        response = self.client.get(f"/admin/builder/connection/{self.conn.pk}/change/")
        self.assertContains(response, 'name="s_ordner"')
        self.assertContains(response, "Ordner mit CSV-Dateien")
        response = self.client.post(f"/admin/builder/connection/{self.conn.pk}/change/", {
            "name": "listen", "kind": "datenquelle", "type": "csv", "description": "", "active": "on",
            "s_ordner": "/neu/ordner", "schutzklasse": "SC2",
        })
        self.assertEqual(response.status_code, 302)
        self.conn.refresh_from_db()
        self.assertEqual(self.conn.settings, {"ordner": "/neu/ordner"})
        self.assertEqual(self.conn.schutzklasse, "SC2")  # setzt der Betrieb (Rechtekonzept Schritt 2)

    def test_communication_matrix_lists_hosts_without_secrets(self):
        import io

        from django.core.management import call_command

        out = io.StringIO()
        with self.settings(BAUKASTEN_DATASOURCES={"dwh": "postgresql://leser:geheim@db.example.com:5432/x"},
                           BAUKASTEN_HTTP_ALLOWED_HOSTS=["api.example.com"]):
            call_command("kommunikationsmatrix", stdout=out)
        text = out.getvalue()
        self.assertIn("| web, worker | db.example.com | 5432 | Datenquelle dwh (Umgebung) |", text)
        self.assertIn("api.example.com", text)
        self.assertNotIn("geheim", text)


class EventTests(PluginTestCase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import User

        from ..models import App, Subscription

        plugins.load()
        self.app = App.objects.create(name="Störungen", published=True)
        self.entity = self.app.entities.create(name="Meldungen")
        self.entity.fields.create(label="Titel")
        self.sub = Subscription.objects.create(app=self.app, url="https://hooks.example.com/x",
                                               events=["record.created", "record.deleted"], secret="s3cret")
        self.designer = User.objects.create_user("des", password="x", is_staff=True)

    def _deliveries(self):
        from ..models import Delivery

        return list(Delivery.objects.select_related("event"))

    def test_record_created_goes_to_outbox_with_data(self):
        self.entity.records.create(data={"titel": "Band steht"})
        (delivery,) = self._deliveries()
        self.assertEqual(delivery.event.type, "record.created")
        self.assertEqual(delivery.event.payload["record"]["data"], {"titel": "Band steht"})
        self.assertEqual(delivery.event.payload["table"], "meldungen")

    def test_not_subscribed_events_create_nothing(self):
        from ..models import Event

        record = self.entity.records.create(data={"titel": "x"})
        record.data = {"titel": "y"}
        record.save()  # record.updated ist nicht abonniert
        self.assertEqual(Event.objects.filter(type="record.updated").count(), 0)

    def test_rollback_removes_event_too(self):
        from django.db import transaction

        from ..models import Event

        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                self.entity.records.create(data={"titel": "x"})
                raise RuntimeError
        self.assertEqual(Event.objects.count(), 0)

    @override_settings(BAUKASTEN_HTTP_ALLOWED_HOSTS=["hooks.example.com"])
    def test_delivery_is_signed_and_marked_done(self):
        import hashlib
        import hmac

        from ..anbindung import events

        self.entity.records.create(data={"titel": "Band steht"})
        with mock.patch("builder.anbindung.services.requests.request") as request:
            request.return_value.status_code = 200
            self.assertEqual(events.deliver_pending(), (1, 0))
        kwargs = request.call_args.kwargs
        body = kwargs["data"]
        expected = "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
        self.assertEqual(kwargs["headers"]["X-Baukasten-Signatur"], expected)
        self.assertEqual(kwargs["headers"]["X-Baukasten-Ereignis"], "record.created")
        self.assertEqual(self._deliveries()[0].status, "zugestellt")

    def test_host_not_allowed_is_retried_then_given_up_with_alert(self):
        from datetime import timedelta

        from django.utils import timezone

        from ..anbindung import events

        self.entity.records.create(data={"titel": "x"})
        now = timezone.now()
        with mock.patch("builder.anbindung.alerts.notify_failure") as notify:
            for i in range(events.MAX_ATTEMPTS):
                events.deliver_pending(now=now + timedelta(days=i))
        delivery = self._deliveries()[0]
        self.assertEqual(delivery.status, "aufgegeben")
        self.assertIn("HttpNotAllowed", delivery.last_error)
        self.assertEqual(notify.call_count, 1)

    def test_backoff_after_first_failure(self):
        from django.utils import timezone

        from ..anbindung import events

        self.entity.records.create(data={"titel": "x"})
        now = timezone.now()
        events.deliver_pending(now=now)
        delivery = self._deliveries()[0]
        self.assertEqual(delivery.attempts, 1)
        self.assertGreater(delivery.next_attempt_at, now)
        self.assertEqual(events.deliver_pending(now=now), (0, 0))  # noch nicht wieder fällig

    def test_app_published_and_script_failed(self):
        from ..models import Event, Script, Subscription

        draft = type(self.app).objects.create(name="Neu", published=False)
        Subscription.objects.create(app=draft, url="https://hooks.example.com/y",
                                    events=["app.published", "script.failed"], secret="x")
        draft.published = True
        draft.save()
        script = Script.objects.create(app=draft, name="Rechnen", code="1/0")
        script.runs.create(trigger="button", ok=False, log="ZeroDivisionError")
        self.assertEqual(list(Event.objects.filter(app=draft).values_list("type", flat=True)),
                         ["app.published", "script.failed"])

    def test_plugin_event_sink_receives_every_event(self):
        from ..anbindung import events

        plugins.load(extra=[beispiel_plugin()])
        self.entity.records.create(data={"titel": "x"})
        self.sub.delete()
        record = self.entity.records.create(data={"titel": "y"})
        record.data = {"titel": "z"}
        record.save()
        with self.assertLogs("baukasten.beispiel", "INFO") as logs:
            events.deliver_pending()
        self.assertEqual(sum("EREIGNIS" in line for line in logs.output), 3)

    def test_designer_creates_subscription_only_for_allowed_hosts(self):
        from ..models import Subscription

        self.client.force_login(self.designer)
        url = f"/designer/{self.app.slug}/ereignisse/"
        self.client.post(url, {"url": "https://evil.example.org/x", "events": ["record.created"]})
        self.assertFalse(Subscription.objects.filter(url__contains="evil").exists())
        with self.settings(BAUKASTEN_HTTP_ALLOWED_HOSTS=["n8n.example.com"]):
            response = self.client.post(url, {"url": "https://n8n.example.com/webhook/1",
                                              "events": ["record.updated"]}, follow=True)
        sub = Subscription.objects.get(url="https://n8n.example.com/webhook/1")
        self.assertEqual(len(sub.secret), 64)
        self.assertContains(response, sub.secret)


class EventCostTests(PluginTestCase):
    def test_many_records_do_not_ask_for_subscriptions_each_time(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        from ..models import App

        plugins.load()
        app = App.objects.create(name="Viel", published=True)
        entity = app.entities.create(name="Zeilen")
        entity.records.create(data={})  # füllt den Zwischenspeicher
        with CaptureQueriesContext(connection) as ctx:
            for i in range(20):
                entity.records.create(data={"n": i})
        subscription_queries = [q for q in ctx.captured_queries if "builder_subscription" in q["sql"]]
        self.assertEqual(subscription_queries, [])


class EmbedTests(PluginTestCase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import User

        from ..models import App

        plugins.load()
        self.app = App.objects.create(name="Kennzahlen", published=True)
        self.user = User.objects.create_user("leser", password="x")

    def _render(self, **props):
        from django.contrib.sessions.backends.base import SessionBase
        from django.test import RequestFactory

        from ..bausteine.blocks import make_block, render_block

        request = RequestFactory().get(f"/a/{self.app.slug}/")
        request.user, request.session = self.user, SessionBase()
        return render_block(request, self.app, make_block("embed", **props))

    @override_settings(BAUKASTEN_EMBED_HOSTS=["app.powerbi.com"])
    def test_allowed_https_host_is_embedded_in_sandbox(self):
        html = self._render(url="https://app.powerbi.com/view?r=abc", title="Werk-KPI", height=480)
        self.assertIn('src="https://app.powerbi.com/view?r=abc"', html)
        self.assertIn("sandbox=", html)
        self.assertIn("height: 480px", html)

    @override_settings(BAUKASTEN_EMBED_HOSTS=["app.powerbi.com"])
    def test_other_hosts_and_http_are_refused(self):
        self.assertIn("EMBED_HOSTS", self._render(url="https://evil.example.org/x"))
        self.assertIn("EMBED_HOSTS", self._render(url="http://app.powerbi.com/x"))
        self.assertNotIn("<iframe", self._render(url="javascript:alert(1)"))

    def test_plugin_provider_appears_in_designer_options(self):
        from django.utils.html import format_html

        from ..bausteine.blocks import REGISTRY
        from ..sdk import EmbedProvider

        class Grafana(EmbedProvider):
            key, label = "grafana", "Grafana"

            def allowed(self, url):
                return url.startswith("https://grafana.example.com/")

            def render(self, url, props, request):
                return {"embed_html": format_html('<div class="grafana" data-src="{}"></div>', url)}

        plugins.load(extra=[Plugin(name="grafana", embeds=[Grafana()])])
        options = next(s for s in REGISTRY["embed"].fields if s["key"] == "provider")["options"]
        self.assertIn(["grafana", "Grafana"], options)
        html = self._render(provider="grafana", url="https://grafana.example.com/d/1")
        self.assertIn('class="grafana"', html)


class OidcTests(TestCase):
    def test_keycloak_default(self):
        from config.oidc import endpoints

        e = endpoints("keycloak", "https://sso.example.com/realms/firma/", {})
        self.assertEqual(e["authorization"], "https://sso.example.com/realms/firma/protocol/openid-connect/auth")
        self.assertEqual(e["jwks"], "https://sso.example.com/realms/firma/protocol/openid-connect/certs")

    def test_entra(self):
        from config.oidc import endpoints

        e = endpoints("entra", "https://login.microsoftonline.com/abc-tenant/v2.0", {})
        self.assertEqual(e["authorization"], "https://login.microsoftonline.com/abc-tenant/oauth2/v2.0/authorize")
        self.assertEqual(e["token"], "https://login.microsoftonline.com/abc-tenant/oauth2/v2.0/token")
        self.assertEqual(e["jwks"], "https://login.microsoftonline.com/abc-tenant/discovery/v2.0/keys")

    def test_generic_needs_endpoints_and_overrides_win(self):
        from config.oidc import endpoints

        with self.assertRaisesMessage(ValueError, "OIDC_AUTHORIZATION_ENDPOINT"):
            endpoints("generic", "https://idp.example.com", {})
        env = {"OIDC_AUTHORIZATION_ENDPOINT": "https://idp.example.com/a", "OIDC_TOKEN_ENDPOINT": "https://idp.example.com/t",
               "OIDC_JWKS_ENDPOINT": "https://idp.example.com/k"}
        self.assertEqual(endpoints("generic", "https://idp.example.com", env)["token"], "https://idp.example.com/t")
        e = endpoints("keycloak", "https://sso.example.com/realms/x", {"OIDC_LOGOUT_ENDPOINT": "https://sso.example.com/bye"})
        self.assertEqual(e["logout"], "https://sso.example.com/bye")
        with self.assertRaises(ValueError):
            endpoints("okta-unbekannt", "https://x", {})

    @override_settings(OIDC_GROUP_MAP="1111-aaaa=Controlling, 2222-bbbb=Lager")
    def test_entra_group_ids_become_names(self):
        from ..kern.auth import claim_names

        names = claim_names({"groups": ["1111-aaaa", "2222-bbbb", "3333-cccc"]}, "groups")
        self.assertEqual(names, {"Controlling", "Lager", "3333-cccc"})


class ScriptFunctionTests(PluginTestCase):
    def setUp(self):
        super().setUp()
        from ..models import App

        plugins.load(extra=[beispiel_plugin()])
        self.app = App.objects.create(name="Planung", published=True)

    def test_sandboxed_script_calls_plugin_function(self):
        from ..scripting.python import run

        result = run('print(plugin("kalenderwoche", "2026-11-29"))', self.app)
        self.assertTrue(result.ok, result.error)
        self.assertEqual(result.log, ["48"])

    def test_unknown_function_is_a_clear_error(self):
        from ..scripting.python import run

        result = run('plugin("gibtsnicht")', self.app)
        self.assertFalse(result.ok)
        self.assertIn("gibtsnicht", result.error)

    def test_automations_only_functions_are_refused_in_normal_scripts(self):
        from ..scripting.python import Handler
        from ..scripting.ops import OpsError
        from ..sdk import ScriptFunction

        plugins.load(extra=[Plugin(name="geheim", script_functions=[
            ScriptFunction("erp_token", lambda app: "t", automations_only=True)])])
        with self.assertRaises(OpsError):
            Handler(self.app)("plugin.call", {"name": "erp_token"})
        self.assertEqual(Handler(self.app, secrets=True)("plugin.call", {"name": "erp_token"}), "t")

    def test_plugin_gets_the_app_of_the_script(self):
        from ..scripting.python import Handler
        from ..sdk import ScriptFunction

        plugins.load(extra=[Plugin(name="x", script_functions=[ScriptFunction("wer", lambda app: app.slug)])])
        self.assertEqual(Handler(self.app)("plugin.call", {"name": "wer"}), self.app.slug)


class HookContributionTests(PluginTestCase):
    def test_blocks_and_actions_from_entry_point_are_listed(self):
        import importlib

        from .. import hooks

        for key in ("beispiel_hallo",):
            hooks.CUSTOM_BLOCKS.pop(key, None)
        hooks.ACTIONS.pop("beispiel_zaehlen", None)
        sys.modules.pop("baukasten_beispiel", None)
        sys.path.insert(0, str(BEISPIEL))
        self.addCleanup(sys.path.remove, str(BEISPIEL))
        ep = mock.Mock()
        ep.name, ep.value = "beispiel", "baukasten_beispiel:plugin"
        ep.dist.name = "baukasten-beispiel"
        ep.load.side_effect = lambda: importlib.import_module("baukasten_beispiel").plugin
        with mock.patch.object(plugins, "_entry_points", return_value=[ep]):
            plugins.load()
        entry = next(p for p in plugins.LOADED if p.name == "beispiel")
        self.assertEqual(entry.provides["blocks"], ["beispiel_hallo"])
        self.assertEqual(entry.provides["actions"], ["beispiel_zaehlen"])
        self.assertIn("kalenderwoche", entry.provides["script_functions"])


# Konformität: das eingebaute Plugin und das Beispiel-Plugin halten das SDK ein
from ..sdk.builtin import plugin as _builtin_plugin  # noqa: E402
from ..sdk.testing import PluginContract  # noqa: E402


class BuiltinPluginContract(PluginContract):
    plugin = _builtin_plugin


class BeispielPluginContract(PluginContract):
    plugin = beispiel_plugin()


class PluginNeuTests(PluginTestCase):
    """python manage.py plugin_neu: das erzeugte Plugin lädt und besteht seinen Konformitätstest."""

    def test_generated_plugin_is_valid(self):
        import importlib
        import tempfile
        import unittest

        from django.core.management import call_command

        from .. import hooks

        folder = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, folder, True)
        call_command("plugin_neu", "probe", "--ordner", folder, stdout=__import__("io").StringIO())
        root = Path(folder) / "probe"
        self.assertIn('probe = "baukasten_probe:plugin"', (root / "pyproject.toml").read_text(encoding="utf-8"))

        sys.path.insert(0, str(root))
        self.addCleanup(sys.path.remove, str(root))
        for name in ("baukasten_probe", "baukasten_probe.tests"):
            self.addCleanup(sys.modules.pop, name, None)
        self.addCleanup(hooks.CUSTOM_BLOCKS.pop, "probe_hallo", None)
        self.addCleanup(hooks.ACTIONS.pop, "probe_pruefen", None)
        module = importlib.import_module("baukasten_probe")
        self.assertEqual(module.plugin.name, "probe")
        self.assertIn("probe_hallo", hooks.CUSTOM_BLOCKS)

        tests = unittest.defaultTestLoader.loadTestsFromName("baukasten_probe.tests")
        result = unittest.TestResult()
        tests.run(result)
        self.assertEqual((result.errors, result.failures), ([], []))
        self.assertGreater(result.testsRun - len(result.skipped), 5)

    def test_refuses_bad_name_and_existing_folder(self):
        import tempfile

        from django.core.management import CommandError, call_command

        folder = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, folder, True)
        with self.assertRaises(CommandError):
            call_command("plugin_neu", "Böse-Name", "--ordner", folder)
        (Path(folder) / "da").mkdir()
        with self.assertRaises(CommandError):
            call_command("plugin_neu", "da", "--ordner", folder)
