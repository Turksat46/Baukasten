"""Textform → Versionsstand (baukasten-app/2).

Der Parser prüft nur, was sich am Text selbst erkennen lässt (Schreibweise, Einrückung, doppelte
Kurznamen, Verweise auf Tabellen und Seiten, die im Text fehlen). Alles Inhaltliche prüft der
vorhandene Code danach wie bei einer JSON-Datei: versions.apply() bzw. ai_designer.normalize().
"""
from dataclasses import dataclass, field

from django.utils.translation import gettext as _, pgettext

from .syntax import (ADDRESS_RE, ATTRIBUTE_RE, FIELD_TYPES, KINDS, SLUG_RE, TRIGGERS, Problem, ascii_alias, literal,
                     read_value, tokens, unblock)

FORMAT = "baukasten-app/2"
MAX_CHARS = 5 * 1024 * 1024  # wie die Obergrenze für hochgeladene App-Dateien
MAX_LINES = 200_000
MAX_ERRORS = 50


class DslError(ValueError):
    """Der Text lässt sich nicht lesen. errors: Liste von (zeile, spalte, meldung)."""

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("; ".join(self.messages()))

    def messages(self):
        return [(_("Zeile %(line)s, Spalte %(col)s: %(error)s") if col else _("Zeile %(line)s: %(error)s"))
                % {"line": line, "col": col, "error": msg} for line, col, msg in self.errors]


@dataclass
class Line:
    number: int
    indent: int
    text: str  # ohne Einrückung
    children: list = field(default_factory=list)
    block: object = None  # Inhalt eines „|“-Blocks (str), wenn die Zeile mit „: |“ endet


# ---------- Zeilen zu einem Baum ----------

def _lines(source, errors):
    raw = source.split("\n")
    if len(raw) > MAX_LINES:
        raise DslError([(MAX_LINES, 0, _("Der Text hat mehr als %(n)s Zeilen.") % {"n": MAX_LINES})])
    roots, stack, i = [], [], 0
    while i < len(raw):
        number, text = i + 1, raw[i].rstrip("\r")
        i += 1
        stripped = text.lstrip(" ")
        if not stripped.strip() or stripped.startswith("#"):
            continue
        indent = len(text) - len(stripped)
        if stripped[0] == "\t" or "\t" in text[:indent]:
            errors.append((number, 1, _("Bitte mit Leerzeichen einrücken, nicht mit Tabulator.")))
            continue
        line = Line(number, indent, stripped.rstrip())
        match = ATTRIBUTE_RE.match(line.text)
        if match and line.text[match.end():].strip() in ("|", "|-"):
            content, i = _block(raw, i, indent, errors)
            line.block = unblock(content, line.text[match.end():].strip())
        while stack and stack[-1].indent >= indent:
            stack.pop()
        if stack:
            parent = stack[-1]
            if parent.children and parent.children[0].indent != indent:
                errors.append((number, indent + 1, _("Die Einrückung passt nicht zu den Zeilen darüber.")))
                continue
            parent.children.append(line)
        else:
            if indent:
                errors.append((number, indent + 1, _("Diese Zeile ist eingerückt, gehört aber zu nichts darüber.")))
                continue
            roots.append(line)
        stack.append(line)
    return roots


def _block(raw, i, indent, errors):
    """Zeilen eines „|“-Blocks ab raw[i]: alle leeren und alle tiefer als indent eingerückten Zeilen."""
    content, width = [], None
    while i < len(raw):
        text = raw[i].rstrip("\r")
        if text.strip():
            own = len(text) - len(text.lstrip(" "))
            if own <= indent:
                break
            if width is None:
                width = own
            if own < width:
                errors.append((i + 1, own + 1, _("Diese Zeile ist weniger eingerückt als die erste Zeile des Blocks.")))
                i += 1
                continue
            content.append(text[width:])
        else:
            content.append(text[width:] if width is not None and len(text) >= width else "")
        i += 1
    return content, i


# ---------- Bedeutung ----------

def _attribute(line):
    """(schlüssel, wert, roh) einer Zeile „schlüssel: wert“ oder None."""
    match = ATTRIBUTE_RE.match(line.text)
    if not match:
        return None
    key = ascii_alias(match.group(1))
    if line.block is not None:
        return key, line.block, None
    value, raw = read_value(line.text[match.end():], offset=line.indent + match.end())
    return key, value, raw


class _Attributes:
    """Einstellungen eines Elements aus der Kopfzeile (schlüssel=wert) und den Zeilen darunter."""

    def __init__(self, line, kind, allowed, errors):
        self.line, self.kind, self.allowed, self.errors = line, kind, allowed, errors
        self.values = {}  # schlüssel -> (wert, roh, zeile, spalte)

    def add(self, key, value, raw, number, col):
        key = ascii_alias(key)
        if key not in self.allowed:
            self.errors.append((number, col, _("„%(key)s“ gibt es bei %(kind)s nicht. Möglich: %(allowed)s.") % {
                "key": key, "kind": self.kind, "allowed": ", ".join(self.allowed)}))
        elif key in self.values:
            self.errors.append((number, col, _("„%(key)s“ steht doppelt.") % {"key": key}))
        else:
            self.values[key] = (value, raw, number, col)

    def get(self, key, kind, default):
        if key not in self.values:
            return default
        value, raw, number, col = self.values[key]
        if kind == "text":
            if raw is not None:
                return raw
            if isinstance(value, str):
                return value
        elif kind == "bool" and isinstance(value, bool):
            return value
        elif kind == "int" and isinstance(value, int) and not isinstance(value, bool):
            return value
        elif kind == "list" and isinstance(value, list) and all(isinstance(v, str) for v in value):
            return value
        elif kind == "slug" and isinstance(raw if raw is not None else value, str) \
                and SLUG_RE.match(raw if raw is not None else value):
            return raw if raw is not None else value
        elif kind == "json":
            return value
        elif kind == "time" and (value is None or isinstance(raw if raw is not None else value, str)):
            return None if value is None else (raw if raw is not None else value)
        elif isinstance(kind, dict):
            name = raw if raw is not None else value
            if isinstance(name, str) and ascii_alias(name) in kind:
                return kind[ascii_alias(name)]
            self.errors.append((number, col, _("„%(key)s: %(name)s“ gibt es nicht. Möglich: %(allowed)s.") % {
                "key": key, "name": name, "allowed": ", ".join(kind)}))
            return default
        hint = {"text": _("ein Text"), "bool": _("ja oder nein"), "int": _("eine ganze Zahl"),
                "list": _("eine Liste [a, b]"), "slug": _("ein Kurzname (Buchstaben, Ziffern, - und _)"),
                "time": _("eine Uhrzeit HH:MM")}[kind]
        self.errors.append((number, col, _("„%(key)s“ erwartet %(hint)s.") % {"key": key, "hint": hint}))
        return default


def _header(line, keyword, errors):
    """Kopfzeile ohne Schlüsselwort in Tokens zerlegen."""
    return tokens(line.text[len(keyword):], offset=line.indent + len(keyword))


def _split(parts, attrs, line):
    """Positionsangaben und schlüssel=wert trennen; schlüssel=wert landet in attrs."""
    positional = []
    for kind, value, col, raw in parts:
        if kind == "pair":
            attrs.add(value[0], value[1], raw, line.number, col)
        else:
            positional.append((kind, value, col, raw))
    return positional


def _name(token):
    kind, value, col, raw = token
    if kind == "string":
        return value
    if kind == "word":
        return raw
    raise Problem(_("Hier wird ein Name erwartet (in Anführungszeichen, wenn er Leerzeichen enthält)."), col)


def _slug(token, what):
    kind, value, col, raw = token
    if kind != "word" or not SLUG_RE.match(raw):
        raise Problem(_("Hier steht der Kurzname %(what)s (nur Buchstaben a–z, Ziffern, - und _).") % {"what": what}, col)
    return raw


def _too_many(rest):
    if rest:
        raise Problem(_("Damit kann ich an dieser Stelle nichts anfangen."), rest[0][2])


def _children(line, attrs, errors, other=None):
    """Kindzeilen: „schlüssel: wert“ in attrs, alles andere an other(line) (oder Fehler)."""
    for child in line.children:
        try:
            attribute = _attribute(child)
            if attribute and child.children:
                nested = child.children[0]
                errors.append((nested.number, nested.indent + 1, _(
                    "Unter „schlüssel: wert“ darf nichts eingerückt stehen (mehrzeilig: „schlüssel: |“).")))
            if attribute:
                attrs.add(*attribute, child.number, child.indent + 1)
            elif other:
                other(child)
            else:
                raise Problem(_("Hier wird „schlüssel: wert“ erwartet."), child.indent + 1)
        except Problem as exc:
            errors.append((child.number, exc.col, exc.message))


APP_KEYS = ("symbol", "beschreibung", "art", "schutzklasse", "gruppen", "übersetzungen")
SCHUTZKLASSEN = {"SC1": "SC1", "SC2": "SC2", "SC3": "SC3", "sc1": "SC1", "sc2": "SC2", "sc3": "SC3"}
TABLE_KEYS = ("anlegen", "bearbeiten", "löschen", "api", "lesen", "schreiben")
FIELD_KEYS = ("formel", "vorbelegung", "reihenfolge")
FIELD_FLAGS = {"pflicht": ("required", True), "nicht-in-liste": ("show_in_list", False),
               "nicht-im-formular": ("show_in_form", False)}
APPROVAL_FLAGS = {"vier-augen": "four_eyes", "sperre": "lock"}
PAGE_KEYS = ("navigation", "öffentlich", "darstellung", "gruppen", "nur-eigentümer", "reihenfolge")
BLOCK_KEYS = ("name", "aktualisieren", "id")
SCRIPT_KEYS = ("sprache", "auslöser", "seite", "tabelle", "intervall", "aktiv", "uhrzeit", "werktags", "zeitlimit",
               "code")
QUERY_KEYS = ("quelle", "sql", "cache", "sync-tabelle", "schlüsselspalte", "sync-intervall")
TOP_KEYS = ("format", "baukasten-version")
LANGUAGES = {"python": "python", "javascript": "javascript"}


class _Parser:
    def __init__(self):
        self.errors = []
        self.result = {"format": FORMAT}
        self.app = None
        self.entities, self.pages, self.scripts, self.queries = [], [], [], []
        self.seen = {"tabelle": {}, "seite": {}, "skript": {}, "abfrage": {}}
        self.checks = []  # (zeile, spalte, art, ziel) – Verweise, erst am Ende prüfbar

    def problem(self, line, exc):
        self.errors.append((line.number, exc.col, exc.message))

    def run(self, roots):
        top = _Attributes(None, pgettext("Textform", "der Datei"), TOP_KEYS, self.errors)
        for line in roots:
            try:
                attribute = _attribute(line)
                if attribute:
                    top.add(*attribute, line.number, 1)
                    if line.children:
                        raise Problem(_("Unter „schlüssel: wert“ darf nichts eingerückt stehen."), 0)
                    continue
                keyword = ascii_alias(line.text.split(None, 1)[0])
                handler = {"app": self.app_line, "tabelle": self.table, "seite": self.page, "skript": self.script,
                           "abfrage": self.query}.get(keyword)
                if not handler:
                    raise Problem(_("Unbekanntes Schlüsselwort „%(keyword)s“. Möglich: app, tabelle, seite, skript, "
                                    "abfrage, format:, baukasten-version:.") % {"keyword": keyword}, 1)
                handler(line, line.text.split(None, 1)[0])
            except Problem as exc:
                self.problem(line, exc)
        fmt = top.get("format", "text", FORMAT)
        if fmt != FORMAT:
            number, col = top.values["format"][2:]
            self.errors.append((number, col, _("Die Textform gibt es für das Format %(format)s, nicht für „%(other)s“.") % {
                "format": FORMAT, "other": fmt}))
        if "baukasten-version" in top.values:
            self.result["baukasten_version"] = top.get("baukasten-version", "text", "")
        if self.app is None:
            self.errors.append((1, 0, _("Es fehlt die Zeile „app \"Name\"“.")))
        self.result.update({"app": self.app or {}, "entities": self.entities, "pages": self.pages,
                            "scripts": self.scripts, "queries": self.queries})
        self.check_references()
        return self.result

    def check_references(self):
        tables, pages = self.seen["tabelle"], self.seen["seite"]
        for number, col, kind, target in self.checks:
            if kind == "tabelle" and ":" in target:
                continue  # Tabelle einer anderen App: Ob sie freigegeben ist, prüft das Einspielen
            known = tables if kind == "tabelle" else pages
            if target not in known:
                text = (_("Eine Tabelle „%(name)s“ gibt es im Text nicht. Vorhanden: %(known)s.") if kind == "tabelle"
                        else _("Eine Seite „%(name)s“ gibt es im Text nicht. Vorhanden: %(known)s."))
                self.errors.append((number, col, text % {"name": target, "known": ", ".join(known) or _("keine")}))

    def unique(self, kind, slug, line, col):
        if slug in self.seen[kind]:
            raise Problem(_("Den Kurznamen „%(slug)s“ gibt es schon (%(kind)s in Zeile %(line)s).") % {
                "slug": slug, "kind": kind, "line": self.seen[kind][slug]}, col)
        self.seen[kind][slug] = line.number

    # --- app ---
    def app_line(self, line, keyword):
        if self.app is not None:
            raise Problem(_("Die Zeile „app“ darf es nur einmal geben."), 1)
        attrs = _Attributes(line, "app", APP_KEYS, self.errors)
        positional = _split(_header(line, keyword, self.errors), attrs, line)
        if not positional:
            raise Problem(_("Nach „app“ steht der Name der App, z. B. app \"Urlaubsanträge\"."), len(keyword) + 1)
        name = _name(positional[0])
        _too_many(positional[1:])
        _children(line, attrs, self.errors)
        translations = attrs.get("übersetzungen", "json", {})
        if not isinstance(translations, dict):
            self.errors.append((line.number, 0, _("„übersetzungen“ erwartet json {...}.")))
            translations = {}
        self.app = {"name": name, "description": attrs.get("beschreibung", "text", ""),
                    "icon": attrs.get("symbol", "text", ""), "translations": translations,
                    "kind": attrs.get("art", KINDS, "app")}
        if "schutzklasse" in attrs.values:  # fehlt in älteren Texten; dann gilt beim Import SC1
            self.app["schutzklasse"] = attrs.get("schutzklasse", SCHUTZKLASSEN, "SC1")
        if "gruppen" in attrs.values:
            self.app["groups"] = attrs.get("gruppen", "list", [])

    # --- tabelle ---
    def table(self, line, keyword):
        attrs = _Attributes(line, "tabelle", TABLE_KEYS, self.errors)
        positional = _split(_header(line, keyword, self.errors), attrs, line)
        if not positional:
            raise Problem(_("Nach „tabelle“ stehen Kurzname und Name, z. B. tabelle antraege \"Anträge\"."),
                          len(keyword) + 1)
        slug = _slug(positional[0], pgettext("Textform", "der Tabelle"))
        name = _name(positional[1]) if len(positional) > 1 else slug
        _too_many(positional[2:])
        self.unique("tabelle", slug, line, positional[0][2])
        fields, keys = [], {}
        _children(line, attrs, self.errors, lambda child: fields.append(self.field(child, len(fields) + 1, keys)))
        self.entities.append({
            "slug": slug, "name": name, "allow_create": attrs.get("anlegen", "bool", True),
            "allow_edit": attrs.get("bearbeiten", "bool", True), "allow_delete": attrs.get("löschen", "bool", True),
            "api_enabled": attrs.get("api", "bool", False), "read_groups": attrs.get("lesen", "list", []),
            "write_groups": attrs.get("schreiben", "list", []), "fields": fields,
        })

    def field(self, line, position, keys):
        attrs = _Attributes(line, pgettext("Textform", "einem Feld"), FIELD_KEYS, self.errors)
        positional = _split(tokens(line.text, offset=line.indent), attrs, line)
        key = _slug(positional[0], pgettext("Textform", "des Felds"))
        if key in keys:
            raise Problem(_("Das Feld „%(key)s“ gibt es in dieser Tabelle schon (Zeile %(line)s).") % {
                "key": key, "line": keys[key]}, line.indent + 1)
        keys[key] = line.number
        if len(positional) < 2 or positional[1][0] != "word":
            raise Problem(_("Nach dem Feld „%(key)s“ steht der Typ: %(types)s.") % {"key": key, "types": ", ".join(FIELD_TYPES)},
                          positional[1][2] if len(positional) > 1 else 0)
        type_name = positional[1][3]
        if type_name not in FIELD_TYPES and type_name not in FIELD_TYPES.values():
            raise Problem(_("Den Feldtyp „%(type)s“ gibt es nicht. Möglich: %(types)s.") % {
                "type": type_name, "types": ", ".join(FIELD_TYPES)}, positional[1][2])
        item = {"key": key, "label": key, "type": FIELD_TYPES.get(type_name, type_name), "required": False,
                "choices": "", "reference": None, "show_in_list": True, "show_in_form": True, "formula": "",
                "default": "", "order": position}
        rest, label = positional[2:], None
        for index, (kind, value, col, raw) in enumerate(rest):
            if kind == "arrow":
                continue
            after_arrow = index > 0 and rest[index - 1][0] == "arrow"
            if label is None and not after_arrow and (kind == "string" or (kind == "word" and index == 0
                                                                            and raw not in FIELD_FLAGS)):
                label = item["label"] = _name((kind, value, col, raw))
                continue
            if kind == "list":
                item["choices"] = "\n".join(value)
            elif kind == "word" and raw in FIELD_FLAGS:
                flag, setting = FIELD_FLAGS[raw]
                item[flag] = setting
            elif kind == "word" and after_arrow:
                if not ADDRESS_RE.match(raw):
                    raise Problem(_("Nach „->“ steht der Kurzname der Zieltabelle (bei einer anderen App "
                                    "app:tabelle)."), col)
                item["reference"] = raw
                self.checks.append((line.number, col, "tabelle", raw))
            else:
                raise Problem(_("„%(text)s“ verstehe ich hier nicht. Möglich: Bezeichnung, -> zieltabelle, [Auswahl, …], "
                                "%(flags)s, formel=…, vorbelegung=…, reihenfolge=….") % {
                    "text": raw if raw is not None else value, "flags": ", ".join(FIELD_FLAGS)}, col)
        arrows = [t for t in rest if t[0] == "arrow"]
        if arrows and not item["reference"]:
            raise Problem(_("Nach „->“ fehlt der Kurzname der Zieltabelle."), arrows[0][2])
        item["formula"] = attrs.get("formel", "text", "")
        item["default"] = attrs.get("vorbelegung", "text", "")
        item["order"] = attrs.get("reihenfolge", "int", position)
        rules = []
        for child in line.children:
            try:
                rules.append(self.approval(child, rules))
            except Problem as exc:
                self.errors.append((child.number, exc.col, exc.message))
        if rules:
            item["approvals"] = rules
        return item

    def approval(self, line, rules):
        """freigabe "Freigegeben" gruppen=[Qualität] vier-augen sperre"""
        parts = tokens(line.text, offset=line.indent)
        if parts[0][0] != "word" or parts[0][3] != "freigabe":
            raise Problem(_("Unter einem Feld stehen nur Freigabe-Regeln: freigabe \"Wert\" gruppen=[…] vier-augen "
                            "sperre. Eine Formel gehört als formel=\"…\" in die Zeile des Felds."), line.indent + 1)
        if line.children:
            raise Problem(_("Unter einer Freigabe-Regel darf nichts eingerückt stehen."), line.indent + 1)
        attrs = _Attributes(line, pgettext("Textform", "einer Freigabe-Regel"), ("gruppen",), self.errors)
        positional = _split(parts[1:], attrs, line)
        if not positional:
            raise Problem(_("Nach „freigabe“ steht der geschützte Auswahlwert in Anführungszeichen."),
                          line.indent + 1)
        rule = {"value": _name(positional[0]), "groups": sorted(set(attrs.get("gruppen", "list", []))),
                "four_eyes": False, "lock": False}
        if any(r["value"] == rule["value"] for r in rules):
            raise Problem(_("Für „%(value)s“ gibt es schon eine Freigabe-Regel.") % {"value": rule["value"]},
                          positional[0][2])
        for kind, _value, col, raw in positional[1:]:
            if kind != "word" or raw not in APPROVAL_FLAGS:
                raise Problem(_("Das verstehe ich hier nicht. Möglich: gruppen=[…], %(flags)s.") % {
                    "flags": ", ".join(APPROVAL_FLAGS)}, col)
            rule[APPROVAL_FLAGS[raw]] = True
        return rule

    # --- seite ---
    def page(self, line, keyword):
        attrs = _Attributes(line, "seite", PAGE_KEYS, self.errors)
        positional = _split(_header(line, keyword, self.errors), attrs, line)
        if not positional:
            raise Problem(_("Nach „seite“ stehen Kurzname und Titel, z. B. seite start \"Start\"."), len(keyword) + 1)
        slug = _slug(positional[0], pgettext("Textform", "der Seite"))
        title = _name(positional[1]) if len(positional) > 1 else slug
        _too_many(positional[2:])
        self.unique("seite", slug, line, positional[0][2])
        layout = []
        _children(line, attrs, self.errors, lambda child: layout.append(self.block(child)))
        self.pages.append({"slug": slug, "title": title, "show_in_nav": attrs.get("navigation", "bool", True),
                           "public": attrs.get("öffentlich", "bool", False),
                           "display": attrs.get("darstellung", {"standard": "standard", "shopfloor": "shopfloor"}, "standard"),
                           "order": attrs.get("reihenfolge", "int", len(self.pages) + 1), "layout": layout,
                           "groups": attrs.get("gruppen", "list", []),
                           "owner_only": attrs.get("nur-eigentümer", "bool", False)})

    def block(self, line):
        parts = tokens(line.text, offset=line.indent)
        kind, value, col, raw = parts[0]
        if kind != "word":
            raise Problem(_("Hier steht der Typ eines Bausteins, z. B. heading, table, form, stat."), col)
        block = {"type": raw}
        attrs = _Attributes(line, pgettext("Textform", "einem Baustein (in der Kopfzeile)"), BLOCK_KEYS, self.errors)
        positional = _split(parts[1:], attrs, line)
        if positional:
            kind, value, col, raw = positional[0]
            value = literal(raw) if kind == "word" else value
            if kind != "word" or not isinstance(value, int) or isinstance(value, bool):
                raise Problem(_("Nach dem Baustein steht höchstens die Breite (3, 4, 6, 8 oder 12)."), col)
            block["width"] = value
            _too_many(positional[1:])
        if "id" in attrs.values:
            block = {"id": attrs.get("id", "text", ""), **block}
        if "name" in attrs.values:
            block["name"] = attrs.get("name", "text", "")
        if "aktualisieren" in attrs.values:
            block["refresh"] = attrs.get("aktualisieren", "int", 0)
        props = {}
        for child in line.children:
            try:
                attribute = _attribute(child)
                if not attribute and child.text.startswith("json "):
                    extra = read_value(child.text, offset=child.indent)[0]
                    if not isinstance(extra, dict):
                        raise Problem(_("Nach „json“ steht hier ein Objekt {…} mit weiteren Einstellungen."),
                                      child.indent + 1)
                    props.update(extra)
                    continue
                if not attribute:
                    raise Problem(_("Unter einem Baustein stehen seine Einstellungen als „schlüssel: wert“."),
                                  child.indent + 1)
                key, value, _raw = attribute
                if key in props:
                    raise Problem(_("„%(key)s“ steht doppelt.") % {"key": key}, child.indent + 1)
                if child.children:
                    raise Problem(_("Unter einer Einstellung darf nichts eingerückt stehen (mehrzeilig: „schlüssel: |“)."),
                                  child.children[0].indent + 1)
                props[key] = value
            except Problem as exc:
                self.problem(child, exc)
        block["props"] = props
        return block

    # --- skript ---
    def script(self, line, keyword):
        attrs = _Attributes(line, "skript", SCRIPT_KEYS, self.errors)
        positional = _split(_header(line, keyword, self.errors), attrs, line)
        if not positional:
            raise Problem(_("Nach „skript“ stehen Kurzname und Name, z. B. skript erinnerung \"Erinnerung\"."),
                          len(keyword) + 1)
        slug = _slug(positional[0], pgettext("Textform", "des Skripts"))
        name = _name(positional[1]) if len(positional) > 1 else slug
        _too_many(positional[2:])
        self.unique("skript", slug, line, positional[0][2])
        _children(line, attrs, self.errors)
        page, entity = attrs.get("seite", "slug", None), attrs.get("tabelle", "slug", None)
        for kind, target in (("seite", page), ("tabelle", entity)):
            if target:
                self.checks.append((attrs.values[kind][2], attrs.values[kind][3], kind, target))
        self.scripts.append({
            "slug": slug, "name": name, "language": attrs.get("sprache", LANGUAGES, "python"),
            "trigger": attrs.get("auslöser", TRIGGERS, "page"), "page": page, "entity": entity,
            "interval_minutes": attrs.get("intervall", "int", 60), "enabled": attrs.get("aktiv", "bool", True),
            "code": attrs.get("code", "text", ""), "daily_time": attrs.get("uhrzeit", "time", None),
            "weekdays_only": attrs.get("werktags", "bool", False),
            "timeout_minutes": attrs.get("zeitlimit", "int", 30),
        })

    # --- abfrage ---
    def query(self, line, keyword):
        attrs = _Attributes(line, "abfrage", QUERY_KEYS, self.errors)
        positional = _split(_header(line, keyword, self.errors), attrs, line)
        if not positional:
            raise Problem(_("Nach „abfrage“ stehen Kurzname und Name, z. B. abfrage lager \"Lagerbestand\"."),
                          len(keyword) + 1)
        slug = _slug(positional[0], pgettext("Textform", "der Abfrage"))
        name = _name(positional[1]) if len(positional) > 1 else slug
        _too_many(positional[2:])
        self.unique("abfrage", slug, line, positional[0][2])
        _children(line, attrs, self.errors)
        sync = attrs.get("sync-tabelle", "slug", None)
        if sync:
            self.checks.append((attrs.values["sync-tabelle"][2], attrs.values["sync-tabelle"][3], "tabelle", sync))
        self.queries.append({
            "slug": slug, "name": name, "source": attrs.get("quelle", "text", ""), "sql": attrs.get("sql", "text", ""),
            "cache_seconds": attrs.get("cache", "int", 0), "sync_entity": sync,
            "key_column": attrs.get("schlüsselspalte", "text", ""), "sync_interval": attrs.get("sync-intervall", "int", 0),
        })


def parse(source):
    """Liest die Textform und gibt einen Versionsstand (dict im Format baukasten-app/2) zurück.

    Wirft DslError mit allen gefundenen Fehlern (Zeile, Spalte, Meldung)."""
    if not isinstance(source, str):
        raise DslError([(1, 0, _("Erwartet wird Text."))])
    if len(source) > MAX_CHARS:
        raise DslError([(1, 0, _("Der Text ist zu lang (höchstens %(mb)s MB).") % {"mb": MAX_CHARS // (1024 * 1024)})])
    source = source.lstrip("﻿")
    errors = []
    try:
        roots = _lines(source, errors)
        parser = _Parser()
        parser.errors = errors
        result = parser.run(roots)
    except RecursionError:
        raise DslError([(1, 0, _("Der Text ist zu tief verschachtelt."))]) from None
    if errors:
        errors.sort(key=lambda e: (e[0], e[1]))
        raise DslError(errors[:MAX_ERRORS])
    return result
