"""Plugins: Lader, SDK-Versionen, Register und die einzelnen Schnittstellen."""
import sys
from pathlib import Path
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from .. import alerts, plugins
from ..sdk import NotificationChannel, Plugin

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
        for scheme in ("sqlite", "postgresql", "postgres", "mysql", "mssql", "databricks"):
            self.assertIn(scheme, plugins.DRIVERS)

    def test_unknown_scheme_is_a_clear_error(self):
        from .. import datasources

        plugins.load()
        with self.assertRaisesMessage(datasources.QueryError, "Unbekannte Art von Datenquelle: snowflake"):
            datasources._connect("snowflake://x", 5)

    def test_plugin_driver_serves_queries_read_only(self):
        import tempfile

        from .. import datasources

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
