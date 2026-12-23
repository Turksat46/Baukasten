"""KI-Chat: ein Chatfenster auf einer Seite, das ein KI-Modell fragt.

- Das Modell (LiteLLM, Model Farm …) kommt aus den KI-Modellen der App (Designer, mit eigenem
  API-Schlüssel) oder aus /admin/ → Verbindungen (builder/anbindung/ki.py). Der Baustein
  nennt die Schutzklasse seiner Daten und nutzt nur Modelle, die diese Schutzklasse verarbeiten dürfen.
- Mit „In Tabellen nachsehen“ bekommt das Modell lesende Werkzeuge für die Tabellen der App, mit den
  Rechten der angemeldeten Person: Es sieht nie mehr als sie.
- Mit „Einträge anlegen und ändern“ darf das Modell Einträge vorschlagen (neu oder geändert). Gespeichert
  wird nichts, bevor die Person den Vorschlag im Chat bestätigt: Der Server prüft die Werte wie das
  Formular, signiert den Vorschlag und zeigt ihn als Karte mit „Speichern“ und „Verwerfen“. Beim Speichern
  gelten wieder die Rechte der Person und die Schalter der Tabelle; das Änderungsprotokoll nennt sie und
  den Weg „KI-Chat“. Löschen kann der Chat nicht.
- Was das Modell tun soll, steht in den Einstellungen des Bausteins auf der gespeicherten Seite, nie
  in der Anfrage. Der Verlauf liegt nur im Browser (sessionStorage) und wird nicht gespeichert.
"""
import json
import logging
import re
import secrets

from django.core import signing
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import TextField
from django.db.models.functions import Cast
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from builder.anbindung import ki
from builder.bausteine.blocks import _PERSON, register
from builder.bausteine.widgets import _urls
from builder.kern import app_i18n, audit, checkliste, freigaben, policy
from builder.models import Field, Record
from builder.scripting.ops import OpsError, TableOps, check_record, coerce, serialize

log = logging.getLogger(__name__)

MAX_NACHRICHTEN = 20      # so viele Nachrichten des Verlaufs gehen an das Modell
MAX_ZEICHEN = 4000        # je Nachricht
MAX_SCHRITTE = 5          # Runden mit Werkzeugen je Frage
MAX_AUFRUFE = 5           # Werkzeug-Aufrufe je Runde
MAX_ERGEBNIS = 20000      # Zeichen je Werkzeug-Ergebnis
SEITENGROESSE = 50
MAX_VORSCHLAEGE = 5       # Vorschläge zum Speichern je Antwort
VORSCHLAG_GUELTIG = 60 * 60  # so lange (Sekunden) lässt sich ein Vorschlag bestätigen
SALT = "baukasten.ki-chat.vorschlag"
LESEN, SCHREIBEN = "lesen", "schreiben"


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
    if field.type == Field.CHECKLIST:
        schema["enum"] = ["io", "nio", "offen"]
    return schema


def _suchen(entity, fields, params):
    """Wie die Liste der API: Volltextsuche „q“, Filter je Feld, Seiten."""
    records = entity.records.all()
    query = str(params.get("q") or "").strip()
    if query:
        records = records.annotate(_text=Cast("data", TextField())).filter(_text__icontains=query[:200])
    for f in fields:
        if params.get(f.key) is not None:
            if f.type == Field.CHECKLIST:
                found = checkliste.filtere(records, f.key, params[f.key])
                records = records.none() if found is None else found
                continue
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


def _schreibfelder(fields):
    """Felder, die das Modell füllen darf: die des Formulars ohne Formeln, Fotos und Checklisten
    (Prüfergebnisse trägt die Person ein, die geprüft hat)."""
    return [f for f in fields if f.show_in_form and not f.formula and f.type not in (Field.PHOTO, Field.CHECKLIST)]


def _wert_schema(field, app):
    schema = {"type": TYPEN.get(field.type, "string"), "description": app_i18n.t(field.label, app)}
    if field.type == Field.CHOICE:
        schema["enum"] = field.choice_list()
    elif field.type == Field.DATE:
        schema["description"] += " (Format JJJJ-MM-TT)"
    elif field.type == Field.REFERENCE and freigaben.verweis_erlaubt(field):
        schema["description"] += f" – Nummer (id) eines Eintrags aus „{app_i18n.t(field.reference.name, app)}“"
    elif field.type == Field.PERSON:
        schema["description"] += " – Benutzername einer Person"
    if field.required:
        schema["description"] += " (Pflichtfeld)"
    return schema


def werkzeuge(app, user, props, vorschlaege=None, lesen=None, schreiben=None):
    """{name: (OpenAI-Werkzeug, Ausführung, Tabellenname, LESEN/SCHREIBEN)}.

    Lesend nur Tabellen, die die Person sehen darf; schreibend nur, wo sie anlegen bzw. ändern darf.
    Schreibende Werkzeuge speichern nie: Sie legen einen Vorschlag in ``vorschlaege`` ab."""
    tools = {}
    wanted = _tabellen(props)
    lesen = bool(props.get("read_data")) if lesen is None else lesen
    schreiben = bool(props.get("write_data")) if schreiben is None else schreiben
    vorschlaege = [] if vorschlaege is None else vorschlaege
    entities = app.entities.prefetch_related("fields", "fields__reference", "read_groups", "write_groups")
    for entity in entities:
        if wanted and entity.slug not in wanted:
            continue
        if schreiben:
            tools.update(_schreibwerkzeuge(app, user, entity, vorschlaege))
        if not lesen or not policy.darf(user, policy.LESEN, entity):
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
            })}}, run_list, name, LESEN)
        tools[get_name] = ({"type": "function", "function": {
            "name": get_name, "description": f"Liest einen Eintrag aus „{name}“ anhand seiner Nummer (id).",
            "parameters": _object({"id": ID}, ["id"])}}, run_get, name, LESEN)
    return tools


def _schreibwerkzeuge(app, user, entity, vorschlaege):
    tools = {}
    fields = list(entity.fields.all())
    writable = _schreibfelder(fields)
    if not writable:
        return tools
    name = app_i18n.t(entity.name, app)
    werte = {f.key: _wert_schema(f, app) for f in writable if f.key != "id"}

    if policy.darf(user, policy.ANLEGEN, entity):
        def run_create(args, entity=entity):
            return _vorschlagen(app, user, entity, None, args, vorschlaege)

        create_name = _tool_name("create", entity.slug)
        tools[create_name] = ({"type": "function", "function": {
            "name": create_name,
            "description": f"Schlägt einen neuen Eintrag in „{name}“ vor. Gespeichert wird erst, wenn die Person "
                           f"den Vorschlag bestätigt. Pflichtfelder müssen gefüllt sein.",
            "parameters": _object(werte, [f.key for f in writable if f.required and f.key in werte])}},
            run_create, name, SCHREIBEN)

    if policy.darf(user, policy.AENDERN, entity):
        def run_update(args, entity=entity):
            record = Record.objects.filter(pk=args.get("id"), entity=entity).first()
            if record is None:
                raise ToolError("Diesen Eintrag gibt es nicht.")
            return _vorschlagen(app, user, entity, record, {k: v for k, v in args.items() if k != "id"}, vorschlaege)

        update_name = _tool_name("update", entity.slug)
        tools[update_name] = ({"type": "function", "function": {
            "name": update_name,
            "description": f"Schlägt Änderungen an einem Eintrag in „{name}“ vor. Nur die Felder angeben, die sich "
                           f"ändern sollen. Gespeichert wird erst, wenn die Person den Vorschlag bestätigt.",
            "parameters": _object({"id": ID, **werte}, ["id"])}}, run_update, name, SCHREIBEN)
    return tools


# ---------- Vorschläge: prüfen, zeigen, nach Bestätigung speichern ----------

def _anzeige(field, value, app):
    """Wert, wie die Person ihn in der Karte sieht."""
    if value is None or value == "":
        return ""
    if field.type == Field.BOOL:
        return gettext("Ja") if value else gettext("Nein")
    if field.type == Field.CHOICE:
        return app_i18n.t(str(value), app)
    if field.type == Field.REFERENCE and field.reference_id:
        sichtbar = freigaben.verweis_sichtbar(field, _PERSON.get())
        ziel = (Record.objects.filter(pk=value, entity_id=field.reference_id).select_related("entity").first()
                if sichtbar else None)
        return f"{ziel} (Nr. {value})" if ziel else f"Nr. {value}"
    text = str(value)
    return text if len(text) <= 300 else text[:297] + "…"


def _feldfehler(exc):
    fehler = {}
    for key, items in (exc.fields or {}).items():
        fehler[key] = "; ".join(str(i.get("message") if isinstance(i, dict) else i) for i in items)
    return fehler or str(exc)


def _vorschlagen(app, user, entity, record, args, vorschlaege):
    """Werte wie das Formular prüfen und als Vorschlag merken. Fehler gehen an das Modell zurück."""
    if len(vorschlaege) >= MAX_VORSCHLAEGE:
        raise ToolError(f"Höchstens {MAX_VORSCHLAEGE} Vorschläge je Antwort. Warte, bis die Person sie bestätigt hat.")
    felder = {f.key: f for f in _schreibfelder(list(entity.fields.all()))}
    unbekannt = sorted(k for k in args if k not in felder)
    if unbekannt:
        raise ToolError("Diese Felder gibt es nicht oder sie sind nicht änderbar: " + ", ".join(unbekannt))
    if not args:
        raise ToolError("Keine Werte angegeben.")
    try:
        form = check_record(entity, args, record, partial=record is not None, user=user, leser=user)
    except OpsError as exc:
        return {"error": f"{exc} Korrigiere die Werte oder frage die Person.", "fields": _feldfehler(exc)}
    neu = form.json_data()
    daten = {k: neu.get(k) for k in args}
    if record is not None:
        daten = {k: v for k, v in daten.items() if record.data.get(k) != v}
        if not daten:
            return {"status": "unverändert", "hinweis": "Der Eintrag hat diese Werte schon."}
    zeilen = [{"label": app_i18n.t(felder[k].label, app),
               "old": _anzeige(felder[k], record.data.get(k), app) if record is not None else "",
               "new": _anzeige(felder[k], v, app)} for k, v in daten.items()]
    vorschlaege.append({"entity": entity, "record": record, "data": daten, "rows": zeilen})
    return {"status": "vorgeschlagen", "vorschlag": len(vorschlaege),
            "hinweis": "Noch nicht gespeichert. Die Person sieht den Vorschlag im Chat und speichert oder verwirft ihn."}


def _karte(app, block, user, vorschlag):
    entity, record = vorschlag["entity"], vorschlag["record"]
    name = app_i18n.t(entity.name, app)
    token = signing.dumps({
        "u": user.pk, "a": app.slug, "b": block.get("id"), "t": entity.slug,
        "r": record.pk if record is not None else None,
        "v": record.updated_at.isoformat() if record is not None else None,
        "d": vorschlag["data"], "n": secrets.token_urlsafe(12)}, salt=SALT, compress=True)
    if record is None:
        title = gettext("Neuer Eintrag in „%(table)s“") % {"table": name}
    else:
        title = gettext("Eintrag „%(record)s“ (Nr. %(id)s) in „%(table)s“ ändern") % {
            "record": record, "id": record.pk, "table": name}
    return {"token": token, "action": "update" if record is not None else "create", "table": name,
            "record_id": record.pk if record is not None else None, "title": title, "rows": vorschlag["rows"]}


def bestaetigen(app, block, payload, user):
    """Einen Vorschlag speichern, den die Person im Chat bestätigt hat."""
    props = block.get("props") or {}
    if not props.get("write_data"):
        raise OpsError(gettext("Dieser Chat darf keine Einträge mehr anlegen oder ändern."))
    try:
        data = signing.loads(str(payload.get("token") or ""), salt=SALT, max_age=VORSCHLAG_GUELTIG)
    except signing.SignatureExpired as exc:
        raise OpsError(gettext("Der Vorschlag ist abgelaufen. Bitte im Chat neu fragen.")) from exc
    except signing.BadSignature as exc:
        raise OpsError(gettext("Ungültiger Vorschlag.")) from exc
    if data.get("u") != user.pk or data.get("a") != app.slug or data.get("b") != block.get("id"):
        raise OpsError(gettext("Ungültiger Vorschlag."))
    merker = f"ki:vorschlag:{data['n']}"
    if not cache.add(merker, 1, VORSCHLAG_GUELTIG + 60):
        raise OpsError(gettext("Dieser Vorschlag ist schon gespeichert."))
    ops = TableOps(app, user=user, enforce_flags=True)
    try:
        with audit.context(via="chat", actor="KI-Chat"):
            if data.get("r") is None:
                saved = ops.create(data["t"], data["d"])
            else:
                record = Record.objects.filter(pk=data["r"], entity__app=app, entity__slug=data["t"]).first()
                if record is None:
                    raise OpsError(gettext("Diesen Eintrag gibt es nicht mehr."))
                if record.updated_at.isoformat() != data.get("v"):
                    raise OpsError(gettext("Der Eintrag wurde inzwischen geändert. Bitte im Chat neu fragen."))
                saved = ops.update(data["t"], record.pk, data["d"])
    except OpsError:
        cache.delete(merker)
        raise
    entity = app.entities.get(slug=data["t"])
    name = app_i18n.t(entity.name, app)
    if data.get("r") is None:
        text = gettext("Gespeichert: neuer Eintrag Nr. %(id)s in „%(table)s“.")
    else:
        text = gettext("Gespeichert: Eintrag Nr. %(id)s in „%(table)s“ geändert.")
    url = reverse("record_edit", args=[app.slug, entity.slug, saved["id"]]) \
        if policy.darf(user, policy.LESEN, entity) else ""
    return {"saved": True, "id": saved["id"], "message": text % {"id": saved["id"], "table": name}, "url": url}


def _systemanweisung(app, props, tools):
    teile = [
        f"Du bist der KI-Assistent in der App „{app_i18n.t(app.name, app)}“ eines internen App-Baukastens. "
        f"Heute ist {timezone.localdate().isoformat()}. Antworte in der Sprache der Frage "
        f"(Oberfläche: {translation.get_language() or 'de'}), sachlich und knapp.",
    ]
    lesbar = sorted({t[2] for t in tools.values() if t[3] == LESEN})
    schreibbar = sorted({t[2] for t in tools.values() if t[3] == SCHREIBEN})
    if lesbar:
        teile.append("Du kannst mit den Werkzeugen in diesen Tabellen nachsehen: " + ", ".join(lesbar) + ". "
                     "Erfinde keine Daten; wenn du etwas nicht findest, sag es. "
                     "Nenne die Nummer (id) der Einträge, auf die du dich beziehst.")
    if schreibbar:
        teile.append("In diesen Tabellen kannst du Einträge zum Anlegen oder Ändern vorschlagen: "
                     + ", ".join(schreibbar) + ". Ein Vorschlag speichert nichts: Die Person sieht ihn im Chat "
                     "und bestätigt oder verwirft ihn. Sag nie, dass etwas gespeichert ist. Frag nach fehlenden "
                     "Pflichtangaben, statt Werte zu erfinden. Löschen kannst du nichts.")
    elif lesbar:
        teile.append("Du kannst nichts ändern.")
    if not tools:
        teile.append("Du hast keinen Zugriff auf die Daten der App und kannst nichts ändern.")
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
        return None, {"error": "Die Parameter sind kein gültiges JSON-Objekt."}
    tabelle = tools[name][2] if tools[name][3] == LESEN else None
    try:
        return tabelle, tools[name][1](args)
    except ToolError as exc:
        return tabelle, {"error": str(exc)}
    except Exception:  # noqa: BLE001 - das Modell bekommt eine Meldung statt eines Absturzes
        log.exception("Ein Werkzeug im KI-Chat ist fehlgeschlagen")
        return tabelle, {"error": "Beim Ausführen ist ein Fehler aufgetreten."}


def antworten(app, block, payload, user):
    """Aktion des Bausteins: eine Frage beantworten ({"answer", "looked_up", ggf. "proposals"}) oder mit
    op=confirm einen Vorschlag speichern. Sonst OpsError."""
    from django.conf import settings

    props = block.get("props") or {}
    if not getattr(user, "is_authenticated", False):
        raise OpsError(gettext("Bitte anmelden."))
    if isinstance(payload, dict) and payload.get("op") == "confirm":
        return bestaetigen(app, block, payload, user)
    verlauf = _verlauf(payload)
    vorschlaege = []
    try:
        modell = ki.waehlen(app, props.get("model"), props.get("protection"))
        ki.anfrage_zaehlen(user)
        tools = werkzeuge(app, user, props, vorschlaege) if ki.kann_werkzeuge(modell) else {}
        nachrichten = [{"role": "system", "content": _systemanweisung(app, props, tools)}, *verlauf]
        specs = [tool[0] for tool in tools.values()]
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
                result = {"answer": text or gettext("Das KI-Modell hat keine Antwort gegeben."),
                          "looked_up": sorted(set(nachgesehen))}
                if vorschlaege:
                    result["proposals"] = [_karte(app, block, user, v) for v in vorschlaege]
                    if not text:
                        result["answer"] = gettext("Bitte prüfe den Vorschlag und speichere ihn.")
                return result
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
        {"key": "write_data", "label": _("Einträge anlegen und ändern (nur nach Bestätigung der Person)"),
         "type": "checkbox", "default": False,
         "help": _("Der Chat schlägt neue oder geänderte Einträge vor; gespeichert wird erst, wenn die Person "
                   "„Speichern“ drückt. Es gelten ihre Rechte und die Schalter der Tabelle. Löschen kann er nicht.")},
        {"key": "tables", "label": _("Nur diese Tabellen (Kurznamen mit Komma, leer: alle)"), "type": "text",
         "default": ""},
        {"key": "greeting", "label": _("Begrüßung"), "type": "text", "default": _("Wie kann ich helfen?")},
        {"key": "placeholder", "label": _("Platzhaltertext"), "type": "text", "default": _("Frage stellen …")},
    ],
    prep_chat,
    category="Anbindung",
    hint=_("Chat mit einem KI-Modell (LiteLLM, Model Farm …), das in den Tabellen der App nachsehen und "
           "Einträge vorschlagen kann"),
    action=antworten,
    template="chat/baustein.html",
    svg="M4 5h16v11H9l-5 4zM8 9h8M8 12h5",
)
