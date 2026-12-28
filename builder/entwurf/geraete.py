"""Geräte verwalten: Bildschirme („Tafeln“) anlegen, koppeln, Seiten freigeben, Zugang entziehen (ADR 0019).

Wer was darf, entscheidet builder/kern/policy.py: GERAET_ANLEGEN (Designer), GERAET_VERWALTEN (wer das
Gerät angelegt hat, und Verwalter), TAFEL_FREIGEBEN je Seite (wer die App bearbeiten darf). Wer eine App
bearbeitet, sieht auch fremde Geräte, die ihre Seiten zeigen, und kann die Freigabe zurücknehmen.
"""
from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from ..bausteine.embeds import adressfehler, sperrgrund
from ..kern import audit, geraete, policy
from ..models import AuditEntry, Device, DevicePage, Page, Script
from .designer import designer_required


class DeviceForm(forms.ModelForm):
    class Meta:
        model = Device
        fields = ["name", "linie", "station", "rotation_seconds", "theme", "active"]


def _status(device):
    """(Text, Art) für die Plakette in Liste und Detailseite."""
    now = timezone.now()
    if device.token_hash and not device.active:
        return _("Pausiert"), ""
    if device.token_hash:
        if device.last_seen and (now - device.last_seen).total_seconds() < geraete.ONLINE_SEKUNDEN:
            return _("Verbunden"), "ok"
        return _("Keine Verbindung"), "warn"
    if device.code_hash and device.code_expires and device.code_expires > now:
        return _("Wartet auf Kopplung"), "warn"
    return _("Nicht gekoppelt"), ""


def hinweise(page):
    """Was auf der Tafel anders aussieht als im Browser oder fehlt, für die Auswahl der Seiten."""
    notes = []
    if not page.app.published:
        notes.append(_("App nicht veröffentlicht: erscheint erst danach."))
    slugs = policy.tabellen_der_seite(page)
    names = [e.name for e in page.app.entities.all() if e.slug in slugs and e.read_groups.all()]
    if names:
        notes.append(_("Nur für Gruppen lesbar, auf der Tafel gesperrt: %(names)s.") % {"names": ", ".join(names)})
    scripts = [s for s in page.app.scripts.all()
               if s.enabled and s.trigger == Script.PAGE and s.page_id in (None, page.pk)]
    if any(s.language == Script.JAVASCRIPT for s in scripts):
        notes.append(_("JavaScript-Skripte laufen auf Tafeln nicht."))
    if any(s.language == Script.PYTHON for s in scripts):
        notes.append(_("Python-Skripte laufen auf Tafeln nur lesend."))
    if any(b.get("type") in policy.NUR_BEDIENUNG for b in page.layout or []):
        notes.append(_("Buttons, Formulare und Filter fehlen auf der Tafel."))
    embeds = _einbettungen(page)
    if embeds:
        notes.append(_("Externe Webseite: nur zum Ansehen, ohne Eingaben und ohne Anmeldung."))
        notes += dict.fromkeys(filter(None, map(adressfehler, embeds)))
    return notes


def _einbettungen(page):
    return [b.get("props") or {} for b in page.layout or [] if b.get("type") == "embed"]


def _warne_vor_leeren_webseiten(request, device):
    """Nach dem Speichern: Welche freigegebenen Webseiten blieben auf der Tafel leer? Fragt höchstens fünf ab."""
    embeds = [(page, props) for page in device.pages.all() for props in _einbettungen(page)]
    for page, props in embeds[:5]:
        grund = sperrgrund(request, props)
        if grund:
            messages.warning(request, _("Seite „%(page)s“: %(reason)s") % {"page": page.title, "reason": grund})


def _auswahl(user, device=None, chosen=None):
    """Seiten zur Auswahl, je App gruppiert. Schon freigegebene Seiten, die user nicht (mehr) freigeben
    dürfte, stehen dabei: abwählen darf man immer. chosen: {Seite: Position} nach einem Fehler."""
    if chosen is None:
        chosen = dict(device.releases.values_list("page_id", "order")) if device else {}
    allowed = set(policy.freigebbare_seiten(user).values_list("pk", flat=True))
    pages = (Page.objects.filter(pk__in=allowed | set(chosen)).select_related("app")
             .prefetch_related("app__entities__read_groups", "app__scripts").order_by("app__name", "order", "id"))
    groups = {}
    for page in pages:
        groups.setdefault(page.app, []).append({
            "page": page, "checked": page.pk in chosen, "order": chosen.get(page.pk) or "", "notes": hinweise(page)})
    return list(groups.items())


def _gewaehlt(post):
    """{Seite: Position ab 1} aus dem Formular. Ohne Zahl kommt eine Seite ans Ende, in der Reihenfolge der Liste."""
    wanted = []
    for raw in post.getlist("seiten")[:200]:
        if raw.isdecimal():
            order = post.get(f"position_{raw}", "").strip()
            wanted.append((int(order) if order.isdecimal() else float("inf"), int(raw)))
    wanted.sort(key=lambda entry: entry[0])
    return {pk: position for position, (_order, pk) in enumerate(wanted, start=1)}


def _freigabe_log(device, page, note):
    audit.log("share", "page", app=page.app, target_id=page.pk, label=page.title,
              note=note % {"name": device.name})


FREI, NICHT_FREI = "Für die Tafel „%(name)s“ freigegeben", "Nicht mehr für die Tafel „%(name)s“ freigegeben"


def _setze_seiten(user, device, chosen):
    """Freigaben auf den gewählten Stand bringen. Neue Seiten nur mit Recht TAFEL_FREIGEBEN; fehlt es für eine,
    ändert sich nichts und die Antwort ist 403."""
    current = {r.page_id: r for r in device.releases.select_related("page__app")}
    added = [Page.objects.select_related("app").filter(pk=pk).first() for pk in chosen if pk not in current]
    for page in added:
        if page is None or not policy.darf(user, policy.TAFEL_FREIGEBEN, page):
            raise PermissionDenied
    for page in added:
        DevicePage.objects.create(device=device, page=page, order=chosen[page.pk])
        _freigabe_log(device, page, FREI)
    for pk, release in current.items():
        if pk not in chosen:
            release.delete()
            _freigabe_log(device, release.page, NICHT_FREI)
        elif release.order != chosen[pk]:
            release.order = chosen[pk]
            release.save(update_fields=["order"])


@designer_required
def device_list(request):
    if request.method == "POST":
        policy.pruefe(request.user, policy.GERAET_ANLEGEN)
        form = DeviceForm(request.POST)
        if form.is_valid():
            form.instance.created_by = request.user
            device = form.save()
            messages.success(request, _("Gerät „%(name)s“ angelegt. Wähle jetzt die Seiten und kopple den Bildschirm.")
                             % {"name": device.name})
            return redirect("device", pk=device.pk)
    else:
        form = DeviceForm()
    own = policy.verwaltbare_geraete(request.user)
    devices = list(own.select_related("created_by").prefetch_related("pages"))
    for device in devices:
        device.status, device.tone = _status(device)
    foreign = (DevicePage.objects.filter(page__in=policy.freigebbare_seiten(request.user))
               .exclude(device__in=own).select_related("device__created_by", "page__app"))
    return render(request, "designer/geraete.html", {"devices": devices, "form": form, "foreign": foreign})


@never_cache
@designer_required
def device_detail(request, pk):
    device = get_object_or_404(Device, pk=pk)
    policy.pruefe(request.user, policy.GERAET_VERWALTEN, device)
    form, chosen = DeviceForm(instance=device), None
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "code":
            # Der Code steht nur in der einen nächsten Antwort im Klartext.
            request.session["geraet_code"] = [device.pk, geraete.neuer_code(device)]
            return redirect("device", pk=device.pk)
        if action == "revoke":
            geraete.entziehen(device)
            messages.success(request, _("Zugang entzogen. Der Bildschirm zeigt spätestens nach etwa 20 Sekunden nichts mehr."))
            return redirect("device", pk=device.pk)
        if action == "delete":
            with transaction.atomic():
                _setze_seiten(request.user, device, {})  # damit die Rücknahme im Protokoll der Apps steht
                device.delete()
            messages.success(request, _("Gerät „%(name)s“ gelöscht.") % {"name": device.name})
            return redirect("devices")
        form, chosen = DeviceForm(request.POST, instance=device), _gewaehlt(request.POST)
        if form.is_valid():
            with transaction.atomic():
                # Nur die Felder des Formulars: Wird der Zugang gleichzeitig entzogen, lebte das Token sonst wieder auf.
                form.save(commit=False).save(update_fields=form.Meta.fields)
                _setze_seiten(request.user, device, chosen)
            messages.success(request, _("Gespeichert. Die Tafel übernimmt es beim nächsten Seitenwechsel."))
            _warne_vor_leeren_webseiten(request, device)
            return redirect("device", pk=device.pk)
    shown = request.session.pop("geraet_code", None)
    history = list(AuditEntry.objects.filter(target_type="device", target_id=str(device.pk))[:15])
    for entry in history:
        entry.action_label = audit.ACTION_LABELS.get(entry.action, entry.action)
        entry.who = entry.username or entry.actor or audit.VIA_LABELS.get(entry.via, "")
        entry.summary = audit.describe(entry)
    device.status, device.tone = _status(device)
    return render(request, "designer/geraet.html", {
        "device": device, "form": form, "groups": _auswahl(request.user, device, chosen), "history": history,
        "code": shown[1] if shown and shown[0] == device.pk else "",
        "tafel_url": request.build_absolute_uri(reverse("tafel")), "code_minutes": geraete.CODE_MINUTEN,
    })


@designer_required
@require_POST
def release_withdraw(request, pk, page):
    """Freigabe einer Seite zurücknehmen: auch bei fremden Geräten, wenn man die App bearbeiten darf."""
    release = get_object_or_404(DevicePage.objects.select_related("device", "page__app"), device=pk, page=page)
    policy.pruefe(request.user, policy.TAFEL_FREIGEBEN, release.page)
    release.delete()
    _freigabe_log(release.device, release.page, NICHT_FREI)
    messages.success(request, _("„%(page)s“ ist für „%(name)s“ nicht mehr freigegeben.")
                     % {"page": release.page.title, "name": release.device.name})
    return redirect("devices")
