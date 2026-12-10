"""Konformitätstests für Plugins. In der CI des Plugin-Repositorys ausführen:

    # tests/test_konform.py im Plugin-Repository
    from builder.sdk.testing import PluginContract
    import baukasten_sap

    class SapKonform(PluginContract):
        plugin = baukasten_sap.plugin

Prüft, ob das Plugin die Schnittstellen des SDK einhält: Versionsangabe, Schlüssel, Schema der
Einstellungen, Hosts, Signaturen. Läuft mit „python manage.py test“ im Baukasten-Repository oder
mit pytest-django im Plugin-Repository.
"""
import inspect

from django.test import SimpleTestCase

from . import (SDK_VERSION, DataSourceDriver, EmbedProvider, EventSink, NotificationChannel, Plugin,
               ScriptFunction)

SCHEMA_TYPES = {"string", "integer", "boolean"}


class PluginContract(SimpleTestCase):
    """Basisklasse: ``plugin`` setzen. Ohne Plugin (die Basisklasse selbst) wird nichts geprüft."""

    plugin = None

    def setUp(self):
        if self.plugin is None:
            self.skipTest("Basisklasse: plugin nicht gesetzt")

    def test_is_plugin_with_name_version_and_sdk(self):
        from builder.anbindung.plugins import sdk_compatible

        self.assertIsInstance(self.plugin, Plugin)
        self.assertRegex(self.plugin.name, r"^[a-z][a-z0-9_-]*$")
        self.assertTrue(str(self.plugin.version))
        self.assertTrue(sdk_compatible(self.plugin.sdk), f"verlangt SDK {self.plugin.sdk}, vorhanden {SDK_VERSION}")

    def test_channels(self):
        for channel in self.plugin.channels:
            self.assertIsInstance(channel, NotificationChannel)
            self.assertRegex(channel.key, r"^[a-z][a-z0-9_]*$")
            self.assertTrue(str(channel.label))
            self.assertIsNot(type(channel).send, NotificationChannel.send, f"{channel.key}: send() fehlt")
            self.assertIsInstance(channel.hosts("https://example.com/x"), list)

    def test_drivers(self):
        for driver in self.plugin.drivers:
            self.assertIsInstance(driver, DataSourceDriver)
            self.assertTrue(driver.schemes, "schemes fehlt")
            self.assertIn(driver.paramstyle, {"qmark", "numeric", "named", "format", "pyformat"})
            self.assertIsNot(type(driver).connect, DataSourceDriver.connect, "connect() fehlt")
            for key, spec in driver.settings_schema.items():
                self.assertRegex(key, r"^[a-z][a-z0-9_]*$")
                self.assertIn(spec.get("type", "string"), SCHEMA_TYPES, f"{key}: unbekannter Typ")
                self.assertTrue(spec.get("title"), f"{key}: title fehlt")
            example = {k: "x" for k in driver.settings_schema}
            self.assertIsInstance(driver.build_url(example), str)

    def test_sinks(self):
        for sink in self.plugin.sinks:
            self.assertIsInstance(sink, EventSink)
            self.assertTrue(sink.key)
            self.assertIsNot(type(sink).handle, EventSink.handle, f"{sink.key}: handle() fehlt")

    def test_embeds(self):
        for embed in self.plugin.embeds:
            self.assertIsInstance(embed, EmbedProvider)
            self.assertTrue(embed.key)
            self.assertFalse(embed.allowed("javascript:alert(1)"), f"{embed.key} erlaubt javascript:")
            self.assertFalse(embed.allowed("http://unsicher.example.com/"), f"{embed.key} erlaubt http://")

    def test_script_functions(self):
        for func in self.plugin.script_functions:
            self.assertIsInstance(func, ScriptFunction)
            self.assertRegex(func.name, r"^[a-z][a-z0-9_]*$")
            self.assertTrue(callable(func.fn))
            params = list(inspect.signature(func.fn).parameters)
            self.assertTrue(params, f"{func.name}: erster Parameter muss die App sein")

    def test_hosts_are_plain_hostnames(self):
        for host in self.plugin.hosts:
            self.assertNotIn("/", host)
            self.assertNotIn(":", host)
