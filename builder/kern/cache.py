"""Redis als Cache, der ausfallen darf.

Der Cache hält nur Dinge, die sich neu berechnen lassen (Ergebnisse von Abfragen, Einstellungen,
Zähler für Anmeldesperre und API-Begrenzung). Sitzungen liegen in der Datenbank. Ist Redis nicht
erreichbar, behandelt dieser Cache jeden Zugriff wie einen Fehltreffer, statt einen Fehler bis zur
Seite durchzureichen: Anmelden, Seiten und `migrate` laufen weiter, nur langsamer.

Nach einem Fehler fragt ein Prozess Redis 10 Sekunden lang gar nicht (sonst wartete jede Anfrage
erst auf den Verbindungs-Timeout) und protokolliert höchstens einmal je Pause. `/metrics` zeigt den
Zustand als ``baukasten_cache_up``.

Bewusste Folge während eines Ausfalls: Anmeldesperre und API-Begrenzung zählen nicht, sie lassen
Anfragen durch, statt alle abzuweisen.
"""
import logging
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


class AusfallsichererRedisCache(RedisCache):
    def _sicher(self, name, default, *args, **kwargs):
        if not _verfuegbar():
            return default
        try:
            return getattr(super(), name)(*args, **kwargs)
        except FEHLER as exc:
            _ausgefallen(exc)
            return default

    def get(self, key, default=None, version=None):
        return self._sicher("get", default, key, default, version=version)

    def get_many(self, keys, version=None):
        return self._sicher("get_many", {}, keys, version=version)

    def has_key(self, key, version=None):
        return self._sicher("has_key", False, key, version=version)

    def add(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        return self._sicher("add", False, key, value, timeout, version=version)

    def set(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        return self._sicher("set", None, key, value, timeout, version=version)

    def set_many(self, data, timeout=DEFAULT_TIMEOUT, version=None):
        return self._sicher("set_many", list(data), data, timeout, version=version)

    def touch(self, key, timeout=DEFAULT_TIMEOUT, version=None):
        return self._sicher("touch", False, key, timeout, version=version)

    def delete(self, key, version=None):
        return self._sicher("delete", False, key, version=version)

    def delete_many(self, keys, version=None):
        return self._sicher("delete_many", None, keys, version=version)

    def clear(self):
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
