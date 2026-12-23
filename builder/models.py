"""Datenmodell des Baukastens.

Eine App besteht aus Tabellen (Entity) mit Feldern (Field) und aus Seiten (Page).
Datensätze (Record) liegen als JSON in einer gemeinsamen Tabelle. Dadurch braucht
eine im Designer geänderte Tabelle keine Datenbank-Migration.
"""
import calendar
import datetime
import hashlib
import math
import re
import secrets

from django.conf import settings
from django.conf import settings as settings_module
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _


class UnicodeJSONEncoder(DjangoJSONEncoder):
    """Speichert Umlaute lesbar, damit die Textsuche sie auf jeder Datenbank findet."""

    def __init__(self, *args, **kwargs):
        kwargs["ensure_ascii"] = False
        super().__init__(*args, **kwargs)


RESERVED_APP_SLUGS = {
    "bausteine", "import", "designer", "admin", "oidc", "api", "mcp",
    "healthz", "readyz", "metrics", "login", "logout", "profil", "hilfe", "ueber", "offline", "teams",
}  # Adressen, die keine App belegen darf
RESERVED_RESOURCE_SLUGS = {"neu"}


def unique_slug(queryset, base, field="slug", sep="-", reserved=RESERVED_RESOURCE_SLUGS):
    base = base or "x"
    slug, i = base, 2
    while slug in reserved or queryset.filter(**{field: slug}).exists():
        slug = f"{base}{sep}{i}"
        i += 1
    return slug


# Schutzklassen (Rechtekonzept §3.1, docs/RECHTE_UND_SCHUTZKLASSEN.md): SC1 < SC2 < SC3. Gemeinsam für Apps,
# Datenquellen und KI-Modelle (builder/anbindung/ki.py nutzt dieselben Konstanten).
SC1, SC2, SC3 = "SC1", "SC2", "SC3"
SCHUTZKLASSEN = (SC1, SC2, SC3)
SCHUTZKLASSE_CHOICES = [(SC1, "SC1"), (SC2, "SC2"), (SC3, "SC3")]


def schutzklasse_rang(schutzklasse):
    """SC1 → 1 … SC3 → 3, Unbekanntes → 0."""
    text = str(schutzklasse or "").strip().upper()
    return SCHUTZKLASSEN.index(text) + 1 if text in SCHUTZKLASSEN else 0


def hoechste_schutzklasse(*schutzklassen):
    """Die strengste der genannten Schutzklassen; Unbekanntes zählt nicht, ohne Angabe SC1."""
    rang = max((schutzklasse_rang(sc) for sc in schutzklassen), default=0)
    return SCHUTZKLASSEN[rang - 1] if rang else SC1


def can_design(user):
    return user.is_authenticated and (user.is_staff or user.has_perm("builder.design_apps"))


def can_automate(user):
    """Automatisierungen bauen: Skripte mit uneingeschränktem Python. Nur Superuser und die Gruppe
    „Automatisierer“ (Recht automate_apps), immer zusammen mit dem Designer-Recht."""
    return can_design(user) and (user.is_superuser or user.has_perm("builder.automate_apps"))


class App(models.Model):
    # Art: normale App mit Seiten oder Automatisierung (nur Python-Skripte im Hintergrund).
    APP, AUTOMATION = "app", "automation"
    KINDS = [(APP, _("App")), (AUTOMATION, _("Automatisierung"))]

    name = models.CharField(_("Name"), max_length=80)
    slug = models.SlugField(unique=True, blank=True)
    description = models.CharField(_("Beschreibung"), max_length=200, blank=True)
    icon = models.CharField(_("Symbol"), max_length=8, blank=True, default="📦")
    published = models.BooleanField(
        _("Veröffentlicht"), default=False, help_text=_("Erst dann sehen Nutzer die App.")
    )
    groups = models.ManyToManyField(
        Group,
        blank=True,
        verbose_name=_("Gruppen"),
        help_text=_("Leer lassen: alle angemeldeten Nutzer dürfen die App verwenden."),
    )
    # Eigentümerin: wer die App angelegt hat. Ohne Eigentümerin (alte Apps, gelöschtes Konto)
    # dürfen alle Designer die App bearbeiten.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        verbose_name=_("Eigentümer/in"),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    editors = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="edited_apps", verbose_name=_("Mitbearbeiter"),
        help_text=_("Designer, die diese App zusätzlich zur Eigentümerin bearbeiten dürfen."),
    )
    editor_groups = models.ManyToManyField(
        Group, blank=True, related_name="edited_apps", verbose_name=_("Mitbearbeiter-Gruppen"),
        help_text=_("Designer in diesen Gruppen dürfen die App bearbeiten."),
    )
    # Übersetzungen der Inhalte: {"en": {"Quelltext": "Übersetzung"}}, siehe builder/kern/app_i18n.py
    translations = models.JSONField(default=dict, blank=True, encoder=UnicodeJSONEncoder)
    kind = models.CharField(_("Art"), max_length=12, choices=KINDS, default=APP)
    # Einstufung (Rechtekonzept Schritt 2, noch ohne Regeln): Schutzklasse der App und fachlich
    # Verantwortliche/r. Ältere Apps stehen auf SC1 mit eingestuft=False („bitte einstufen“).
    schutzklasse = models.CharField(
        _("Schutzklasse"), max_length=3, choices=SCHUTZKLASSE_CHOICES, default=SC1, db_default=SC1,
        help_text=_("Wie schutzbedürftig die Daten der App sind. Genutzte Datenquellen können sie erhöhen."))
    eingestuft = models.BooleanField(
        _("Eingestuft"), default=False, db_default=False,
        help_text=_("Nein: Die Schutzklasse wurde noch nicht bewusst gewählt (ältere oder importierte App)."))
    data_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="data_owner_apps",
        verbose_name=_("Data Owner"),
        help_text=_("Fachlich verantwortlich für die Daten und dafür, wer sie sieht. Kann die Eigentümerin sein."))

    class Meta:
        verbose_name = _("App")
        verbose_name_plural = _("Apps")
        ordering = ["name"]
        permissions = [("design_apps", _("Darf Apps im Designer bearbeiten")),
                       ("automate_apps", _("Darf Automatisierungen mit uneingeschränktem Python bauen"))]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "app"
            if base in RESERVED_APP_SLUGS:
                base += "-app"
            self.slug = unique_slug(App.objects, base)
        super().save(*args, **kwargs)

    @classmethod
    def editable_by(cls, user):
        """Apps, die diese Person im Designer bearbeiten darf."""
        if not can_design(user):
            return cls.objects.none()
        if user.is_superuser:
            return cls.objects.all()
        apps = cls.objects.filter(
            models.Q(created_by__isnull=True) | models.Q(created_by=user) | models.Q(editors=user)
            | models.Q(editor_groups__in=user.groups.all())
        ).distinct()
        return apps if can_automate(user) else apps.exclude(kind=cls.AUTOMATION)

    @property
    def is_automation(self):
        return self.kind == self.AUTOMATION

    def user_can_edit(self, user):
        """Im Designer bearbeiten: Eigentümerin, Mitbearbeiter (einzeln oder per Gruppe), Admins.
        Immer nur mit Designer-Recht."""
        if not can_design(user) or (self.is_automation and not can_automate(user)):
            return False
        if user.is_superuser or self.created_by_id is None or self.created_by_id == user.pk:
            return True
        return (self.editors.filter(pk=user.pk).exists()
                or self.editor_groups.filter(pk__in=user.groups.values("pk")).exists())

    def user_can_manage(self, user):
        """Mitbearbeiter verwalten und die App löschen: Eigentümerin und Admins.
        Apps ohne Eigentümerin bleiben wie bisher für alle Designer offen."""
        return (can_design(user) and (not self.is_automation or can_automate(user))
                and (user.is_superuser or self.created_by_id in (None, user.pk)))

    def user_can_use(self, user):
        if self.is_automation:  # hat keine Seiten; bedient wird sie nur im Designer
            return False
        if self.user_can_edit(user):
            return True
        if not self.published:
            return False
        group_ids = list(self.groups.values_list("id", flat=True))
        return not group_ids or user.groups.filter(id__in=group_ids).exists()

    @property
    def home_page(self):
        return self.pages.order_by("order", "id").first()

    def genutzte_datenquellen(self):
        """Verbindungen der Art Datenquelle, die diese App nutzt: in gespeicherten Abfragen und in Skripten
        (db.query("name", …)). Im Skript zählt der Name als Zeichenkette im Code; das erkennt im Zweifel
        eine Quelle zu viel, aber keine zu wenig, wenn der Name im Code steht."""
        quellen = Connection.objects.filter(kind=Connection.DATASOURCE)
        namen = set(self.queries.values_list("source", flat=True))
        code = "\n".join(c for c in self.scripts.values_list("code", flat=True) if c)
        if code:
            for name in quellen.exclude(name__in=namen).values_list("name", flat=True):
                if re.search(r"""(['"])%s\1""" % re.escape(name), code):
                    namen.add(name)
        return quellen.filter(name__in=namen)

    @property
    def wirksame_schutzklasse(self):
        """Maximum aus eigener Einstufung und allen genutzten Datenquellen (Rechtekonzept §3.1).
        Wer eine SC2-Quelle einbindet, macht die App damit zu SC2."""
        quellen = self.genutzte_datenquellen().values_list("schutzklasse", flat=True) if self.pk else []
        return hoechste_schutzklasse(self.schutzklasse, *quellen)

    def public_reach(self):
        """Was Gäste ohne Anmeldung auslösen dürfen: Skripte der Buttons und Tabellen der
        Formulare auf öffentlichen Seiten. Gibt (Skript-Kurznamen, Tabellen-Kurznamen) zurück."""
        scripts, entities = set(), set()
        if not self.published:
            return scripts, entities
        for page in self.pages.filter(public=True):
            for block in page.layout or []:
                props = block.get("props") or {}
                if block.get("type") == "button" and props.get("target") == "script" and props.get("script"):
                    scripts.add(props["script"])
                elif block.get("type") == "form" and props.get("entity"):
                    entities.add(props["entity"])
        return scripts, entities


class Entity(models.Model):
    app = models.ForeignKey(App, related_name="entities", on_delete=models.CASCADE)
    name = models.CharField(_("Name"), max_length=80)
    slug = models.SlugField(blank=True)
    allow_create = models.BooleanField(_("Anlegen erlaubt"), default=True)
    allow_edit = models.BooleanField(_("Bearbeiten erlaubt"), default=True)
    allow_delete = models.BooleanField(_("Löschen erlaubt"), default=True)
    api_enabled = models.BooleanField(_("Über die API erreichbar"), default=False)
    read_groups = models.ManyToManyField(
        Group, blank=True, related_name="readable_entities", verbose_name=_("Lesen dürfen"),
        help_text=_("Leer lassen: alle, die die App benutzen dürfen."))
    write_groups = models.ManyToManyField(
        Group, blank=True, related_name="writable_entities", verbose_name=_("Ändern dürfen"),
        help_text=_("Anlegen, Bearbeiten, Löschen. Leer lassen: alle, die die App benutzen dürfen."))
    # Gemeinsame Stammdaten (ADR 0018): Apps, die diese Tabelle als „app:tabelle“ nur lesen dürfen.
    # Eingestellt nur im Designer der Quell-App (kern/freigaben.py); steht nie in Export oder Version.
    shared_apps = models.ManyToManyField(
        App, blank=True, related_name="geteilte_tabellen", verbose_name=_("Für andere Apps freigeben (nur lesen)"),
        help_text=_("Diese Apps dürfen die Einträge auf ihren Seiten, in Verweisen und Skripten lesen, nie ändern."))

    # Nur im Speicher: die App, in der diese Tabelle als fremde Tabelle gezeigt wird (freigaben.tabelle).
    fremd_in = None

    class Meta:
        verbose_name = _("Tabelle")
        verbose_name_plural = _("Tabellen")
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["app", "slug"], name="entity_slug_per_app")]

    def __str__(self):
        return self.name

    @property
    def adresse(self):
        """Kurzname, wie ihn die gerade nutzende App schreibt: „tabelle“ oder, fremd, „app:tabelle“."""
        return f"{self.app.slug}:{self.slug}" if self.fremd_in is not None else self.slug

    def label_key(self):
        """Schlüssel des Feldes, das einen Eintrag benennt (das erste Feld), oder None.

        Je Objekt zwischengespeichert: Einträge aus ``entity.records`` teilen sich dieses Objekt,
        so kostet das Benennen vieler Einträge eine Abfrage statt einer je Eintrag. Mit
        ``prefetch_related("fields")`` kostet es keine."""
        if not hasattr(self, "_label_key"):
            first = next(iter(self.fields.all()), None)
            self._label_key = first.key if first else None
        return self._label_key

    def save(self, *args, **kwargs):
        if self.fremd_in is not None:  # Schalter sind hier nur für die Anzeige auf „aus“ gestellt
            raise PermissionDenied("Eine Tabelle einer anderen App ist nur lesbar.")
        if not self.slug:
            self.slug = unique_slug(self.app.entities, slugify(self.name) or "tabelle")
        self.__dict__.pop("_label_key", None)
        super().save(*args, **kwargs)

    def _in_groups(self, user, relation):
        """Ohne Gruppen: alle mit App-Zugriff. Bearbeiter der App dürfen immer.
        Das Ergebnis merkt sich die Tabelle je Person (eine Anfrage fragt oft mehrfach)."""
        cache = self.__dict__.setdefault("_rights_cache", {})
        key = (relation, getattr(user, "pk", None))
        if key not in cache:
            group_ids = list(getattr(self, relation).values_list("pk", flat=True))
            cache[key] = (not group_ids
                          or (user is not None and user.is_authenticated
                              and (self.app.user_can_edit(user) or user.groups.filter(pk__in=group_ids).exists())))
        return cache[key]

    def user_can_read(self, user):
        """Einträge sehen (Listen, Kennzahlen, Export, Bearbeiten-Formular)."""
        return self._in_groups(user, "read_groups")

    def user_can_write(self, user):
        """Einträge anlegen, bearbeiten oder löschen (zusätzlich zu den Schaltern der Tabelle).
        Bestehende Einträge ändern braucht außerdem das Leserecht."""
        return self._in_groups(user, "write_groups")


class Field(models.Model):
    TEXT, LONGTEXT, NUMBER, DECIMAL, DATE = "text", "longtext", "number", "decimal", "date"
    BOOL, CHOICE, EMAIL, URL, REFERENCE = "bool", "choice", "email", "url", "reference"
    HTML, PHOTO, PERSON, CHECKLIST = "html", "photo", "person", "checklist"
    TYPES = [
        (TEXT, _("Text")),
        (LONGTEXT, _("Langer Text")),
        (HTML, _("Formatierter Text (HTML)")),
        (NUMBER, _("Ganze Zahl")),
        (DECIMAL, _("Kommazahl")),
        (DATE, _("Datum")),
        (BOOL, _("Ja/Nein")),
        (CHOICE, _("Auswahl")),
        (EMAIL, _("E-Mail")),
        (URL, _("Link")),
        (REFERENCE, _("Verweis auf Tabelle")),
        (PHOTO, _("Foto")),
        (PERSON, _("Person")),
        (CHECKLIST, _("Checkliste")),
    ]

    entity = models.ForeignKey(Entity, related_name="fields", on_delete=models.CASCADE)
    label = models.CharField(_("Bezeichnung"), max_length=80)
    key = models.SlugField(blank=True, editable=False)
    type = models.CharField(_("Typ"), max_length=12, choices=TYPES, default=TEXT)
    required = models.BooleanField(_("Pflichtfeld"), default=False)
    choices = models.TextField(
        _("Auswahlwerte"), blank=True, help_text=_("Für „Auswahl“: ein Wert pro Zeile. Für „Checkliste“: ein Prüfpunkt pro Zeile.")
    )
    reference = models.ForeignKey(
        Entity,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="referenced_by",
        verbose_name=_("Verweist auf"),
        help_text=_("Für „Verweis auf Tabelle“. Bei „Checkliste“: Tabelle mit den Prüfpunkten (erstes Feld = Text)."),
    )
    # Ziel „app:tabelle“ eines Verweises, das es (noch) nicht gibt oder das nicht freigegeben ist, z. B. nach
    # einem Import. Mit der Freigabe wird daraus wieder ein echter Verweis (freigaben.setze).
    reference_offen = models.CharField(max_length=110, blank=True, default="", db_default="", editable=False)
    show_in_list = models.BooleanField(_("In Listen anzeigen"), default=True)
    show_in_form = models.BooleanField(
        _("Im Formular anzeigen"), default=True,
        help_text=_("Aus für Felder, die ein Skript füllt (z. B. ein erzeugter Link). Der Wert bleibt beim Bearbeiten erhalten."),
    )
    formula = models.CharField(
        _("Formel (optional)"), max_length=200, blank=True,
        help_text=_("Berechnet den Wert beim Speichern automatisch aus anderen Zahlenfeldern, z. B. preis * menge oder ausschuss - prognose."),
    )
    default = models.CharField(
        _("Vorbelegung (optional)"), max_length=200, blank=True, default="", db_default="",
        help_text=_("Steht beim Öffnen eines neuen Formulars schon im Feld, lässt sich aber ändern: ein fester Wert oder "
                    "heute, schichttag, aktuelle-schicht, aktuelle-stunde, meine-linie, meine-station, ich."),
    )
    order = models.PositiveIntegerField(default=0)
    # Freigabe mit Rolle (ADR 0020), nur für Auswahlfelder: wer einen Wert setzen darf. Liste von
    # {"value", "groups", "four_eyes", "lock"}, siehe kern/freigabe.py. db_default: alte Pods legen
    # beim Rolling Update weiter Felder ohne diese Spalte an.
    approvals = models.JSONField(_("Freigabe-Regeln"), default=list, db_default=models.Value([], models.JSONField()),
                                 blank=True, editable=False, encoder=UnicodeJSONEncoder)

    class Meta:
        verbose_name = _("Feld")
        verbose_name_plural = _("Felder")
        ordering = ["order", "id"]
        constraints = [models.UniqueConstraint(fields=["entity", "key"], name="field_key_per_entity")]

    def __str__(self):
        return self.label

    def save(self, *args, **kwargs):
        if not self.key:
            base = slugify(self.label).replace("-", "_") or "feld"
            self.key = unique_slug(self.entity.fields, base, field="key", sep="_")
        if not self.pk and not self.order:
            last = self.entity.fields.order_by("-order").first()
            self.order = (last.order + 1) if last else 1
        if self.reference_id or self.type != self.REFERENCE:
            self.reference_offen = ""
        super().save(*args, **kwargs)
        self.entity.__dict__.pop("_label_key", None)

    def delete(self, *args, **kwargs):
        self.entity.__dict__.pop("_label_key", None)
        return super().delete(*args, **kwargs)

    def choice_list(self):
        return [c.strip() for c in self.choices.splitlines() if c.strip()]


class Record(models.Model):
    entity = models.ForeignKey(Entity, related_name="records", on_delete=models.CASCADE)
    data = models.JSONField(default=dict, encoder=UnicodeJSONEncoder)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Eintrag")
        verbose_name_plural = _("Einträge")
        ordering = ["-id"]

    def __str__(self):
        key = self.entity.label_key()
        value = self.data.get(key) if key else None
        return str(value) if value not in (None, "") else f"#{self.pk}"

    def save(self, *args, **kwargs):
        if self.entity_id and self.entity.fremd_in is not None:
            raise PermissionDenied("Einträge einer Tabelle einer anderen App sind nur lesbar.")
        if isinstance(self.data, dict) and self.entity_id:
            self._felder = list(self.entity.fields.all())  # auch für den Freigabe-Nachweis (kern/freigabe.py)
            apply_formulas(self.entity, self.data, self._felder)
        super().save(*args, **kwargs)


class RecordApprovalQuerySet(models.QuerySet):
    """Freigaben sind ein Nachweis: Sammel-Änderungen und -Löschungen gibt es nicht."""

    def _refuse(self, *args, **kwargs):
        raise TypeError("Freigaben sind unveränderlich.")

    update = bulk_update = delete = _refuse
    update.alters_data = delete.alters_data = True


class RecordApproval(models.Model):
    """Nachweis einer Freigabe: wer einen Eintrag wann in einen geschützten Wert gesetzt hat (ADR 0020).

    Entsteht automatisch (kern/freigabe.py) und wird nie geändert; gelöscht wird er nur mit dem Eintrag.
    Der Name wird mitgespeichert, damit der Nachweis das Konto überlebt."""

    record = models.ForeignKey(Record, related_name="approvals", on_delete=models.CASCADE)
    field_key = models.CharField(max_length=50)
    value = models.CharField(max_length=500)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    username = models.CharField(max_length=150, blank=True)
    name = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = RecordApprovalQuerySet.as_manager()

    class Meta:
        verbose_name = _("Freigabe")
        verbose_name_plural = _("Freigaben")
        ordering = ["-id"]

    def __str__(self):
        return f"{self.field_key}: {self.value} – {self.name}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("Freigaben sind unveränderlich.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Freigaben sind unveränderlich.")


FORMULA_FUNCS = {"round": round, "abs": abs, "min": min, "max": max}
# Datumsfelder rechnen in Formeln als Tageszahl: faellig - start sind Tage, letzte + intervall ein Datum.
FORMULA_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def _date_number(raw):
    """„2026-11-26“ → Tageszahl (date.toordinal), sonst None."""
    m = FORMULA_DATE.match(str(raw)) if isinstance(raw, str) else None
    if not m:
        return None
    try:
        return float(datetime.date(*map(int, m.groups())).toordinal())
    except ValueError:
        return None


def _add_months(day_number, months):
    """Tageszahl plus n Monate; der 31. wird im kürzeren Monat zum letzten Tag."""
    day = datetime.date.fromordinal(int(day_number))
    total = day.year * 12 + day.month - 1 + int(months)
    year, month = divmod(total, 12)
    last = calendar.monthrange(year, month + 1)[1]
    return float(datetime.date(year, month + 1, min(day.day, last)).toordinal())


def formula_problem(expr, allowed_keys):
    """Prüft eine Formel beim Anlegen des Feldes. Gibt einen Fehlertext oder None zurück."""
    import ast

    from django.utils.translation import gettext

    try:
        tree = ast.parse(str(expr or "").strip(), mode="eval")
    except SyntaxError:
        return gettext("Die Formel ist kein gültiger Rechenausdruck.")
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    unknown = sorted(names - set(allowed_keys) - calls)
    if unknown:
        return gettext("Diese Zahlen- oder Datumsfelder gibt es in der Tabelle nicht: %(names)s") % {
            "names": ", ".join(unknown)}
    # Probelauf mit verschiedenen Werten (gleiche Werte ergäben bei a / (a - b) eine Division durch 0):
    # findet nicht erlaubte Zeichen wie ** oder Funktionen außer round/abs/min/max/add_months.
    if evaluate_formula(expr, {key: 740000.5 + 1.25 * i for i, key in enumerate(allowed_keys)}) is None:
        return gettext("Erlaubt sind Zahlen, Zahlen- und Datumsfelder, + - * / und round, abs, min, max, add_months.")
    return None


def evaluate_formula(expr, data):
    """Wertet eine arithmetische Formel sicher über AST aus (ohne eval). Gibt Zahl oder None zurück."""
    import ast
    import operator

    OPS = {
        ast.Add: operator.add, ast.Sub: operator.sub,
        ast.Mult: operator.mul, ast.Div: operator.truediv,
    }
    UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
    FUNCS = {**FORMULA_FUNCS, "add_months": _add_months}

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        if isinstance(node, ast.Name):
            raw = (data or {}).get(node.id)
            if raw is None or raw == "" or isinstance(raw, bool):
                raise ValueError
            day = _date_number(raw)
            return day if day is not None else float(raw)
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            left, right = _eval(node.left), _eval(node.right)
            return OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
            return UNARY[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCS:
            args = [_eval(a) for a in node.args]
            if node.func.id == "round" and len(args) == 2:
                return float(round(args[0], int(args[1])))
            if node.func.id == "add_months":
                return _add_months(*args)
            return float(FUNCS[node.func.id](*args))
        raise ValueError

    text = str(expr or "").strip()
    if not text:
        return None
    try:
        tree = ast.parse(text, mode="eval")
        val = _eval(tree)
    except Exception:
        return None
    # Unendlich oder „keine Zahl“ (z. B. 1e308 * 10) lässt sich weder runden noch als JSON speichern.
    if not math.isfinite(val):
        return None
    return round(val, 4)


def apply_formulas(entity, data, fields=None):
    """Berechnet alle Formel-Felder einer Tabelle und trägt das Ergebnis in data ein.

    Formeln dürfen andere Formelfelder nutzen, auch weiter hinten stehende: Es wird so oft
    gerechnet, bis sich nichts mehr ändert (höchstens so oft, wie es Formelfelder gibt)."""
    formulas = [f for f in (entity.fields.all() if fields is None else fields) if f.formula]
    for _round in range(max(len(formulas), 1)):
        changed = False
        for f in formulas:
            val = evaluate_formula(f.formula, data)
            if val is not None and f.type == Field.NUMBER:
                val = int(round(val))
            elif val is not None and f.type == Field.DATE:
                try:
                    val = datetime.date.fromordinal(int(round(val))).isoformat()
                except (ValueError, OverflowError):
                    val = None
            if val is None and f.key not in data:
                continue
            # Lässt sich nicht rechnen (Feld geleert, Division durch 0): Wert leeren statt den alten stehen lassen.
            if data.get(f.key) != val:
                data[f.key] = val
                changed = True
        if not changed:
            break


class Attachment(models.Model):
    """Bild aus formatiertem Text (Feldtyp HTML), z. B. ein Diagramm aus einem Bericht von n8n,
    oder ein Foto aus einem Feld vom Typ „Foto“ (z. B. ein Fehlerteil, aufgenommen an der Linie).

    Liegt in der Datenbank statt auf der Platte: So braucht der Baukasten in Kubernetes kein
    gemeinsames Volume. Gleiche Bilder einer App werden über den Hash nur einmal gespeichert."""

    app = models.ForeignKey(App, related_name="attachments", on_delete=models.CASCADE)
    sha256 = models.CharField(max_length=64)
    content_type = models.CharField(max_length=40)
    data = models.BinaryField()
    size = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Bild")
        verbose_name_plural = _("Bilder")
        constraints = [models.UniqueConstraint(fields=["app", "sha256"], name="attachment_hash_per_app")]

    def __str__(self):
        return f"{self.sha256[:12]} ({self.content_type})"


class Page(models.Model):
    app = models.ForeignKey(App, related_name="pages", on_delete=models.CASCADE)
    title = models.CharField(_("Titel"), max_length=80)
    slug = models.SlugField(blank=True)
    show_in_nav = models.BooleanField(_("Im Menü anzeigen"), default=True)
    public = models.BooleanField(
        _("Ohne Anmeldung erreichbar"), default=False,
        help_text=_("Jeder mit dem Link kann die Seite öffnen, ihre Formulare absenden und ihre Buttons auslösen."),
    )
    order = models.PositiveIntegerField(default=0)
    layout = models.JSONField(default=list, encoder=UnicodeJSONEncoder)
    version = models.PositiveIntegerField(default=1, editable=False)
    # Shopfloor: große Schrift und große Touch-Flächen für Linien-PCs, Terminals und Handys.
    STANDARD, SHOPFLOOR = "standard", "shopfloor"
    DISPLAYS = [(STANDARD, _("Standard")), (SHOPFLOOR, _("Shopfloor (groß, für Touch)"))]
    # db_default: Alte Pods (ohne dieses Feld) legen beim Rolling Update weiter Seiten an.
    display = models.CharField(_("Darstellung"), max_length=12, choices=DISPLAYS, default=STANDARD,
                               db_default=STANDARD)
    # Wer die Seite sehen darf, innerhalb der App. Leer: alle, die die App benutzen dürfen.
    # Schützt die Seite (Menü, Aufruf, Bausteine, Widgets), nicht die Tabellen dahinter.
    groups = models.ManyToManyField(
        Group, blank=True, related_name="visible_pages", verbose_name=_("Sichtbar für Gruppen"),
        help_text=_("Leer lassen: alle, die die App benutzen dürfen."),
    )
    # Nur Eigentümer/in der App und Verwalter (z. B. eine Prüf- oder Admin-Seite). Geht vor den
    # Gruppen und schließt „Ohne Anmeldung erreichbar“ aus; Mitbearbeiter sehen die Seite nicht.
    owner_only = models.BooleanField(
        _("Nur Eigentümer der App"), default=False, db_default=False,
        help_text=_("Nur die Eigentümerin der App und Verwalter sehen die Seite, auch nicht die Mitbearbeiter."),
    )

    class Meta:
        verbose_name = _("Seite")
        verbose_name_plural = _("Seiten")
        ordering = ["order", "id"]
        constraints = [models.UniqueConstraint(fields=["app", "slug"], name="page_slug_per_app")]

    def __str__(self):
        return self.title

    def user_can_view(self, user):
        """Darf diese Person (mit Zugriff auf die App) die Seite sehen? Öffentliche Seiten sieht jeder,
        Bearbeiter der App sehen alle Seiten, Seiten „Nur Eigentümer“ nur Eigentümerin und Verwalter."""
        if self.owner_only:
            return user.is_authenticated and self.app.user_can_manage(user)
        if self.public or self.app.user_can_edit(user):
            return True
        group_ids = [g.pk for g in self.groups.all()]
        return not group_ids or (user.is_authenticated and user.groups.filter(pk__in=group_ids).exists())

    @classmethod
    def visible_to(cls, app, user, queryset=None):
        """Seiten der App, die diese Person sehen darf (siehe user_can_view)."""
        pages = app.pages.all() if queryset is None else queryset
        if user.is_authenticated and app.user_can_manage(user):
            return pages
        if app.user_can_edit(user):
            return pages.filter(owner_only=False)
        allowed = models.Q(public=True) | models.Q(groups__isnull=True)
        if user.is_authenticated:
            allowed |= models.Q(groups__in=user.groups.all())
        return pages.filter(pk__in=app.pages.filter(allowed).values("pk")).filter(owner_only=False)

    def save(self, *args, **kwargs):
        if self.owner_only:  # eine Seite nur für Eigentümer ist nie öffentlich
            self.public = False
        if not self.slug:
            self.slug = unique_slug(self.app.pages, slugify(self.title) or "seite")
        if not self.pk and not self.order:
            last = self.app.pages.order_by("-order").first()
            self.order = (last.order + 1) if last else 1
        if self.pk and not self._state.adding:
            self.version = (self.version or 1) + 1
            if kwargs.get("update_fields") is not None:
                fields = list(kwargs["update_fields"])
                if "version" not in fields:
                    fields.append("version")
                kwargs["update_fields"] = fields
        super().save(*args, **kwargs)


class CustomBlock(models.Model):
    """Eigener Baustein, im Designer ohne Programmierung angelegt.

    „html“: eigenes Markup mit Platzhaltern für selbst definierte Einstellungen.
    „preset“: ein fertig eingestellter Standard-Baustein als wiederverwendbare Vorlage.
    """

    HTML, PRESET = "html", "preset"
    KINDS = [(HTML, _("HTML-Baustein")), (PRESET, _("Vorlage"))]

    name = models.CharField(_("Name"), max_length=80)
    slug = models.SlugField(unique=True, blank=True)
    description = models.CharField(_("Kurzbeschreibung"), max_length=120, blank=True)
    kind = models.CharField(max_length=10, choices=KINDS, default=HTML)
    html = models.TextField(_("HTML"), blank=True)
    settings = models.TextField(_("Einstellungen"), blank=True)
    preset = models.JSONField(default=dict, blank=True, encoder=UnicodeJSONEncoder)
    created_by = models.ForeignKey(
        settings_module.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Eigener Baustein")
        verbose_name_plural = _("Eigene Bausteine")
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(CustomBlock.objects, slugify(self.name) or "baustein")
        super().save(*args, **kwargs)

    def setting_specs(self):
        """Liest Einstellungen: JSON-Liste oder Zeilen „Bezeichnung [: typ] = Standardwert“."""
        import json as _json
        import re as _re

        text = (self.settings or "").strip()
        if text.startswith("["):
            try:
                raw = _json.loads(text)
            except ValueError:
                raw = None
            if isinstance(raw, list):
                specs, seen = [], set()
                for item in raw:
                    if not isinstance(item, dict):
                        continue
                    label = str(item.get("label") or item.get("key") or "").strip()
                    key = slugify(str(item.get("key") or label)).replace("-", "_")
                    if not key or key in seen:
                        continue
                    seen.add(key)
                    ftype = str(item.get("type") or "text").strip().lower()
                    if ftype not in ("text", "textarea", "number", "checkbox", "select"):
                        ftype = "text"
                    default = item.get("default", "")
                    if ftype == "checkbox":
                        default = bool(default) if isinstance(default, bool) else str(default).lower() in ("1", "true", "ja", "yes")
                    else:
                        default = str(default) if default is not None else ""
                    spec = {"key": key, "label": label or key, "default": default, "type": ftype}
                    if ftype == "select":
                        opts = [str(o).strip() for o in (item.get("options") or []) if str(o).strip()]
                        spec["options"] = [[o, o] for o in opts]
                    specs.append(spec)
                return specs

        specs, seen = [], set()
        for line in self.settings.splitlines():
            left, _sep, default = line.partition("=")
            left, default = left.strip(), default.strip()
            if not left:
                continue
            label, sep_type, type_expr = left.partition(":")
            label = label.strip()
            key = slugify(label).replace("-", "_")
            if not key or key in seen:
                continue
            seen.add(key)
            ftype = "textarea" if len(default) > 60 else "text"
            options = None
            if sep_type:
                expr = type_expr.strip()
                m = _re.match(r"^select\((.+)\)$", expr, _re.IGNORECASE)
                if m:
                    ftype = "select"
                    options = [[o.strip(), o.strip()] for o in m.group(1).split(",") if o.strip()]
                elif expr.lower() in ("text", "textarea", "number", "checkbox"):
                    ftype = expr.lower()
            if ftype == "checkbox":
                default = default.lower() in ("1", "true", "ja", "yes")
            spec = {"key": key, "label": label, "default": default, "type": ftype}
            if options is not None:
                spec["options"] = options
            specs.append(spec)
        return specs


class ApiKey(models.Model):
    """Zugangsschlüssel für die API einer App. Gespeichert wird nur der Hash."""

    app = models.ForeignKey(App, related_name="api_keys", on_delete=models.CASCADE)
    name = models.CharField(_("Name"), max_length=80, help_text=_("Wofür der Schlüssel gedacht ist, z. B. „Auswertung Excel“."))
    prefix = models.CharField(max_length=12, editable=False)
    key_hash = models.CharField(max_length=64, unique=True, editable=False)
    can_write = models.BooleanField(_("Darf schreiben"), default=False,
                                    help_text=_("Ohne Haken kann der Schlüssel nur lesen."))
    created_by = models.ForeignKey(
        settings_module.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    last_used = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("API-Schlüssel")
        verbose_name_plural = _("API-Schlüssel")
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.prefix}…)"

    @staticmethod
    def hash(key):
        return hashlib.sha256(key.encode()).hexdigest()

    @classmethod
    def issue(cls, app, name, can_write=False, user=None):
        """Erzeugt einen Schlüssel. Der Klartext wird nur hier zurückgegeben."""
        key = "bk_" + secrets.token_urlsafe(32)
        obj = cls.objects.create(app=app, name=name, can_write=can_write, created_by=user,
                                 prefix=key[:9], key_hash=cls.hash(key))
        return obj, key


class DesignerToken(models.Model):
    """Persönlicher Schlüssel für den Designer-MCP-Server (/mcp/designer/): Eine KI nach Wahl
    baut damit Apps mit den Rechten dieser Person. Gespeichert wird nur der Hash."""

    user = models.ForeignKey(settings_module.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="designer_tokens")
    name = models.CharField(_("Name"), max_length=80,
                            help_text=_("Wofür der Schlüssel gedacht ist, z. B. „Claude Desktop“ oder „Cursor“."))
    prefix = models.CharField(max_length=12, editable=False)
    key_hash = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("KI-Zugang zum Designer")
        verbose_name_plural = _("KI-Zugänge zum Designer")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.prefix}…)"

    @classmethod
    def issue(cls, user, name):
        """Erzeugt einen Schlüssel. Der Klartext wird nur hier zurückgegeben."""
        key = "bkd_" + secrets.token_urlsafe(32)
        obj = cls.objects.create(user=user, name=name[:80], prefix=key[:10], key_hash=ApiKey.hash(key))
        return obj, key

    @classmethod
    def find(cls, key):
        if not key or not key.startswith("bkd_"):
            return None
        return cls.objects.filter(key_hash=ApiKey.hash(key)).select_related("user").first()


class Tutorial(models.Model):
    """Geführte Einführung „Deine erste App“ einer Person (siehe builder/entwurf/tutorial.py).

    Der Fortschritt wird nicht gespeichert, sondern bei jedem Aufruf aus dem Zustand
    der App abgeleitet: Ein Schritt ist erledigt, sobald die App ihn enthält."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tutorial")
    app = models.ForeignKey(App, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Einführung")
        verbose_name_plural = _("Einführungen")

    def __str__(self):
        return f"{self.user} – {self.app or '…'}"


class AppVersion(models.Model):
    """Gespeicherter Stand einer App: Einstellungen, Tabellen, Felder und Seiten, ohne die Daten."""

    app = models.ForeignKey(App, related_name="versions", on_delete=models.CASCADE)
    number = models.PositiveIntegerField()
    note = models.CharField(_("Notiz"), max_length=200, blank=True,
                            help_text=_("Was sich geändert hat, z. B. „Auswertung ergänzt“."))
    automatic = models.BooleanField(default=False)
    snapshot = models.JSONField(encoder=UnicodeJSONEncoder)
    created_by = models.ForeignKey(
        settings_module.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Version")
        verbose_name_plural = _("Versionen")
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["app", "number"], name="version_number_per_app")]

    def __str__(self):
        return f"{self.app.name} v{self.number}"


class Script(models.Model):
    """Skript in Python (läuft auf dem Server) oder JavaScript (läuft im Browser)."""

    PYTHON, JAVASCRIPT = "python", "javascript"
    LANGUAGES = [(PYTHON, "Python"), (JAVASCRIPT, "JavaScript")]
    PAGE, BUTTON, SAVE, SCHEDULE = "page", "button", "save", "schedule"
    DAILY, CONTINUOUS, MANUAL = "daily", "continuous", "manual"
    TRIGGERS = [
        (PAGE, _("Beim Öffnen einer Seite")),
        (BUTTON, _("Per Button")),
        (SAVE, _("Nach dem Speichern eines Eintrags")),
        (SCHEDULE, _("Zeitgesteuert im Hintergrund")),
        (DAILY, _("Täglich zu einer Uhrzeit")),
        (CONTINUOUS, _("Läuft ständig")),
        (MANUAL, _("Nur von Hand oder per Webhook")),
    ]
    PYTHON_ONLY = {SAVE, SCHEDULE}
    APP_TRIGGERS = (PAGE, BUTTON, SAVE, SCHEDULE)
    AUTOMATION_TRIGGERS = (SCHEDULE, DAILY, CONTINUOUS, MANUAL)

    app = models.ForeignKey(App, related_name="scripts", on_delete=models.CASCADE)
    name = models.CharField(_("Name"), max_length=80)
    slug = models.SlugField(blank=True)
    language = models.CharField(_("Sprache"), max_length=12, choices=LANGUAGES, default=PYTHON)
    trigger = models.CharField(_("Auslöser"), max_length=10, choices=TRIGGERS, default=PAGE)
    page = models.ForeignKey(Page, null=True, blank=True, on_delete=models.SET_NULL, verbose_name=_("Seite"),
                             help_text=_("Leer lassen: auf allen Seiten der App."))
    entity = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.CASCADE, verbose_name=_("Tabelle"),
                               help_text=_("Leer lassen: nach dem Speichern in jeder Tabelle der App."))
    interval_minutes = models.PositiveIntegerField(_("Alle … Minuten"), default=60)
    # Nur Automatisierungen:
    daily_time = models.TimeField(_("Uhrzeit"), null=True, blank=True)
    weekdays_only = models.BooleanField(_("Nur werktags (Mo–Fr)"), default=False)
    timeout_minutes = models.PositiveIntegerField(
        _("Zeitlimit in Minuten"), default=30,
        help_text=_("Dauert ein Lauf länger, wird er abgebrochen. Gilt nicht für „Läuft ständig“."))
    enabled = models.BooleanField(_("Aktiv"), default=True)
    code = models.TextField(_("Code"), blank=True)
    created_by = models.ForeignKey(
        settings_module.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    updated_at = models.DateTimeField(auto_now=True)
    last_run_at = models.DateTimeField(null=True, blank=True)
    # Zustand im Hintergrunddienst (nur Automatisierungen, siehe scripting/worker.py)
    next_run_at = models.DateTimeField(null=True, blank=True)
    running_since = models.DateTimeField(null=True, blank=True)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    run_requested = models.BooleanField(default=False)
    request_event = models.JSONField(null=True, blank=True, encoder=UnicodeJSONEncoder)
    stop_requested = models.BooleanField(default=False)
    failures = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = _("Skript")
        verbose_name_plural = _("Skripte")
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["app", "slug"], name="script_slug_per_app")]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self.app.scripts, slugify(self.name) or "skript")
        super().save(*args, **kwargs)


class ScriptRun(models.Model):
    RUNNING, OK, ERROR, SKIPPED, ABORTED, STOPPED = "running", "ok", "error", "skipped", "aborted", "stopped"
    STATUSES = [(RUNNING, _("läuft")), (OK, _("ok")), (ERROR, _("Fehler")), (SKIPPED, _("übersprungen")),
                (ABORTED, _("abgebrochen")), (STOPPED, _("gestoppt"))]

    script = models.ForeignKey(Script, related_name="runs", on_delete=models.CASCADE)
    started_at = models.DateTimeField(auto_now_add=True)
    trigger = models.CharField(max_length=10)
    duration_ms = models.PositiveIntegerField(default=0)
    ok = models.BooleanField(default=True)
    log = models.TextField(blank=True)
    error = models.TextField(blank=True)
    # Nur Automatisierungen; ältere Läufe haben keinen Status (dann zählt „ok“).
    status = models.CharField(max_length=10, choices=STATUSES, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Skriptlauf")
        verbose_name_plural = _("Skriptläufe")
        ordering = ["-id"]

    @property
    def state(self):
        return self.status or (self.OK if self.ok else self.ERROR)


class DataQuery(models.Model):
    """Lesende Abfrage an eine externe Datenbank (z. B. Databricks); live anzeigen oder in eine Tabelle spiegeln."""

    app = models.ForeignKey(App, related_name="queries", on_delete=models.CASCADE)
    name = models.CharField(_("Name"), max_length=80)
    slug = models.SlugField(blank=True)
    source = models.CharField(_("Datenquelle"), max_length=40)
    sql = models.TextField(_("SQL-Abfrage"), help_text=_("Nur lesende Abfragen (SELECT oder WITH). Parameter als :name."))
    cache_seconds = models.PositiveIntegerField(
        _("Ergebnis zwischenspeichern (Sekunden)"), default=60,
        help_text=_("Wie lange ein Ergebnis wiederverwendet wird, bevor die Datenbank erneut gefragt wird."))
    sync_entity = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="synced_by", verbose_name=_("In Tabelle spiegeln"))
    key_column = models.CharField(
        _("Schlüsselspalte"), max_length=80, blank=True,
        help_text=_("Spalte, die einen Datensatz eindeutig kennzeichnet. Leer: Tabelle wird bei jedem Abgleich neu befüllt."))
    created_by = models.ForeignKey(
        settings_module.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    sync_interval = models.PositiveIntegerField(
        _("Automatisch abgleichen alle … Minuten"), default=0, help_text=_("0 = nur auf Knopfdruck."))
    last_sync_at = models.DateTimeField(null=True, blank=True)
    last_sync_ok = models.BooleanField(default=True)
    last_sync_message = models.CharField(max_length=500, blank=True)

    class Meta:
        verbose_name = _("Abfrage")
        verbose_name_plural = _("Abfragen")
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["app", "slug"], name="query_slug_per_app")]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self.app.queries, slugify(self.name) or "abfrage")
        super().save(*args, **kwargs)


class AuditEntry(models.Model):
    """Änderungsprotokoll: wer hat wann was geändert, auf welchem Weg (builder/kern/audit.py).

    Bleibt erhalten, wenn App oder Konto gelöscht werden (Namen werden mitgespeichert).
    Wird nie bearbeitet; gelöscht wird nur nach Ablauf von AUDIT_RETENTION_DAYS.
    """

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    app = models.ForeignKey(App, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    app_slug = models.CharField(max_length=50, blank=True)
    app_name = models.CharField(max_length=80, blank=True)
    user = models.ForeignKey(settings_module.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    username = models.CharField(max_length=150, blank=True)
    actor = models.CharField(max_length=120, blank=True,
                             help_text=_("Womit: API-Schlüssel, KI-Zugang, Skript …"))
    via = models.CharField(max_length=12)
    action = models.CharField(max_length=12)
    target_type = models.CharField(max_length=12)
    target_id = models.CharField(max_length=40, blank=True)
    target_label = models.CharField(max_length=200, blank=True)
    scope = models.CharField(max_length=50, blank=True, help_text=_("Kurzname der Tabelle bei Einträgen und Feldern"))
    changes = models.JSONField(default=dict, blank=True, encoder=UnicodeJSONEncoder)
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        verbose_name = _("Protokolleintrag")
        verbose_name_plural = _("Änderungsprotokoll")
        ordering = ["-id"]
        indexes = [models.Index(fields=["app", "-id"], name="audit_app_newest"),
                   models.Index(fields=["target_type", "target_id"], name="audit_target")]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.username or self.actor} {self.action} {self.target_label}"


class PlatformSettings(models.Model):
    """Fachliche Einstellungen, unter /admin/ änderbar ohne Neustart (builder/kern/platform.py).

    Es gibt genau einen Datensatz. Ein leeres Feld heißt: Es gilt der Wert aus der Umgebung
    (settings.py). Zugangsdaten und Technisches (Datenbank, Hosts, Keycloak) gehören nicht hierher.
    """

    public_rate = models.PositiveIntegerField(
        _("Anfragen von Gästen je Adresse und Minute"), null=True, blank=True,
        help_text=_("Öffentliche Seiten. 0 = keine Grenze."))
    ai_writes = models.PositiveIntegerField(
        _("Änderungen je KI-Zugang in 10 Minuten"), null=True, blank=True, help_text=_("0 = keine Grenze."))
    audit_retention_days = models.PositiveIntegerField(
        _("Änderungsprotokoll aufbewahren (Tage)"), null=True, blank=True,
        help_text=_("Danach werden Einträge gelöscht. 0 = nie. Mit dem Datenschutz abstimmen."))
    script_timeout = models.PositiveIntegerField(
        _("Zeitlimit für Skripte normaler Apps (Sekunden)"), null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(50)],
        help_text=_("1 bis 50. Seiten warten so lange auf ihre Skripte."))
    script_max_calls = models.PositiveIntegerField(
        _("Zugriffe je Skriptlauf (normale Apps)"), null=True, blank=True,
        validators=[MinValueValidator(10)])
    automation_max_timeout_minutes = models.PositiveIntegerField(
        _("Längstes Zeitlimit für Automatisierungen (Minuten)"), null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(1440)])
    alert_channel = models.CharField(
        _("Alarmierung bei Hintergrund-Fehlern"), max_length=16, blank=True, default="",
        # Auswahl kommt aus den geladenen Plugins (builder/anbindung/plugins.py, Formular in admin.py)
        help_text=_("Sendet eine Benachrichtigung, wenn eine Automatisierung, ein geplantes Skript oder ein Datenquellen-Abgleich fehlschlägt."),
    )
    alert_target = models.CharField(
        _("Alarm-Ziel (Teams-Webhook-URL, E-Mail oder API-URL)"), max_length=500, blank=True, default="",
    )
    alert_auth_header = models.CharField(
        _("Alarm-Authorization-Header (optional, für API-Call)"), max_length=300, blank=True, default="",
        help_text=_("Z. B. Bearer <Token>, wird beim API-Call als Authorization-Header mitgesendet."),
    )
    read_only = models.BooleanField(
        _("Nur lesen (Wartung)"), null=True, blank=True,
        help_text=_("Für große Updates, Datenbank-Umzug oder Rücksicherung: Alle können ansehen, aber nichts "
                    "speichern; geplante Skripte und Automatisierungen starten nicht. Superuser dürfen weiter "
                    "ändern. Alle sehen dazu ein Wartungs-Band."))
    # db_default: 1.0.0 legt die Einstellungen beim ersten Aufruf unter /admin/ ohne diese Spalte an.
    read_only_text = models.CharField(
        _("Text im Nur-lesen-Modus"), max_length=300, blank=True, default="", db_default="",
        help_text=_("Optional, z. B. „Großes Update bis ca. 19 Uhr.“"))
    # Geprüft im Formular unter /admin/ (admin.py) mit builder/kern/schicht.py
    shifts = models.TextField(
        _("Schichtmodell"), blank=True, default="", db_default="",
        help_text=_("Je Zeile Name=Beginn-Ende, z. B. „Früh=06:00-14:00“. Lücken sind erlaubt, Überlappungen nicht. "
                    "Eine Nachtschicht gehört zu dem Tag, an dem sie beginnt."))
    updated_at = models.DateTimeField(_("Zuletzt geändert"), auto_now=True)
    updated_by = models.ForeignKey(settings_module.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+", editable=False,
                                   verbose_name=_("Geändert von"))

    class Meta:
        verbose_name = _("Einstellungen")
        verbose_name_plural = _("Einstellungen")

    def __str__(self):
        return str(_("Einstellungen des Baukastens"))

    def save(self, *args, **kwargs):
        self.pk = 1  # genau ein Datensatz
        super().save(*args, **kwargs)


class ReleaseNote(models.Model):
    """Was ist neu: Release Notes für alle Nutzer, auf der Seite „Über den Baukasten“ (/ueber/).

    Gepflegt unter /admin/. Sichtbar erst, wenn „veröffentlicht“ angehakt ist.
    """

    version = models.CharField(_("Version"), max_length=20, help_text=_("z. B. 1.1.0"))
    title = models.CharField(_("Titel"), max_length=120, help_text=_("In einem Satz: was bringt diese Version?"))
    body = models.TextField(_("Text"), blank=True,
                            help_text=_("Markdown: Absätze, **fett**, Listen mit „- “, Überschriften mit „### “."))
    released_on = models.DateField(_("Datum"), default=timezone.localdate)
    published = models.BooleanField(_("Veröffentlicht"), default=False,
                                    help_text=_("Erst dann sehen alle Nutzer diesen Eintrag."))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Release Note")
        verbose_name_plural = _("Release Notes")
        ordering = ["-released_on", "-id"]

    def __str__(self):
        return f"{self.version}: {self.title}"


class Announcement(models.Model):
    """Systemmeldung für alle Nutzer, z. B. „Update heute 18 Uhr, kurze Unterbrechung“.

    Gepflegt unter /admin/. Erscheint als schmales Band unter der Kopfzeile auf jeder Seite
    (Startseite, alle Apps, Anmeldung), solange sie aktiv ist und im Zeitfenster liegt.
    Ohne Eintrag erscheint nichts.
    """

    INFO = "info"
    WARNING = "warnung"
    MAINTENANCE = "wartung"
    KINDS = [(INFO, _("Information")), (WARNING, _("Warnung")), (MAINTENANCE, _("Wartung"))]

    text = models.CharField(_("Meldung"), max_length=300,
                            help_text=_("Ein, zwei Sätze, z. B. „Update heute 18 Uhr, ca. 10 Minuten nicht erreichbar.“"))
    kind = models.CharField(_("Art"), max_length=10, choices=KINDS, default=INFO)
    link = models.URLField(_("Link"), blank=True, help_text=_("Optional: mehr dazu, z. B. Release Notes oder Statusseite."))
    active = models.BooleanField(_("Aktiv"), default=True, help_text=_("Abhaken, um die Meldung sofort auszublenden."))
    starts_at = models.DateTimeField(_("Anzeigen ab"), null=True, blank=True, help_text=_("Leer = sofort."))
    ends_at = models.DateTimeField(_("Anzeigen bis"), null=True, blank=True,
                                   help_text=_("Leer = bis sie jemand ausschaltet."))
    dismissible = models.BooleanField(_("Wegklickbar"), default=True,
                                      help_text=_("Jede Person kann sie für sich ausblenden (gemerkt im Browser). "
                                                  "Wird die Meldung geändert, erscheint sie wieder."))
    on_login = models.BooleanField(_("Auch auf der Anmeldeseite"), default=True)
    created_by = models.ForeignKey(settings_module.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name=_("Angelegt von"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(_("Geändert"), auto_now=True)

    class Meta:
        verbose_name = _("Systemmeldung")
        verbose_name_plural = _("Systemmeldungen")
        ordering = ["-updated_at", "-id"]

    def __str__(self):
        return self.text[:60]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": _("„Anzeigen bis“ muss nach „Anzeigen ab“ liegen.")})

    def is_visible(self, now=None):
        now = now or timezone.now()
        return (self.active and (self.starts_at is None or self.starts_at <= now)
                and (self.ends_at is None or now < self.ends_at))


class HomeWidget(models.Model):
    """Persönliches Widget auf der Startseite: verweist auf einen Baustein einer App-Seite."""

    user = models.ForeignKey(settings_module.AUTH_USER_MODEL, related_name="home_widgets", on_delete=models.CASCADE)
    page = models.ForeignKey(Page, related_name="home_widgets", on_delete=models.CASCADE)
    block_id = models.CharField(max_length=40)
    title = models.CharField(max_length=80, blank=True)
    width = models.PositiveSmallIntegerField(default=4)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]
        constraints = [models.UniqueConstraint(fields=["user", "page", "block_id"], name="home_widget_per_user")]

    def __str__(self):
        return f"{self.user} -> {self.page}:{self.block_id}"


class AppUsage(models.Model):
    """Persönliche Nutzung einer App für die Startseite: Favorit (Stern), zuletzt geöffnete Seite, Badge „Neu“."""

    user = models.ForeignKey(settings_module.AUTH_USER_MODEL, related_name="app_usage", on_delete=models.CASCADE)
    app = models.ForeignKey(App, related_name="usage", on_delete=models.CASCADE)
    favorite = models.BooleanField(default=False)
    last_page = models.ForeignKey(Page, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    last_opened_at = models.DateTimeField(null=True, blank=True)
    # Wann die App zum ersten Mal auf der Startseite dieser Person stand (für das Badge „Neu“)
    first_seen_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "app"], name="app_usage_per_user")]

    def __str__(self):
        return f"{self.user} -> {self.app}"


class TourSeen(models.Model):
    """Eine Person hat eine Führung (siehe builder/entwurf/tours.py) gesehen.

    So startet sie auf anderen Geräten und in anderen Browsern nicht erneut von selbst.
    Gäste ohne Konto merken sich das weiterhin nur im Browser."""

    user = models.ForeignKey(settings_module.AUTH_USER_MODEL, related_name="seen_tours", on_delete=models.CASCADE)
    tour_id = models.CharField(max_length=40)
    seen_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Gesehene Führung")
        verbose_name_plural = _("Gesehene Führungen")
        constraints = [models.UniqueConstraint(fields=["user", "tour_id"], name="tour_seen_per_user")]

    def __str__(self):
        return f"{self.user}: {self.tour_id}"


class Connection(models.Model):
    """Verbindung zu einem anderen System, eingerichtet vom Betrieb unter /admin/ (builder/anbindung/connections.py).

    Arten: Datenquellen über einen Treiber (eingebaut oder aus einem Plugin) und KI-Modelle über eine
    OpenAI-kompatible Schnittstelle (builder/anbindung/ki.py, z. B. LiteLLM). Zugangsdaten stehen
    nie hier, sondern als {secret:NAME} in den Einstellungen; der Wert kommt aus der Umgebung
    (CONNECTION_SECRET_NAME, z. B. aus dem Secret baukasten-verbindungen)."""

    DATASOURCE = "datenquelle"
    KI = "ki"
    KINDS = [(DATASOURCE, _("Datenquelle")), (KI, _("KI-Modell"))]

    name = models.SlugField(_("Kurzname"), max_length=40, unique=True,
                            help_text=_("Unter diesem Namen wählen Designer die Quelle aus."))
    kind = models.CharField(_("Art"), max_length=20, choices=KINDS, default=DATASOURCE)
    type = models.CharField(_("Typ"), max_length=40, help_text=_("Treiber, z. B. postgresql oder databricks; bei KI-Modellen openai"))
    settings = models.JSONField(_("Einstellungen"), default=dict, blank=True, encoder=UnicodeJSONEncoder)
    apps = models.ManyToManyField(App, blank=True, related_name="connections", verbose_name=_("Nur für diese Apps"),
                                  help_text=_("Leer lassen: alle Apps dürfen die Verbindung nutzen."))
    active = models.BooleanField(_("Aktiv"), default=True)
    description = models.CharField(_("Beschreibung"), max_length=200, blank=True)
    last_check_at = models.DateTimeField(_("Zuletzt geprüft"), null=True, blank=True)
    last_check_ok = models.BooleanField(_("Erreichbar"), null=True, blank=True)
    last_check_message = models.CharField(_("Ergebnis der Prüfung"), max_length=500, blank=True)
    # Nur für Datenquellen; KI-Modelle haben ihre Grenze in den Einstellungen (max_schutzklasse).
    schutzklasse = models.CharField(
        _("Schutzklasse"), max_length=3, choices=SCHUTZKLASSE_CHOICES, default=SC1, db_default=SC1,
        help_text=_("Nur für Datenquellen: Schutzklasse der Daten aus dieser Quelle, Maschinendaten mindestens SC2. "
                    "Apps, die die Quelle nutzen, haben mindestens diese Schutzklasse."))

    class Meta:
        verbose_name = _("Verbindung")
        verbose_name_plural = _("Verbindungen")
        ordering = ["name"]

    def __str__(self):
        return self.name


class AppKiZugang(models.Model):
    """Zugang einer App zu einem KI-Anbieter (LiteLLM, Model Farm …) mit eigenem API-Schlüssel.

    Eingerichtet von den Verwaltern der App im Designer (builder/anbindung/ki.py). Welche Anbieter es
    gibt, ihre Adresse und die höchste Schutzklasse legt der Betrieb fest (KI_LITELLM_URL …). Der
    Schlüssel liegt nur verschlüsselt hier (builder/anbindung/geheim.py), wird nie wieder angezeigt
    und gehört nicht zu Versionen, Export oder Duplikat der App."""

    app = models.ForeignKey(App, related_name="ki_zugaenge", on_delete=models.CASCADE)
    anbieter = models.CharField(_("Anbieter"), max_length=20)
    base_url = models.CharField(_("Eigene Adresse"), max_length=300, blank=True,
                                help_text=_("Nur wenn abweichend vom Betrieb; der Host muss freigegeben sein."))
    api_key = models.TextField(_("API-Schlüssel (verschlüsselt)"), blank=True, editable=False)
    api_key_ende = models.CharField(max_length=4, blank=True, editable=False)
    modelle = models.JSONField(_("Modelle"), default=list, blank=True, encoder=UnicodeJSONEncoder)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("KI-Zugang einer App")
        verbose_name_plural = _("KI-Zugänge der Apps")
        ordering = ["app", "anbieter"]
        constraints = [models.UniqueConstraint(fields=["app", "anbieter"], name="ki_zugang_je_app_und_anbieter")]

    def __str__(self):
        return f"{self.app} · {self.anbieter}"


class Subscription(models.Model):
    """Abonnement: Ereignisse einer App per HTTP POST an eine Adresse schicken (builder/anbindung/events.py)."""

    EVENTS = [
        ("record.created", _("Eintrag angelegt")), ("record.updated", _("Eintrag geändert")),
        ("record.deleted", _("Eintrag gelöscht")), ("app.published", _("App veröffentlicht")),
        ("script.failed", _("Skript fehlgeschlagen")),
    ]

    app = models.ForeignKey(App, related_name="subscriptions", on_delete=models.CASCADE)
    url = models.URLField(_("Adresse"), max_length=500,
                          help_text=_("Der Host muss in HTTP_ALLOWED_HOSTS freigegeben sein."))
    events = models.JSONField(_("Ereignisse"), default=list)
    entity = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.CASCADE, verbose_name=_("Nur Tabelle"))
    secret = models.CharField(max_length=64, editable=False)
    active = models.BooleanField(_("Aktiv"), default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Abonnement")
        verbose_name_plural = _("Abonnements")
        ordering = ["id"]

    def __str__(self):
        return f"{self.app.slug} → {self.url}"


class Event(models.Model):
    """Ein Ereignis in der Outbox. Entsteht in derselben Transaktion wie die Änderung."""

    app = models.ForeignKey(App, null=True, blank=True, related_name="events", on_delete=models.SET_NULL)
    type = models.CharField(max_length=40, db_index=True)
    payload = models.JSONField(default=dict, encoder=UnicodeJSONEncoder)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _("Ereignis")
        verbose_name_plural = _("Ereignisse")
        ordering = ["id"]


class Delivery(models.Model):
    """Zustellung eines Ereignisses an ein Abonnement oder an einen EventSink eines Plugins."""

    PENDING, DONE, FAILED = "offen", "zugestellt", "aufgegeben"
    event = models.ForeignKey(Event, related_name="deliveries", on_delete=models.CASCADE)
    subscription = models.ForeignKey(Subscription, null=True, blank=True, related_name="deliveries",
                                     on_delete=models.CASCADE)
    sink = models.CharField(max_length=40, blank=True)
    status = models.CharField(max_length=12, default=PENDING, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(db_index=True)
    last_error = models.CharField(max_length=500, blank=True)

    class Meta:
        verbose_name = _("Zustellung")
        verbose_name_plural = _("Zustellungen")
        ordering = ["id"]


class GroupInfo(models.Model):
    """Herkunft einer Django-Gruppe und, bei Teams, wer sie pflegt (Rechtekonzept §2.3, ADR 0017).

    - IdP: Mitglieder kommen bei jeder Anmeldung aus Keycloak/oneIdm (builder/kern/auth.py).
    - Team: Mitglieder pflegen die verantwortliche Person und ihre Vertretung im Baukasten
      (builder/laufzeit/teams.py). Die Anmeldung lässt sie stehen.

    Eine Gruppe ohne Datensatz gilt als IdP. So bleiben alle Gruppen von vor dieser Funktion, was sie
    waren, und neue Gruppen aus Keycloak brauchen keinen Datensatz. Teams sind gewöhnliche Gruppen:
    Überall, wo Gruppen gewählt werden (App, Seite, Tabelle, Mitbearbeiter), sind sie wählbar."""

    IDP, TEAM = "idp", "team"
    ORIGINS = [(IDP, _("Anmeldung (IdP)")), (TEAM, _("Team"))]  # später: Regel

    group = models.OneToOneField(Group, related_name="info", on_delete=models.CASCADE)
    origin = models.CharField(_("Herkunft"), max_length=10, choices=ORIGINS, default=IDP, db_index=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name=_("Verantwortlich"), null=True, blank=True,
                              related_name="teams_verantwortlich", on_delete=models.SET_NULL)
    deputy = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name=_("Vertretung"), null=True, blank=True,
                               related_name="teams_vertretung", on_delete=models.SET_NULL)
    description = models.CharField(_("Beschreibung"), max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Herkunft einer Gruppe")
        verbose_name_plural = _("Herkunft der Gruppen")
        ordering = ["group__name"]

    def __str__(self):
        return f"{self.group.name} ({self.get_origin_display()})"

    @property
    def is_team(self):
        return self.origin == self.TEAM

    @classmethod
    def team_ids(cls):
        """Primärschlüssel aller Gruppen, die Teams sind."""
        return set(cls.objects.filter(origin=cls.TEAM).values_list("group_id", flat=True))


class Device(models.Model):
    """Gekoppelter Bildschirm („Tafel“) in der Halle: zeigt freigegebene Seiten ohne Personen-Anmeldung,
    nur lesend (ADR 0019, builder/kern/geraete.py). Token und Kopplungscode liegen nur als Hash vor."""

    AUTO, LIGHT, DARK = "auto", "light", "dark"
    THEMES = [(AUTO, _("Wie der Browser")), (LIGHT, _("Hell")), (DARK, _("Dunkel"))]
    ROTATION_MIN, ROTATION_MAX = 5, 3600

    name = models.CharField(_("Name"), max_length=80, help_text=_("z. B. „Tafel Montage 3“"))
    linie = models.CharField(_("Linie"), max_length=80, blank=True, default="", help_text=_("Wo das Gerät steht."))
    station = models.CharField(_("Station"), max_length=80, blank=True, default="")
    pages = models.ManyToManyField(Page, through="DevicePage", related_name="devices", blank=True,
                                   verbose_name=_("Freigegebene Seiten"))
    rotation_seconds = models.PositiveIntegerField(
        _("Seitenwechsel alle … Sekunden"), default=30,
        validators=[MinValueValidator(ROTATION_MIN), MaxValueValidator(ROTATION_MAX)],
        help_text=_("Bei nur einer Seite: so oft wird sie neu geladen."))
    theme = models.CharField(_("Erscheinungsbild"), max_length=5, choices=THEMES, default=AUTO)
    active = models.BooleanField(_("Aktiv"), default=True,
                                 help_text=_("Aus: Das Gerät zeigt nichts mehr, bleibt aber gekoppelt."))
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name=_("Angelegt von"))
    created_at = models.DateTimeField(auto_now_add=True)
    paired_at = models.DateTimeField(null=True, blank=True, editable=False)
    last_seen = models.DateTimeField(null=True, blank=True, editable=False)
    token_hash = models.CharField(max_length=64, blank=True, default="", db_index=True, editable=False)
    code_hash = models.CharField(max_length=64, blank=True, default="", db_index=True, editable=False)
    code_expires = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        verbose_name = _("Gerät")
        verbose_name_plural = _("Geräte")
        ordering = ["name", "id"]

    def __str__(self):
        return self.name


class DevicePage(models.Model):
    """Freigabe einer Seite für ein Gerät, mit Reihenfolge."""

    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="releases")
    page = models.ForeignKey(Page, on_delete=models.CASCADE, related_name="releases")
    order = models.PositiveIntegerField(_("Reihenfolge"), default=0)

    class Meta:
        verbose_name = _("Freigabe für ein Gerät")
        verbose_name_plural = _("Freigaben für Geräte")
        ordering = ["order", "page__app__name", "page__order", "page_id"]
        constraints = [models.UniqueConstraint(fields=["device", "page"], name="device_page_once")]

    def __str__(self):
        return f"{self.device} – {self.page}"
