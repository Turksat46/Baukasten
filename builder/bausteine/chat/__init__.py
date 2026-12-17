"""KI-Chat: ein Chatfenster auf einer Seite, das ein KI-Modell fragt.

- Das Modell (LiteLLM, Model Farm …) kommt aus den KI-Modellen der App (Designer, mit eigenem
  API-Schlüssel) oder aus /admin/ → Verbindungen (builder/anbindung/ki.py). Der Baustein
  nennt die Schutzklasse seiner Daten und nutzt nur Modelle, die diese Schutzklasse verarbeiten dürfen.
- Mit „In Tabellen nachsehen“ bekommt das Modell lesende Werkzeuge für die Tabellen der App, mit den
  Rechten der angemeldeten Person: Es sieht nie mehr als sie. Ändern kann der Chat nichts.
- Was das Modell tun soll, steht in den Einstellungen des Bausteins auf der gespeicherten Seite, nie
  in der Anfrage. Der Verlauf liegt nur im Browser (sessionStorage) und wird nicht gespeichert.
"""
import json
import logging
import re

from django.core.paginator import Paginator
from django.db.models import TextField
from django.db.models.functions import Cast
from django.utils import timezone, translation
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from builder.anbindung import ki
from builder.bausteine.blocks import register
from builder.bausteine.widgets import _urls
from builder.kern import app_i18n, policy
from builder.models import Field, Record
from builder.scripting.ops import OpsError, coerce, serialize

log = logging.getLogger(__name__)

MAX_NACHRICHTEN = 20      # so viele Nachrichten des Verlaufs gehen an das Modell
MAX_ZEICHEN = 4000        # je Nachricht
MAX_SCHRITTE = 5          # Runden mit Werkzeugen je Frage
MAX_AUFRUFE = 5           # Werkzeug-Aufrufe je Runde
MAX_ERGEBNIS = 20000      # Zeichen je Werkzeug-Ergebnis
SEITENGROESSE = 50


# Schlichte JSON-Schemas je Feldtyp (wie beim MCP-Server, der als Eingang hier nicht importiert wird)
TYPEN = {Field.NUMBER: "integer", Field.REFERENCE: "integer", Field.DECIMAL: "number", Field.BOOL: "boolean"}
ID = {"type": "integer", "description": "Nummer (id) des Eintrags"}


class ToolError(Exception):
    pass


def _tool_name(*parts):
    return re.sub(r"[^A-Za-z0-9_-]", "_", "_".join(parts))[:64]


def _object(properties, required=()):
    schema = {"type": "object", "properties": properties, "additionalProperties": False}
    if required:
        schema["required"] = list(required)
    return schema


def _filter_schema(field, app):
    schema = {"type": TYPEN.get(field.type, "string"),
              "description": f"Nur Einträge, bei denen „{app_i18n.t(field.label, app)}“ genau diesen Wert hat"}
    if field.type == Field.CHOICE:
        schema["enum"] = field.choice_list()
    if field.type == Field.DATE:
        schema["description"] += " (Format JJJJ-MM-TT)"
    return schema


def _suchen(entity, fields, params):
    """Wie die Liste der API: Volltextsuche „q“, Filter je Feld, Seiten."""
    records = entity.records.all()
    query = str(params.get("q") or "").strip()
    if query:
        records = records.annotate(_text=Cast("data", TextField())).filter(_text__icontains=query[:200])
    for f in fields:
        if params.get(f.key) is not None:
            records = records.filter(**{f"data__{f.key}": coerce(f, params[f.key])})
    try:
        size = min(max(int(params.get("page_size") or 20), 1), SEITENGROESSE)
    except (TypeError, ValueError):
        size = 20
    page = Paginator(records.order_by("id"), size).get_page(params.get("page"))
    return {"count": page.paginator.count, "page": page.number, "pages": page.paginator.num_pages,
            "results": [serialize(r, fields) for r in page.object_list]}


def _tabellen(props):
    return {s.strip() for s in str(props.get("tables") or "").replace(";", ",").split(",") if s.strip()}


def werkzeuge(app, user, props):
    """{name: (OpenAI-Werkzeug, Ausführung, Tabellenname)} – nur lesend, nur Tabellen, die die Person sehen darf."""
    tools = {}
    wanted = _tabellen(props)
    entities = app.entities.prefetch_related("fields", "fields__reference", "read_groups", "write_groups")
    for entity in entities:
        if wanted and entity.slug not in wanted:
            continue
        if not policy.darf(user, policy.LESEN, entity):
            continue
        fields = list(entity.fields.all())
        name = app_i18n.t(entity.name, app)
        names = ", ".join(f"{f.key} ({app_i18n.t(f.label, app)})" for f in fields)

        def run_list(args, entity=entity, fields=fields):
            return _suchen(entity, fields, args)

        def run_get(args, entity=entity, fields=fields):
            record = Record.objects.filter(pk=args.get("id"), entity=entity).first()
            if record is None:
                raise ToolError("Diesen Eintrag gibt es nicht.")
            return serialize(record, fields)

        list_name, get_name = _tool_name("list", entity.slug), _tool_name("get", entity.slug)
        tools[list_name] = ({"type": "function", "function": {
            "name": list_name,
            "description": f"Sucht Einträge in der Tabelle „{name}“. Felder: {names}. Antwort: count, page, pages, "
                           f"results. Höchstens {SEITENGROESSE} je Seite.",
            "parameters": _object({
                "q": {"type": "string", "description": "Volltextsuche in allen Feldern"},
                "page": {"type": "integer", "minimum": 1, "description": "Seite der Ergebnisliste (ab 1)"},
                "page_size": {"type": "integer", "minimum": 1, "maximum": SEITENGROESSE},
                **{f.key: _filter_schema(f, app) for f in fields if f.key not in ("q", "page", "page_size")},
            })}}, run_list, name)
        tools[get_name] = ({"type": "function", "function": {
            "name": get_name, "description": f"Liest einen Eintrag aus „{name}“ anhand seiner Nummer (id).",
            "parameters": _object({"id": ID}, ["id"])}}, run_get, name)
    return tools


def _systemanweisung(app, props, tools):
    teile = [
        f"Du bist der KI-Assistent in der App „{app_i18n.t(app.name, app)}“ eines internen App-Baukastens. "
        f"Heute ist {timezone.localdate().isoformat()}. Antworte in der Sprache der Frage "
        f"(Oberfläche: {translation.get_language() or 'de'}), sachlich und knapp.",
    ]
    if tools:
        tabellen = sorted({t[2] for t in tools.values()})
        teile.append("Du kannst mit den Werkzeugen in diesen Tabellen nachsehen: " + ", ".join(tabellen) + ". "
                     "Du kannst nichts ändern. Erfinde keine Daten; wenn du etwas nicht findest, sag es. "
                     "Nenne die Nummer (id) der Einträge, auf die du dich beziehst.")
    else:
        teile.append("Du hast keinen Zugriff auf die Daten der App.")
    anweisung = str(props.get("instructions") or "").strip()
    if anweisung:
        teile.append("Anweisung der Person, die diese App gebaut hat:\n" + anweisung[:4000])
    return "\n\n".join(teile)


def _verlauf(payload):
    raw = payload.get("messages") if isinstance(payload, dict) else None
    if not isinstance(raw, list) or not raw:
        raise OpsError(gettext("Keine Frage gestellt."))
    verlauf = []
    for item in raw[-MAX_NACHRICHTEN:]:
        if not isinstance(item, dict) or item.get("role") not in ("user", "assistant"):
            continue
        text = str(item.get("content") or "").strip()[:MAX_ZEICHEN]
        if text:
            verlauf.append({"role": item["role"], "content": text})
    if not verlauf or verlauf[-1]["role"] != "user":
        raise OpsError(gettext("Keine Frage gestellt."))
    return verlauf


def _ausfuehren(tools, call):
    function = call.get("function") or {}
    name = function.get("name")
    if name not in tools:
        return None, {"error": "Dieses Werkzeug gibt es nicht."}
    try:
        args = json.loads(function.get("arguments") or "{}")
        if not isinstance(args, dict):
            raise ValueError
    except ValueError:
        return tools[name][2], {"error": "Die Parameter sind kein gültiges JSON-Objekt."}
    try:
        return tools[name][2], tools[name][1](args)
    except ToolError as exc:
        return tools[name][2], {"error": str(exc)}
    except Exception:  # noqa: BLE001 - das Modell bekommt eine Meldung statt eines Absturzes
        log.exception("Ein Werkzeug im KI-Chat ist fehlgeschlagen")
        return tools[name][2], {"error": "Beim Lesen ist ein Fehler aufgetreten."}


def antworten(app, block, payload, user):
    """Aktion des Bausteins: eine Frage beantworten. {"answer", "looked_up"} oder OpsError."""
    from django.conf import settings

    props = block.get("props") or {}
    if not getattr(user, "is_authenticated", False):
        raise OpsError(gettext("Bitte anmelden."))
    verlauf = _verlauf(payload)
    try:
        modell = ki.waehlen(app, props.get("model"), props.get("protection"))
        ki.anfrage_zaehlen(user)
        tools = werkzeuge(app, user, props) if props.get("read_data") and ki.kann_werkzeuge(modell) else {}
        nachrichten = [{"role": "system", "content": _systemanweisung(app, props, tools)}, *verlauf]
        specs = [spec for spec, _run, _name in tools.values()]
        frist = ki.Frist(settings.BAUKASTEN_KI_TIMEOUT)
        nachgesehen, usage = [], {"total_tokens": 0}
        for schritt in range(MAX_SCHRITTE + 1):
            angebot = specs if specs and schritt < MAX_SCHRITTE else None
            message, used = ki.chat(modell, nachrichten, angebot, timeout=frist.rest())
            usage["total_tokens"] += int(used.get("total_tokens") or 0)
            calls = [c for c in (message.get("tool_calls") or []) if isinstance(c, dict)][:MAX_AUFRUFE]
            if not calls or not angebot:
                ki.verbrauch_merken(app, usage)
                text = str(message.get("content") or "").strip()
                return {"answer": text or gettext("Das KI-Modell hat keine Antwort gegeben."),
                        "looked_up": sorted(set(nachgesehen))}
            nachrichten.append({"role": "assistant", "content": message.get("content"), "tool_calls": calls})
            for call in calls:
                tabelle, ergebnis = _ausfuehren(tools, call)
                if tabelle:
                    nachgesehen.append(tabelle)
                nachrichten.append({"role": "tool", "tool_call_id": call.get("id") or "",
                                    "content": json.dumps(ergebnis, ensure_ascii=False, default=str)[:MAX_ERGEBNIS]})
    except ki.KiError as exc:
        raise OpsError(str(exc)) from exc
    ki.verbrauch_merken(app, usage)
    raise OpsError(gettext("Das KI-Modell ist zu keinem Ergebnis gekommen. Bitte die Frage genauer stellen."))


def prep_chat(request, app, block):
    props = block["props"]
    ctx = {**_urls(request, app, block)}
    try:
        modell = ki.waehlen(app, props.get("model"), props.get("protection"))
        ctx["model_name"] = modell.description or modell.name
    except ki.KiError as exc:
        ctx["not_ready"] = str(exc)
    return ctx


register(
    "chat", _("KI-Chat"), "💬",
    [
        {"key": "title", "label": _("Titel"), "type": "text", "default": _("KI-Assistent")},
        {"key": "protection", "label": _("Schutzklasse der Daten"), "type": "select", "default": "",
         "options": [["", _("Bitte wählen")], ["SC1", "SC1"], ["SC2", "SC2"], ["SC3", "SC3"]],
         "help": _("Die höchste Schutzklasse der Daten, die der Chat sieht. Es werden nur KI-Modelle genutzt, "
                   "die diese Schutzklasse verarbeiten dürfen.")},
        {"key": "model", "label": _("KI-Modell"), "type": "ki_model", "default": "",
         "help": _("Modelle richten Verwalter der App in der App-Übersicht unter „KI-Modelle“ ein. Leer: das "
                   "erste Modell, das die Schutzklasse verarbeiten darf.")},
        {"key": "instructions", "label": _("Anweisung an das Modell"), "type": "textarea", "default": "",
         "help": _("Was der Assistent tun soll, z. B. „Hilf bei der Suche nach Fehlerteilen und schlage "
                   "Ursachen vor.“")},
        {"key": "read_data", "label": _("In Tabellen nachsehen (nur lesen, mit den Rechten der Person)"),
         "type": "checkbox", "default": True},
        {"key": "tables", "label": _("Nur diese Tabellen (Kurznamen mit Komma, leer: alle)"), "type": "text",
         "default": ""},
        {"key": "greeting", "label": _("Begrüßung"), "type": "text", "default": _("Wie kann ich helfen?")},
        {"key": "placeholder", "label": _("Platzhaltertext"), "type": "text", "default": _("Frage stellen …")},
    ],
    prep_chat,
    category="Anbindung",
    hint=_("Chat mit einem KI-Modell (LiteLLM, Model Farm …), das in den Tabellen der App nachsehen kann"),
    action=antworten,
    template="chat/baustein.html",
    svg="M4 5h16v11H9l-5 4zM8 9h8M8 12h5",
)
