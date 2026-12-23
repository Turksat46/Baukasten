"""Versionsstand → Textform, kanonisch: feste Reihenfolge, feste Einrückung (2 Leerzeichen), Standardwerte
weggelassen. Gleicher Stand ergibt immer denselben Text, damit Diffs nur echte Änderungen zeigen."""
import json

from .parser import APPROVAL_FLAGS, FORMAT
from .syntax import (ADDRESS_RE, ATTRIBUTE_RE, FIELD_TYPE_NAMES, KIND_NAMES, SLUG_RE, TRIGGER_NAMES, format_attribute,
                     format_list, format_word, quote)


def _name(value):
    return quote(str(value if value is not None else ""))


def _slug(value, pattern=SLUG_RE):
    value = str(value or "")
    if not pattern.match(value):
        raise ValueError(f"Kurzname „{value}“ lässt sich nicht als Text schreiben.")
    return value


def _app(meta, out):
    out.append(f"app {_name(meta.get('name'))}")
    if meta.get("icon"):
        out += format_attribute("symbol", meta["icon"], 2)
    if meta.get("description"):
        out += format_attribute("beschreibung", meta["description"], 2)
    if meta.get("kind", "app") != "app":
        out += format_attribute("art", KIND_NAMES.get(meta["kind"], meta["kind"]), 2)
    if meta.get("schutzklasse"):
        out += format_attribute("schutzklasse", meta["schutzklasse"], 2)
    if meta.get("groups"):
        out += format_attribute("gruppen", list(meta["groups"]), 2)
    if meta.get("translations"):
        out += format_attribute("übersetzungen", meta["translations"], 2)


def _field(f, position):
    parts = [_slug(f.get("key")), FIELD_TYPE_NAMES.get(f.get("type"), str(f.get("type"))), _name(f.get("label"))]
    if f.get("reference"):
        parts += ["->", _slug(f["reference"], ADDRESS_RE)]
    if f.get("choices"):
        parts.append(format_list(str(f["choices"]).split("\n")))
    if f.get("required"):
        parts.append("pflicht")
    if f.get("show_in_list") is False:
        parts.append("nicht-in-liste")
    if f.get("show_in_form") is False:
        parts.append("nicht-im-formular")
    if f.get("formula"):
        parts.append(f"formel={quote(f['formula'])}")
    if f.get("default"):
        parts.append(f"vorbelegung={quote(f['default'])}")
    if f.get("order") not in (None, position):
        parts.append(f"reihenfolge={format_word(f['order'])}")
    return "  " + " ".join(parts)


def _approval(rule):
    parts = ["    freigabe", _name(rule.get("value"))]
    if rule.get("groups"):
        parts.append(f"gruppen={format_list(rule['groups'])}")
    parts += [flag for flag, key in APPROVAL_FLAGS.items() if rule.get(key)]
    return " ".join(parts)


def _entity(e, out):
    out.append(f"tabelle {_slug(e.get('slug'))} {_name(e.get('name'))}")
    for flag, key in (("allow_create", "anlegen"), ("allow_edit", "bearbeiten"), ("allow_delete", "löschen")):
        if e.get(flag) is False:
            out += format_attribute(key, False, 2)
    if e.get("api_enabled"):
        out += format_attribute("api", True, 2)
    for relation, key in (("read_groups", "lesen"), ("write_groups", "schreiben")):
        if e.get(relation):
            out += format_attribute(key, list(e[relation]), 2)
    for position, f in enumerate(e.get("fields") or [], start=1):
        out.append(_field(f, position))
        out += [_approval(rule) for rule in f.get("approvals") or []]


def _block(block, out, ids):
    head = [str(block.get("type"))]
    if not SLUG_RE.match(head[0]):
        raise ValueError(f"Bausteintyp „{head[0]}“ lässt sich nicht als Text schreiben.")
    if "width" in block:
        head.append(format_word(block["width"]))
    if block.get("name"):
        head.append(f"name={format_word(block['name'])}")
    if "refresh" in block:
        head.append(f"aktualisieren={format_word(block['refresh'])}")
    if ids and block.get("id"):
        head.append(f"id={format_word(str(block['id']))}")
    out.append("  " + " ".join(head))
    props = block.get("props") if isinstance(block.get("props"), dict) else {}
    odd = {}
    for key, value in props.items():
        if ATTRIBUTE_RE.match(f"{key}:") and ATTRIBUTE_RE.match(f"{key}:").group(1) == key and key != "json":
            out += format_attribute(key, value, 4)
        else:
            odd[key] = value
    if odd:  # Einstellungen mit ungewöhnlichem Namen (nur aus Erweiterungen denkbar)
        out.append("    json " + json.dumps(odd, ensure_ascii=False))


def _page(p, position, out, ids):
    out.append(f"seite {_slug(p.get('slug'))} {_name(p.get('title'))}")
    if p.get("show_in_nav") is False:
        out += format_attribute("navigation", False, 2)
    if p.get("public"):
        out += format_attribute("öffentlich", True, 2)
    if p.get("display") and p.get("display") != "standard":
        out += format_attribute("darstellung", p["display"], 2)
    if p.get("groups"):
        out += format_attribute("gruppen", list(p["groups"]), 2)
    if p.get("owner_only"):
        out += format_attribute("nur-eigentümer", True, 2)
    if p.get("order") not in (None, position):
        out += format_attribute("reihenfolge", p["order"], 2)
    for block in p.get("layout") or []:
        if isinstance(block, dict):
            _block(block, out, ids)


def _script(s, out):
    out.append(f"skript {_slug(s.get('slug'))} {_name(s.get('name'))}")
    if s.get("language", "python") != "python":
        out += format_attribute("sprache", s["language"], 2)
    out += format_attribute("auslöser", TRIGGER_NAMES.get(s.get("trigger"), str(s.get("trigger"))), 2)
    for key, attr, default in (("page", "seite", None), ("entity", "tabelle", None),
                               ("interval_minutes", "intervall", 60), ("enabled", "aktiv", True),
                               ("daily_time", "uhrzeit", None), ("weekdays_only", "werktags", False),
                               ("timeout_minutes", "zeitlimit", 30)):
        if key in s and s[key] != default:
            out += format_attribute(attr, s[key], 2)
    if s.get("code"):
        out += format_attribute("code", s["code"], 2)


def _query(q, out):
    out.append(f"abfrage {_slug(q.get('slug'))} {_name(q.get('name'))}")
    for key, attr, default in (("source", "quelle", ""), ("cache_seconds", "cache", 0),
                               ("sync_entity", "sync-tabelle", None), ("key_column", "schlüsselspalte", ""),
                               ("sync_interval", "sync-intervall", 0), ("sql", "sql", "")):
        if q.get(key, default) != default:
            out += format_attribute(attr, q[key], 2)


def dump(snapshot, ids=False):
    """Gibt einen Versionsstand als Text aus. ids=True schreibt die Baustein-IDs mit (verlustfrei,
    aber unruhiger); ohne vergibt das Einspielen neue IDs."""
    out = [f"format: {snapshot.get('format') or FORMAT}"]
    if snapshot.get("baukasten_version"):
        out += format_attribute("baukasten-version", str(snapshot["baukasten_version"]), 0)
    sections = [(_app, snapshot.get("app") or {})]
    sections += [(_entity, e) for e in snapshot.get("entities") or []]
    for position, page in enumerate(snapshot.get("pages") or [], start=1):
        sections.append((lambda p, o, position=position: _page(p, position, o, ids), page))
    sections += [(_script, s) for s in snapshot.get("scripts") or []]
    sections += [(_query, q) for q in snapshot.get("queries") or []]
    for writer, item in sections:
        out.append("")
        writer(item, out)
    return "\n".join(out) + "\n"
