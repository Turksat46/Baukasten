"""Teams: Gruppen, deren Mitglieder der Baukasten selbst pflegt (Rechtekonzept §2.3, ADR 0017).

Gruppen aus der Anmeldung (Keycloak/oneIdm) ersetzt der Baukasten bei jedem Login. Teams nicht:
Ihre Mitglieder tragen die verantwortliche Person und ihre Vertretung hier ein, ohne Antrag bei
der IT. Ein Team ist eine gewöhnliche Django-Gruppe mit einem GroupInfo-Datensatz (Herkunft
„Team“) und lässt sich deshalb überall wählen, wo heute Gruppen gewählt werden.

Wer was darf, entscheidet builder/kern/policy.py (TEAM_ANLEGEN, MITGLIEDER_PFLEGEN,
TEAM_VERWALTEN). Jede Änderung landet als „Freigabe“ (share) im Änderungsprotokoll.
"""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET

from ..kern import audit, freigabe, personen, policy
from ..models import AuditEntry, GroupInfo

MAX_NAME = 150  # wie Group.name


def _log(info, note, changes=None):
    audit.log("share", "team", target_id=info.group_id, label=info.group.name, note=note, changes=changes)


def _person(text):
    """Aktives Konto zu Benutzername oder E-Mail, sonst None."""
    return personen.finde(text)


def _anzeige(user):
    return (user.get_full_name() or user.get_username()) if user else "–"


def verwendung(group, limit=10):
    """Wo die Gruppe als Recht eingetragen ist (Apps, Seiten, Tabellen, Mitbearbeiter …), als Texte.

    Geht alle Verknüpfungen der Baukasten-Modelle zur Gruppe durch, damit neue Gruppenfelder
    ohne Änderung hier mitzählen."""
    found = []
    for rel in Group._meta.related_objects:
        model = rel.related_model
        if model._meta.app_label != "builder" or not rel.many_to_many:
            continue
        for obj in getattr(group, rel.get_accessor_name()).all()[:limit]:
            found.append(f"{model._meta.verbose_name}: {obj} ({rel.field.verbose_name})")
    found += [f"{f.entity.app.name}: {f.entity.name} – {f.label} ({_('Freigabe-Regeln')})"
              for f in freigabe.felder_mit_gruppe(group.name)[:limit]]
    return found[:limit]


def reservierte_namen():
    """Namen, die ein Team nie tragen darf (klein geschrieben): Gruppen mit Sonderrolle, die es auf
    einer frischen Installation oft noch nicht gibt. Ein Team „Baukasten-Designer“ bekäme sonst beim
    nächsten Login das Designer-Recht, ein Team mit dem Namen einer Standardgruppe jede Person."""
    from ..kern.auth import DESIGNER_GROUP

    names = {DESIGNER_GROUP, "Automatisierer", *settings.DEFAULT_USER_GROUPS}
    return {name[:MAX_NAME].lower() for name in names}


def _name_belegt(name, exclude_pk=None):
    if name.lower() in reservierte_namen():
        return True
    return Group.objects.filter(name__iexact=name).exclude(pk=exclude_pk).exists()


def _name_in_freigaben(name):
    """Nennt eine Freigabe-Regel eine Gruppe dieses Namens, die es nicht gibt (z. B. nach einem Import)?
    Dann darf kein Team so heißen: Seine Mitglieder könnten sonst ungewollt freigeben."""
    return not Group.objects.filter(name__iexact=name).exists() and bool(freigabe.felder_mit_gruppe(name))


def _name_abgelehnt(name, exclude_pk=None):
    """Fehlertext, wenn ein Team nicht so heißen darf, sonst „“."""
    if _name_belegt(name, exclude_pk):
        # Auch Gruppen aus der Anmeldung: Ein Team darf nie eine IdP-Gruppe übernehmen.
        return _("Eine Gruppe „%(name)s“ gibt es schon. Bitte einen anderen Namen wählen.") % {"name": name}
    if _name_in_freigaben(name):
        return _("Der Name „%(name)s“ steht in Freigabe-Regeln einer App. Bitte einen anderen Namen wählen und das "
                 "Team dort eintragen.") % {"name": name}
    return ""


def _search_allowed(user):
    return policy.darf(user, policy.TEAM_ANLEGEN) or policy.pflegbare_teams(user).exists()


@login_required
def team_list(request):
    """Liste der Teams, die man pflegen darf, und „Neues Team“."""
    can_create = policy.darf(request.user, policy.TEAM_ANLEGEN)
    if request.method == "POST":
        if not can_create:
            raise PermissionDenied
        name = " ".join(request.POST.get("name", "").split())[:MAX_NAME]
        if not name:
            messages.error(request, _("Bitte einen Namen eingeben."))
        elif _name_abgelehnt(name):
            messages.error(request, _name_abgelehnt(name))
        else:
            with transaction.atomic():
                group = Group.objects.create(name=name)
                info = GroupInfo.objects.create(group=group, origin=GroupInfo.TEAM, owner=request.user,
                                                description=request.POST.get("description", "").strip()[:300])
                _log(info, "Team angelegt", {"owner": [None, request.user.get_username()]})
            messages.success(request, _("Team „%(name)s“ angelegt. Du bist dafür verantwortlich.") % {"name": name})
            return redirect("team", pk=info.pk)
    teams = policy.pflegbare_teams(request.user).order_by("group__name")
    return render(request, "builder/teams.html", {"teams": teams, "can_create": can_create})


@login_required
def team_detail(request, pk):
    info = get_object_or_404(GroupInfo.objects.select_related("group", "owner", "deputy"), pk=pk,
                             origin=GroupInfo.TEAM)
    policy.pruefe(request.user, policy.MITGLIEDER_PFLEGEN, info)
    can_manage = policy.darf(request.user, policy.TEAM_VERWALTEN, info)
    if request.method == "POST":
        response = _team_action(request, info, can_manage)
        if response is not None:
            return response
        return redirect("team", pk=info.pk)
    history = AuditEntry.objects.filter(target_type="team", target_id=str(info.group_id))[:20]
    for entry in history:
        entry.action_label = audit.ACTION_LABELS.get(entry.action, entry.action)
        entry.who = entry.username or entry.actor or audit.VIA_LABELS.get(entry.via, "")
    return render(request, "builder/team.html", {
        "info": info, "team": info.group, "can_manage": can_manage,
        "members": info.group.user_set.order_by("last_name", "first_name", "username"),
        "usage": verwendung(info.group), "history": history,
    })


def _team_action(request, info, can_manage):
    action = request.POST.get("action")
    group = info.group
    if action == "add_member":
        text = request.POST.get("username", "").strip()
        user = _person(text)
        if user is None:
            messages.error(request, _("Es gibt kein aktives Konto „%(name)s“.") % {"name": text})
        elif group.user_set.filter(pk=user.pk).exists():
            messages.info(request, _("%(name)s ist schon im Team.") % {"name": _anzeige(user)})
        else:
            user.groups.add(group)
            _log(info, f"Mitglied hinzugefügt: {user.get_username()}")
            messages.success(request, _("%(name)s ist jetzt im Team.") % {"name": _anzeige(user)})
        return None
    if action == "remove_member":
        user_pk = request.POST.get("user", "")
        for user in group.user_set.filter(pk=int(user_pk)) if user_pk.isdigit() else ():
            user.groups.remove(group)
            _log(info, f"Mitglied entfernt: {user.get_username()}")
            messages.success(request, _("%(name)s ist nicht mehr im Team.") % {"name": _anzeige(user)})
        return None
    if not can_manage:
        raise PermissionDenied
    if action == "settings":
        return _settings(request, info)
    if action == "delete":
        used = verwendung(group)
        if used:
            messages.error(request, _("Das Team ist noch als Recht eingetragen und lässt sich deshalb nicht löschen. "
                                      "Erst dort entfernen: %(where)s") % {"where": "; ".join(used)})
            return None
        name = group.name
        _log(info, f"Team gelöscht ({group.user_set.count()} Mitglieder)")
        group.delete()  # löscht GroupInfo mit
        messages.success(request, _("Team „%(name)s“ gelöscht.") % {"name": name})
        return redirect("teams")
    return None


def _settings(request, info):
    """Name, Beschreibung, Verantwortliche/r und Vertretung ändern."""
    group = info.group
    changes = {}
    name = " ".join(request.POST.get("name", "").split())[:MAX_NAME]
    if name and name != group.name:
        abgelehnt = _name_abgelehnt(name, exclude_pk=group.pk)
        if abgelehnt:
            messages.error(request, abgelehnt)
            return None
        changes["name"] = [group.name, name]
        group.name = name
    description = request.POST.get("description", "").strip()[:300]
    if description != info.description:
        changes["description"] = [info.description, description]
        info.description = description
    for field, label in (("owner", _("Verantwortlich")), ("deputy", _("Vertretung"))):
        text = request.POST.get(field, "").strip()
        current = getattr(info, field)
        if field == "owner" and not text:
            messages.error(request, _("Ein Team braucht eine verantwortliche Person."))
            return None
        user = _person(text) if text else None
        if text and user is None:
            messages.error(request, _("%(field)s: Es gibt kein aktives Konto „%(name)s“.") % {"field": label, "name": text})
            return None
        if (user.pk if user else None) != (current.pk if current else None):
            changes[field] = [current.get_username() if current else None, user.get_username() if user else None]
            setattr(info, field, user)
    if info.deputy_id and info.deputy_id == info.owner_id:
        messages.error(request, _("Verantwortliche Person und Vertretung müssen verschiedene Personen sein."))
        return None
    if not changes:
        return None
    with transaction.atomic():
        group.save()
        if "name" in changes:
            freigabe.gruppe_umbenannt(*changes["name"])
        info.save()
        _log(info, "Team geändert", changes)
    messages.success(request, _("Gespeichert."))
    if not policy.darf(request.user, policy.MITGLIEDER_PFLEGEN, info):
        return redirect("teams")  # Team weitergegeben: die Seite ist jetzt nicht mehr erreichbar
    return None


@login_required
@require_GET
def team_people_search(request):
    """GET ?q=… → {"results": [{"username", "name"}]} für die Personenwahl auf der Team-Seite.

    Nur für Personen, die Teams anlegen oder pflegen dürfen; ohne E-Mail-Adressen."""
    if not _search_allowed(request.user):
        raise PermissionDenied
    results = [{"username": p.get_username(), "name": p.get_full_name()}
               for p in personen.suche(request.GET.get("q", "")[:100])]
    response = JsonResponse({"results": results})
    response["Cache-Control"] = "no-store"
    return response
