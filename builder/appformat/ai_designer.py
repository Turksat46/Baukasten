"""Apps mit einer KI nach Wahl bauen: Designer-Werkzeuge für den MCP-Server /mcp/designer/.

Eine KI (Claude, Cursor, n8n …) bekommt mit einem persönlichen Schlüssel (DesignerToken)
dieselben Rechte wie die Person im Designer und kann damit Apps anlegen und ändern.

Das Format ist das Versionsformat (versions.py), nur freundlicher: Kurznamen dürfen fehlen,
Auswahlwerte dürfen eine Liste sein, die App-Angaben stehen oben statt unter "app".
Jeder Fehler kommt mit Pfad und Erklärung zurück, damit die KI ihn selbst beheben kann.

Schutz:
- Neue Apps sind Entwürfe; veröffentlichen, Gruppen, öffentliche Seiten und API-Freigaben
  bleiben Sache eines Menschen im Designer (bestehende Einstellungen bleiben erhalten).
- Neue oder geänderte Skripte sind ausgeschaltet, bis jemand sie im Designer prüft.
- Vor jeder Änderung sichert der Baukasten eine Version; restore_version macht sie rückgängig.
- Automatisierungen nur mit dem Recht dafür; Schreibvorgänge je Schlüssel begrenzt.
"""
import copy
from datetime import time

from django.core.cache import cache
from django.db import transaction
from django.urls import reverse
from django.utils.text import slugify

from ..kern import app_i18n, audit, freigabe, freigaben
from ..kern.kontext import vorbelegung_problem
from . import versions
from ..bausteine.blocks import WIDTHS, all_types
from ..models import App, Field, Script, can_automate

LIMITS = {"entities": 30, "fields": 60, "pages": 30, "blocks": 100, "scripts": 30, "code": 100_000}
FIELD_TYPES = [key for key, _label in Field.TYPES]


class Invalid(Exception):
    """Die Definition ist ungültig; errors ist eine Liste von „Pfad: Erklärung“."""

    def __init__(self, errors, warnings=()):
        super().__init__("; ".join(errors))
        self.errors = list(errors)
        self.warnings = list(warnings)


# ---------- Lesen ----------

def export(app):
    """Eine App im Format der Werkzeuge (wie create_app/update_app es erwarten)."""
    data = versions.snapshot(app)
    meta = data.pop("app")
    data.pop("format", None)
    data.pop("queries", None)  # Abfragen pflegt nur der Designer (Datenquellen richtet der Betrieb ein)
    meta.pop("translations", None)
    meta.pop("groups", None)  # wer die App benutzen darf, legt nur ein Mensch fest
    for entity in data["entities"]:
        for f in entity["fields"]:
            if f["type"] in (Field.CHOICE, Field.CHECKLIST):
                f["choices"] = [c.strip() for c in (f["choices"] or "").splitlines() if c.strip()]
            else:
                f.pop("choices", None)
            if f["type"] not in (Field.REFERENCE, Field.CHECKLIST):
                f.pop("reference", None)
            if not f.get("formula"):
                f.pop("formula", None)
            if not f.get("default"):
                f.pop("default", None)
    result = {"slug": app.slug, **meta, "published": app.published, **data}
    if shared := shared_tables(app):
        result["available_shared_tables"] = shared
    return result


def shared_tables(app):
    """Tabellen anderer Apps, die diese App nur lesen darf (nur zur Auskunft, beim Ändern ignoriert)."""
    return [{"slug": ref, "name": freigaben.anzeigename(app, e), "read_only": True,
             "fields": [{"key": f.key, "label": f.label, "type": f.type} for f in e.fields.all()]}
            for ref, e in freigaben.fremde(app).items()]


def export_text(app):
    """Eine App in der Textform (builder/appformat/dsl), mit demselben Inhalt wie export()."""
    from . import dsl

    data = versions.snapshot(app)
    data.pop("queries", None)
    data.pop("baukasten_version", None)
    data["app"].pop("translations", None)
    data["app"].pop("groups", None)
    return dsl.dump(data)


def summary(app):
    return {"slug": app.slug, "name": app.name, "icon": app.icon, "kind": app.kind,
            "published": app.published, "tables": app.entities.count(), "pages": app.pages.count(),
            "scripts": app.scripts.count()}


# ---------- Prüfen und umwandeln ----------

def _unique(base, taken, sep):
    base = base or "x"
    slug, i = base, 2
    while slug in taken:
        slug = f"{base}{sep}{i}"
        i += 1
    taken.add(slug)
    return slug


def _bool(value, default):
    return default if value is None else bool(value)


def normalize(definition, app=None, kind=App.APP):
    """Prüft eine Definition und macht daraus einen Versionsstand. Gibt (stand, warnungen) zurück
    oder wirft Invalid mit allen Fehlern auf einmal."""
    errors, warnings = [], []
    if not isinstance(definition, dict):
        raise Invalid(["definition: erwartet wird ein JSON-Objekt."])
    data = copy.deepcopy(definition)
    if isinstance(data.get("app"), dict):  # Versionsformat (Download aus dem Designer) annehmen
        data = {**data["app"], **{k: v for k, v in data.items() if k not in ("app", "format")}}
    current = versions.snapshot(app) if app else None

    name = str(data.get("name") or (app.name if app else "")).strip()
    if not name:
        errors.append("name: Die App braucht einen Namen.")
    meta = {"name": name[:80], "description": str(data.get("description") or "")[:200],
            "icon": str(data.get("icon") or (app.icon if app else "📦"))[:8], "kind": kind}

    # Tabellen: fehlen sie, bleibt es beim jetzigen Stand
    if "entities" not in data and current:
        entities = current["entities"]
    else:
        entities = _entities(data.get("entities", []), errors, warnings)
    # je Tabelle: Feld-Key -> Zieltabelle (nur bei Verweisen, sonst None)
    entity_fields = {e["slug"]: {f["key"]: f.get("reference") for f in e["fields"]} for e in entities}
    own = set(entity_fields)
    foreign = _foreign_tables(app, current)
    for ref, fields in foreign.items():
        entity_fields[ref] = fields or {}
    _check_references(entities, errors, foreign)

    if kind == App.AUTOMATION and data.get("pages"):
        errors.append("pages: Automatisierungen haben keine Seiten.")
    if "pages" not in data and current:
        pages = current["pages"]
    else:
        pages = [] if kind == App.AUTOMATION else _pages(data.get("pages", []), entity_fields, errors, warnings)
    for ref in sorted(_used_foreign(entities, pages) & {r for r, f in foreign.items() if f is None}):
        warnings.append(f"„{ref}“: Diese Tabelle einer anderen App ist nicht (mehr) freigegeben; Verweise und "
                        "Bausteine darauf bleiben leer, bis jemand sie im Designer der anderen App freigibt.")

    if kind == App.APP and not pages:
        warnings.append("pages: Die App hat keine Seiten; Nutzer sehen dann nichts. Tipp: eine Seite mit einem "
                        "Baustein „table“ je Tabelle.")
    snapshot = {"format": versions.FORMAT, "app": meta, "entities": entities, "pages": pages}
    if "scripts" in data:
        snapshot["scripts"] = _scripts(data["scripts"], kind, {p["slug"] for p in pages}, own,
                                       errors, warnings)
    if errors:
        raise Invalid(errors, warnings)
    return snapshot, warnings


def _used_foreign(entities, pages):
    """Adressen „app:tabelle“, die Verweisfelder und Bausteine nennen."""
    refs = {f.get("reference") for e in entities for f in e["fields"]}
    types = all_types()
    for block in (b for p in pages for b in p["layout"] if isinstance(b, dict) and b.get("type") in types):
        props = block.get("props") if isinstance(block.get("props"), dict) else {}
        refs |= {props.get(spec["key"]) for spec in types[block["type"]].fields
                 if spec["type"] == "entity" and isinstance(props.get(spec["key"]), str)}
    return {ref for ref in refs if freigaben.ist_fremd(ref)}


def _foreign_tables(app, current):
    """{Adresse: {Feld: Zieltabelle}} der freigegebenen Tabellen anderer Apps. None statt der Felder: die App
    nutzt die Tabelle schon, darf sie aber nicht (mehr) lesen. Eine KI darf solche Stellen stehen lassen,
    aber keine neuen, nicht freigegebenen Tabellen ansprechen (und erfährt nicht, ob es sie gibt)."""
    if app is None:
        return {}
    result = {ref: {f.key: freigaben.adresse(app, f.reference) if f.reference_id else None for f in e.fields.all()}
              for ref, e in freigaben.fremde(app).items()}
    for ref in _used_foreign(current["entities"], current["pages"]):
        result.setdefault(ref, None)
    return result


def _approvals(raw, ftype, choices, path, errors):
    try:
        rules = freigabe.saubere_regeln(raw)
    except ValueError as exc:
        errors.append(f"{path}.approvals: {exc}")
        return []
    values = [c.strip() for c in choices.splitlines()]
    if ftype != Field.CHOICE or any(r["value"] not in values for r in rules):
        errors.append(f"{path}.approvals: Freigabe-Regeln gibt es nur für Auswahlwerte (choices) eines Auswahlfelds.")
    return rules


def _entities(raw, errors, warnings):
    if not isinstance(raw, list):
        errors.append("entities: erwartet wird eine Liste von Tabellen.")
        return []
    if len(raw) > LIMITS["entities"]:
        errors.append(f"entities: höchstens {LIMITS['entities']} Tabellen.")
    result, slugs = [], set()
    for i, item in enumerate(raw[:LIMITS["entities"]]):
        path = f"entities[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{path}: erwartet wird ein Objekt mit name und fields.")
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            errors.append(f"{path}.name: Jede Tabelle braucht einen Namen.")
        slug = _unique(slugify(str(item.get("slug") or name))[:50] or "tabelle", slugs, "-")
        fields_raw = item.get("fields")
        if not isinstance(fields_raw, list) or not fields_raw:
            errors.append(f"{path}.fields: Jede Tabelle braucht mindestens ein Feld.")
            fields_raw = []
        if len(fields_raw) > LIMITS["fields"]:
            errors.append(f"{path}.fields: höchstens {LIMITS['fields']} Felder je Tabelle.")
        fields, keys = [], set()
        for j, f in enumerate(fields_raw[:LIMITS["fields"]]):
            fpath = f"{path}.fields[{j}]"
            if not isinstance(f, dict):
                errors.append(f"{fpath}: erwartet wird ein Objekt mit label und type.")
                continue
            label = str(f.get("label") or "").strip()
            if not label:
                errors.append(f"{fpath}.label: Jedes Feld braucht eine Bezeichnung.")
            ftype = str(f.get("type") or Field.TEXT).strip().lower()
            if ftype not in FIELD_TYPES:
                errors.append(f"{fpath}.type: „{ftype}“ gibt es nicht. Erlaubt: {', '.join(FIELD_TYPES)}.")
            key = _unique(slugify(str(f.get("key") or label)).replace("-", "_")[:50] or "feld", keys, "_")
            choices = f.get("choices") or ""
            if isinstance(choices, list):
                choices = "\n".join(str(c).strip() for c in choices if str(c).strip())
            choices = str(choices)
            if ftype == Field.CHOICE and not choices.strip():
                errors.append(f"{fpath}.choices: Ein Auswahlfeld braucht Auswahlwerte (Liste von Texten).")
            reference = f.get("reference") if ftype in (Field.REFERENCE, Field.CHECKLIST) else None
            if ftype == Field.REFERENCE and not reference:
                errors.append(f"{fpath}.reference: Ein Verweis braucht den Kurznamen (slug) der Zieltabelle.")
            default = f.get("default")
            default = ("ja" if default else "nein") if isinstance(default, bool) else str(default if default is not None else "")
            default = default.strip()[:200]
            problem = vorbelegung_problem(ftype, default, choices)
            if problem:
                warnings.append(f"{fpath}.default: {problem}")
            if ftype == Field.CHECKLIST and bool(choices.strip()) == bool(reference):
                errors.append(f"{fpath}: Eine Checkliste braucht entweder choices (Prüfpunkte) oder reference (Tabelle "
                              "mit den Prüfpunkten), nicht beides.")
            elif ftype == Field.CHECKLIST and freigaben.ist_fremd(reference):
                errors.append(f"{fpath}.reference: Prüfpunkte kommen aus einer Tabelle dieser App.")
            fields.append({"key": key, "label": label[:80] or key, "type": ftype, "required": bool(f.get("required")),
                           "choices": choices[:5000], "reference": str(reference)[:101] if reference else None,
                           "show_in_list": _bool(f.get("show_in_list"), True),
                           "show_in_form": _bool(f.get("show_in_form"), True),
                           "formula": str(f.get("formula") or "").strip()[:200], "default": default, "order": j + 1})
            if f.get("approvals"):
                fields[-1]["approvals"] = _approvals(f["approvals"], ftype, choices, fpath, errors)
        result.append({"slug": slug, "name": name[:80] or slug,
                       "allow_create": _bool(item.get("allow_create"), True),
                       "allow_edit": _bool(item.get("allow_edit"), True),
                       "allow_delete": _bool(item.get("allow_delete"), True),
                       "api_enabled": False, "fields": fields})
    return result


def _check_references(entities, errors, foreign=()):
    slugs = {e["slug"] for e in entities} | set(foreign)
    for i, e in enumerate(entities):
        for j, f in enumerate(e["fields"]):
            if f["type"] in (Field.REFERENCE, Field.CHECKLIST) and f["reference"] and f["reference"] not in slugs:
                errors.append(f"entities[{i}].fields[{j}].reference: Eine Tabelle „{f['reference']}“ gibt es nicht. "
                              f"Vorhanden: {', '.join(sorted(slugs)) or 'keine'}.")


def _pages(raw, entity_fields, errors, warnings):
    if not isinstance(raw, list):
        errors.append("pages: erwartet wird eine Liste von Seiten.")
        return []
    if len(raw) > LIMITS["pages"]:
        errors.append(f"pages: höchstens {LIMITS['pages']} Seiten.")
    types = all_types()
    result, slugs = [], set()
    for i, page in enumerate(raw[:LIMITS["pages"]]):
        path = f"pages[{i}]"
        if not isinstance(page, dict):
            errors.append(f"{path}: erwartet wird ein Objekt mit title und layout.")
            continue
        title = str(page.get("title") or "").strip()
        if not title:
            errors.append(f"{path}.title: Jede Seite braucht einen Titel.")
        slug = _unique(slugify(str(page.get("slug") or title))[:50] or "seite", slugs, "-")
        layout = page.get("layout") or []
        if not isinstance(layout, list):
            errors.append(f"{path}.layout: erwartet wird eine Liste von Bausteinen.")
            layout = []
        if len(layout) > LIMITS["blocks"]:
            errors.append(f"{path}.layout: höchstens {LIMITS['blocks']} Bausteine je Seite.")
        for j, block in enumerate(layout[:LIMITS["blocks"]]):
            _check_block(block, f"{path}.layout[{j}]", types, entity_fields, errors, warnings)
        result.append({"slug": slug, "title": title[:80] or slug, "show_in_nav": _bool(page.get("show_in_nav"), True),
                       "public": False, "order": i + 1, "layout": layout[:LIMITS["blocks"]],
                       "display": "shopfloor" if page.get("display") == "shopfloor" else "standard"})
    # Verweise auf Seiten (Button „Seite öffnen“) erst prüfen, wenn alle Kurznamen feststehen
    for i, page in enumerate(result):
        for j, block in enumerate(page["layout"]):
            target = (block.get("props") or {}).get("page") if isinstance(block, dict) else None
            if target and target not in slugs:
                errors.append(f"pages[{i}].layout[{j}].props.page: Eine Seite „{target}“ gibt es nicht. "
                              f"Vorhanden: {', '.join(sorted(slugs))}.")
    return result


def _check_block(block, path, types, entity_fields, errors, warnings):
    if not isinstance(block, dict) or block.get("type") not in types:
        found = block.get("type") if isinstance(block, dict) else block
        errors.append(f"{path}.type: Den Baustein „{found}“ gibt es nicht. Erlaubt: {', '.join(types)}.")
        return
    if block.get("width") not in (None, *WIDTHS):
        errors.append(f"{path}.width: erlaubt sind {', '.join(map(str, WIDTHS))} (Spalten von 12).")
    props = block.get("props") if isinstance(block.get("props"), dict) else {}
    specs = {spec["key"]: spec for spec in types[block["type"]].fields}
    for key in props:
        if key not in specs:
            warnings.append(f"{path}.props.{key}: Diese Einstellung kennt der Baustein „{block['type']}“ nicht; "
                            f"sie wird ignoriert. Bekannt: {', '.join(specs) or 'keine'}.")
    for key, spec in specs.items():
        value = props.get(key)
        if value in (None, ""):
            continue
        if spec["type"] == "entity" and spec.get("own") and freigaben.ist_fremd(value):
            errors.append(f"{path}.props.{key}: „{value}“ gehört zu einer anderen App und lässt sich nur lesen; der "
                          f"Baustein „{block['type']}“ braucht eine eigene Tabelle.")
        elif spec["type"] == "entity" and value not in entity_fields:
            errors.append(f"{path}.props.{key}: Eine Tabelle „{value}“ gibt es nicht. "
                          f"Vorhanden: {', '.join(sorted(entity_fields)) or 'keine'}.")
        elif spec["type"] == "field":
            entity = field_entity(spec, specs, props, entity_fields)
            unreadable = freigaben.ist_fremd(entity) and not entity_fields.get(entity)
            if entity in entity_fields and not unreadable and value not in entity_fields[entity]:
                errors.append(f"{path}.props.{key}: Die Tabelle „{entity}“ hat kein Feld „{value}“. "
                              f"Vorhanden: {', '.join(sorted(entity_fields[entity]))}.")
        elif spec["type"] == "select":
            allowed = [str(option[0]) for option in spec.get("options", [])]
            if allowed and str(value) not in allowed:
                errors.append(f"{path}.props.{key}: „{value}“ ist nicht erlaubt. Erlaubt: {', '.join(allowed)}.")


def field_entity(spec, specs, props, entity_fields, depth=0):
    """Zu welcher Tabelle gehört eine Feld-Einstellung? Standard: die Einstellung „entity“.
    Mit "of" eine andere Tabellen-Einstellung oder, wenn "of" ein Verweisfeld nennt, dessen Zieltabelle."""
    of = spec.get("of", "entity")
    parent = specs.get(of)
    if parent and parent["type"] == "field" and depth < 3:
        owner = field_entity(parent, specs, props, entity_fields, depth + 1)
        return (entity_fields.get(owner) or {}).get(props.get(of))
    return props.get(of)


def _scripts(raw, kind, pages, entity_fields, errors, warnings):
    if not isinstance(raw, list):
        errors.append("scripts: erwartet wird eine Liste von Skripten.")
        return []
    triggers = Script.AUTOMATION_TRIGGERS if kind == App.AUTOMATION else Script.APP_TRIGGERS
    languages = (Script.PYTHON,) if kind == App.AUTOMATION else (Script.PYTHON, Script.JAVASCRIPT)
    result, slugs = [], set()
    for i, item in enumerate(raw[:LIMITS["scripts"]]):
        path = f"scripts[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{path}: erwartet wird ein Objekt mit name, trigger und code.")
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            errors.append(f"{path}.name: Jedes Skript braucht einen Namen.")
        language = str(item.get("language") or Script.PYTHON)
        trigger = str(item.get("trigger") or triggers[0])
        if language not in languages:
            errors.append(f"{path}.language: erlaubt: {', '.join(languages)}.")
        if trigger not in triggers:
            errors.append(f"{path}.trigger: „{trigger}“ ist hier nicht erlaubt. Erlaubt: {', '.join(triggers)}.")
        if language == Script.JAVASCRIPT and trigger in Script.PYTHON_ONLY:
            errors.append(f"{path}.trigger: JavaScript läuft nur beim Öffnen einer Seite (page) oder per Button.")
        code = str(item.get("code") or "")
        if len(code) > LIMITS["code"]:
            errors.append(f"{path}.code: höchstens {LIMITS['code']} Zeichen.")
        page, entity = item.get("page"), item.get("entity")
        if page and page not in pages:
            errors.append(f"{path}.page: Eine Seite „{page}“ gibt es nicht.")
        if entity and entity not in entity_fields:
            errors.append(f"{path}.entity: Eine Tabelle „{entity}“ gibt es nicht.")
        daily = item.get("daily_time")
        if trigger == Script.DAILY:
            try:
                time.fromisoformat(str(daily))
            except ValueError:
                errors.append(f"{path}.daily_time: Uhrzeit als „HH:MM“ angeben.")
        result.append({
            "slug": _unique(slugify(str(item.get("slug") or name))[:50] or "skript", slugs, "-"),
            "name": name[:80], "language": language, "trigger": trigger, "page": page or None,
            "entity": entity or None, "interval_minutes": int(item.get("interval_minutes") or 60),
            "enabled": False, "code": code, "daily_time": str(daily) if daily else None,
            "weekdays_only": bool(item.get("weekdays_only")), "timeout_minutes": int(item.get("timeout_minutes") or 30),
        })
    return result


def _protect_approvals(snapshot, app):
    new = {(e["slug"], f["key"]): f for e in snapshot["entities"] for f in e["fields"]}
    warnings = []
    for slug, key in Field.objects.filter(entity__app=app, approvals=[]).values_list("entity__slug", "key"):
        # Regeln vorschlagen darf die KI nur mit einem neuen Feld: An einem vorhandenen sperrten sie Einträge,
        # ohne dass ein Mensch das wollte.
        if new.get((slug, key), {}).pop("approvals", None):
            warnings.append(f"entities.{slug}.fields.{key}: Freigabe-Regeln an einem vorhandenen Feld legt nur ein "
                            "Mensch im Designer an; die Angabe wurde weggelassen.")
    kept_entities, errors = {e["slug"] for e in snapshot["entities"]}, []
    for field in Field.objects.filter(entity__app=app).exclude(approvals=[]).select_related("entity"):
        slug = field.entity.slug
        item = new.get((slug, field.key))
        if item is None:
            if slug in kept_entities:  # fehlende Tabellen bleiben beim Einspielen samt Feldern bestehen
                errors.append(f"entities.{slug}.fields.{field.key}: Das Feld hat Freigabe-Regeln und darf nur im "
                              "Designer entfernt werden.")
            continue
        values = [c.strip() for c in item["choices"].splitlines()]
        lost = [r["value"] for r in field.approvals if r["value"] not in values]
        if item["type"] != field.type or lost:
            errors.append(f"entities.{slug}.fields.{field.key}: Typ und geschützte Werte ({', '.join(lost) or 'alle'}) "
                          "müssen bleiben, solange im Designer Freigabe-Regeln dafür stehen.")
        item["approvals"] = copy.deepcopy(field.approvals)
    if errors:
        raise Invalid(errors)
    return warnings


def protect(snapshot, app):
    """Was nur Menschen freigeben: öffentliche Seiten, Seitenrechte („Sichtbar für“: Gruppen und
    „Nur Eigentümer“), API-Freigaben und geprüfte Skripte bleiben, wie sie im Designer eingestellt
    sind; alles Neue ist aus bzw. für alle mit Zugriff auf die App sichtbar. Vorhandene Freigabe-Regeln
    bleiben ebenso; würde die Änderung sie aushebeln (Feld, Typ oder Wert weg), wird sie abgelehnt.
    Ändert snapshot und gibt Hinweise zurück."""
    if app is None:
        return []
    warnings = _protect_approvals(snapshot, app)
    existing = {p.slug: p for p in app.pages.prefetch_related("groups")}
    for page in snapshot["pages"]:
        old = existing.get(page["slug"])
        page["owner_only"] = bool(old and old.owner_only)
        page["public"] = bool(old and old.public and not old.owner_only)
        page["groups"] = sorted(g.name for g in old.groups.all()) if old else []
    api = set(app.entities.filter(api_enabled=True).values_list("slug", flat=True))
    for entity in snapshot["entities"]:
        entity["api_enabled"] = entity["slug"] in api
    if "scripts" in snapshot:
        approved = {sc.slug: sc for sc in app.scripts.all()}
        for item in snapshot["scripts"]:
            old = approved.get(item["slug"])
            unchanged = old and old.code == item["code"] and old.trigger == item["trigger"] \
                and old.language == item["language"]
            item["enabled"] = bool(unchanged and old.enabled)
    return warnings


# ---------- Schreiben ----------

def check_rate(token):
    """Höchstens BAUKASTEN_AI_WRITES Änderungen je Schlüssel in 10 Minuten."""
    from ..kern import platform

    limit = platform.value("ai_writes")
    if not limit:
        return True
    key = f"baukasten-ki:{token.pk}"
    cache.add(key, 0, 600)
    try:
        return cache.incr(key) <= limit
    except ValueError:
        cache.set(key, 1, 600)
        return True


@transaction.atomic
def create(user, definition, label):
    kind = App.AUTOMATION if (definition or {}).get("kind") == App.AUTOMATION else App.APP
    if kind == App.AUTOMATION and not can_automate(user):
        raise Invalid(["kind: Automatisierungen darf nur die Gruppe „Automatisierer“ anlegen."])
    snapshot, warnings = normalize(definition, kind=kind)
    with audit.quiet():  # eine Zusammenfassung unten statt Einzeleinträgen
        app = App.objects.create(name=snapshot["app"]["name"], kind=kind, created_by=user)
    try:
        versions.apply(app, snapshot)
    except versions.InvalidSnapshot as exc:
        raise Invalid([f"definition: {exc}"], warnings) from exc
    versions.create_version(app, user, f"Angelegt über den KI-Zugang „{label}“"[:200], automatic=True)
    warnings += versions.missing_shares(app)
    audit.log("create", "app", app=app, target_id=app.pk, label=app.name,
              note=f"{app.entities.count()} Tabellen, {app.pages.count()} Seiten, {app.scripts.count()} Skripte")
    return app, warnings


@transaction.atomic
def update(user, app, definition, label):
    snapshot, warnings = normalize(definition, app=app, kind=app.kind)
    warnings += protect(snapshot, app)
    snapshot["app"].pop("translations", None)
    before = versions.create_version(app, user, f"Vor Änderung über den KI-Zugang „{label}“"[:200], automatic=True)
    try:
        kept = versions.apply(app, snapshot)
    except versions.InvalidSnapshot as exc:
        raise Invalid([f"definition: {exc}"], warnings) from exc
    audit.log("update", "app", app=app, target_id=app.pk, label=app.name,
              note=f"Ganze App neu gesetzt; vorher gesichert als Version {before.number}")
    return before, kept, warnings


@transaction.atomic
def translate(user, app, language, table, label, overwrite=False):
    """Übersetzungen eintragen (app_i18n.merge). Ersetzt der Aufruf vorhandene, sichert er vorher eine Version."""
    # Sperren und neu lesen: Eine KI schickt gern mehrere Portionen gleichzeitig.
    app = App.objects.select_for_update().get(pk=app.pk)
    before = app.translations
    result = app_i18n.merge(app, language, table, overwrite)
    if not result["new"] and not result["replaced"]:
        return app, result, None
    version = None
    if result["replaced"]:
        after, app.translations = app.translations, before
        version = versions.create_version(app, user, f"Vor Übersetzung über den KI-Zugang „{label}“"[:200], automatic=True)
        app.translations = after
    app.save(update_fields=["translations"])
    audit.log("update", "app", app=app, target_id=app.pk, label=app.name,
              note=f"Übersetzungen ({language}): {len(result['new'])} eingetragen, {len(result['replaced'])} ersetzt")
    return app, result, version


def designer_url(request, app):
    return request.build_absolute_uri(reverse("designer_app", args=[app.slug]))
