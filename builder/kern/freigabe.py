"""Freigabe mit Rolle: geschützte Werte eines Auswahlfelds, Sperre und Nachweis (ADR 0020).

Regeln stehen in Field.approvals: [{"value", "groups", "four_eyes", "lock"}, …].

- value: geschützter Wert. groups: Namen der Gruppen, die ihn setzen dürfen; leer = alle mit
  Schreibrecht. Eine Gruppe, die es nicht gibt, berechtigt niemanden.
- four_eyes: nicht die Person, die den Eintrag angelegt hat.
- lock: Solange der Wert gesetzt ist, ändern und löschen nur Berechtigte den Eintrag.

Wer etwas darf, entscheidet policy.py (FREIGEBEN; AENDERN und LOESCHEN an einem Eintrag). Hier steht, was
alle Schreibwege gemeinsam nutzen: prüfen gegen den Stand der Datenbank, Texte, Nachweis (RecordApproval).
"""
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.db.models.signals import post_save
from django.utils.translation import gettext as _

from . import app_i18n, audit, policy
from ..models import Field, Record, RecordApproval

MAX_REGELN = 50


class Verweigert(PermissionDenied):
    """Freigabe fehlt oder Eintrag gesperrt. field: Kurzname des Felds (None: der ganze Eintrag)."""

    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


# ---------- Regeln prüfen und pflegen ----------

def saubere_regeln(raw):
    """Regeln aus Datei, Textform oder Designer prüfen. Wirft ValueError mit einem Text."""
    if raw in (None, ""):
        return []
    if not isinstance(raw, list) or len(raw) > MAX_REGELN:
        raise ValueError(_("Freigabe-Regeln sind eine Liste."))
    result, werte = [], set()
    for item in raw:
        if not isinstance(item, dict) or set(item) - {"value", "groups", "four_eyes", "lock"}:
            raise ValueError(_("Eine Freigabe-Regel hat value, groups, four_eyes und lock."))
        value, groups = item.get("value"), item.get("groups") or []
        if not isinstance(value, str) or not value.strip() or len(value) > 500:
            raise ValueError(_("Eine Freigabe-Regel braucht den geschützten Wert (value)."))
        if not isinstance(groups, list) or not all(isinstance(g, str) and g.strip() and len(g) <= 150 for g in groups):
            raise ValueError(_("Die Gruppen einer Freigabe-Regel sind eine Liste von Namen."))
        if not all(isinstance(item.get(k, False), bool) for k in ("four_eyes", "lock")):
            raise ValueError(_("four_eyes und lock sind Ja/Nein-Werte."))
        if value.strip() in werte:
            raise ValueError(_("Für „%(value)s“ gibt es schon eine Freigabe-Regel.") % {"value": value.strip()})
        werte.add(value.strip())
        result.append({"value": value.strip(), "groups": sorted(set(groups)), "four_eyes": item.get("four_eyes", False),
                       "lock": item.get("lock", False)})
    return result


def genannte_gruppen(regeln):
    return {g for r in regeln or [] if isinstance(r, dict) for g in r.get("groups") or []}


def felder_mit_gruppe(name):
    """Felder, deren Regeln diese Gruppe nennen (Groß- und Kleinschreibung egal)."""
    fields = Field.objects.exclude(approvals=[]).select_related("entity__app")
    return [f for f in fields if name.casefold() in {g.casefold() for g in genannte_gruppen(f.approvals)}]


def gruppe_umbenannt(alt, neu):
    """Ein Team heißt jetzt anders: Die Regeln ziehen mit."""
    for field in felder_mit_gruppe(alt):
        for regel in field.approvals:
            regel["groups"] = sorted({neu if g == alt else g for g in regel.get("groups") or []})
        field.save(update_fields=["approvals"])


# ---------- Texte ----------

def grund(user, regel, record=None, gruppen=None):
    """Warum die Person den Wert nicht setzen darf, z. B. „nur Qualität“."""
    groups = regel.get("groups") or []
    if groups and not (policy.gruppen_von(user) if gruppen is None else gruppen) & set(groups):
        return _("nur %(groups)s") % {"groups": ", ".join(groups)}
    if not (user is not None and getattr(user, "is_authenticated", False)):
        return _("nur angemeldete Personen")
    if record is None:
        return _("erst nach dem Anlegen, durch eine andere Person")
    return _("nicht durch die Person, die den Eintrag angelegt hat")


def verbotene_werte(user, field, record=...):
    """{Wert: Grund} der Auswahlwerte, die die Person nicht setzen darf. Ohne record: bei keinem Eintrag
    (Vier-Augen hängt am Eintrag und zählt dann nicht)."""
    result = {}
    if not field.approvals:
        return result
    gruppen = policy.gruppen_von(user)
    for value in field.choice_list():
        for regel in policy.regeln(field, value):
            if record is ...:
                groups = regel.get("groups") or []
                erlaubt = getattr(user, "is_authenticated", False) and (not groups or bool(gruppen & set(groups)))
            else:
                erlaubt = policy.darf(user, policy.FREIGEBEN, policy.Statuswechsel(field, value, record))
            if not erlaubt:
                result[value] = grund(user, regel, None if record is ... else record, gruppen)
    return result


def sperrtext(user, record, fields=None):
    """Hinweis, warum die Person den Eintrag gerade nicht ändern darf; „“, wenn sie es darf."""
    sperre = policy.sperre(user, record, fields)
    if sperre is None:
        return ""
    field, regel = sperre
    return _("Dieser Eintrag ist gesperrt, solange „%(field)s“ auf „%(value)s“ steht. Ändern und löschen: %(reason)s.") % {
        "field": app_i18n.t(field.label), "value": app_i18n.t(regel["value"]), "reason": grund(user, regel, record)}


# ---------- Durchsetzen ----------

def pruefe_aenderung(user, entity, record, neu, fields=None):
    """Wirft Verweigert, wenn die Person den Eintrag (Stand der Datenbank; None: neu) nicht so ändern darf.
    neu: Werte je Kurzname, die geschrieben werden sollen."""
    fields = [f for f in (entity.fields.all() if fields is None else fields) if f.approvals]
    if not fields:
        return
    alt = (record.data or {}) if record is not None else {}
    if record is not None:
        text = sperrtext(user, record, fields)
        if text:
            raise Verweigert(text)
    for f in fields:
        if f.key not in neu or neu[f.key] == alt.get(f.key):
            continue
        for regel in policy.regeln(f, neu[f.key]):
            if not policy.darf(user, policy.FREIGEBEN, policy.Statuswechsel(f, neu[f.key], record)):
                raise Verweigert(_("„%(value)s“ darfst du nicht setzen: %(reason)s.") % {
                    "value": app_i18n.t(regel["value"]), "reason": grund(user, regel, record)}, f.key)


def gesperrte(user, records, fields):
    """Einträge aus records (QuerySet), die die Person wegen einer Sperre nicht ändern oder löschen darf."""
    fields = [f for f in fields if f.approvals]
    query = Q()
    for f in fields:
        if any(regel.get("lock") for regel in f.approvals):
            # Alles außer den Werten, die sicher nicht sperren: So fallen auch andere Schreibweisen auf.
            frei = [w for w in f.choice_list() if not any(r.get("lock") for r in policy.regeln(f, w))]
            wert = f"data__{f.key}"
            query |= Q(**{f"{wert}__isnull": False}) & ~Q(**{wert: None}) & ~Q(**{f"{wert}__in": [*frei, ""]})
    if not query:
        return []
    gruppen = policy.gruppen_von(user)
    return [r for r in records.filter(query) if policy.sperre(user, r, fields, gruppen) is not None]


def pruefe_loeschen(user, entity, records):
    """Vor dem Löschen, in derselben Transaktion: sperrt die Zeilen und wirft Verweigert, wenn ein Eintrag
    darunter ist, den die Person nicht löschen darf. records: QuerySet dieser Tabelle."""
    fields = [f for f in entity.fields.all() if f.approvals]
    if not fields:
        return
    # Erst alle Zeilen sperren, dann prüfen: Sonst könnte dazwischen jemand freigeben.
    list(records.order_by("pk").select_for_update(of=("self",)).values_list("pk", flat=True))
    gefunden = gesperrte(user, records, fields)
    if gefunden:
        text = sperrtext(user, gefunden[0], fields)
        if len(gefunden) > 1:
            text = _("%(n)s Einträge sind gesperrt, z. B. „%(record)s“.") % {
                "n": len(gefunden), "record": gefunden[0]} + " " + text
        raise Verweigert(text)


# ---------- Nachweis ----------

def _wer(user):
    """(Konto, Benutzername, angezeigter Name). Skripte stehen als Skript da, nicht als Person."""
    ctx = audit.current()
    user = user if user is not None else ctx.user
    if not (user is not None and getattr(user, "is_authenticated", False)):
        user = None
    name = (user.get_full_name() or user.get_username()) if user else ""
    if ctx.via in ("script", "automation"):
        name = _("%(script)s (ausgelöst von %(name)s)") % {"script": ctx.actor, "name": name} if name else ctx.actor
    return user, user.get_username() if user else "", (name or ctx.actor or str(audit.VIA_LABELS.get(ctx.via, "")))[:300]


def protokolliere(record, fields, alt=None, user=None):
    """Nachweis für jeden Wechsel in einen geschützten Wert. alt: Daten vorher (None: neuer Eintrag)."""
    for f in fields:
        value = (record.data or {}).get(f.key)
        if not f.approvals or value == (alt or {}).get(f.key) or not policy.regeln(f, value):
            continue
        account, username, name = _wer(user)
        RecordApproval.objects.create(record=record, field_key=f.key, value=value, user=account, username=username,
                                      name=name)


def _record_saved(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    fields = getattr(instance, "_felder", None)
    if fields is None:
        fields = list(instance.entity.fields.all())
    # _audit_old: Stand der Datenbank vor dem Speichern (audit._record_pre_save)
    protokolliere(instance, fields, None if created else getattr(instance, "_audit_old", None),
                  getattr(instance, "_freigabe_person", None))


def nachweise(record, fields):
    """Für die Anzeige: je Feld die Freigabe des jetzigen Werts, [{"label", "value", "name", "created_at"}]."""
    fields = [f for f in fields if f.approvals and policy.regeln(f, (record.data or {}).get(f.key))]
    if not fields:
        return []
    letzte = {}
    for a in record.approvals.order_by("id"):
        letzte[a.field_key] = a
    return [{"label": app_i18n.t(f.label), "value": app_i18n.t(a.value), "name": a.name, "created_at": a.created_at}
            for f in fields for a in [letzte.get(f.key)] if a is not None and a.value == record.data.get(f.key)]


def connect():
    post_save.connect(_record_saved, sender=Record, dispatch_uid="freigabe-record-post")
