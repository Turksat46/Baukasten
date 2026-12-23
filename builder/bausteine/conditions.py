"""Feste Bedingung eines Bausteins: zeigt oder zählt nur Einträge, für die sie gilt.

Eine Bedingung je Zeile, alle müssen zutreffen. Links steht ein Feld (Bezeichnung oder Kurzname),
rechts ein Wert, ein anderes Feld oder ein Datum:

    Status != Behoben
    Priorität = Hoch, Mittel          (eins von mehreren Werten)
    Nächste Fälligkeit < heute
    Datum >= monatsanfang
    Bestand < Mindestbestand          (zwei Felder vergleichen)
    Bemerkung ist leer
    Erledigt = nein

Datumswörter: heute, heute+7, heute-30, wochenanfang, monatsanfang, quartalsanfang, jahresanfang
(englisch: today, weekstart, monthstart, quarterstart, yearstart; is empty, is not empty, contains).

Schicht und Ort (builder/kern/schicht.py, kontext.py):

    Datum >= schichtbeginn            (Schichttag der laufenden Schicht, auch schichtbeginn-1; shiftstart)
    Schicht = aktuelle-schicht        (Name der laufenden Schicht; current-shift)
    Linie = meine-linie               (Linie dieses Geräts oder Browsers; my-line, meine-station, my-station)
    Teile-ID (DMC) = {code}           (Parameter ?code=… aus der Adresse der Seite)

Fehlt so ein Wert (keine Schicht, kein Platz eingestellt, Parameter nicht in der Adresse), trifft die Zeile
auf nichts zu, auch bei „!=“. Eingesetzter Text ist immer nur ein Wert: Operatoren, Feldnamen, Datumswörter
und Kommas darin haben keine Bedeutung.

Ein Baustein mit Bedingung legt sie während seines Renderns am Request ab (siehe active()).
filtered() in blocks.py wendet sie dann auf seine Tabelle an. So gilt die Bedingung für jeden
Baustein, der seine Einträge über filtered() holt, ohne dass jeder Baustein sie kennen muss.
"""
import math
import re
from contextlib import contextmanager
from datetime import date, timedelta

from django.contrib.auth.models import AnonymousUser
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from ..kern import checkliste, freigaben, kontext, schicht
from ..models import Field

_ATTR = "baukasten_condition"
OPERATORS = [("ist nicht leer", "notempty"), ("is not empty", "notempty"), ("ist leer", "empty"), ("is empty", "empty"),
             ("enthält", "contains"), ("contains", "contains"), ("!=", "ne"), ("≠", "ne"),
             ("<=", "le"), ("≤", "le"), (">=", "ge"), ("≥", "ge"), ("=", "eq"), ("<", "lt"), (">", "gt")]
_OP_RE = re.compile("|".join(re.escape(op) for op, _k in OPERATORS))
_DATE_WORD = re.compile(r"^(heute|today|wochenanfang|weekstart|monatsanfang|monthstart|quartalsanfang|quarterstart|"
                        r"jahresanfang|yearstart|schichtbeginn|shiftstart)\s*(?:([+-])\s*(\d{1,4}))?$",
                        re.IGNORECASE)
MAX_LINES = 50  # mehr meldet der Baustein als Fehler, statt Zeilen still wegzulassen
# Wörter für Text, Auswahl und Verweis -> Wort in kontext.wort()
_CONTEXT_WORDS = {"aktuelle-schicht": kontext.SCHICHT, "current-shift": kontext.SCHICHT,
                  "meine-linie": kontext.LINIE, "my-line": kontext.LINIE,
                  "meine-station": kontext.STATION, "my-station": kontext.STATION}
_CONTEXT_TYPES = (Field.TEXT, Field.LONGTEXT, Field.CHOICE, Field.REFERENCE)
_PARAM = re.compile(r"\{([\w.-]{1,80})\}")
MAX_PARAM = 200
NEVER = "never"  # rechte Seite (NEVER, Grund): Die Zeile trifft auf keinen Eintrag zu


class ConditionError(ValueError):
    pass


class PlaceMissing(ConditionError):
    """Die Bedingung braucht Linie oder Station, eingestellt ist aber keine. word: meine-linie, meine-station."""

    def __init__(self, word):
        super().__init__(_("Für diesen Platz ist noch keine Linie oder Station eingestellt."))
        self.word = word


class _Missing(Exception):
    """Ein Wert der rechten Seite fehlt gerade; args[0] nennt das Kontextwort oder den Parameter."""


class _Fixed(str):
    """Eingesetzter Wert (Kontextwort oder Parameter): wird nur noch verglichen, nie gedeutet."""


def _find_field(fields, name):
    name = name.strip()
    wanted = slugify(name).replace("-", "_")
    for f in fields:
        if f.key == name or f.label.strip().lower() == name.lower() or f.key == wanted:
            return f
    return None


def _reference(field, op, value, request, by_id=False):
    """Werte für ein Verweisfeld: Nummern der Einträge, deren Name passt. Darf die Person die Namen nicht sehen
    (Tabelle einer anderen App), passt keiner; sonst ließen sich Namen durch Probieren erraten."""
    target = freigaben.verweisziel(field, getattr(request, "user", None) or AnonymousUser())
    if by_id and value.isdecimal() and op != "contains":
        return [int(value)]
    records = kontext.eintraege_mit_namen(target, value, enthaelt=op == "contains")
    return list(records.values_list("pk", flat=True)[:1000]) if records is not None else []


def _fixed(field, value):
    """Eingesetzter Text als Wert dieses Feldtyps. Passt er nicht, gilt er als fehlend."""
    if field.type in (Field.NUMBER, Field.DECIMAL):
        number = _number(value)
        if number is None or not math.isfinite(number):
            raise _Missing("{}")
    elif field.type == Field.DATE:
        try:
            value = date.fromisoformat(value[:10]).isoformat()
        except ValueError:
            raise _Missing("{}") from None
    elif field.type == Field.BOOL and value.lower() not in ("1", "0", "true", "false", "ja", "nein", "yes", "no"):
        raise _Missing("{}")
    return [_Fixed(value)]


def _values(field, op, value, request):
    """Ein Wert der rechten Seite nach dem Einsetzen von Kontextwörtern und Parametern, als Liste."""
    names = _PARAM.findall(value)
    if names:
        params = getattr(request, "GET", None) or {}

        def insert(match):
            given = str(params.get(match.group(1)) or "").strip()[:MAX_PARAM]
            if not given:
                raise _Missing(match.group(0))
            return given

        inserted = _PARAM.sub(insert, value).strip()
        if field.type == Field.REFERENCE:
            # ?id=… und Filter (?tabelle.feld=…) nennen die Nummer des Eintrags, alles andere (?code=…) seinen
            # Namen. Bewusst kein Ausweichen: Ein unbekannter Code „12“ darf nicht Eintrag 12 zeigen.
            by_id = value == "{" + names[0] + "}" and (names[0] == "id" or "." in names[0])
            return _reference(field, op, inserted, request, by_id=by_id)
        return _fixed(field, inserted)
    word = _CONTEXT_WORDS.get(value.lower()) if field.type in _CONTEXT_TYPES else None
    if word:
        found = kontext.wort(word, request)
        if not found:
            raise _Missing(word)
        return _reference(field, op, found, request) if field.type == Field.REFERENCE else [_Fixed(found)]
    if field.type == Field.REFERENCE and value and (op == "contains" or _number(value) is None):
        return _reference(field, op, value, request)  # Name statt Nummer
    if field.type == Field.DATE and value.lower().startswith(("schichtbeginn", "shiftstart")):
        day = _date_word(value, None)
        return [_Fixed(day)] if day else [value]
    return [value]


def _right_side(field, op, right, request):
    """("value", [Werte]) oder (NEVER, Grund). Bei „=“ genügt es, wenn einer der Werte vorhanden ist."""
    given = [v.strip() for v in right.split(",")] if op in ("eq", "ne") else [right]
    values, missing = [], None
    for value in [v for v in given if v != ""] or [""]:
        try:
            values += _values(field, op, value, request)
        except _Missing as exc:
            if op != "eq":
                return NEVER, exc.args[0]
            missing = exc.args[0]
    if missing is not None and not values:
        return NEVER, missing
    if not values and op != "ne":
        return NEVER, ""  # kein Eintrag heißt so
    return "value", values


def parse(text, entity, request=None):
    """Liste von (Feld, Operator, rechte Seite).

    rechte Seite: ("field", Feld) | ("value", [Werte]) | (NEVER, Grund). Ohne request fehlen Linie, Station
    und Parameter der Adresse; Zeilen damit treffen dann auf nichts zu."""
    if not (text or "").strip():
        return []
    fields = list(entity.fields.all())
    result = []
    lines = [ln.strip() for ln in str(text).splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) > MAX_LINES:
        raise ConditionError(_("Höchstens %(max)s Bedingungen je Baustein, hier sind es %(n)s.")
                             % {"max": MAX_LINES, "n": len(lines)})
    for line in lines:
        match = _OP_RE.search(line)
        if not match:
            raise ConditionError(_("Bedingung „%(line)s“: Vergleich fehlt (=, !=, <, >, <=, >=, enthält, ist leer).")
                                 % {"line": line})
        op = dict(OPERATORS)[match.group(0)]
        left, right = line[:match.start()].strip(), line[match.end():].strip()
        field = _find_field(fields, left)
        if not field:
            raise ConditionError(_("Bedingung „%(line)s“: Ein Feld „%(name)s“ gibt es in „%(table)s“ nicht.")
                                 % {"line": line, "name": left, "table": entity.name})
        if op in ("empty", "notempty"):
            result.append((field, op, ("value", [])))
            continue
        # Platzhalter und Kontextwörter sind nie Feldnamen (der Kurzname von „{code}“ wäre sonst „code“)
        context = _PARAM.search(right) or (field.type in _CONTEXT_TYPES and right.lower() in _CONTEXT_WORDS)
        other = _find_field(fields, right) if right and not context else None
        if other and other is not field:
            result.append((field, op, ("field", other)))
        else:
            result.append((field, op, _right_side(field, op, right, request)))
    return result


def _date_word(text, today):
    m = _DATE_WORD.match(text.strip())
    if not m:
        return None
    word = {"today": "heute", "weekstart": "wochenanfang", "monthstart": "monatsanfang", "quarterstart": "quartalsanfang",
            "yearstart": "jahresanfang", "shiftstart": "schichtbeginn"}.get(m.group(1).lower(), m.group(1).lower())
    if word == "schichtbeginn":
        base = schicht.schichttag()
    elif word == "heute":
        base = today
    elif word == "wochenanfang":
        base = today - timedelta(days=today.weekday())
    elif word == "monatsanfang":
        base = today.replace(day=1)
    elif word == "quartalsanfang":
        base = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
    else:
        base = date(today.year, 1, 1)
    if m.group(2):
        days = int(m.group(3))
        base = base + timedelta(days=days if m.group(2) == "+" else -days)
    return base.isoformat()


def _number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace(",", ".").strip())
    except (TypeError, ValueError):
        return None


def _normalize(field, value, today):
    """Wert für den Vergleich: Zahl, ISO-Datum, True/False oder Text in Kleinbuchstaben."""
    if value in (None, ""):
        return None
    if field.type in (Field.NUMBER, Field.DECIMAL):
        return _number(value)
    if field.type == Field.REFERENCE:
        return _number(value)
    if field.type == Field.DATE:
        text = str(value).strip()
        if isinstance(value, _Fixed):
            return text[:10]
        return _date_word(text, today) or text[:10]
    if field.type == Field.BOOL:
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("1", "true", "ja", "yes", "wahr", "x")
    if field.type == Field.CHECKLIST:
        return checkliste.vergleichswert(value)  # Status: „i. O.“, „n. i. O.“ oder „offen“
    return str(value).strip().lower()


def _compare(op, left, right):
    if op == "contains":
        return left is not None and right is not None and str(right) in str(left)
    if op == "eq":
        return left == right
    if op == "ne":
        return left != right
    if left is None or right is None:
        return False
    try:
        return {"lt": left < right, "le": left <= right, "gt": left > right, "ge": left >= right}[op]
    except TypeError:
        return False


def matches(conditions, data, today=None):
    today = today or timezone.localdate()
    for field, op, (kind, rhs) in conditions:
        if kind == NEVER:
            return False
        left = _normalize(field, data.get(field.key), today)
        if op == "empty":
            if left is not None and left is not False:
                return False
            continue
        if op == "notempty":
            if left is None:
                return False
            continue
        if kind == "field":
            if not _compare(op, left, _normalize(rhs, data.get(rhs.key), today)):
                return False
            continue
        if field.type == Field.BOOL and left is None:
            left = False
        rights = [_normalize(field, v, today) for v in rhs]
        if op == "eq":
            if left not in rights:
                return False
        elif op == "ne":
            if left in rights:
                return False
        elif field.type == Field.REFERENCE and op == "contains":
            if left not in rights:  # rights: Einträge, deren Name den Text enthält
                return False
        elif not _compare(op, left, rights[0]):
            return False
    return True


def apply(records, entity, conditions):
    if not conditions:
        return records
    if any(kind == NEVER for _field, _op, (kind, _rhs) in conditions):
        return records.none()
    today = timezone.localdate()
    keep = [pk for pk, data in records.values_list("pk", "data").iterator() if matches(conditions, data or {}, today)]
    return records.filter(pk__in=keep)


def current(request, entity):
    """Bedingung des gerade gerenderten Bausteins, falls sie für diese Tabelle gilt."""
    active_cond = getattr(request, _ATTR, None) if request is not None else None
    if active_cond and active_cond[0] == entity.pk:
        return active_cond[1]
    return None


@contextmanager
def active(request, app, block):
    """Legt die Bedingung des Bausteins für die Dauer seines Renderns am Request ab.

    Wirft ConditionError, wenn die Bedingung nicht verstanden wird, und PlaceMissing, wenn sie Linie oder
    Station braucht und keine eingestellt ist (blocks.py zeigt dann einen ruhigen Hinweis)."""
    props = block.get("props") or {}
    text = (props.get("where") or "").strip()
    if not text or request is None:
        yield
        return
    from .blocks import _entity

    entity = _entity(app, props.get("entity"))
    if not entity:
        yield
        return
    conditions = parse(text, entity, request)
    for _field, _op, (kind, reason) in conditions:
        if kind == NEVER and reason in (kontext.LINIE, kontext.STATION):
            raise PlaceMissing(reason)
    previous = getattr(request, _ATTR, None)
    setattr(request, _ATTR, (entity.pk, conditions))
    try:
        yield
    finally:
        setattr(request, _ATTR, previous)


WHERE_SPEC = {
    "key": "where", "label": gettext_lazy("Nur Einträge, für die gilt (optional)"), "type": "textarea", "default": "",
    "help": gettext_lazy("Eine Bedingung je Zeile, z. B. „Status != Erledigt“, „Fällig < heute“, „Datum >= monatsanfang“ "
              "oder „Bestand < Mindestbestand“. Auch „Datum >= schichtbeginn“, „Schicht = aktuelle-schicht“, "
              "„Linie = meine-linie“ und „Teil = {code}“ (Parameter ?code=… der Adresse)."),
}
# Bausteine, deren Einträge über filtered() kommen und die darum eine Bedingung haben können
WHERE_TYPES = ("table", "cards", "stat", "progress", "chart", "donut", "timeline", "line", "kanban", "checklist",
               "calendar", "gantt", "pivot", "scatter", "boxplot", "histogram", "heatmap", "report_feed", "sliders")
