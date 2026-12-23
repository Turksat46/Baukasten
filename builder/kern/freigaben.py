"""Gemeinsame Stammdaten: Tabellen einer anderen App nur lesend nutzen (ADR 0018).

Eine Tabelle der eigenen App heißt überall „tabelle“, die einer anderen App „app-slug:tabelle-slug“.
Benutzbar ist sie, solange die Quell-App sie freigibt (Entity.shared_apps). Diese Datei löst Adressen
auf und verwaltet Freigaben; wer die Einträge sehen darf, entscheidet policy.darf_lesen_in.

    entity = freigaben.tabelle(app, "gmd-andon:stoerungen")   # Entity oder None

Eine so aufgelöste fremde Tabelle trägt fremd_in = nutzende App. Anlegen, Bearbeiten, Löschen und API
sind an ihr ausgeschaltet, policy.darf erlaubt an ihr nur LESEN, und save() verweigert. So kann auch
ein Baustein, der nichts von fremden Tabellen weiß, sie nur anzeigen.
"""
from django.db import transaction
from django.db.models import Q, TextField
from django.db.models.functions import Cast
from django.utils.translation import gettext as _

from ..models import App, Entity, Field, Page, Script

TRENNER = ":"


def ist_fremd(ref):
    return isinstance(ref, str) and TRENNER in ref


def adresse(app, entity):
    """So schreibt app den Kurznamen dieser Tabelle: „tabelle“ (eigene) oder „app:tabelle“ (fremde)."""
    return entity.slug if entity.app_id == app.pk else f"{entity.app.slug}{TRENNER}{entity.slug}"


def anzeigename(app, entity):
    """„Tabelle“ oder „App › Tabelle“ für Auswahllisten im Designer."""
    return entity.name if entity.app_id == app.pk else f"{entity.app.name} › {entity.name}"


def fehlt(ref):
    """Hinweis statt Inhalt. Verrät nicht, ob es die Tabelle gibt oder nur die Freigabe fehlt."""
    return _("Die Tabelle „%(name)s“ gibt es nicht oder sie ist für diese App nicht (mehr) freigegeben.") % {"name": ref}


def _markiere(app, entity):
    entity.fremd_in = app
    entity.allow_create = entity.allow_edit = entity.allow_delete = entity.api_enabled = False
    return entity


def fremde(app):
    """{Adresse: Entity} aller für app freigegebenen Tabellen. Je App-Objekt (also je Anfrage) nur einmal
    geladen: Auf einer Tafel lesen viele Bausteine dieselben Tabellen."""
    cache = app.__dict__.get("_fremde_tabellen")
    if cache is None:
        entities = (Entity.objects.filter(shared_apps=app).exclude(app=app).select_related("app")
                    .prefetch_related("fields").order_by("app__name", "name"))
        cache = app.__dict__["_fremde_tabellen"] = {adresse(app, e): _markiere(app, e) for e in entities}
    return cache


def tabelle(app, ref, frisch=False):
    """Tabelle zu einem Kurznamen: der eigenen App oder, als „app:tabelle“, die einer anderen, wenn sie für
    app freigegeben ist. Sonst None. frisch=True fragt die Freigabe neu ab (Skripte laufen lange)."""
    ref = str(ref or "")
    if not ref:
        return None
    if not ist_fremd(ref):
        return app.entities.filter(slug=ref).first()
    if not frisch:
        return fremde(app).get(ref)
    quelle, _sep, slug = ref.partition(TRENNER)
    entity = (Entity.objects.filter(app__slug=quelle, slug=slug, shared_apps=app).exclude(app=app)
              .select_related("app").first())
    return _markiere(app, entity) if entity else None


def freigegeben(app, entity, frisch=False):
    """Darf app diese Tabelle nutzen (eigene immer)?"""
    if entity.app_id == app.pk or (entity.fremd_in is not None and entity.fremd_in.pk == app.pk):
        return True
    if frisch:
        return entity.shared_apps.filter(pk=app.pk).exists()
    return _fremde_nach_id(app, entity.pk) is not None


def _fremde_nach_id(app, pk):
    return next((e for e in fremde(app).values() if e.pk == pk), None)


# ---------- Verweisfelder ----------

def nutzende_app(entity):
    """App, in der die Einträge gerade gezeigt werden: bei einer fremden Tabelle nicht die Quell-App."""
    return entity.fremd_in if entity.fremd_in is not None else entity.app


def verweis_erlaubt(field, frisch=False):
    """Zeigt das Verweisfeld auf eine Tabelle, die die nutzende App lesen darf? (Ohne Rechte der Person.)"""
    return bool(field.reference_id) and freigegeben(nutzende_app(field.entity), field.reference, frisch)


def verweis_sichtbar(field, person):
    """Darf person hier die Namen der Einträge sehen, auf die das Feld zeigt?

    Verweise innerhalb der eigenen App bleiben, wie sie waren: Den Namen sieht, wer den Eintrag sieht."""
    from . import policy

    if not field.reference_id:
        return False
    app = nutzende_app(field.entity)
    eigene = app.__dict__.get("_eigene_tabellen")  # je Anfrage: erspart eine Abfrage je Verweisfeld
    if eigene is None:
        eigene = app.__dict__["_eigene_tabellen"] = set(app.entities.values_list("pk", flat=True))
    if field.reference_id in eigene:
        return True
    ziel = _fremde_nach_id(app, field.reference_id)
    if ziel is not None:
        return policy.darf_lesen_in(person, app, ziel)
    return field.reference.app_id == app.pk  # eben erst angelegt


def verweisziel(field, person):
    """Zieltabelle eines Verweisfelds, wenn person deren Einträge hier sehen darf, sonst None."""
    return field.reference if verweis_sichtbar(field, person) else None


def ziel_adresse(field):
    """Zieltabelle eines Verweisfelds für Export und Version, auch wenn sie gerade nicht erreichbar ist."""
    if field.reference_id:
        return adresse(field.entity.app, field.reference)
    return field.reference_offen or None


# ---------- Freigeben, Übersicht ----------

@transaction.atomic
def setze(entity, apps):
    """Freigaben einer Tabelle auf genau diese Apps setzen. Gibt (neu, entzogen) als App-Listen zurück.

    Wer das darf, prüft der Aufrufer (Designer der Quell-App). Verweisfelder, die nach einem Import noch
    auf diese Freigabe warten, werden damit wieder echte Verweise."""
    vorher = {a.pk: a for a in entity.shared_apps.all()}
    nachher = {a.pk: a for a in apps if a.pk != entity.app_id}
    entity.shared_apps.set(nachher.values())
    neu = [a for pk, a in nachher.items() if pk not in vorher]
    if neu:
        Field.objects.filter(entity__app__in=neu, type=Field.REFERENCE, reference__isnull=True,
                             reference_offen=f"{entity.app.slug}{TRENNER}{entity.slug}"
                             ).update(reference=entity, reference_offen="")
    return neu, [a for pk, a in vorher.items() if pk not in nachher]


def nutzung(entities):
    """Welche anderen Apps nutzen diese Tabellen? Liste von {app, freigegeben, felder, seiten, skripte},
    nach Name. Nur Anzahlen: Aufbau und Inhalt der anderen App bleiben deren Sache."""
    entities = list(entities)
    result = {}

    def zeile(app):
        return result.setdefault(app.pk, {"app": app, "freigegeben": False, "felder": 0, "seiten": 0, "skripte": 0})

    for entity in entities:
        ref = f"{entity.app.slug}{TRENNER}{entity.slug}"
        for app in entity.shared_apps.all():
            zeile(app)["freigegeben"] = True
        for field in (Field.objects.filter(Q(reference=entity) | Q(reference_offen=ref))
                      .exclude(entity__app=entity.app_id).select_related("entity__app")):
            zeile(field.entity.app)["felder"] += 1
        pages = (Page.objects.exclude(app=entity.app_id).annotate(_text=Cast("layout", TextField()))
                 .filter(_text__contains=f'"{ref}"').select_related("app"))
        for page in pages:
            zeile(page.app)["seiten"] += 1
        for script in (Script.objects.exclude(app=entity.app_id).select_related("app")
                       .filter(Q(code__contains=f'"{ref}"') | Q(code__contains=f"'{ref}'"))):
            zeile(script.app)["skripte"] += 1
    return sorted(result.values(), key=lambda z: z["app"].name.casefold())


def waehlbare_apps(user, entity):
    """Apps, für die user diese Tabelle freigeben kann: die er bearbeiten darf, plus schon eingetragene."""
    ids = set(App.editable_by(user).values_list("pk", flat=True)) | set(entity.shared_apps.values_list("pk", flat=True))
    return App.objects.filter(pk__in=ids).exclude(pk=entity.app_id).order_by("name")


def _merke_ziel(sender, instance, **kwargs):
    """Wird die Tabelle (oder ihre App) gelöscht, merken sich Verweise anderer Apps die Adresse."""
    (Field.objects.filter(reference=instance).exclude(entity__app=instance.app_id)
     .update(reference_offen=f"{instance.app.slug}{TRENNER}{instance.slug}"))


def connect():
    from django.db.models.signals import pre_delete

    pre_delete.connect(_merke_ziel, sender=Entity, dispatch_uid="baukasten-freigaben-predel")
