"""Lädt Plugins und hält ihre Beiträge in Registern (siehe builder/sdk und docs/adr/0013).

Quellen, in dieser Reihenfolge:
1. die eingebauten Fähigkeiten (builder/sdk/builtin.py),
2. installierte Pakete mit Entry Point in der Gruppe „baukasten.plugins“.

Ein Plugin, das nicht lädt oder eine unpassende SDK-Version verlangt, wird übersprungen und
mit Grund unter /verwaltung/plugins/ angezeigt; der Baukasten startet trotzdem.
"""
import logging
import re
from dataclasses import dataclass, field
from importlib import metadata

from .sdk import SDK_VERSION, Plugin

log = logging.getLogger(__name__)
GROUP = "baukasten.plugins"


@dataclass
class Loaded:
    name: str
    version: str = ""
    sdk: str = ""
    source: str = ""
    description: str = ""
    error: str = ""
    provides: dict = field(default_factory=dict)
    hosts: list = field(default_factory=list)
    worker_only: bool = False

    @property
    def ok(self):
        return not self.error


LOADED = []
CHANNELS = {}
DRIVERS = {}
SINKS = {}
EMBEDS = {}


def _version_tuple(text):
    parts = [int(p) for p in re.findall(r"\d+", text)[:3]]
    return tuple(parts + [0] * (3 - len(parts)))


def sdk_compatible(spec, version=SDK_VERSION):
    """Prüft eine Angabe wie '>=1.0,<2' gegen die SDK-Version (ohne Zusatzpakete)."""
    current = _version_tuple(version)
    for part in filter(None, (p.strip() for p in str(spec or "").split(","))):
        match = re.match(r"^(>=|<=|==|!=|>|<)\s*([\d.]+)$", part)
        if not match:
            return False
        op, wanted = match.group(1), _version_tuple(match.group(2))
        ok = {">=": current >= wanted, "<=": current <= wanted, "==": current == wanted,
              "!=": current != wanted, ">": current > wanted, "<": current < wanted}[op]
        if not ok:
            return False
    return True


def _register(plugin, source):
    entry = Loaded(name=plugin.name, version=str(plugin.version), sdk=plugin.sdk, source=source,
                   description=plugin.description, hosts=list(plugin.hosts), worker_only=plugin.worker_only)
    if not sdk_compatible(plugin.sdk):
        entry.error = f"verlangt SDK {plugin.sdk}, vorhanden ist {SDK_VERSION}"
        LOADED.append(entry)
        return entry
    for channel in plugin.channels:
        if not channel.key:
            continue
        CHANNELS[channel.key] = channel
        entry.provides.setdefault("channels", []).append(channel.key)
    for driver in plugin.drivers:
        for scheme in driver.schemes:
            DRIVERS[scheme] = driver
            entry.provides.setdefault("drivers", []).append(scheme)
    for sink in plugin.sinks:
        if sink.key:
            SINKS[sink.key] = sink
            entry.provides.setdefault("sinks", []).append(sink.key)
    for embed in plugin.embeds:
        if embed.key:
            EMBEDS[embed.key] = embed
            entry.provides.setdefault("embeds", []).append(embed.key)
    LOADED.append(entry)
    return entry


def _entry_points():
    try:
        return list(metadata.entry_points(group=GROUP))
    except Exception:  # noqa: BLE001
        log.exception("Entry Points für %s nicht lesbar", GROUP)
        return []


def load(extra=()):
    """Lädt eingebaute und installierte Plugins neu. extra: zusätzliche Plugin-Objekte (Tests)."""
    LOADED.clear()
    CHANNELS.clear()
    DRIVERS.clear()
    SINKS.clear()
    EMBEDS.clear()
    from .sdk import builtin

    _register(builtin.plugin, "eingebaut")
    for ep in _entry_points():
        try:
            plugin = ep.load()
            if not isinstance(plugin, Plugin):
                raise TypeError(f"{ep.value} ist kein builder.sdk.Plugin")
            _register(plugin, f"Paket {ep.dist.name if ep.dist else ep.value}")
        except Exception as exc:  # ein kaputtes Plugin darf den Start nicht verhindern
            log.exception("Plugin %s konnte nicht geladen werden", ep.name)
            LOADED.append(Loaded(name=ep.name, source=ep.value, error=f"{type(exc).__name__}: {exc}"))
    for plugin in extra:
        _register(plugin, "Test")
    _update_block_options()
    return LOADED


def _update_block_options():
    """Die Auswahl „Anbieter“ im Baustein „Einbettung“ folgt den geladenen EmbedProvidern."""
    from .blocks import REGISTRY

    block = REGISTRY.get("embed")
    if block is None:
        return
    for spec in block.fields:
        if spec["key"] == "provider":
            spec["options"] = [[key, str(e.label or key)] for key, e in EMBEDS.items()]


def channel_choices():
    return [(key, str(ch.label or key)) for key, ch in CHANNELS.items()]
