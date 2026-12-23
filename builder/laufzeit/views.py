"""Laufzeit: das, was Nutzer einer fertigen App sehen."""
import csv
import json
import re
import secrets
import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db.models import TextField
from django.db.models.functions import Cast
from django.http import Http404, HttpResponse, JsonResponse, StreamingHttpResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.utils.translation import gettext as _
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST

from ..anbindung import datasources
from .. import hooks
from ..schnittstellen import openapi
from ..kern import app_i18n, audit, checkliste, freigabe, freigaben, kontext, platform
from ..bausteine.blocks import (all_types, display_value, person, reference_labels, render_block, render_layout,
                                table_rights)
from ..kern.forms import RecordForm
from ..kern.geraete import GeraeteNutzer
from ..models import App, Field, HomeWidget, Page, Record, Script, can_design
from ..kern.page_path import set_page_path
from ..kern.policy import (AENDERN, ANLEGEN, AUSFUEHREN, BEARBEITEN, BENUTZEN, EXPORTIEREN, IMPORTIEREN, LESEN, LOESCHEN, SEHEN, darf,
                           darf_lesen_in, pruefe, sichtbare_seiten)
from ..scripting import python as python_scripts
from ..scripting.ops import OpsError, TableOps, delete_records
from ..scripting.triggers import execute, page_scripts, run_page

def get_app(request, slug):
    app = get_object_or_404(App, slug=slug, kind=App.APP)  # Automatisierungen haben keine Seiten
    pruefe(request.user, BENUTZEN, app)
    app_i18n.activate(app)  # Texte der App in der Sprache der Person anzeigen
    return app


def deny(request):
    """Ohne Anmeldung zur Anmeldung, sonst 403."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    raise PermissionDenied


def permission_denied(request, exception=None):
    """Eigene Seite für Fehler 403: sagt, was fehlt, wer helfen kann, und führt zurück."""
    context = {}
    match = getattr(request, "resolver_match", None)
    slug = match.kwargs.get("app") if match else None
    app = App.objects.filter(slug=slug).select_related("created_by").first() if isinstance(slug, str) else None
    if app is not None and request.user.is_authenticated:
        owner = app.created_by
        context["app"] = app
        context["owner"] = (owner.get_full_name() or owner.get_username()) if owner else ""
        start = reverse("page", args=[app.slug]) if app.kind == App.APP else ""
        if start and start != request.path and darf(request.user, BENUTZEN, app):
            context["app_url"] = start
    return render(request, "403.html", context, status=403)


def runtime_access(request, slug):
    """App für die Laufzeit: (app, guest) oder eine Antwort (Anmeldung, zu viele Anfragen).

    guest=True heißt: Die Person darf die App nicht regulär benutzen (nicht angemeldet oder
    nicht in den Gruppen) und bekommt nur öffentliche Seiten und was auf ihnen steht."""
    app = get_object_or_404(App, slug=slug, kind=App.APP)
    if darf(request.user, BENUTZEN, app):
        app_i18n.activate(app)
        return app, False
    if not app.published or not app.pages.filter(public=True).exists():
        return deny(request)
    if not guest_allowed(request):
        return HttpResponse(_("Zu viele Anfragen. Bitte versuche es gleich noch einmal."), status=429,
                            headers={"Retry-After": "60"})
    app_i18n.activate(app)
    return app, True


def guest_allowed(request):
    """Anfragebegrenzung für Gäste je Adresse und Minute (PUBLIC_RATE, änderbar unter /admin/)."""
    from ..kern import platform

    limit = platform.value("public_rate")
    if not limit:
        return True
    from ..kern.security import client_ip

    key = f"oeffentlich:{client_ip(request)}:{int(time.time() // 60)}"
    cache.add(key, 0, 90)
    try:
        return cache.incr(key) <= limit
    except ValueError:
        cache.set(key, 1, 90)
        return True


def safe_next(request, fallback):
    target = request.POST.get("next") or request.GET.get("next") or ""
    if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return target
    return fallback


# Breiten der Widgets auf der Startseite in Spalten von 12: ein Drittel, halb, zwei Drittel, ganz
WIDGET_WIDTHS = (4, 6, 8, 12)

PINNABLE_WIDGET_TYPES = {
    "stat", "progress", "chart", "donut", "line", "timeline", "notice",
    "table", "cards", "checklist", "query", "output",
    "scatter", "boxplot", "heatmap", "histogram", "spec_chart",
}


def _is_pinnable(block):
    btype = block.get("type") or ""
    return btype in PINNABLE_WIDGET_TYPES or btype.startswith(("c-", "x-"))


def _block_label(block, types_map):
    props = block.get("props") or {}
    btype = types_map.get(block.get("type"))
    fallback = str(btype.label) if btype else str(block.get("type") or "")
    return str(props.get("title") or props.get("label") or props.get("text") or fallback).strip()[:80]


@login_required
def home(request):
    apps = [a for a in App.objects.prefetch_related("pages", "scripts", "queries") if darf(request.user, BENUTZEN, a)]
    app_ids = {a.pk for a in apps}
    types_map = all_types()
    for app in apps:
        pages = list(sichtbare_seiten(request.user, app))
        app.visible_pages = pages
        app.page_count = sum(1 for p in pages if p.show_in_nav)
        app.tone = sum(map(ord, app.slug)) % 5 + 1  # feste Farbe je App für die Kachel
        notices = []
        for p in pages:
            for b in p.layout or []:
                if b.get("type") == "notice":
                    props = b.get("props") or {}
                    text = str(props.get("text") or props.get("title") or "").strip()
                    if text:
                        notices.append({"page": p.title, "text": text[:100]})
                        if len(notices) >= 2:
                            break
            if len(notices) >= 2:
                break
        app.page_notices = notices
        if darf(request.user, BEARBEITEN, app):
            script_errors = sum(1 for s in app.scripts.all() if s.failures > 0)
            query_errors = sum(1 for q in app.queries.all() if q.last_sync_at and not q.last_sync_ok)
            app.error_count = script_errors + query_errors
        else:
            app.error_count = 0

    widgets = []
    pinned_keys = set()
    visible_ids = {p.pk for app in apps for p in app.visible_pages}
    for w in HomeWidget.objects.filter(user=request.user).select_related("page", "page__app"):
        if w.page.app_id not in app_ids or w.page_id not in visible_ids:
            continue
        block = next((b for b in (w.page.layout or []) if b.get("id") == w.block_id), None)
        if block is None:
            continue
        pinned_keys.add((w.page_id, w.block_id))
        w.display_title = w.title or _block_label(block, types_map)
        w.col_width = w.width if w.width in WIDGET_WIDTHS else 4
        widgets.append(w)

    # Widget-Auswahl wie unter Android: je App eine Gruppe mit allen anpinnbaren Bausteinen.
    widget_groups = []
    for app in apps:
        items = []
        for p in app.visible_pages:
            for b in p.layout or []:
                bid = b.get("id")
                if not bid or not _is_pinnable(b) or (p.pk, bid) in pinned_keys:
                    continue
                btype = types_map.get(b.get("type"))
                items.append({
                    "value": f"{p.pk}:{bid}",
                    "label": _block_label(b, types_map),
                    "page": p.title,
                    "kind": str(btype.label) if btype else str(b.get("type") or ""),
                    "preview_url": reverse("page_block", args=[app.slug, p.slug, bid]),
                })
        if items:
            widget_groups.append({"app": app, "items": items})

    from . import startseite

    usage = startseite.nutzung(request.user, apps)
    new_ids = startseite.neue_apps(request.user, apps, usage)
    for app in apps:
        app.is_new = app.pk in new_ids
        app.favorite = bool(usage.get(app.pk) and usage[app.pk].favorite)
    apps.sort(key=lambda a: not a.favorite)  # Favoriten zuerst, sonst Reihenfolge wie bisher

    # Für Designer: Anlege-Fenster „Neue App bauen“ und „Weiterbearbeiten: ‹App›“
    new_app_form = continue_app = None
    if can_design(request.user):
        from ..entwurf.designer import new_app_initial
        from ..kern.forms import NewAppForm

        new_app_form = NewAppForm(initial=new_app_initial(request.user), user=request.user)
        continue_app = startseite.weiter_bearbeiten(request.user)

    hour = timezone.localtime().hour
    greeting = _("Guten Morgen") if 5 <= hour < 11 else _("Guten Tag") if hour < 18 else _("Guten Abend")
    return render(request, "builder/home.html", {
        "apps": apps, "greeting": greeting, "today": timezone.localdate(),
        "drafts": sum(1 for a in apps if not a.published), "show_search": bool(apps),
        "favorites": sum(1 for a in apps if a.favorite),
        "recent": startseite.zuletzt(apps, usage),
        "tasks": startseite.fuer_mich(request.user, apps),
        "search_index": startseite.suchindex(apps),
        "new_app_form": new_app_form, "continue_app": continue_app,
        "widgets": widgets, "widget_groups": widget_groups,
        "widget_sizes": [(4, "⅓", _("Ein Drittel breit")), (6, "½", _("Halb breit")),
                         (8, "⅔", _("Zwei Drittel breit")), (12, _("Ganz"), _("Ganze Breite"))],
    })


@login_required
@require_POST
def home_widget_add(request):
    target = str(request.POST.get("target") or "").strip()
    page_id, sep, block_id = target.partition(":")
    if not sep or not page_id.isdigit() or not block_id:
        messages.error(request, _("Bitte einen gültigen Baustein auswählen."))
        return redirect("home")
    page = get_object_or_404(Page.objects.select_related("app"), pk=int(page_id))
    pruefe(request.user, SEHEN, page)
    pruefe(request.user, BENUTZEN, page.app)  # Gäste pinnen nichts an
    block = next((b for b in (page.layout or []) if b.get("id") == block_id), None)
    if block is None or not _is_pinnable(block):
        messages.error(request, _("Dieser Baustein kann nicht als Widget angepinnt werden."))
        return redirect("home")
    width = int(block.get("width") or 4)
    if width not in WIDGET_WIDTHS:
        width = 6 if width >= 6 else 4
    # Neue Widgets kommen ans Ende, die Anordnung der vorhandenen bleibt
    last = HomeWidget.objects.filter(user=request.user).order_by("-order").values_list("order", flat=True).first()
    HomeWidget.objects.get_or_create(
        user=request.user, page=page, block_id=block_id,
        defaults={"title": _block_label(block, all_types()), "width": width,
                  "order": 0 if last is None else last + 1},
    )
    return redirect("home")


@login_required
@require_POST
def home_widget_remove(request, pk):
    get_object_or_404(HomeWidget, pk=pk, user=request.user).delete()
    return redirect("home")


@login_required
@require_POST
def home_widgets_arrange(request):
    """Reihenfolge und Breite der eigenen Widgets speichern („Anordnen“ auf der Startseite).

    Erwartet {"widgets": [{"id": 3, "width": 6}, …]} in der gewünschten Reihenfolge.
    Fremde oder unbekannte Widgets und ungültige Breiten werden übergangen."""
    try:
        items = json.loads(request.body).get("widgets")
        if not isinstance(items, list):
            raise ValueError
    except (ValueError, AttributeError):
        return JsonResponse({"error": _("Ungültige Daten.")}, status=400)
    own = {w.pk: w for w in HomeWidget.objects.filter(user=request.user)}
    changed = []
    for item in items:
        widget = own.pop(item.get("id"), None) if isinstance(item, dict) else None
        if widget is None:
            continue
        if item.get("width") in WIDGET_WIDTHS:
            widget.width = item["width"]
        widget.order = len(changed)
        changed.append(widget)
    for widget in own.values():  # nicht mitgeschickte Widgets (z. B. gerade unsichtbare) ans Ende
        widget.order = len(changed)
        changed.append(widget)
    HomeWidget.objects.bulk_update(changed, ["width", "order"])
    return JsonResponse({"ok": True})


def runtime_config(request, app, page, blocks):
    """Was der Browser für JavaScript-Skripte und automatische Aktualisierung braucht."""
    js_page = [{"slug": sc.slug, "name": sc.name, "code": sc.code}
               for sc in page_scripts(app, page, language=Script.JAVASCRIPT)]
    used = {b.get("props", {}).get("script") for b in (page.layout if page else [])
            if b.get("type") == "button" and b.get("props", {}).get("target") == "script"}
    js_buttons = {sc.slug: {"slug": sc.slug, "name": sc.name, "code": sc.code}
                  for sc in app.scripts.filter(language=Script.JAVASCRIPT, trigger=Script.BUTTON, enabled=True, slug__in=used)}
    refresh = any(b["refresh"] or b.get("lazy") for b in blocks)
    if not (js_page or js_buttons or refresh):
        return None
    return {
        "sandbox": reverse("script_sandbox"), "bridge": reverse("script_bridge", args=[app.slug]),
        "block_url": reverse("page_block", args=[app.slug, page.slug, "BLOCK"]) if page else "",
        "csrf": get_token(request), "scripts": js_page, "buttons": js_buttons,
        "timeout": int(platform.value("script_timeout") * 1000), "page": page.slug if page else "",
        "user": python_scripts.user_info(request.user), "show_errors": darf(request.user, BEARBEITEN, app),
    }


def _interactive(blocks):
    """Braucht die Seite die Skripte für interaktive Bausteine (Drag-and-drop, Checkliste …)?"""
    types = all_types()
    return any(getattr(types.get(b.get("type")), "action", None) for b in blocks)


def nav_pages(app, guest, user=None):
    pages = app.pages.filter(show_in_nav=True)
    return pages.filter(public=True) if guest else sichtbare_seiten(user, app, pages)


def visible_page(request, app, guest, slug):
    """Die aufgerufene Seite, wenn die Person sie sehen darf: (Seite, None) oder (None, Antwort).
    Ohne Kurznamen die erste Seite, die sie sehen darf."""
    if not slug:
        if guest:  # Gäste: wie bisher die erste Seite, sonst zur Anmeldung (siehe page())
            return app.home_page, None
        return sichtbare_seiten(request.user, app).order_by("order", "id").first(), None
    current = get_object_or_404(app.pages, slug=slug)
    if darf(request.user, SEHEN, current):
        return current, None
    return None, deny(request)


def page(request, app, page=None):
    access = runtime_access(request, app)
    if isinstance(access, HttpResponse):
        return access
    app, guest = access
    current, denied = visible_page(request, app, guest, page)
    if denied:
        return denied
    if guest and not (current and current.public):
        return deny(request)
    if not guest:
        from .startseite import merke_besuch

        merke_besuch(request.user, app, current)
    overrides, notes, errors = run_page(request, app, current) if current else ({}, [], [])
    blocks = render_layout(request, app, current, overrides=overrides,
                           lazy=settings.BAUKASTEN_LAZY_QUERIES) if current else []
    return render(request, "builder/page.html", {
        "app": app,
        "page": current,
        "nav_pages": nav_pages(app, guest, request.user),
        "blocks": blocks,
        "script_notes": notes,
        "script_errors": errors if darf(request.user, BEARBEITEN, app) else [],
        "runtime": runtime_config(request, app, current, blocks) if current else None,
        "interactive": _interactive(blocks),
    })


def page_block(request, app, page, block):
    """Ein einzelner Baustein, für die automatische Aktualisierung."""
    access = runtime_access(request, app)
    if isinstance(access, HttpResponse):
        return access
    app, guest = access
    current, denied = visible_page(request, app, guest, page)
    if denied:
        return denied
    found = next((b for b in current.layout if b.get("id") == block), None)
    if found is None:
        return HttpResponse(status=404)
    # Links im Baustein (Filter per Klick, next=) sollen auf die Seite zeigen, nicht hierher.
    set_page_path(request, reverse("page", args=[app.slug, current.slug]))
    overrides = run_page(request, app, current)[0] if found.get("name") else {}
    html = render_block(request, app, found, all_types(), overrides)
    response = HttpResponse(html or "", content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-store"
    return response


@login_required
@require_POST
def block_action(request, app, page, block):
    """Aktionen interaktiver Bausteine (Einsatzplanung, Kanban, Checkliste, Schieberegler).

    Was erlaubt ist, steht in den Einstellungen des Bausteins auf der gespeicherten Seite, nie in der
    Anfrage. Gespeichert wird mit den Rechten der Person (Tabellen-Schalter, Pflichtfelder, Protokoll).
    Antwort 409 mit confirm=true: Warnung (z. B. Überplanung), mit force=true trotzdem ausführen."""
    from ..bausteine import planning

    app = get_app(request, app)
    current = get_object_or_404(app.pages, slug=page)
    pruefe(request.user, SEHEN, current)
    found = next((b for b in current.layout or [] if b.get("id") == block), None)
    if found is None:
        return JsonResponse({"error": _("Diesen Baustein gibt es auf der Seite nicht (mehr).")}, status=404)
    try:
        payload = json.loads(request.body)
    except ValueError:
        return JsonResponse({"error": _("Ungültige Daten.")}, status=400)
    block_type = all_types().get(found.get("type"))
    if not block_type or not block_type.action:
        return JsonResponse({"error": _("Dieser Baustein hat keine Aktionen.")}, status=400)
    # Wer den Baustein nur als „gesperrt“ sieht, löst auch keine Aktion aus (Meldungen nennen Namen).
    denied, _read_only = table_rights(request, app, found, block_type)
    if denied:
        return JsonResponse({"error": denied}, status=403)
    try:
        with person(request.user):
            return JsonResponse(block_type.action(app, found, payload, request.user))
    except planning.Refused as exc:
        return JsonResponse(exc.payload(), status=409)
    except OpsError as exc:
        return JsonResponse({"error": str(exc), "fields": exc.fields}, status=400)


@require_POST
def run_script(request, app, name):
    """Python-Skript per Button. Gäste nur für Buttons auf öffentlichen Seiten."""
    access = runtime_access(request, app)
    if isinstance(access, HttpResponse):
        return access
    app, guest = access
    script = app.scripts.filter(slug=name, language=Script.PYTHON, trigger=Script.BUTTON, enabled=True).first()
    if script is None or not darf(request.user, AUSFUEHREN, script):
        # Gäste erfahren nicht, ob es das Skript gibt
        return deny(request) if guest else HttpResponse(status=404)
    # Parameter der Seite (aus der Adresse) und des Formulars; das Formular hat Vorrang.
    params = {**request.GET.dict(), **request.POST.dict()}
    params.pop("csrfmiddlewaretoken", None)
    result = execute(script, Script.BUTTON, user=request.user, params=params, request=request)
    for text in result.messages:
        messages.success(request, text)
    if not result.ok:
        messages.error(request, _("Das Skript „%(name)s“ ist fehlgeschlagen.") % {"name": script.name}
                       + (" " + result.error_text() if darf(request.user, BEARBEITEN, app) else ""))
    elif not result.messages:
        messages.success(request, _("Erledigt."))
    return redirect(safe_next(request, reverse("page", args=[app.slug])))


@login_required
@require_POST
def script_bridge(request, app):
    """Brücke für JavaScript-Skripte: Tabellen mit den Rechten der angemeldeten Person, gespeicherte Abfragen."""
    app = get_app(request, app)
    try:
        payload = json.loads(request.body)
        op, args = str(payload.get("op", "")), payload.get("args") or {}
        if not isinstance(args, dict):
            raise ValueError
    except (ValueError, AttributeError):
        return JsonResponse({"error": _("Ungültige Daten.")}, status=400)
    try:
        if op.startswith("table.") and op[6:] in ("filter", "get", "count", "aggregate", "create", "update", "delete"):
            ops = TableOps(app, user=request.user, enforce_flags=True)
            return JsonResponse({"result": getattr(ops, op[6:])(**args)})
        if op == "query.run":
            query = app.queries.filter(slug=str(args.get("slug"))).first()
            if query is None:
                return JsonResponse({"error": _("Die Abfrage „%(name)s“ gibt es in dieser App nicht.") % {"name": args.get("slug")}}, status=404)
            return JsonResponse({"result": datasources.run_saved(query)["rows"]})
    except OpsError as exc:
        return JsonResponse({"error": str(exc), "fields": exc.fields}, status=400)
    except datasources.QueryBusy as exc:
        response = JsonResponse({"error": str(exc), "busy": True}, status=503)
        response["Retry-After"] = "3"
        return response
    except datasources.QueryError as exc:
        message = datasources.public_message(exc, darf(request.user, BEARBEITEN, app))
        return JsonResponse({"error": message}, status=400)
    except TypeError:
        return JsonResponse({"error": _("Ungültige Daten.")}, status=400)
    return JsonResponse({"error": _("Unbekannte Anfrage.")}, status=400)


@xframe_options_sameorigin
def script_sandbox(request):
    """Abgeschottete Umgebung für JavaScript-Skripte: eigener Ursprung (sandbox), kein Netz, keine Cookies."""
    nonce = secrets.token_urlsafe(16)
    response = render(request, "builder/sandbox.html", {"nonce": nonce})
    response["Content-Security-Policy"] = (
        f"default-src 'none'; script-src 'nonce-{nonce}'; worker-src blob:; connect-src 'none'; "
        "img-src 'none'; style-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'none'"
    )
    response["Cache-Control"] = "no-store"
    return response


def _record_form(request, app, entity, record=None, guest=False):
    home_url = reverse("page", args=[app.slug])
    # Formular-Bausteine senden ihre Felder mit Präfix; das eigenständige Formular ohne.
    prefix = request.POST.get("form_prefix") or None
    initial = None
    if record is None and request.method == "GET":
        # Vorbelegung aus den Feldern und der Adresse, z. B. …/neu/?datum=2026-11-19 aus dem Kalender
        initial = kontext.vorbelegung(request, entity) or None
    form = RecordForm(entity, request.POST or None, request.FILES or None, record=record, prefix=prefix,
                      user=request.user, leser=request.user, **({"initial": initial} if initial else {}))
    if request.method == "POST" and form.is_valid():
        try:
            form.save(request.user)
        except freigabe.Verweigert as exc:  # seit der Prüfung freigegeben oder geändert
            form.add_error(None, str(exc))
        else:
            messages.success(request, _("Gespeichert."))
            for feld, wert in form.inzwischen:
                messages.info(request, _("„%(field)s“ wurde inzwischen geändert und bleibt auf „%(value)s“.")
                              % {"field": feld, "value": wert})
            return redirect(safe_next(request, home_url))
    history = []
    if record and darf(request.user, BEARBEITEN, app):
        from ..entwurf.designer import _audit_labels
        from ..models import AuditEntry

        history = [_audit_labels(e) for e in AuditEntry.objects.filter(
            app=app, target_type="record", target_id=str(record.pk)).select_related("user")[:10]]
    return render(request, "builder/record_form.html", {
        "app": app, "entity": entity, "form": form, "record": record, "history": history,
        "nav_pages": nav_pages(app, guest, request.user),
        "next": safe_next(request, home_url), "form_prefix": prefix or "",
        "shopfloor": _shopfloor_target(app, safe_next(request, home_url)),
    })


def _shopfloor_target(app, url):
    """Kommt die Person von einer Shopfloor-Seite dieser App (Adresse in „next“)? Dann zeigt auch das
    Formular große Schrift und große Schaltflächen."""
    from urllib.parse import urlsplit

    from django.urls import Resolver404, resolve

    try:
        match = resolve(urlsplit(url).path)
    except Resolver404:
        return False
    if match.url_name != "page" or match.kwargs.get("app") != app.slug:
        return False
    pages = app.pages.filter(slug=match.kwargs["page"]) if match.kwargs.get("page") else app.pages.order_by("order", "id")[:1]
    return any(p.display == Page.SHOPFLOOR for p in pages)


def record_create(request, app, entity):
    """Eintrag anlegen. Gäste nur in Tabellen, deren Formular auf einer öffentlichen Seite steht."""
    access = runtime_access(request, app)
    if isinstance(access, HttpResponse):
        return access
    app, guest = access
    entity = app.entities.filter(slug=entity).first()
    if entity is None or not darf(request.user, ANLEGEN, entity):
        # Gäste erfahren nicht, ob es die Tabelle gibt
        if entity is None and not guest:
            return HttpResponse(status=404)
        return deny(request)
    return _record_form(request, app, entity, guest=guest)


@login_required
def record_edit(request, app, entity, pk):
    app = get_app(request, app)
    entity = get_object_or_404(app.entities, slug=entity)
    pruefe(request.user, AENDERN, entity)
    return _record_form(request, app, entity, get_object_or_404(Record, pk=pk, entity=entity))


SCAN_JUNK = re.compile(r"[\x00-\x1f\x7f]")


def _scan_value(field, code, person):
    """Gescannter Code als gespeicherter Wert des Feldes; None, wenn er nicht passt.
    Bei einem Verweis: Nummer des Eintrags der Zieltabelle, dessen Name (erstes Feld) der Code ist."""
    if field.type == Field.NUMBER:
        try:
            return int(code)
        except ValueError:
            return None
    if field.type == Field.REFERENCE:
        return kontext.verweis_nach_name(field, code, person)
    return code


@login_required
def scan(request, app, entity):
    """Baustein „Scannen“: Code suchen und den Eintrag öffnen, oder ein neues Formular mit dem Code.

    Der Code kommt vom Handscanner (Tastatur-Emulation) oder der Kamera. Steuerzeichen (z. B. das
    Gruppentrennzeichen in GS1-DataMatrix) werden entfernt. Rechte prüfen danach Formular und Seite."""
    from urllib.parse import urlencode

    from django.db.models import Q
    from django.db.models.fields.json import KeyTextTransform
    from django.db.models.functions import Lower

    from ..bausteine.blocks import filter_param, filter_value, nur_eigene
    from ..bausteine.scan import CODE_TYPES, NEW

    app = get_app(request, app)
    entity = freigaben.tabelle(app, entity)  # auch „app:tabelle“: öffnen ja, anlegen nie
    if entity is None:
        raise Http404
    pruefe(request.user, LESEN, entity)
    fremd = entity.fremd_in is not None
    back = safe_next(request, reverse("page", args=[app.slug]))
    code = SCAN_JUNK.sub("", request.GET.get("code") or "").strip()[:200]
    field = entity.fields.filter(key=request.GET.get("feld") or "", type__in=CODE_TYPES).first()
    if not code or field is None:
        messages.error(request, _("Kein Code gescannt."))
        return redirect(back)
    target = app.pages.filter(slug=request.GET.get("seite") or "").first()

    def target_url(**params):
        return reverse("page", args=[app.slug, target.slug]) + "?" + urlencode({**params, "code": code})

    # Zielseite auch ohne Treffer, dann nur mit code= (Einstellung des Bausteins, nur „Eintrag öffnen“)
    open_unknown = target is not None and request.GET.get("leer") == "1" and request.GET.get("modus") != NEW
    value = _scan_value(field, code, request.user)
    if value is None and open_unknown:
        return redirect(target_url())
    if value is None:
        messages.error(request, _("„%(code)s“ passt nicht zum Feld „%(field)s“.") % {"code": code, "field": app_i18n.t(field.label)})
        return redirect(back)
    prefill = {}
    for part in re.split(r"[;\n]", request.GET.get("vorbelegung") or "")[:10]:
        key, _sep, raw = part.partition("=")
        if key.strip() and raw.strip():
            prefill[key.strip()[:40]] = raw.strip()[:200]
    create_url = "" if fremd else (reverse("record_create", args=[app.slug, entity.slug]) + "?"
                  + urlencode({**prefill, field.key: value, "next": back}))
    if request.GET.get("modus") == NEW and fremd:
        messages.error(request, nur_eigene(entity))
        return redirect(back)
    if request.GET.get("modus") == NEW:
        return redirect(create_url)
    if isinstance(value, str):
        matches = (entity.records.annotate(_code=Lower(KeyTextTransform(field.key, "data")))
                   .filter(_code=value.lower()))
    else:  # Zahl oder Verweis; Verweise stehen je nach Herkunft als Zahl oder als Text im Eintrag
        matches = entity.records.filter(Q(**{f"data__{field.key}": value}) | Q(**{f"data__{field.key}": str(value)}))
    found = list(matches.order_by("-pk")[:2])
    if not found:
        if request.GET.get("neu") and darf(request.user, ANLEGEN, entity):
            messages.info(request, _("„%(code)s“ ist neu. Bitte die übrigen Angaben ergänzen.") % {"code": code})
            return redirect(create_url)
        if open_unknown:
            return redirect(target_url())
        messages.error(request, _("„%(code)s“ wurde nicht gefunden.") % {"code": code})
        return redirect(back)
    if len(found) > 1:
        messages.warning(request, _("Mehrere Einträge mit „%(code)s“. Die Liste ist danach gefiltert.") % {"code": code})
        joiner = "&" if "?" in back else "?"
        return redirect(back + joiner + urlencode({filter_param(entity, field): filter_value(field, value)}))
    record = found[0]
    if target is not None:
        return redirect(target_url(id=record.pk))
    if darf(request.user, AENDERN, entity):
        return redirect(reverse("record_edit", args=[app.slug, entity.slug, record.pk]) + "?" + urlencode({"next": back}))
    messages.error(request, _("Gefunden (#%(pk)s), aber du darfst den Eintrag nicht ändern.") % {"pk": record.pk})
    return redirect(back)


@login_required
@require_POST
def record_delete(request, app, entity, pk):
    app = get_app(request, app)
    entity = get_object_or_404(app.entities, slug=entity)
    pruefe(request.user, LOESCHEN, entity)
    record = get_object_or_404(Record, pk=pk, entity=entity)
    try:
        delete_records(entity, Record.objects.filter(pk=record.pk), request.user)
        messages.success(request, _("Gelöscht."))
    except OpsError as exc:  # durch eine Freigabe gesperrt
        messages.error(request, str(exc))
    return redirect(safe_next(request, reverse("page", args=[app.slug])))


@login_required
@require_POST
def run_action(request, app, name):
    app = get_app(request, app)
    registered = hooks.ACTIONS.get(name)
    if not registered:
        raise PermissionDenied
    result = registered["fn"](request, app)
    if isinstance(result, HttpResponse):
        return result
    if result:
        messages.success(request, str(result))
    return redirect(safe_next(request, reverse("page", args=[app.slug])))


class _Echo:
    def write(self, value):
        return value


_NEGATIVE_NUMBER = re.compile(r"-\d[\d.,\s]*")


def _csv_cell(value):
    """Verhindert, dass Excel einen Zellinhalt als Formel ausführt. Negative Zahlen bleiben Zahlen."""
    text = str(value)
    if text[:1] in ("=", "+", "@", "\t", "\r") or (text[:1] == "-" and not _NEGATIVE_NUMBER.fullmatch(text)):
        return "'" + text
    return text


@login_required
def entity_export(request, app, entity):
    from ..bausteine.blocks import filtered

    app = get_app(request, app)
    entity = get_object_or_404(app.entities, slug=entity)
    pruefe(request.user, EXPORTIEREN, entity)
    audit.log("export", "entity", app=app, target_id=entity.pk, label=entity.name, scope=entity.slug,
              note=audit.filter_note(request.GET))
    fields = list(entity.fields.all())
    writer = csv.writer(_Echo(), delimiter=";")
    qs = filtered(request, entity).order_by("id")

    def rows():
        yield "\ufeff" + writer.writerow([f.label for f in fields])
        batch = []
        for record in qs.iterator(chunk_size=500):
            batch.append(record)
            if len(batch) == 500:
                yield from write(batch)
                batch = []
        yield from write(batch)

    def write(batch):
        refs = reference_labels(fields, batch, request.user)
        for record in batch:
            yield writer.writerow([_csv_cell(
                checkliste.als_text(record.data.get(f.key)) if f.type == Field.CHECKLIST
                else display_value(f, record.data.get(f.key), refs)) for f in fields])

    response = StreamingHttpResponse(rows(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{entity.slug}.csv"'
    return response


@login_required
def query_export(request, app, query):
    """CSV einer gespeicherten Abfrage. Nur f\u00fcr Personen, die die App benutzen d\u00fcrfen."""
    app = get_app(request, app)
    dq = get_object_or_404(app.queries, slug=query)
    # Nur Parameter, die im SQL vorkommen: andere Adress-Parameter w\u00fcrden je Aufruf
    # einen neuen Cache-Eintrag und damit eine neue Abfrage an die Datenbank erzeugen.
    used = datasources.param_names(dq.sql)
    params = {k: v for k, v in request.GET.items() if k in used}
    try:
        res = datasources.run_saved(dq, params)
    except datasources.QueryError as exc:
        message = datasources.public_message(exc, darf(request.user, BEARBEITEN, app))
        return HttpResponse(message, status=400, content_type="text/plain; charset=utf-8")
    audit.log("export", "query", app=app, target_id=dq.pk, label=dq.name, note=audit.filter_note(params))
    writer = csv.writer(_Echo(), delimiter=";")
    columns = res["columns"]

    def rows():
        yield "\ufeff" + writer.writerow(columns)
        for row in res["rows"]:  # Zeilen sind Dictionaries {Spalte: Wert}
            values = [row.get(c) for c in columns] if isinstance(row, dict) else list(row)
            yield writer.writerow([_csv_cell("" if c is None else str(c)) for c in values])

    response = StreamingHttpResponse(rows(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{dq.slug}.csv"'
    return response


@login_required
def entity_import(request, app, entity):
    """Zweistufiger CSV-Import für eine Tabelle: Datei hochladen, Spalten zuordnen, importieren."""
    from . import csv_import

    app = get_app(request, app)
    entity = get_object_or_404(app.entities, slug=entity)
    pruefe(request.user, IMPORTIEREN, entity)
    # Formelfelder werden beim Speichern berechnet; eine Spalte dorthin würde nur überschrieben.
    fields = [f for f in entity.fields.all() if not f.formula]
    session_key = f"csv_import:{app.slug}:{entity.slug}"
    back = safe_next(request, reverse("page", args=[app.slug]))
    errors = []

    if request.method == "POST":
        step = request.POST.get("step", "upload")
        if step == "reset":
            request.session.pop(session_key, None)
            # Zurück auf dieselbe Seite; „next“ nur, wenn es eine erlaubte Adresse ist, und kodiert (CodeQL).
            target, keep = reverse("entity_import", args=[app.slug, entity.slug]), safe_next(request, "")
            return redirect(target + ("?" + urlencode({"next": keep}) if keep else ""))
        if step == "upload":
            upload = request.FILES.get("file")
            if not upload:
                messages.error(request, _("Bitte eine CSV-Datei auswählen."))
            else:
                try:
                    headers, rows = csv_import.parse_csv(upload.read())
                    request.session[session_key] = {"headers": headers, "rows": rows}
                except csv_import.CsvImportError as exc:
                    messages.error(request, str(exc))
        elif step == "import":
            staged = request.session.get(session_key)
            if not staged:
                messages.error(request, _("Bitte zuerst eine CSV-Datei hochladen."))
            else:
                headers, rows = staged["headers"], staged["rows"]
                mapping = [request.POST.get(f"col_{i}", "") for i in range(len(headers))]
                skip_errors = bool(request.POST.get("skip_errors"))
                try:
                    created, errors = csv_import.run_import(
                        app, entity, rows, mapping, request.user, skip_errors=skip_errors,
                    )
                    if created and not errors:
                        request.session.pop(session_key, None)
                        messages.success(request, _("%(n)s Einträge importiert.") % {"n": created})
                        return redirect(back)
                    if created and errors:
                        request.session.pop(session_key, None)
                        messages.warning(
                            request,
                            _("%(n)s Einträge importiert, %(err)s Zeilen übersprungen.") % {"n": created, "err": len(errors)},
                        )
                    elif errors:
                        messages.error(request, _("Import abgebrochen: %(err)s fehlerhafte Zeilen.") % {"err": len(errors)})
                except csv_import.CsvImportError as exc:
                    messages.error(request, str(exc))

    staged = request.session.get(session_key)
    columns = []
    preview = []
    if staged:
        guessed = csv_import.guess_mapping(staged["headers"], fields)
        columns = [{"index": i, "header": h, "guess": guessed[i]} for i, h in enumerate(staged["headers"])]
        preview = staged["rows"][:5]

    return render(request, "builder/entity_import.html", {
        "app": app,
        "entity": entity,
        "fields": fields,
        "staged": staged,
        "columns": columns,
        "preview": preview,
        "row_count": len(staged["rows"]) if staged else 0,
        "errors": errors[:20],
        "more_errors": max(len(errors) - 20, 0),
        "back": back,
    })



# ---------- API-Dokumentation ----------

@login_required
def api_index(request):
    """Alle Apps, deren API die angemeldete Person einsehen darf."""
    apps = [a for a in App.objects.prefetch_related("entities", "groups") if darf(request.user, BENUTZEN, a)]
    rows = [{"app": a, "tables": [e for e in a.entities.all() if e.api_enabled]} for a in apps]
    return render(request, "builder/api_index.html", {"rows": rows, "custom_endpoints": sorted(hooks.API_ENDPOINTS)})


@login_required
def api_docs(request, app):
    app = get_app(request, app)
    spec = openapi.build(request, app)
    operations = []
    for path, item in spec["paths"].items():
        for method, operation in item.items():
            if method == "parameters":
                continue
            operations.append({"method": method.upper(), "path": path, "summary": operation["summary"],
                               "tag": operation["tags"][0]})
    return render(request, "builder/api_docs.html", {
        "app": app, "operations": operations,
        "tables": [{"name": e.name, "slug": e.slug, "fields": [
                        {"field": f, "target": f.reference.name if freigaben.verweis_sichtbar(f, request.user) else ""}
                        for f in e.fields.all()]}
                   for e in app.entities.filter(api_enabled=True).prefetch_related("fields__reference")
                   if darf(request.user, LESEN, e)],
        "base": request.build_absolute_uri(reverse("api_describe", args=[app.slug])),
        "spec_url": reverse("api_docs_spec", args=[app.slug]),
        "public_spec_url": request.build_absolute_uri(reverse("api_openapi", args=[app.slug])),
        "import_url": request.build_absolute_uri(reverse("api_docs_import", args=[app.slug, openapi.import_token(request.user, app)])),
        "nav_pages": nav_pages(app, False, request.user),
    })


@login_required
def api_docs_spec(request, app):
    app = get_app(request, app)
    return JsonResponse(openapi.build(request, app), json_dumps_params={"ensure_ascii": False})


def api_docs_import(request, app, token):
    """OpenAPI-Beschreibung über den Import-Link: für Bruno, Postman oder Insomnia, die beim Import per Adresse
    weder Anmeldung noch Schlüssel mitschicken. Der Link gilt 24 Stunden, nur für diese App, und nur solange die
    Person, die ihn erzeugt hat, die App noch benutzen darf. Er zeigt den Aufbau, keine Einträge."""
    from django.contrib.auth import get_user_model
    from django.utils import translation
    app = get_object_or_404(App, slug=app, kind=App.APP)
    found = openapi.read_import_token(token, app)
    user = get_user_model().objects.filter(pk=found[0], is_active=True).first() if found else None
    if user is None or not darf(user, BENUTZEN, app):
        return JsonResponse({"error": _("Der Import-Link ist ungültig oder abgelaufen. Auf der API-Seite der App gibt es einen neuen.")},
                            status=404)
    with translation.override(found[1] or translation.get_language()):
        app_i18n.activate(app)
        spec = openapi.build(request, app)
    response = JsonResponse(spec, json_dumps_params={"ensure_ascii": False})
    response["Cache-Control"] = "no-store"
    return response


@login_required
@xframe_options_sameorigin
def api_docs_ui(request, app):
    """Swagger UI ohne die Stile der Oberfläche, eingebettet in api_docs."""
    app = get_app(request, app)
    return render(request, "builder/api_swagger.html", {"app": app, "spec_url": reverse("api_docs_spec", args=[app.slug])})


def shared_image(user, source, sha):
    """Bild aus einer Tabelle, die source für eine andere App freigibt, in der user sie lesen darf: Ohne
    Zugang zur Quell-App zeigten Bausteine dort sonst kaputte Bilder. Nur Bilder dieser Einträge. Auch für
    Tafeln (user = GeraeteNutzer): darf_lesen_in lässt nur Tabellen zu, die ihre Seiten zeigen."""
    if not (user.is_authenticated or isinstance(user, GeraeteNutzer)) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        return False
    for entity in source.entities.filter(shared_apps__isnull=False).distinct().prefetch_related("shared_apps"):
        if (any(darf_lesen_in(user, app, entity) for app in entity.shared_apps.all())
                and entity.records.annotate(_text=Cast("data", TextField())).filter(_text__contains=sha).exists()):
            return True
    return False


def attachment(request, app, name):
    """Bild aus formatiertem Text. Sehen darf es, wer die App benutzen darf; bei Apps mit
    öffentlichen Seiten auch Gäste (ohne Anfragebegrenzung, die Bilder ändern sich nie)."""
    from ..models import Attachment

    target = get_object_or_404(App, slug=app, kind=App.APP)
    sha = name.split(".", 1)[0][:64]
    allowed = darf(request.user, BENUTZEN, target)
    if not allowed and not (target.published and target.pages.filter(public=True).exists()) \
            and not shared_image(request.user, target, sha):
        return deny(request)
    return attachment_response(get_object_or_404(Attachment, app=target, sha256=sha))


def attachment_response(found):
    response = HttpResponse(bytes(found.data), content_type=found.content_type)
    response["Cache-Control"] = "private, max-age=31536000, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Content-Disposition"] = "inline"
    return response
