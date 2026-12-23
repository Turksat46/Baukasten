"""Persönliche Teile der Startseite: Favoriten, zuletzt geöffnet, „Neu“, „Für mich zu tun“, Suchindex.

- Favoriten und zuletzt geöffnete Seite stehen in AppUsage (je Person und App eine Zeile).
  Seitenaufrufe schreiben höchstens einmal je Minute und Seite, damit Seitenwechsel billig bleiben.
- „Neu“ ist eine App, die nach dem ersten Besuch der Startseite dazugekommen ist (angelegt,
  installiert, veröffentlicht oder freigegeben) und die die Person noch nicht geöffnet hat.
- „Für mich zu tun“ sind Einträge, in denen die Person in einem Feld vom Typ „Person“ steht und die
  nicht erledigt sind. Erledigt heißt: Ein Auswahlfeld des Eintrags hat einen Wert wie „erledigt“,
  „abgeschlossen“ oder „storniert“ (ERLEDIGT). Nur Tabellen, die die Person lesen darf.
"""
from datetime import timedelta

from django.core.cache import cache
from django.contrib.auth.decorators import login_required
from django.db.models import Min, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..kern.policy import BENUTZEN, LESEN, darf
from ..models import App, AppUsage, AuditEntry, Field, Record

ZULETZT_ANZAHL = 5
NEU_TAGE = 14  # so lange bleibt das Badge „Neu“ höchstens stehen, gezählt ab dem ersten Anzeigen
WEITER_TAGE = 90  # „Weiterbearbeiten“ nur für Änderungen der letzten 90 Tage
WEITER_PRUEFEN = 50  # so viele jüngste Protokolleinträge werden dafür höchstens angesehen
AUFGABEN_ANZAHL = 8
ERLEDIGT = {"erledigt", "abgeschlossen", "geschlossen", "fertig", "storniert", "abgelehnt", "abgebrochen",
            "done", "closed", "cancelled", "canceled", "rejected"}


def merke_besuch(user, app, page):
    """Seitenaufruf für „Zuletzt geöffnet“ merken (höchstens einmal je Minute und Seite)."""
    if not getattr(user, "is_authenticated", False):
        return
    from ..kern import platform

    if platform.read_only():  # Wartung: nichts schreiben
        return
    if not cache.add(f"baukasten-besuch:{user.pk}:{app.pk}:{page.pk if page else 0}", 1, 60):
        return
    AppUsage.objects.update_or_create(user=user, app=app,
                                      defaults={"last_page": page, "last_opened_at": timezone.now()})


def nutzung(user, apps):
    """{app_id: AppUsage} der Person für die gegebenen Apps."""
    return {u.app_id: u for u in AppUsage.objects.filter(user=user, app__in=[a.pk for a in apps])}


def neue_apps(user, apps, usage):
    """IDs der Apps mit Badge „Neu“; merkt sich dabei, welche Apps die Person jetzt zum ersten Mal sieht.

    Der erste Besuch der Startseite ist der Ausgangspunkt: Was dann schon da ist, gilt als bekannt.
    So ist weder nach dem Ausrollen noch für ein neues Konto alles auf einmal neu.
    """
    from ..kern import platform

    now = timezone.now()
    start = AppUsage.objects.filter(user=user).aggregate(first=Min("first_seen_at"))["first"]
    unseen = [a.pk for a in apps if a.pk not in usage or usage[a.pk].first_seen_at is None]
    if unseen and not platform.read_only():  # Wartung: nichts schreiben
        AppUsage.objects.bulk_create([AppUsage(user=user, app_id=pk, first_seen_at=now)
                                      for pk in unseen if pk not in usage], ignore_conflicts=True)
        AppUsage.objects.filter(user=user, app__in=[pk for pk in unseen if pk in usage],
                                first_seen_at__isnull=True).update(first_seen_at=now)
    if start is None:
        return set()
    new = set()
    for app in apps:
        u = usage.get(app.pk)
        seen = u.first_seen_at if u and u.first_seen_at else now
        if not (u and u.last_opened_at) and seen > start and now - seen < timedelta(days=NEU_TAGE):
            new.add(app.pk)
    return new


def zuletzt(apps, usage):
    """Bis zu ZULETZT_ANZAHL zuletzt geöffnete Apps mit Seite, neueste zuerst."""
    by_id = {a.pk: a for a in apps}
    rows = sorted((u for u in usage.values() if u.last_opened_at and u.app_id in by_id),
                  key=lambda u: u.last_opened_at, reverse=True)[:ZULETZT_ANZAHL]
    result = []
    for u in rows:
        app = by_id[u.app_id]
        page = next((p for p in app.visible_pages if p.pk == u.last_page_id), None)
        url = reverse("page", args=[app.slug, page.slug]) if page else reverse("page", args=[app.slug])
        result.append({"app": app, "page": page, "url": url, "when": u.last_opened_at})
    return result


def weiter_bearbeiten(user):
    """Die App, die diese Person zuletzt im Designer geändert hat, oder None.

    Quelle ist das Änderungsprotokoll (Weg „designer“): Es zählen Änderungen, nicht bloßes Öffnen.
    Nur Apps (keine Automatisierungen), die sie heute noch bearbeiten darf.
    """
    if not getattr(user, "is_authenticated", False):
        return None
    since = timezone.now() - timedelta(days=WEITER_TAGE)
    # Nur die jüngsten Einträge der Person (Index auf user_id); Rechte danach je App prüfen,
    # statt bei jedem Aufruf der Startseite alle bearbeitbaren Apps zu ermitteln.
    # Exporte (z. B. des Protokolls im Designer) sind Lesen, keine Änderung.
    recent = (AuditEntry.objects.filter(user=user, via="designer", created_at__gte=since, app__isnull=False)
              .exclude(action="export").order_by("-id").values_list("app_id", flat=True)[:WEITER_PRUEFEN])
    seen = []
    for app_id in recent:
        if app_id in seen:
            continue
        seen.append(app_id)
        app = App.objects.filter(pk=app_id).exclude(kind=App.AUTOMATION).first()
        if app and app.user_can_edit(user):
            return app
    return None


def suchindex(apps):
    """Apps und ihre Seiten für die Suche auf der Startseite (im Browser durchsucht)."""
    from ..kern.app_i18n import t

    items = []
    for app in apps:
        name = t(app.name, app)
        items.append({"k": "app", "t": str(name), "d": str(t(app.description or "", app))[:160], "i": app.icon or "",
                      "u": reverse("page", args=[app.slug])})
        for page in app.visible_pages:
            items.append({"k": "seite", "t": str(t(page.title, app)), "a": str(name), "i": app.icon or "",
                          "u": reverse("page", args=[app.slug, page.slug])})
    return items


def fuer_mich(user, apps):
    """Offene Einträge, in denen die Person in einem Feld vom Typ „Person“ steht."""
    username = user.get_username()
    if not username or not apps:
        return []
    fields = list(Field.objects.filter(type=Field.PERSON, entity__app__in=apps)
                  .select_related("entity", "entity__app"))
    if not fields:
        return []
    by_entity = {}
    for f in fields:
        by_entity.setdefault(f.entity, []).append(f)
    found = []
    for entity, person_fields in by_entity.items():
        if not darf(user, LESEN, entity):
            continue
        cond = Q()
        for f in person_fields:
            cond |= Q(**{f"data__{f.key}": username})
        choice_keys = list(entity.fields.filter(type=Field.CHOICE).values_list("key", flat=True))
        choice_keys.sort(key=lambda k: "status" not in k)  # ein Feld „Status“ zeigt den Stand am besten
        for record in Record.objects.filter(entity=entity).filter(cond).order_by("-updated_at")[:50]:
            if any(str(record.data.get(k) or "").strip().lower() in ERLEDIGT for k in choice_keys):
                continue
            status = next((str(record.data[k]) for k in choice_keys if record.data.get(k)), "")
            found.append({"record": record, "label": str(record), "entity": entity, "app": entity.app,
                          "status": status, "updated_at": record.updated_at,
                          "url": reverse("record_edit", args=[entity.app.slug, entity.slug, record.pk])})
    found.sort(key=lambda r: r["updated_at"], reverse=True)
    return found[:AUFGABEN_ANZAHL]


@login_required
@require_POST
def app_favorit(request, app):
    """Stern auf der Kachel: App als Favorit an- oder abwählen."""
    app = get_object_or_404(App, slug=app, kind=App.APP)
    if not darf(request.user, BENUTZEN, app):
        return JsonResponse({"error": "forbidden"}, status=403)
    usage, _created = AppUsage.objects.get_or_create(user=request.user, app=app)
    usage.favorite = not usage.favorite
    usage.save(update_fields=["favorite"])
    if request.headers.get("Accept", "").startswith("application/json"):
        return JsonResponse({"favorite": usage.favorite})
    return redirect("home")  # ohne JavaScript: zurück zur Startseite (kein frei wählbares Ziel)
