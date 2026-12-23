"""Redis als Cache, der ausfallen darf.

Der Cache hält nur Dinge, die sich neu berechnen lassen (Ergebnisse von Abfragen, Einstellungen,
Zähler für Anmeldesperre und API-Begrenzung). Sitzungen liegen in der Datenbank. Ist Redis nicht
erreichbar, behandelt dieser Cache jeden Zugriff wie einen Fehltreffer, statt einen Fehler bis zur
Seite durchzureichen: Anmelden, Seiten und `migrate` laufen weiter, nur langsamer.

Nach einem Fehler fragt ein Prozess Redis 10 Sekunden lang gar nicht (sonst wartete jede Anfrage
erst auf den Verbindungs-Timeout) und protokolliert höchstens einmal je Pause. `/metrics` zeigt den
Zustand als ``baukasten_cache_up``.

Ausnahme sind Merker, die mit ``add`` gesetzt werden („nur einmal je Zeitraum“, Plätze für Abfragen,
Wiederholungsschutz der Alarme). Sie immer als „schon vergeben“ zu melden hieße: keine Alarme, keine
Live-Abfragen, keine Aufräumarbeiten. Während eines Ausfalls führt sie deshalb jeder Prozess für sich.

Bewusste Folge während eines Ausfalls: Anmeldesperre und API-Begrenzung zählen nicht, sie lassen
Anfragen durch, statt alle abzuweisen.
"""
import logging
import threading
import time

from django.core.cache.backends.base import DEFAULT_TIMEOUT
from django.core.cache.backends.redis import RedisCache

log = logging.getLogger(__name__)

PAUSE = 10.0  # Sekunden ohne Redis nach einem Fehler


def _fehlerklassen():
    try:
        from redis.exceptions import RedisError
    except ImportError:  # ohne redis-Paket kann dieses Backend ohnehin nicht laufen
        return (ConnectionError, TimeoutError, OSError)
    return (RedisError, ConnectionError, TimeoutError, OSError)


FEHLER = _fehlerklassen()


_pause_bis = 0.0  # je Prozess: bis wann Redis nicht gefragt wird


def _verfuegbar():
    return time.monotonic() >= _pause_bis


def _ausgefallen(exc):
    global _pause_bis
    if _verfuegbar():
        log.warning("Cache (Redis) nicht erreichbar, %.0f s ohne Cache: %s", PAUSE, exc)
    _pause_bis = time.monotonic() + PAUSE


class _LokaleMerker:
    """Ersatz für ``add`` während eines Ausfalls: Merker mit Ablaufzeit, nur in diesem Prozess."""

    def __init__(self):
        self._merker = {}  # Schlüssel -> (Wert, läuft ab)
        self._sperre = threading.Lock()

    def add(self, key, value, sekunden):
        jetzt = time.monotonic()
        with self._sperre:
            self._merker = {k: v for k, v in self._merker.items() if v[1] > jetzt}
            if key in self._merker:
                return False
            self._merker[key] = (value, float("inf") if sekunden is None else jetzt + sekunden)
            return True

    def get(self, key, default=None):
        wert, bis = self._merker.get(key, (default, 0.0))
        return wert if bis > time.monotonic() else default

    def delete(self, key):
        with self._sperre:
            return self._merker.pop(key, None) is not None

    def clear(self):
        with self._sperre:
            self._merker = {}


_lokal = _LokaleMerker()


class AusfallsichererRedisCache(RedisCache):
    def _sicher(self, name, default, *args, **kwargs):
        """Ruft Redis; bei Ausfall kommt ``default`` zurück (eine Funktion wird dann aufgerufen)."""
        if _verfuegbar():
            try:
                return getattr(super(), name)(*args, **kwargs)
            except FEHLER as exc:
                _ausgefallen(exc)
        return default() if callable(default) else default

    def _lokaler_schluessel(self, key, version):
        return self.make_key(key, version=version)

    def get(self, key, default=None, version=None):
        return self._sicher("get", lambda: _lokal.get(self._lokaler_schluessel(key, version), default),
                            key, default, version=version)

    def get_many(self, keys, version=None):
        return self._sicher("get_many", {}, keys, version=version)

    def has_key(self, key, version=None):
        return self._sicher("has_key", False, key, version=version)

    def add(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        sekunden = self.default_timeout if timeout is DEFAULT_TIMEOUT else timeout
        return self._sicher("add", lambda: _lokal.add(self._lokaler_schluessel(key, version), value, sekunden),
                            key, value, timeout, version=version)

    def set(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        _lokal.delete(self._lokaler_schluessel(key, version))
        return self._sicher("set", None, key, value, timeout, version=version)

    def set_many(self, data, timeout=DEFAULT_TIMEOUT, version=None):
        return self._sicher("set_many", list(data), data, timeout, version=version)

    def touch(self, key, timeout=DEFAULT_TIMEOUT, version=None):
        return self._sicher("touch", False, key, timeout, version=version)

    def delete(self, key, version=None):
        # Immer auch den lokalen Merker: Er kann aus einem Ausfall stammen, der inzwischen vorbei ist.
        lokal = _lokal.delete(self._lokaler_schluessel(key, version))
        return self._sicher("delete", lokal, key, version=version)

    def delete_many(self, keys, version=None):
        return self._sicher("delete_many", None, keys, version=version)

    def clear(self):
        _lokal.clear()
        return self._sicher("clear", False)

    def incr(self, key, delta=1, version=None):
        # Bei Ausfall wie ein fehlender Schlüssel (ValueError); die Aufrufer fangen das schon ab.
        if not _verfuegbar():
            raise ValueError(f"Key '{key}' not found.")
        try:
            return super().incr(key, delta, version=version)
        except FEHLER as exc:
            _ausgefallen(exc)
            raise ValueError(f"Key '{key}' not found.") from exc


def erreichbar():
    """1, wenn der Cache antwortet oder kein ausfallsicherer Redis-Cache eingestellt ist, sonst 0."""
    from django.core.cache import caches

    backend = caches["default"]
    if not isinstance(backend, AusfallsichererRedisCache):
        return 1
    try:
        backend._cache.get_client(write=False).ping()
    except FEHLER as exc:
        _ausgefallen(exc)
        return 0
    return 1
