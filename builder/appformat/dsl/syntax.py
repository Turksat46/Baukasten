"""Gemeinsame Teile von Parser und Printer: Schlüsselwörter, Werte, mehrzeilige Texte.

Werte in der Textform:

    "Text mit Leerzeichen"   Zeichenkette (Schreibweise wie in JSON, also auch \\n, \\")
    Text ohne Anführung      Zeichenkette, bis zum Zeilenende (nach „schlüssel:“) bzw. bis zum
                             nächsten Leerzeichen (in einer Kopfzeile nach „schlüssel=“)
    ja / nein                Wahrheitswert
    null                     kein Wert
    12, -3, 2.5              Zahl
    [a, b, "c, d"]           Liste von Zeichenketten
    json {...} / json [...]  beliebiger JSON-Wert (nur für seltene Fälle, z. B. Übersetzungen)
    |  bzw.  |-              mehrzeiliger Text in den folgenden, tiefer eingerückten Zeilen;
                             „|“ endet mit genau einem Zeilenumbruch, „|-“ ohne
"""
import json
import re

from django.utils.translation import gettext as _

FORMAT_LINE = "format"

# Feldtypen: deutsch in der Textform, intern englisch (Field.TYPES). Beides wird gelesen.
FIELD_TYPES = {
    "text": "text", "langtext": "longtext", "html": "html", "zahl": "number", "kommazahl": "decimal",
    "datum": "date", "janein": "bool", "auswahl": "choice", "email": "email", "link": "url",
    "verweis": "reference", "foto": "photo", "person": "person", "checkliste": "checklist",
}
FIELD_TYPE_NAMES = {internal: name for name, internal in FIELD_TYPES.items()}

TRIGGERS = {
    "seite": "page", "button": "button", "speichern": "save", "zeitplan": "schedule", "täglich": "daily",
    "ständig": "continuous", "manuell": "manual",
}
TRIGGER_NAMES = {internal: name for name, internal in TRIGGERS.items()}

KINDS = {"app": "app", "automatisierung": "automation"}
KIND_NAMES = {internal: name for name, internal in KINDS.items()}

# Schreibweisen ohne Umlaute (Tastatur, KI) werden beim Lesen auf die mit Umlaut abgebildet.
ASCII = {"loeschen": "löschen", "oeffentlich": "öffentlich", "uebersetzungen": "übersetzungen",
         "ausloeser": "auslöser", "taeglich": "täglich", "staendig": "ständig",
         "schluesselspalte": "schlüsselspalte", "nur-eigentuemer": "nur-eigentümer"}

NUMBER_RE = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]+)?$")
SLUG_RE = re.compile(r"^[-a-zA-Z0-9_]+$")
ADDRESS_RE = re.compile(r"^[-a-zA-Z0-9_]+(:[-a-zA-Z0-9_]+)?$")  # tabelle oder app:tabelle
ATTRIBUTE_RE = re.compile(r"^([^\W\d][\w-]*):(?=\s|$)")
KEYWORDS = {"ja": True, "nein": False, "null": None}
LIST_SPECIAL = set('",[]')
_decoder = json.JSONDecoder()


class Problem(Exception):
    """Ein Fehler in einer Zeile; col zählt ab 1 innerhalb der Zeile (0: ganze Zeile)."""

    def __init__(self, message, col=0):
        super().__init__(message)
        self.message = message
        self.col = col


def ascii_alias(word):
    return ASCII.get(word, word)


# ---------- Lesen ----------

def literal(raw):
    """Ein Wert ohne Anführungszeichen: ja/nein/null, Zahl, sonst der Text selbst."""
    if raw in KEYWORDS:
        return KEYWORDS[raw]
    if NUMBER_RE.match(raw):
        return json.loads(raw)
    return raw


def read_string(text, i):
    """Zeichenkette in JSON-Schreibweise ab text[i] == '"'. Gibt (wert, ende) zurück."""
    try:
        value, end = _decoder.raw_decode(text, i)
    except ValueError as exc:
        raise Problem(_("Die Zeichenkette ist nicht abgeschlossen oder enthält ein ungültiges Escape (\\)."),
                      i + 1) from exc
    return value, end


def read_list(text, i):
    """Liste von Zeichenketten ab text[i] == '['. Gibt (liste, ende) zurück."""
    items, i = [], i + 1
    while True:
        while i < len(text) and text[i] in " \t":
            i += 1
        if i < len(text) and text[i] == "]" and not items:
            return items, i + 1
        if i >= len(text):
            raise Problem(_("Die Liste ist nicht mit „]“ abgeschlossen."), i + 1)
        if text[i] == '"':
            item, i = read_string(text, i)
        else:
            start = i
            while i < len(text) and text[i] not in ",]":
                i += 1
            item = text[start:i].strip()
            if not item:
                raise Problem(_("Leerer Listeneintrag. Für einen leeren Text \"\" schreiben."), start + 1)
            if '"' in item or "[" in item:
                raise Problem(_("Listeneintrag „%(item)s“ bitte in Anführungszeichen setzen.") % {"item": item}, start + 1)
        items.append(item)
        while i < len(text) and text[i] in " \t":
            i += 1
        if i >= len(text):
            raise Problem(_("Die Liste ist nicht mit „]“ abgeschlossen."), i + 1)
        if text[i] == "]":
            return items, i + 1
        if text[i] != ",":
            raise Problem(_("Zwischen Listeneinträgen steht ein Komma."), i + 1)
        i += 1


def read_value(text, offset=0):
    """Der Wert hinter „schlüssel:“ (Rest der Zeile). Gibt (wert, roh) zurück; roh ist der Text, wenn
    der Wert ohne Anführungszeichen geschrieben war, sonst None. „|“ und „|-“ behandelt der Parser."""
    rest = text.strip()
    if rest.startswith('"'):
        value, end = read_string(text, text.index('"'))
        if text[end:].strip():
            raise Problem(_("Nach der Zeichenkette darf in dieser Zeile nichts mehr stehen."), offset + end + 1)
        return value, None
    if rest.startswith("["):
        value, end = read_list(text, text.index("["))
        if text[end:].strip():
            raise Problem(_("Nach der Liste darf in dieser Zeile nichts mehr stehen."), offset + end + 1)
        return value, None
    if rest == "json" or rest.startswith("json "):
        try:
            return json.loads(rest[4:]), None
        except (ValueError, RecursionError) as exc:
            raise Problem(_("Kein gültiges JSON nach „json“: %(error)s") % {"error": exc}, offset + 1) from exc
    return literal(rest), rest


def tokens(text, offset=0):
    """Zerlegt eine Kopfzeile in Wörter, Zeichenketten, Listen, „->“ und schlüssel=wert.

    Jedes Element: (art, wert, spalte[, roh]) mit art in word, string, list, arrow, pair; bei pair ist
    wert (schlüssel, wert) und roh der Text ohne Anführung (oder None)."""
    result, i = [], 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
            continue
        col = offset + i + 1
        if c == '"':
            value, i = read_string(text, i)
            result.append(("string", value, col, None))
        elif c == "[":
            value, i = read_list(text, i)
            result.append(("list", value, col, None))
        elif text.startswith("->", i):
            result.append(("arrow", "->", col, None))
            i += 2
        else:
            start = i
            while i < len(text) and not text[i].isspace() and text[i] != "=":
                i += 1
            word = text[start:i]
            if i < len(text) and text[i] == "=" and word:
                i += 1
                if i < len(text) and text[i] == '"':
                    value, i = read_string(text, i)
                    raw = None
                elif i < len(text) and text[i] == "[":
                    value, i = read_list(text, i)
                    raw = None
                else:
                    vstart = i
                    while i < len(text) and not text[i].isspace():
                        i += 1
                    raw = text[vstart:i]
                    if not raw:
                        raise Problem(_("Nach „%(word)s=“ fehlt der Wert.") % {"word": word}, offset + vstart + 1)
                    value = literal(raw)
                result.append(("pair", (word, value), col, raw))
            else:
                if i < len(text) and text[i] == "=":  # „=wert“ ohne Schlüssel
                    raise Problem(_("Vor „=“ fehlt der Name der Einstellung."), col)
                result.append(("word", word, col, word))
    return result


def unblock(lines, chomp):
    """Inhalt eines mehrzeiligen Textes (bereits ohne Einrückung) zusammensetzen."""
    lines = list(lines)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return ""
    return "\n".join(lines) + ("\n" if chomp == "|" else "")


# ---------- Schreiben ----------

def _plain_ok(value):
    """Darf diese Zeichenkette hinter „schlüssel:“ ohne Anführungszeichen stehen?"""
    return (value != "" and value == value.strip() and value not in KEYWORDS and not NUMBER_RE.match(value)
            and value[0] not in '"[|' and value != "json" and not value.startswith("json ")
            and value.isprintable())


def quote(value):
    return json.dumps(value, ensure_ascii=False)


def format_word(value):
    """Wert in einer Kopfzeile (schlüssel=wert): ohne Leerzeichen und Sonderzeichen auch ohne Anführung."""
    if isinstance(value, bool) or value is None:
        return {True: "ja", False: "nein", None: "null"}[value]
    if isinstance(value, (int, float)):
        return json.dumps(value)
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return format_list(value)
    if isinstance(value, str) and _plain_ok(value) and not any(c.isspace() or c in '"[]=' for c in value):
        return value
    return quote(value)


def format_list(items):
    parts = []
    for item in items:
        plain = (item and item == item.strip() and item.isprintable() and not (set(item) & LIST_SPECIAL))
        parts.append(item if plain else quote(item))
    return "[" + ", ".join(parts) + "]"


def block_lines(value, indent):
    """Mehrzeiliger Text als „|“-Block, falls er sich damit genau so wieder lesen lässt, sonst None."""
    if "\n" not in value or "\r" in value:
        return None
    chomp = "|" if value.endswith("\n") else "|-"
    body = value[:-1] if chomp == "|" else value
    lines = body.split("\n")
    first = next((line for line in lines if line.strip()), "")
    if not first or first[0].isspace():
        return None  # Einrückung der ersten Zeile ließe sich nicht vom Block trennen
    if unblock(lines, chomp) != value:
        return None
    pad = " " * indent
    return chomp, [pad + line if line else "" for line in lines]


def format_attribute(key, value, indent):
    """Zeilen für „schlüssel: wert“ (bei mehrzeiligem Text mit Blockzeilen)."""
    pad = " " * indent
    if isinstance(value, str):
        if "\n" in value:
            block = block_lines(value, indent + 2)
            if block:
                chomp, lines = block
                return [f"{pad}{key}: {chomp}", *lines]
            return [f"{pad}{key}: {quote(value)}"]
        return [f"{pad}{key}: {value if _plain_ok(value) else quote(value)}"]
    if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
        return [f"{pad}{key}: {format_word(value)}"]
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return [f"{pad}{key}: {format_list(value)}"]
    return [f"{pad}{key}: json {json.dumps(value, ensure_ascii=False)}"]
