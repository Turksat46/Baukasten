"""Wer darf was: alle Rechte-Entscheidungen des Baukastens an einer Stelle (ADR 0012).

Ansichten, Bausteine, Skript-Brücke und Tabellen-Zugriff fragen nur noch hier:

    from .policy import darf, pruefe, LESEN
    if not darf(request.user, LESEN, entity): ...
    pruefe(request.user, AENDERN, entity)        # sonst PermissionDenied

Die Modelle liefern nur Fakten (Gruppen der App, der Seite, der Tabelle; Designer-Recht). Was eine
Aktion daraus macht – Schalter der Tabelle, Gäste auf öffentlichen Seiten, Bearbeiter dürfen
immer – steht ausschließlich in diesem Modul. Neue Zugriffswege bekommen eine Aktion hier und eine
Zeile im Matrix-Test (tests/test_policy.py), keine eigene Prüfung.

Begriffe:
- Mitglied: angemeldet und darf die App benutzen (App-Gruppen oder Bearbeiter).
- Gast: alle anderen. Gäste erreichen nur öffentliche Seiten veröffentlichter Apps und was dort
  steht (Formulare, Buttons; siehe App.public_reach).
"""
from dataclasses import dataclass

from django.core.exceptions import PermissionDenied
from django.db.models import Q

from ..models import App, Entity, GroupInfo, Page, Record, Script, can_automate, can_design

# ---------- Aktionen ----------

# ohne Objekt (obj=None)
DESIGNEN = "designen"              # Designer öffnen, Apps anlegen
AUTOMATISIEREN = "automatisieren"  # Automatisierungen mit echtem Python
TEAM_ANLEGEN = "team_anlegen"      # neues Team (Gruppe, die im Baukasten gepflegt wird)

# App
BENUTZEN = "benutzen"              # Seiten der App öffnen (ohne Gäste-Zugang)
BEARBEITEN = "bearbeiten"          # im Designer ändern; sieht und darf in der App alles
VERWALTEN = "verwalten"            # Mitbearbeiter verwalten, App löschen
EINSTUFEN = "einstufen"            # Schutzklasse und Data Owner setzen (Rechtekonzept Schritt 2)
SC3_EINSTUFEN = "sc3_einstufen"    # auf SC3 hochstufen bzw. neu als SC3 anlegen; App darf ungespeichert sein

# Seite
SEHEN = "sehen"

# Tabelle
LESEN = "lesen"                    # Einträge sehen: Listen, Kennzahlen, Diagramme, Bearbeiten-Formular
SCHREIBEN = "schreiben"            # Gruppenrecht „Ändern dürfen“, ohne die Schalter der Tabelle
ANLEGEN = "anlegen"                # neuer Eintrag (Formular, API, Skript-Brücke); auch Gäste über öffentliche Formulare
AENDERN = "aendern"                # bestehenden Eintrag bearbeiten
LOESCHEN = "loeschen"
EXPORTIEREN = "exportieren"        # CSV-Export
IMPORTIEREN = "importieren"        # CSV-Import

# Eintrag (Record): AENDERN und LOESCHEN wie bei der Tabelle, zusätzlich darf keine Freigabe ihn sperren
# Statuswechsel (Auswahlfeld mit Freigabe-Regeln, ADR 0020)
FREIGEBEN = "freigeben"            # einen geschützten Wert setzen; auch App-Bearbeiter und Superuser nur mit Gruppe

# Skript (Button)
AUSFUEHREN = "ausfuehren"

# Team (GroupInfo mit Herkunft „Team“; Gruppen aus dem IdP pflegt das IdP, hier niemand)
MITGLIEDER_PFLEGEN = "mitglieder_pflegen"  # Personen hinzufügen und entfernen
TEAM_VERWALTEN = "team_verwalten"          # Name, Verantwortliche/r, Vertretung ändern; Team löschen


@dataclass(frozen=True)
class Statuswechsel:
    """Auswahlfeld field soll value bekommen. record: Eintrag (Stand der Datenbank), None beim Anlegen."""

    field: object
    value: object
    record: object = None


# ---------- Fakten ----------

def _angemeldet(user):
    return user is not None and getattr(user, "is_authenticated", False)


def mitglied(user, app):
    """Darf die App regulär benutzen (kein Gast)."""
    return _angemeldet(user) and app.user_can_use(user)


def _gemerkt(app, key, compute):
    """Je App-Objekt (also je Anfrage) nur einmal ausrechnen: Seiten fragen oft viele Bausteine ab."""
    cache = app.__dict__.setdefault("_policy_cache", {})
    if key not in cache:
        cache[key] = compute()
    return cache[key]


def _gast_erreicht(app):
    """Gäste nur bei veröffentlichten Apps mit öffentlichen Seiten (siehe views.runtime_access)."""
    return _gemerkt(app, "gast", lambda: app.kind == App.APP and app.published
                    and app.pages.filter(public=True).exists())


def _oeffentlich(app):
    """(Skript-Kurznamen, Tabellen-Kurznamen), die Gäste über öffentliche Seiten auslösen dürfen."""
    return _gemerkt(app, "reach", app.public_reach)


# ---------- Entscheidungen ----------

def _app(user, action, app):
    if action == BENUTZEN:
        return mitglied(user, app)
    if action == BEARBEITEN:
        return _angemeldet(user) and app.user_can_edit(user)
    if action in (VERWALTEN, EINSTUFEN):
        return _angemeldet(user) and app.user_can_manage(user)
    if action == SC3_EINSTUFEN:
        # Rechtekonzept §3.1: SC3 nur durch Admins (Superuser), nicht durch Designer mit Staff-Status.
        return _angemeldet(user) and user.is_superuser and can_design(user)
    raise ValueError(f"Unbekannte Aktion {action!r} für eine App")


def _seite(user, action, page):
    if action != SEHEN:
        raise ValueError(f"Unbekannte Aktion {action!r} für eine Seite")
    if page.public and (_gast_erreicht(page.app) or mitglied(user, page.app)):
        return True
    return mitglied(user, page.app) and page.user_can_view(user)


def _tabelle(user, action, entity):
    app = entity.app
    member = mitglied(user, app)
    lesen = entity.user_can_read(user)
    schreiben = entity.user_can_write(user)
    if action == LESEN:
        return lesen and (member or _gast_erreicht(app))
    if action == SCHREIBEN:
        return schreiben and (member or _gast_erreicht(app))
    if action == ANLEGEN:
        if not (entity.allow_create and schreiben):
            return False
        return member or entity.slug in _oeffentlich(app)[1]
    if action == AENDERN:
        return member and entity.allow_edit and lesen and schreiben
    if action == LOESCHEN:
        return member and entity.allow_delete and lesen and schreiben
    if action == EXPORTIEREN:
        return member and lesen
    if action == IMPORTIEREN:
        return member and entity.allow_create and schreiben
    raise ValueError(f"Unbekannte Aktion {action!r} für eine Tabelle")


def _skript(user, action, script):
    if action != AUSFUEHREN:
        raise ValueError(f"Unbekannte Aktion {action!r} für ein Skript")
    app = script.app
    if mitglied(user, app):
        return True
    return _gast_erreicht(app) and script.slug in _oeffentlich(app)[0]


def _team(user, action, info):
    if action not in (MITGLIEDER_PFLEGEN, TEAM_VERWALTEN):
        raise ValueError(f"Unbekannte Aktion {action!r} für ein Team")
    if not (_angemeldet(user) and info.is_team):
        return False
    if user.is_superuser or (info.owner_id is not None and info.owner_id == user.pk):
        return True
    # Die Vertretung pflegt Mitglieder, gibt das Team aber nicht weiter und löscht es nicht.
    return action == MITGLIEDER_PFLEGEN and info.deputy_id is not None and info.deputy_id == user.pk


# ---------- Freigaben (Field.approvals) ----------

def gruppen_von(user):
    return set(user.groups.values_list("name", flat=True)) if _angemeldet(user) else set()


def regeln(field, value):
    """Freigabe-Regeln des Felds für diesen Wert (meist keine oder eine)."""
    if not isinstance(value, str) or not isinstance(field.approvals, list):
        return []
    return [r for r in field.approvals if isinstance(r, dict) and str(r.get("value")).strip() == value.strip()]


def _regel_erfuellt(user, regel, record, gruppen):
    """Gehört die Person zu denen, die diesen Wert setzen dürfen? Bearbeiter der App und Superuser sind
    nicht ausgenommen: Die Freigabe ist fachlich, nicht technisch. Ohne Person immer nein."""
    if not _angemeldet(user):
        return False
    groups = regel.get("groups")
    if not isinstance(groups, list) or (groups and not gruppen & set(groups)):
        return False
    # Vier Augen: beim Anlegen wäre die Person selbst die, die den Eintrag anlegt.
    return not regel.get("four_eyes") or (record is not None and record.created_by_id != user.pk)


def _statuswechsel(user, wechsel, gruppen=None):
    treffer = regeln(wechsel.field, wechsel.value)
    if not treffer:
        return True
    gruppen = gruppen_von(user) if gruppen is None else gruppen
    return all(_regel_erfuellt(user, r, wechsel.record, gruppen) for r in treffer)


def sperre(user, record, fields=None, gruppen=None):
    """(Feld, Regel), die den Eintrag für diese Person sperrt, sonst None. Sperrt eine Regel, dürfen nur
    Berechtigte ändern und löschen, bei „Vier Augen“ also auch nicht, wer ihn angelegt hat."""
    for f in record.entity.fields.all() if fields is None else fields:
        for regel in regeln(f, (record.data or {}).get(f.key)):
            if regel.get("lock"):
                gruppen = gruppen_von(user) if gruppen is None else gruppen
                if not _regel_erfuellt(user, regel, record, gruppen):
                    return f, regel
    return None


def _eintrag(user, action, record):
    if action not in (AENDERN, LOESCHEN):
        raise ValueError(f"Unbekannte Aktion {action!r} für einen Eintrag")
    return _tabelle(user, action, record.entity) and sperre(user, record) is None


def darf(user, action, obj=None):
    """True, wenn user die Aktion an obj ausführen darf. Unbekannte Kombinationen sind ein
    Programmierfehler (ValueError), kein stilles Nein."""
    if obj is None:
        if action == DESIGNEN:
            return _angemeldet(user) and can_design(user)
        if action == AUTOMATISIEREN:
            return _angemeldet(user) and can_automate(user)
        if action == TEAM_ANLEGEN:
            return _angemeldet(user) and can_design(user)
        raise ValueError(f"Aktion {action!r} braucht ein Objekt")
    if isinstance(obj, Entity):
        return _tabelle(user, action, obj)
    if isinstance(obj, Record):
        return _eintrag(user, action, obj)
    if isinstance(obj, Statuswechsel):
        if action != FREIGEBEN:
            raise ValueError(f"Unbekannte Aktion {action!r} für einen Statuswechsel")
        return _statuswechsel(user, obj)
    if isinstance(obj, Page):
        return _seite(user, action, obj)
    if isinstance(obj, App):
        return _app(user, action, obj)
    if isinstance(obj, Script):
        return _skript(user, action, obj)
    if isinstance(obj, GroupInfo):
        return _team(user, action, obj)
    raise ValueError(f"Für {type(obj).__name__} gibt es keine Rechte")


def pruefe(user, action, obj=None):
    """Wie darf, aber ohne Recht PermissionDenied (Fehlerseite 403)."""
    if not darf(user, action, obj):
        raise PermissionDenied


def sichtbare_seiten(user, app, queryset=None):
    """Seiten der App, die user sehen darf, als QuerySet (Menü, Seitenlinks, Startseite).
    Gleiche Regel wie darf(user, SEHEN, seite), nur für viele Seiten auf einmal."""
    pages = app.pages.all() if queryset is None else queryset
    if not mitglied(user, app):
        return pages.filter(public=True) if _gast_erreicht(app) else pages.none()
    return Page.visible_to(app, user, pages)


def pflegbare_teams(user):
    """Teams, deren Mitglieder user pflegen darf, als QuerySet (Teamliste, Profil).
    Gleiche Regel wie darf(user, MITGLIEDER_PFLEGEN, team), nur für viele Teams auf einmal."""
    teams = GroupInfo.objects.filter(origin=GroupInfo.TEAM).select_related("group", "owner", "deputy")
    if not _angemeldet(user):
        return teams.none()
    if user.is_superuser:
        return teams
    return teams.filter(Q(owner=user) | Q(deputy=user))
