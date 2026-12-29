"""MCP-Server für den Designer: /mcp/designer/

Eine KI nach Wahl (Claude Desktop, Claude Code, Cursor, n8n …) baut damit Apps: anlegen,
lesen, prüfen, ändern, Versionen zurückholen. Anmeldung mit einem persönlichen Schlüssel
(„Authorization: Bearer bkd_…“, erzeugt auf der Profilseite). Die KI hat genau die Rechte
der Person im Designer. Die eigentliche Arbeit steckt in ai_designer.py.
"""
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from ..appformat import ai_designer, dsl, versions
from .api import unauthorized
from ..bausteine.blocks import BUILTIN_PLACEHOLDERS, WIDTHS, all_types
from .mcp import ToolError, _object, dispatch, serve
from ..models import App, AppVersion, CustomBlock, DesignerToken, Field, Script, can_automate, can_design
from ..kern import app_i18n
from ..kern.sanitize import ALLOWED_ATTRS, ALLOWED_TAGS, DROP_WITH_CONTENT, sanitize_html_report

INSTRUCTIONS = (
    "Designer des Baukastens: Apps aus Tabellen (entities) mit Feldern und Seiten (pages) aus Bausteinen. "
    "Vorgehen: 1. guide lesen (Format, Feldtypen, Bausteine mit Einstellungen, Beispiel). "
    "2. Für Änderungen get_app holen, anpassen und vollständig an update_app geben. "
    "3. validate_app prüft ohne zu speichern. Fehler nennen den Pfad, z. B. pages[0].layout[2].props.entity. "
    "Statt definition (JSON) geht überall auch text in der Textform (siehe guide, text_syntax); "
    "get_app mit as_text=true liefert sie, Fehler nennen dann Zeile und Spalte. "
    "Neue Apps sind Entwürfe; Veröffentlichen, öffentliche Seiten, API-Freigaben und das Einschalten von "
    "Skripten macht ein Mensch im Designer. "
    "Übersetzungen: get_translations liefert die fehlenden Texte, set_translations trägt sie ein. Vor jeder Änderung wird eine Version gesichert (restore_version)."
)


TEXTS_DEFAULT, TEXTS_MAX = 150, 500  # Texte je Antwort von get_translations; KI-Clients begrenzen die Antwortgröße


def _text(value):
    return str(value) if value is not None else None


def guide():
    """Alles, was eine KI über das Format wissen muss, aus dem laufenden System erzeugt."""
    blocks = []
    for t in all_types().values():
        props = []
        for spec in t.fields:
            item = {"key": spec["key"], "type": spec["type"], "label": _text(spec.get("label"))}
            if "default" in spec:
                item["default"] = spec["default"] if isinstance(spec["default"], (bool, int)) else _text(spec["default"])
            if spec.get("of"):
                item["of"] = spec["of"]
            if spec.get("options"):
                item["options"] = [str(option[0]) for option in spec["options"]]
            props.append(item)
        blocks.append({"type": t.key, "label": _text(t.label), "category": _text(t.category),
                       "hint": _text(t.hint), "props": props})
    return {
        "format": {
            "name": "Name der App (Pflicht)", "description": "kurze Beschreibung", "icon": "ein Emoji",
            "kind": "app (Standard) oder automation (nur Python-Skripte im Hintergrund, keine Seiten)",
            "entities": "Tabellen: [{name, slug?, allow_create?, allow_edit?, allow_delete?, fields: [...]}]",
            "fields": "Felder: [{label, key?, type, required?, choices? (Liste, nur choice und checklist), "
                      "reference? (slug der Zieltabelle, nur reference; bei checklist die Tabelle mit den Prüfpunkten statt choices), "
                      "approvals? (nur choice: [{value, groups: [Gruppennamen], four_eyes, lock}] – wer einen Wert setzen darf; "
                      "vorhandene Regeln ändert nur ein Mensch im Designer), "
                      "formula? (Rechenausdruck, z. B. preis * menge; Datumsfelder zählen als Tage: letzte + intervall, add_months(datum, 12); Zieltyp number, decimal oder date), "
                      "show_in_list?, show_in_form?, default? (Vorbelegung im neuen Formular: fester Wert oder heute, "
                      "schichttag, aktuelle-schicht, aktuelle-stunde, meine-linie, meine-station, ich)}]",
            "pages": "Seiten: [{title, slug?, show_in_nav?, display? (standard|shopfloor: groß für Touch und Linien-PCs), layout: [Bausteine]}]",
            "block": "Baustein: {type, width? (3, 4, 6, 8 oder 12 von 12 Spalten), name? (für Skripte), "
                     "props: {Einstellungen}}",
            "scripts": "optional: [{name, language (python/javascript), trigger, code, page?, entity?, "
                       "interval_minutes?, daily_time? (HH:MM), weekdays_only?, timeout_minutes?}]",
            "slugs": "Kurznamen (slug, key) dürfen fehlen und entstehen aus dem Namen: klein, ohne Umlaute "
                     "(„Geräte“ wird „gerate“, „Ausleihe von“ wird „ausleihe_von“). Wer auf eine Tabelle "
                     "verweist, gibt den slug lieber selbst an.",
        },
        "field_types": [{"type": key, "label": str(label)} for key, label in Field.TYPES],
        "blocks": blocks,
        "widths": list(WIDTHS),
        "references_in_blocks": "Einstellungen vom Typ entity nennen den slug einer Tabelle, vom Typ field den "
                                "key eines Feldes dieser Tabelle, vom Typ page den slug einer Seite. Hat eine "
                                "field-Einstellung \"of\", gehört das Feld zu der Tabelle in dieser Einstellung "
                                "(z. B. of: target); nennt \"of\" selbst ein Verweisfeld, zu dessen Zieltabelle.",
        "shared_tables": "Tabellen anderer Apps, die für diese App freigegeben sind, nennt get_app unter "
                         "available_shared_tables. Ihr slug „app:tabelle“ gilt in entity-Einstellungen, als "
                         "reference und in app.table('app:tabelle'), immer nur lesend (nicht in form, csv_import, "
                         "export). Freigeben kann nur ein Mensch im Designer der anderen App.",
        "script_triggers": {"app": list(Script.APP_TRIGGERS), "automation": list(Script.AUTOMATION_TRIGGERS)},
        "script_commands": ("Python: app.table('slug').filter(feld=wert) / .create(feld=wert) / .update(id, …) / "
                            ".count(); ui.set('name', value=…); message('…'); print(); in Automatisierungen echtes "
                            "Python mit requests und secret('NAME'). JavaScript: dieselben Befehle mit await."),
        "rules": [
            "Neue Apps sind Entwürfe. Veröffentlichen und Nutzergruppen stellt ein Mensch im Designer ein.",
            "Öffentliche Seiten, Seitenrechte (Sichtbar für: Gruppen, nur Eigentümer) und API-Freigaben "
            "kann die KI nicht setzen; bestehende bleiben erhalten.",
            "Neue oder geänderte Skripte sind ausgeschaltet, bis ein Mensch sie im Designer einschaltet.",
            "update_app ersetzt Tabellen, Seiten und (falls angegeben) Skripte durch die Definition. Fehlt "
            "entities, pages oder scripts, bleibt dieser Teil unverändert.",
            "Tabellen werden nie gelöscht, auch wenn sie in der Definition fehlen (ihre Daten bleiben).",
            "Vor jeder Änderung entsteht eine Version; restore_version holt sie zurück.",
            "Datenquellen pflegt nur der Designer.",
            "Übersetzungen stehen nicht in der Definition: get_translations liest sie, set_translations trägt sie "
            "ein. Nach einem geänderten Text fehlt seine Übersetzung wieder.",
        ],
        "design_system": {
            "css_classes": [
                "card", "card-head", "grid", "col col-3", "col col-4", "col col-6", "col col-8", "col col-12",
                "btn", "btn-secondary", "btn-small", "badge", "notice", "notice-warning", "muted", "small", "key",
            ],
            "note": "Keine externen CSS-Frameworks (kein Tailwind/Bootstrap). Inline-Styles sind stark eingeschränkt.",
        },
        "custom_block_html_rules": {
            "allowed_tags": sorted(ALLOWED_TAGS),
            "allowed_attrs": {k: sorted(v) for k, v in ALLOWED_ATTRS.items()},
            "forbidden_tags": sorted(DROP_WITH_CONTENT),
            "builtin_placeholders": BUILTIN_PLACEHOLDERS,
            "setting_types": ["text", "textarea", "number", "checkbox", "select"],
            "usage": "Eigene HTML-Bausteine per save_custom_block anlegen und als type=\"c-<slug>\" in Seiten nutzen.",
        },
        "example": EXAMPLE,
        "text_syntax": {
            "about": "Dieselbe App als Text statt JSON (Argument text bei validate_app, create_app, update_app; "
                     "get_app mit as_text=true). Eine Zeile je Feld und je Einstellung, Einrückung mit 2 "
                     "Leerzeichen, mehrzeiliger Code nach „code: |“ eingerückt darunter. Fehler nennen Zeile "
                     "und Spalte.",
            "fields": "Feldzeile: key typ \"Bezeichnung\" [-> zieltabelle oder app:tabelle] [[Auswahl, …]] [pflicht] "
                      "[nicht-in-liste] [nicht-im-formular] [formel=\"…\"]. Typen: " + ", ".join(dsl.syntax.FIELD_TYPES),
            "blocks": "Bausteinzeile: typ [breite] [name=…], darunter je Einstellung „schlüssel: wert“.",
            "values": "Text ohne Anführung bis Zeilenende; \"…\" wenn er wie Zahl, ja/nein oder null aussieht; "
                      "Listen [a, b]; mehrzeilig mit |.",
            "scripts": "skript slug \"Name\", darunter auslöser: " + ", ".join(dsl.syntax.TRIGGERS)
                       + ", seite:, tabelle:, uhrzeit:, code: |",
            "example": _example_text(),
        },
    }


def _example_text():
    snapshot, _warnings = ai_designer.normalize(EXAMPLE)
    return dsl.dump(snapshot)


EXAMPLE = {
    "name": "Geräteverleih", "icon": "🔧", "description": "Wer hat welches Gerät ausgeliehen?",
    "entities": [
        {"name": "Geräte", "slug": "geraete", "fields": [
            {"label": "Bezeichnung", "type": "text", "required": True},
            {"label": "Kategorie", "type": "choice", "choices": ["Werkzeug", "Messgerät", "IT"]},
            {"label": "Verfügbar", "type": "bool"},
        ]},
        {"name": "Ausleihen", "slug": "ausleihen", "fields": [
            {"label": "Gerät", "key": "geraet", "type": "reference", "reference": "geraete", "required": True},
            {"label": "Person", "type": "text", "required": True},
            {"label": "Von", "type": "date"},
            {"label": "Bis", "type": "date"},
        ]},
    ],
    "pages": [
        {"title": "Übersicht", "slug": "uebersicht", "layout": [
            {"type": "heading", "props": {"text": "Geräteverleih", "level": "1"}},
            {"type": "stat", "width": 4, "props": {"label": "Geräte", "entity": "geraete"}},
            {"type": "stat", "width": 4, "props": {"label": "Ausleihen", "entity": "ausleihen"}},
            {"type": "chart", "width": 4, "props": {"label": "Nach Kategorie", "entity": "geraete", "field": "kategorie"}},
            {"type": "table", "props": {"entity": "geraete"}},
        ]},
        {"title": "Ausleihen", "slug": "ausleihen", "layout": [
            {"type": "form", "width": 6, "props": {"entity": "ausleihen", "submit_label": "Ausleihen"}},
            {"type": "table", "width": 6, "props": {"entity": "ausleihen"}},
        ]},
    ],
}


def _app(user, slug):
    app = App.editable_by(user).filter(slug=str(slug or "")).first()
    if app is None:
        raise ToolError(f"Die App „{slug}“ gibt es nicht oder du darfst sie nicht bearbeiten. Siehe list_apps.")
    return app


def _definition(args):
    """Definition aus definition (JSON) oder text (Textform, builder/appformat/dsl). Text wird zum Versionsstand
    gelesen und wie ein Download aus dem Designer behandelt (normalize nimmt dieses Format an)."""
    text = args.get("text")
    if text is None:
        return args.get("definition")
    if args.get("definition") is not None:
        raise ai_designer.Invalid(["Bitte entweder definition (JSON) oder text angeben, nicht beides."])
    try:
        data = dsl.parse(str(text))
    except dsl.DslError as exc:
        raise ai_designer.Invalid([f"text: {message}" for message in exc.messages()]) from exc
    return {**data["app"], **{k: v for k, v in data.items() if k not in ("app", "format")}}


def _get(app, args, request):
    """Werkzeug get_app: JSON wie export() oder, mit as_text, die Textform."""
    if args.get("as_text"):
        return {"slug": app.slug, "published": app.published, "text": ai_designer.export_text(app),
                "designer_url": ai_designer.designer_url(request, app)}
    return {**ai_designer.export(app), "designer_url": ai_designer.designer_url(request, app)}


def _invalid(exc):
    return ToolError("Die Definition ist nicht gültig:\n- " + "\n- ".join(exc.errors)
                     + ("\nHinweise:\n- " + "\n- ".join(exc.warnings) if exc.warnings else ""))


def _restore(app, version, user):
    """Version wiederherstellen, außer sie ändert Freigabe-Regeln (ADR 0020). Gibt die erhaltenen Tabellen zurück."""
    try:
        aenderungen = versions.regel_aenderungen(app, version.snapshot)
        if aenderungen:
            raise ToolError("Diese Version ändert Freigabe-Regeln. Wiederherstellen kann sie nur ein Mensch im "
                            "Designer:\n- " + "\n- ".join(text for _field, _regeln, text in aenderungen))
        return versions.restore(version, user)
    except versions.InvalidSnapshot as exc:
        raise ToolError(f"Diese Version lässt sich nicht wiederherstellen: {exc}") from exc


def _list_custom_blocks():
    """Alle eigenen HTML-Bausteine mit Einstellungen und Platzhaltern (Werkzeug list_custom_blocks)."""
    items = []
    for cb in CustomBlock.objects.filter(kind=CustomBlock.HTML).order_by("name"):
        items.append({
            "slug": cb.slug,
            "type": f"c-{cb.slug}",
            "name": cb.name,
            "description": cb.description,
            "settings": cb.setting_specs(),
            "placeholders": [s["key"] for s in cb.setting_specs()] + BUILTIN_PLACEHOLDERS,
            "html": cb.html,
        })
    return {"custom_blocks": items}


def _save_custom_block(user, args):
    """Legt einen eigenen HTML-Baustein an oder ändert ihn (Werkzeug save_custom_block)."""
    import json as _json

    name = str(args.get("name") or "").strip()[:80]
    if not name:
        raise ToolError("Bitte einen Namen für den Baustein angeben.")
    raw_html = str(args.get("html") or "")
    clean_html, warnings = sanitize_html_report(raw_html)
    if not clean_html.strip():
        raise ToolError("Nach der Sicherheitsbereinigung ist kein HTML übrig. Siehe custom_block_html_rules in guide.")
    raw_settings = args.get("settings")
    if isinstance(raw_settings, list):
        settings_text = _json.dumps(raw_settings, ensure_ascii=False)
    else:
        settings_text = str(raw_settings or "")
    slug = str(args.get("slug") or "").strip()
    cb = CustomBlock.objects.filter(slug=slug, kind=CustomBlock.HTML).first() if slug else None
    created = cb is None
    if cb is None:
        cb = CustomBlock(name=name, kind=CustomBlock.HTML, created_by=user)
        if slug:
            cb.slug = slug
    else:
        cb.name = name
    cb.description = str(args.get("description") or "")[:120]
    cb.settings = settings_text
    cb.html = clean_html
    cb.save()
    return {
        "saved": True,
        "created": created,
        "slug": cb.slug,
        "type": f"c-{cb.slug}",
        "placeholders": [s["key"] for s in cb.setting_specs()] + BUILTIN_PLACEHOLDERS,
        "settings": cb.setting_specs(),
        "warnings": warnings,
    }


def _validate(user, args):
    """Prüft eine Definition, ohne zu speichern (Werkzeug validate_app)."""
    slug = args.get("app")
    app = _app(user, slug) if slug else None
    try:
        data = _definition(args)
    except ai_designer.Invalid as exc:
        return {"valid": False, "errors": exc.errors, "warnings": []}
    kind = app.kind if app else (App.AUTOMATION if isinstance(data, dict) and data.get("kind") == App.AUTOMATION
                                 else App.APP)
    try:
        _snapshot, warnings = ai_designer.normalize(data, app=app, kind=kind)
    except ai_designer.Invalid as exc:
        return {"valid": False, "errors": exc.errors, "warnings": exc.warnings}
    return {"valid": True, "errors": [], "warnings": warnings}


def _language(args):
    """Zielsprache aus language; ohne Angabe die einzige eingerichtete."""
    codes = [code for code, _name in app_i18n.target_languages()]
    if not codes:
        raise ToolError("Es ist nur eine Sprache eingerichtet (Einstellung LANGUAGES), es gibt nichts zu übersetzen.")
    language = str(args.get("language") or "").strip() or (codes[0] if len(codes) == 1 else "")
    if language not in codes:
        raise ToolError(f"language: Bitte eine dieser Sprachen angeben: {', '.join(codes)}.")
    return language


def _progress(app, language):
    texts = [text for text, _where in app_i18n.collect(app)]
    table = app_i18n.mapping(app, language)
    return {"texts": len(texts), "missing": sum(1 for text in texts if not table.get(text))}


def _get_translations(user, args):
    """Texte einer App zum Übersetzen, ohne app der Stand aller Apps (Werkzeug get_translations)."""
    language = _language(args)
    head = {"source_language": app_i18n.source_language(), "language": language}
    if not args.get("app"):
        return {**head, "apps": [{"slug": a.slug, "name": a.name, **_progress(a, language)}
                                 for a in App.editable_by(user).order_by("name")]}
    app = _app(user, args["app"])
    table = app_i18n.mapping(app, language)
    try:
        offset = max(0, int(args.get("offset") or 0))
        limit = min(max(1, int(args.get("limit") or TEXTS_DEFAULT)), TEXTS_MAX)
    except (TypeError, ValueError) as exc:
        raise ToolError("offset und limit müssen ganze Zahlen sein.") from exc
    rows = [{"text": text, "where": where, **({"translation": table[text]} if table.get(text) else {})}
            for text, where in app_i18n.collect(app) if args.get("all") or not table.get(text)]
    result = {**head, "app": app.slug, **_progress(app, language), "items": rows[offset:offset + limit]}
    if offset + limit < len(rows):
        result["next_offset"] = offset + limit
    return result


def _set_translations(token, args, request):
    """Übersetzungen eintragen (Werkzeug set_translations)."""
    app, language, table = _app(token.user, args.get("app")), _language(args), args.get("translations")
    if not isinstance(table, dict) or not table or not all(isinstance(v, str) for v in table.values()):
        raise ToolError('translations: Bitte als Objekt {"Quelltext": "Übersetzung"} mit mindestens einem Eintrag angeben.')
    app, done, version = ai_designer.translate(token.user, app, language, table, token.name,
                                               overwrite=args.get("overwrite") is True)
    result = {"app": app.slug, "language": language, "added": len(done["new"]), "replaced": len(done["replaced"]),
              "missing": _progress(app, language)["missing"],
              "designer_url": request.build_absolute_uri(reverse("designer_translations", args=[app.slug]))}
    if done["kept"]:
        result["kept_existing"] = done["kept"]
    if done["unknown"]:
        result["unknown_texts"] = done["unknown"]
        result["hint"] = "unknown_texts gibt es in der App nicht. Den Text genau wie in get_translations angeben."
    if version:
        result["backup_version"] = version.number
    return result


def build_tools(token, request):
    user = token.user
    tools = {}

    def add(name, title, description, schema, run, read_only=True, destructive=False):
        tools[name] = ({
            "name": name, "title": title, "description": description, "inputSchema": schema,
            "annotations": {"title": title, "readOnlyHint": read_only, "destructiveHint": destructive,
                            "idempotentHint": read_only, "openWorldHint": False},
        }, run)

    def write(fn):
        def run(args, request):
            if not ai_designer.check_rate(token):
                raise ToolError("Zu viele Änderungen in kurzer Zeit. Bitte in ein paar Minuten erneut versuchen.")
            return fn(args, request)
        return run

    definition = {"type": "object", "additionalProperties": True,
                  "description": "App-Definition wie in guide beschrieben (name, entities, pages, optional scripts)"}
    app_arg = {"type": "string", "description": "Kurzname (slug) der App, siehe list_apps"}
    text = {"type": "string", "description": "Statt definition: die App in der Textform (siehe guide, text_syntax)"}

    add("guide", "Anleitung und Format",
        "Format der App-Definition: Feldtypen, alle Bausteine mit ihren Einstellungen, Regeln und ein "
        "vollständiges Beispiel. Vor dem ersten Anlegen oder Ändern lesen.", _object({}), lambda a, r: guide())

    def run_list(args, request):
        return {"apps": [ai_designer.summary(a) for a in App.editable_by(user).order_by("name")],
                "may_create_automations": can_automate(user)}

    add("list_apps", "Apps auflisten", "Alle Apps und Automatisierungen, die du im Designer bearbeiten darfst.",
        _object({}), run_list)

    def run_get(args, request):
        return _get(_app(user, args.get("app")), args, request)

    add("get_app", "App lesen",
        "Die vollständige Definition einer App (Tabellen, Felder, Seiten mit Bausteinen, Skripte). "
        "Für Änderungen holen, anpassen und an update_app geben. Mit as_text=true in der Textform (kürzer).",
        _object({"app": app_arg, "as_text": {"type": "boolean", "description": "Als Textform statt JSON"}}, ["app"]),
        run_get)

    def run_validate(args, request):
        return _validate(user, args)

    add("validate_app", "Definition prüfen",
        "Prüft eine Definition, ohne etwas zu speichern. Mit app: als Änderung dieser App.",
        _object({"definition": definition, "text": text, "app": app_arg}), run_validate)

    def run_create(args, request):
        try:
            app, warnings = ai_designer.create(user, _definition(args), token.name)
        except ai_designer.Invalid as exc:
            raise _invalid(exc) from exc
        return {"created": True, "app": ai_designer.summary(app), "warnings": warnings,
                "designer_url": ai_designer.designer_url(request, app),
                "next": "Die App ist ein Entwurf. Ansehen, Skripte prüfen und veröffentlichen im Designer."}

    add("create_app", "App anlegen",
        "Legt eine neue App als Entwurf an. Ein Kurzname für die App entsteht aus dem Namen.",
        _object({"definition": definition, "text": text}), write(run_create), read_only=False)

    def run_update(args, request):
        app = _app(user, args.get("app"))
        try:
            before, kept, warnings = ai_designer.update(user, app, _definition(args), token.name)
        except ai_designer.Invalid as exc:
            raise _invalid(exc) from exc
        result = {"updated": True, "app": ai_designer.summary(app), "warnings": warnings,
                  "backup_version": before.number, "designer_url": ai_designer.designer_url(request, app),
                  "undo": f"restore_version mit app={app.slug} und number={before.number}"}
        if kept:
            result["kept_tables"] = kept
        return result

    add("update_app", "App ändern",
        "Bringt eine App auf den Stand der Definition. Vorher wird automatisch eine Version gesichert.",
        _object({"app": app_arg, "definition": definition, "text": text}, ["app"]), write(run_update),
        read_only=False, destructive=True)

    language_arg = {"type": "string", "description": "Zielsprache, z. B. en; darf fehlen, wenn es nur eine gibt"}

    add("get_translations", "Texte zum Übersetzen lesen",
        "Ohne app: je App, wie viele Texte es gibt und wie viele noch nicht übersetzt sind. Mit app: die Texte ohne "
        "Übersetzung samt Fundort (mit all=true auch die übersetzten), seitenweise über next_offset.",
        _object({"app": app_arg, "language": language_arg,
                 "all": {"type": "boolean", "description": "Auch schon übersetzte Texte mit ihrer Übersetzung"},
                 "offset": {"type": "integer", "description": "Ab dem wievielten Text (next_offset)"},
                 "limit": {"type": "integer", "description": f"Texte je Antwort, höchstens {TEXTS_MAX}"}}),
        lambda a, r: _get_translations(user, a))

    add("set_translations", "Übersetzungen eintragen",
        "Trägt Übersetzungen ein und wirkt sofort, auch in veröffentlichten Apps. Den Text genau wie in "
        "get_translations angeben, am besten alle Texte einer App in einem Aufruf (Grenze für Änderungen). "
        "Formatierung, Zeilenumbrüche und Platzhalter beibehalten; bleibt ein Text gleich (z. B. ein Eigenname), "
        "ihn unverändert als Übersetzung eintragen. Vorhandene Übersetzungen bleiben (kept_existing); overwrite=true "
        "nur, wenn die Person das ausdrücklich möchte, dann wird vorher eine Version gesichert.",
        _object({"app": app_arg, "language": language_arg,
                 "translations": {"type": "object", "additionalProperties": {"type": "string"},
                                  "description": "{Quelltext: Übersetzung}"},
                 "overwrite": {"type": "boolean", "description": "Vorhandene Übersetzungen ersetzen"}},
                ["app", "translations"]),
        write(lambda a, r: _set_translations(token, a, r)), read_only=False, destructive=True)

    def run_versions(args, request):
        app = _app(user, args.get("app"))
        return {"versions": [{"number": v.number, "note": v.note, "automatic": v.automatic,
                              "created_at": v.created_at.isoformat()} for v in app.versions.all()[:30]]}

    add("list_versions", "Versionen auflisten", "Gespeicherte Versionen einer App, neueste zuerst.",
        _object({"app": app_arg}, ["app"]), run_versions)

    def run_restore(args, request):
        app = _app(user, args.get("app"))
        version = AppVersion.objects.filter(app=app, number=args.get("number")).first()
        if version is None:
            raise ToolError("Diese Version gibt es nicht. Siehe list_versions.")
        kept = _restore(app, version, user)
        return {"restored": version.number, "app": ai_designer.summary(app), "kept_tables": kept}

    add("restore_version", "Version wiederherstellen",
        "Holt einen gespeicherten Stand zurück. Der jetzige Stand wird vorher selbst als Version gesichert. "
        "Stände, die Freigabe-Regeln ändern würden, werden abgelehnt.",
        _object({"app": app_arg, "number": {"type": "integer", "description": "Nummer der Version"}},
                ["app", "number"]), write(run_restore), read_only=False, destructive=True)

    def run_list_custom_blocks(args, request):
        return _list_custom_blocks()

    add("list_custom_blocks", "Eigene Bausteine auflisten",
        "Listet alle eigenen HTML-Bausteine (c-<slug>) mit ihren Einstellungen und Platzhaltern auf.",
        _object({}), run_list_custom_blocks)

    def run_save_custom_block(args, request):
        return _save_custom_block(user, args)

    add("save_custom_block", "Eigenen Baustein anlegen oder ändern",
        "Legt einen eigenen HTML-Baustein (c-<slug>) an oder aktualisiert ihn. Einstellungen können als "
        "JSON-Liste ([{key?, label, type?, default?, options?}]) oder Textzeilen übergeben werden.",
        _object({
            "name": {"type": "string", "description": "Anzeigename des Bausteins"},
            "slug": {"type": "string", "description": "Optional: bestehender Kurzname zum Aktualisieren"},
            "description": {"type": "string", "description": "Kurze Beschreibung"},
            "settings": {"description": "Einstellungen als JSON-Liste oder Textzeilen"},
            "html": {"type": "string", "description": "HTML mit {{ platzhalter }}-Marken"},
        }, ["name", "html"]), write(run_save_custom_block), read_only=False)

    def run_delete_custom_block(args, request):
        slug = str(args.get("slug") or "").strip()
        cb = CustomBlock.objects.filter(slug=slug, kind=CustomBlock.HTML).first()
        if cb is None:
            raise ToolError(f"Eigenen Baustein „{slug}“ gibt es nicht.")
        cb.delete()
        return {"deleted": True, "slug": slug}

    add("delete_custom_block", "Eigenen Baustein löschen",
        "Löscht einen eigenen HTML-Baustein anhand seines Kurznamens (slug).",
        _object({"slug": {"type": "string", "description": "Kurzname (slug) des Bausteins"}}, ["slug"]),
        write(run_delete_custom_block), read_only=False, destructive=True)
    return tools


def login(request):
    header = request.headers.get("Authorization", "")
    token = DesignerToken.find(header[7:].strip() if header.lower().startswith("bearer ") else "")
    if token is None:
        return unauthorized()
    if not token.user.is_active or not can_design(token.user):
        return JsonResponse({"error": "Dieses Konto hat kein Designer-Recht (mehr)."}, status=403)
    now = timezone.now()
    if not token.last_used or (now - token.last_used).total_seconds() > 60:
        DesignerToken.objects.filter(pk=token.pk).update(last_used=now)
    return token


def answer(request, token, message):
    from ..kern import audit

    info = {"name": "baukasten-designer", "title": "Baukasten: Designer", "instructions": INSTRUCTIONS}
    with audit.context(user=token.user, actor=f"KI-Zugang {token.name}", via="ki"):
        return dispatch(request, message, info, lambda: build_tools(token, request))


@csrf_exempt
def endpoint(request):
    return serve(request, login, answer)
