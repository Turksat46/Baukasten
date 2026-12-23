"""Ausfallsicherheit: Redis darf ausfallen (kern/cache.py), Verweise bleiben in ihrer Tabelle."""
import socket
from unittest import mock

from django.core import cache as django_cache
from django.test import override_settings

from ..bausteine.blocks import reference_labels
from ..kern import cache as ausfall
from ..models import App, Entity, Field, Record
from .base import Base, TestCase


def _freier_port():
    """Ein Port, auf dem sicher niemand lauscht."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


TOTER_REDIS = {"default": {"BACKEND": "builder.kern.cache.AusfallsichererRedisCache",
                           "LOCATION": "redis://127.0.0.1:%d/0",
                           "OPTIONS": {"socket_connect_timeout": 0.5, "socket_timeout": 0.5}}}


class RedisAusfallTests(Base):
    def setUp(self):
        super().setUp()
        caches = {"default": dict(TOTER_REDIS["default"], LOCATION=TOTER_REDIS["default"]["LOCATION"] % _freier_port())}
        override = override_settings(CACHES=caches)
        override.enable()
        self.addCleanup(override.disable)
        # Django legt Cache-Objekte je Thread an; den alten wegwerfen, damit der tote Redis gilt
        self.addCleanup(self._cache_zuruecksetzen)
        self._cache_zuruecksetzen()
        ausfall._pause_bis = 0.0

    def _cache_zuruecksetzen(self):
        try:
            del django_cache.caches._connections.default
        except AttributeError:
            pass
        ausfall._pause_bis = 0.0
        ausfall._lokal.clear()

    def test_zugriffe_sind_fehltreffer(self):
        cache = django_cache.caches["default"]
        self.assertIsInstance(cache, ausfall.AusfallsichererRedisCache)
        self.assertEqual(cache.get("x", "standard"), "standard")
        self.assertIsNone(cache.set("x", 1))
        self.assertTrue(cache.add("x", 1))
        self.assertEqual(cache.get_many(["a", "b"]), {})
        self.assertEqual(cache.get_or_set("y", 7), 7)
        with self.assertRaises(ValueError):
            cache.incr("zaehler")
        self.assertEqual(ausfall.erreichbar(), 0)

    def test_merker_gelten_waehrend_des_ausfalls_im_prozess(self):
        cache = django_cache.caches["default"]
        self.assertTrue(cache.add("merker", "a", 60))
        self.assertFalse(cache.add("merker", "b", 60))
        self.assertEqual(cache.get("merker"), "a")
        self.assertTrue(cache.delete("merker"))
        self.assertTrue(cache.add("merker", "c", 60))
        with mock.patch.object(ausfall.time, "monotonic", return_value=ausfall.time.monotonic() + 61):
            self.assertIsNone(cache.get("merker"))
            self.assertTrue(cache.add("merker", "d", 60))
        cache.set("merker", "e")
        self.assertIsNone(cache.get("merker"))

    @override_settings(BAUKASTEN_ALERT_REPEAT_MINUTES=60)
    def test_alarm_geht_trotz_ausfall_raus_aber_nicht_doppelt(self):
        from ..anbindung import alerts, plugins

        werte = {"alert_channel": "probe", "alert_target": "ziel"}
        kanal = mock.Mock()
        with mock.patch.object(alerts.platform, "value", side_effect=lambda name: werte.get(name, "")), \
                mock.patch.dict(plugins.CHANNELS, {"probe": kanal}):
            self.assertTrue(alerts.notify_failure("Worker", "kaputt", "Einzelheiten"))
            self.assertFalse(alerts.notify_failure("Worker", "kaputt", "Einzelheiten"))
            self.assertTrue(alerts.notify_failure("Worker", "etwas anderes", ""))
        self.assertEqual(kanal.send.call_count, 2)

    @override_settings(BAUKASTEN_QUERY_PARALLEL=1, BAUKASTEN_QUERY_WAIT=0)
    def test_abfragen_laufen_und_bleiben_begrenzt(self):
        from ..anbindung import datasources

        with datasources.slot("lager", 30):
            with self.assertRaises(datasources.QueryBusy):
                with datasources.slot("lager", 30):
                    pass
        with datasources.slot("lager", 30):  # der Platz ist wieder frei
            pass

    def test_nach_fehler_wird_redis_eine_weile_nicht_gefragt(self):
        cache = django_cache.caches["default"]
        cache.get("x")
        with mock.patch("django.core.cache.backends.redis.RedisCache.get") as gefragt:
            self.assertIsNone(cache.get("x"))
        gefragt.assert_not_called()

    def test_anmelden_und_seiten_gehen_weiter(self):
        response = self.client.post("/login/", {"username": "nutzer", "password": "x"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(f"/a/{self.app.slug}/").status_code, 200)

    def test_metrik_zeigt_ausfall(self):
        from ..metrics import collect

        self.assertIn("baukasten_cache_up 0", collect())


class CacheErreichbarTests(TestCase):
    def test_ohne_redis_gilt_der_cache_als_erreichbar(self):
        self.assertEqual(ausfall.erreichbar(), 1)

    @override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
    def test_anderes_backend(self):
        self.assertEqual(ausfall.erreichbar(), 1)


class VerweisNamenTests(Base):
    def test_verweis_zeigt_nur_eintraege_der_zieltabelle(self):
        """Ein Verweis auf die ID eines Eintrags aus einer fremden App bekommt keinen fremden Namen."""
        ziel = Entity.objects.create(app=self.app, slug="orte", name="Orte")
        Field.objects.create(entity=ziel, key="name", label="Name", type=Field.TEXT)
        ort = Record.objects.create(entity=ziel, data={"name": "Halle 1"})
        verweis = Field.objects.create(entity=self.entity, key="ort", label="Ort", type=Field.REFERENCE,
                                       reference=ziel)
        fremd_app = App.objects.create(name="Fremd", slug="fremd")
        fremd_tabelle = Entity.objects.create(app=fremd_app, slug="geheim", name="Geheim")
        Field.objects.create(entity=fremd_tabelle, key="name", label="Name", type=Field.TEXT)
        geheim = Record.objects.create(entity=fremd_tabelle, data={"name": "Gehaltsliste"})

        richtig = Record(entity=self.entity, data={"ort": ort.pk})
        falsch = Record(entity=self.entity, data={"ort": geheim.pk})
        refs = reference_labels([verweis], [richtig, falsch])
        self.assertEqual(refs, {ort.pk: str(ort)})
        self.assertNotIn(geheim.pk, refs)
