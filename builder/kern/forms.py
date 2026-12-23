"""Formulare. RecordForm entsteht zur Laufzeit aus den Feldern einer Tabelle."""
from datetime import date

from django import forms
from django.db import transaction
from django.db.models import Case, IntegerField, Q, When
from django.utils.html import format_html
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from . import app_i18n, checkliste, freigabe, freigaben, policy
from .. import hooks
from ..models import ApiKey, App, CustomBlock, DataQuery, Entity, Field, Page, Record, Script
from .sanitize import sanitize_html


class HtmlFormField(forms.CharField):
    """Formatierter Text: wird beim Prüfen bereinigt, eingebettete Bilder werden gespeichert."""

    def __init__(self, app=None, **kwargs):
        self.app = app
        kwargs.setdefault("widget", forms.Textarea(attrs={"rows": 8, "class": "html-source"}))
        kwargs.setdefault("help_text", _("HTML oder Markdown (z. B. **fett**), mit Listen, Tabellen und Bildern. Skripte werden entfernt."))
        super().__init__(strip=False, **kwargs)

    def clean(self, value):
        from .rich import html_to_text, prepare_html, to_html

        value = super().clean(value)
        if not value:
            return value
        html = prepare_html(to_html(value), self.app)  # Text ohne HTML gilt als Markdown
        if self.required and not html_to_text(html) and "<img" not in html:
            raise forms.ValidationError(self.error_messages["required"], code="required")
        return html


REMOVE_PHOTO = "__entfernen__"


class PhotoInput(forms.FileInput):
    """Foto aufnehmen oder auswählen. Am Handy öffnet sich direkt die Kamera; photo.js verkleinert das
    Bild vor dem Hochladen. Zeigt das bisherige Foto und bietet „Foto entfernen“ an."""

    needs_multipart_form = True

    def __init__(self, attrs=None):
        super().__init__({"accept": "image/*", "capture": "environment", "data-photo": "", **(attrs or {})})
        self.current = None

    def value_from_datadict(self, data, files, name):
        upload = files.get(name) if files else None
        if upload:
            return upload
        if data.get(f"{name}-entfernen"):
            return REMOVE_PHOTO
        return data.get(name)  # API und Skripte schicken Text (Adresse oder data:image/…)

    def render(self, name, value, attrs=None, renderer=None):

        from .rich import is_photo_url

        field = super().render(name, None, attrs, renderer)
        current = self.current if is_photo_url(self.current) else None
        if not current:
            return format_html('<div class="photo-input">{}</div>', field)
        return format_html(
            '<div class="photo-input"><img class="photo-thumb" src="{}" alt="{}">{}'
            '<label class="check"><input type="checkbox" name="{}-entfernen"> {}</label></div>',
            current, _("Bisheriges Foto"), field, name, _("Foto entfernen"))


class PersonInput(forms.TextInput):
    """Textfeld mit Auswahlliste (personenwahl.js); zeigt den vollen Namen der gewählten Person."""

    def __init__(self, search_url="", attrs=None):
        super().__init__({"autocomplete": "off", "spellcheck": "false", **(attrs or {})})
        self.search_url = search_url

    def render(self, name, value, attrs=None, renderer=None):
        from django.templatetags.static import static
        from django.utils.html import format_html

        from .personen import anzeigename

        field = super().render(name, value, attrs, renderer)
        shown = anzeigename(value) if value else ""
        hint = format_html('<span class="person-current muted small">{}</span>', shown) if shown and shown != value else ""
        return format_html('<div class="person-field"><div class="person-picker" data-person-search="{}" data-person-input="input">{}</div>{}</div>'
                           '<script src="{}" defer></script>', self.search_url, field, hint, static("builder/personenwahl.js"))


class PersonFormField(forms.CharField):
    """Feldtyp Person: gespeichert wird der Benutzername eines aktiven Kontos."""

    def __init__(self, *args, search_url="", **kwargs):
        kwargs.setdefault("max_length", 150)
        super().__init__(*args, widget=PersonInput(search_url=search_url), **kwargs)

    def clean(self, value):
        value = super().clean(value)
        if not value:
            return value
        from .personen import finde

        user = finde(value)
        if user is None:
            raise forms.ValidationError(_("Diese Person kennt der Baukasten nicht. Wähle sie aus der Liste."),
                                        code="unknown_person")
        return user.get_username()


class PhotoFormField(forms.Field):
    """Feldtyp Foto. Gespeichert wird das Bild wie Bilder aus formatiertem Text (Modell Attachment),
    im Eintrag steht seine Adresse. Pflicht prüft RecordForm, weil dort das bisherige Foto bekannt ist."""

    widget = PhotoInput

    def __init__(self, app=None, **kwargs):
        self.app = app
        self.photo_required = kwargs.pop("required", False)
        kwargs.setdefault("help_text", _("Am Handy öffnet sich die Kamera. Bilder bis 5 MB, große Fotos werden verkleinert."))
        super().__init__(required=False, **kwargs)

    def clean(self, value):
        from .rich import MAX_IMAGE_BYTES, is_photo_url, store_data_images, store_image

        if value in (None, "") or value is False:
            return None
        if value == REMOVE_PHOTO:
            return REMOVE_PHOTO
        if hasattr(value, "read"):  # hochgeladene Datei
            if value.size and value.size > MAX_IMAGE_BYTES:
                raise forms.ValidationError(_("Das Foto ist zu groß (höchstens 5 MB)."))
            url = store_image(self.app, value.read(MAX_IMAGE_BYTES + 1)) if self.app else None
            if not url:
                raise forms.ValidationError(_("Das ist kein Foto (erlaubt: JPEG, PNG, GIF, WebP)."))
            return url
        value = str(value).strip()
        if value.startswith("data:image/"):
            stored = store_data_images(f'src="{value}"', self.app)
            url = stored[5:-1] if stored.startswith('src="') else ""
            if url:
                return url
            raise forms.ValidationError(_("Das ist kein Foto (erlaubt: JPEG, PNG, GIF, WebP bis 5 MB)."))
        if self.app is not None and is_photo_url(value, self.app):
            return value
        raise forms.ValidationError(_("Ein Foto lässt sich hochladen oder als data:image/…;base64 übergeben."))


class LockedReferenceField(forms.CharField):
    """Verweis, dessen Zieltabelle es nicht gibt, nicht (mehr) freigegeben ist oder die Person nicht lesen
    darf. Der gespeicherte Wert bleibt und erscheint als „#id“; neu wählen lässt sich nichts. Nie Pflicht:
    Sonst ließe sich nach dem Entzug einer Freigabe in der eigenen Tabelle nichts mehr speichern."""

    def __init__(self, reason, **kwargs):
        self.reason = reason
        super().__init__(required=False, disabled=True, help_text=f"{reason} " + _("Der gespeicherte Wert bleibt."),
                         **kwargs)

    def prepare_value(self, value):
        return "" if value in (None, "") else f"#{value}"

    def to_python(self, value):  # unverändert: kommt immer aus dem gespeicherten Eintrag
        return value

    def validate(self, value):
        pass

    def run_validators(self, value):
        pass


class ChecklistInput(forms.Widget):
    """Je Prüfpunkt drei große Knöpfe (Radio-Gruppe) und eine Bemerkung; braucht kein JavaScript.
    punkte: Funktion, die beim Anzeigen die geltenden Prüfpunkte liefert (siehe RecordForm)."""

    template_name = "builder/felder/checkliste.html"
    use_fieldset = True

    def __init__(self, attrs=None):
        super().__init__(attrs)
        self.punkte = list

    def value_from_datadict(self, data, files, name):
        try:
            count = int(data.get(f"{name}-anzahl", ""))
        except (TypeError, ValueError):
            return data.get(name)  # API und Skripte schicken eine Liste oder {punkt: ergebnis}
        return checkliste.Formularliste(
            {"punkt": str(data.get(f"{name}-{i}-punkt") or ""), "ergebnis": data.get(f"{name}-{i}-ergebnis"),
             "bemerkung": str(data.get(f"{name}-{i}-bemerkung") or "")}
            for i in range(max(0, min(count, checkliste.MAX_PUNKTE + 1))))

    def value_omitted_from_data(self, data, files, name):
        return name not in data and f"{name}-anzahl" not in data

    def id_for_label(self, id_):
        return ""  # die Beschriftung ist die Legende der Gruppe

    def render(self, name, value, attrs=None, renderer=None):
        from django.template.loader import render_to_string

        werte = {" ".join(p["punkt"].split()): p for p in checkliste.eintraege(value) if isinstance(p["punkt"], str)}
        punkte = self.punkte()
        zeilen = []
        for i, punkt in enumerate(punkte[:checkliste.MAX_PUNKTE]):
            wert = werte.get(punkt) or {}
            zeilen.append({"name": f"{name}-{i}", "punkt": punkt, "label": app_i18n.t(punkt),
                           "ergebnis": wert.get("ergebnis"), "bemerkung": wert.get("bemerkung") or ""})
        return render_to_string(self.template_name, {
            "name": name, "zeilen": zeilen, "max_text": checkliste.MAX_TEXT, "required": self.is_required,
            "ergebnisse": [(key, checkliste.SYMBOLE[key], label) for key, label in checkliste.ERGEBNISSE]})


class ChecklistFormField(forms.Field):
    """Feldtyp Checkliste. Geprüft wird in RecordForm.clean(), wenn alle Angaben bekannt sind, die
    bestimmen, welche Prüfpunkte gelten."""

    widget = ChecklistInput

    def __init__(self, **kwargs):
        self.pflicht = kwargs.pop("required", False)
        super().__init__(required=False, **kwargs)
        self.widget.is_required = self.pflicht


VORHER = "-vorher"


class ProtectedSelect(forms.Select):
    """Auswahl mit Freigabe-Regeln: Werte, die die Person nicht setzen darf, sind nicht wählbar und
    nennen den Grund. Geprüft wird unabhängig davon beim Speichern."""

    gesperrt = {}  # Wert -> Grund
    vorher = None  # Wert beim Öffnen des Formulars; geht versteckt mit (RecordForm._unberuehrt)

    def render(self, name, value, attrs=None, renderer=None):
        html = super().render(name, value, attrs, renderer)
        if self.vorher is None:
            return html
        return html + format_html('<input type="hidden" name="{}" value="{}">', name + VORHER, self.vorher)

    def create_option(self, name, value, label, *args, **kwargs):
        grund = self.gesperrt.get(str(value))
        option = super().create_option(name, value, f"{label} ({grund})" if grund else label, *args, **kwargs)
        if grund:
            option["attrs"]["disabled"] = True
        return option


def _form_field(field):
    # Beschriftungen in der Sprache der Person; die Werte (z. B. Auswahlwerte) bleiben in der Quellsprache.
    kw = {"label": app_i18n.t(field.label), "required": field.required}
    t = field.type
    if t == Field.LONGTEXT:
        return forms.CharField(widget=forms.Textarea(attrs={"rows": 4}), **kw)
    if t == Field.HTML:
        return HtmlFormField(app=field.entity.app, **kw)
    if t == Field.PHOTO:
        return PhotoFormField(app=field.entity.app, **kw)
    if t == Field.PERSON:
        from django.urls import NoReverseMatch, reverse

        try:
            url = reverse("app_people_search", args=[field.entity.app.slug])
        except NoReverseMatch:
            url = ""
        return PersonFormField(search_url=url, **kw)
    if t == Field.NUMBER:
        return forms.IntegerField(**kw)
    if t == Field.DECIMAL:
        return forms.FloatField(**kw)
    if t == Field.DATE:
        return forms.DateField(widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"), **kw)
    if t == Field.BOOL:
        return forms.BooleanField(label=kw["label"], required=False)
    if t == Field.CHOICE:
        options = [("", _("– bitte wählen –"))] + [(c, app_i18n.t(c)) for c in field.choice_list()]
        return forms.ChoiceField(choices=options, **({"widget": ProtectedSelect} if field.approvals else {}), **kw)
    if t == Field.CHECKLIST:
        return ChecklistFormField(**kw)
    if t == Field.EMAIL:
        return forms.EmailField(**kw)
    if t == Field.URL:
        return forms.URLField(assume_scheme="https", **kw)
    if t == Field.REFERENCE and not freigaben.verweis_erlaubt(field, frisch=True):
        return LockedReferenceField(freigaben.fehlt(freigaben.ziel_adresse(field)) if freigaben.ziel_adresse(field) else
                                    _("Die Tabelle, auf die dieses Feld verweist, gibt es nicht mehr."), label=kw["label"])
    if t == Field.REFERENCE:
        queryset = Record.objects.filter(entity_id=field.reference_id).prefetch_related("entity__fields")
        return forms.ModelChoiceField(queryset=queryset, empty_label=_("– bitte wählen –"), **kw)
    return forms.CharField(max_length=500, **kw)


class RecordForm(forms.Form):
    """user: Person, deren Freigaben gelten (Field.approvals). Ohne Person (API-Schlüssel, Gast) ist jeder
    geschützte Statuswechsel verboten. als_app=True: Python-Skripte der App, sie sind davon ausgenommen.
    leser: Person, deren Leserecht für Verweise auf Tabellen anderer Apps gilt (Gäste: AnonymousUser). None nur
    ohne Bezug zu einer Person: Skripte und API-Schlüssel, dort zählt allein die Freigabe der Tabelle.
    nur: nur diese Felder schreiben (Teil-Update), alle anderen bleiben, wie sie in der Datenbank stehen."""

    inzwischen = ()  # nach save(): [(Feld, Wert)], die jemand anderes geändert hat und die so geblieben sind

    def __init__(self, entity, *args, record=None, user=None, leser=None, als_app=False, nur=None, **kwargs):
        self.entity = entity
        self.record = record
        self.user = user
        self.als_app = als_app
        self.nur = nur
        # Felder, die ein Skript füllt (show_in_form aus), erscheinen nicht im Formular,
        # Formelfelder auch nicht: Ihr Wert wird beim Speichern berechnet. Nennt ein Python-Skript der App ein
        # solches Feld ausdrücklich (app.table(…).update(id, feld=…)), schreibt es den Wert.
        genannt = set(nur if nur is not None else (args[0] if args and args[0] else {})) if als_app else set()
        self.entity_fields = [f for f in entity.fields.all() if (f.show_in_form or f.key in genannt) and not f.formula]
        if record is not None and "initial" not in kwargs:
            kwargs["initial"] = self._initial(record)
        super().__init__(*args, **kwargs)
        for f in self.entity_fields:
            self.fields[f.key] = _form_field(f)
            if (leser is not None and isinstance(self.fields[f.key], forms.ModelChoiceField)
                    and not freigaben.verweis_sichtbar(f, leser)):
                self.fields[f.key] = LockedReferenceField(
                    _("Für die Tabelle „%(name)s“ fehlt dir die Berechtigung.") % {"name": f.reference.name},
                    label=self.fields[f.key].label)
            if f.type == Field.PHOTO:
                self.fields[f.key].widget.current = (record.data or {}).get(f.key) if record is not None else None
            elif f.type == Field.CHECKLIST:
                self.fields[f.key].widget.punkte = lambda f=f: self._pruefpunkte(f)
        self._freigaben_zeigen()

    # ---------- Freigaben ----------

    def _freigaben_zeigen(self):
        """gesperrt: Hinweis, wenn die Person diesen Eintrag nicht ändern darf („“: sie darf)."""
        self.gesperrt, self.nachweise = "", []
        alle = [f for f in self.entity.fields.all() if f.approvals]
        if self.als_app or not alle:
            return
        gruppen = policy.gruppen_von(self.user)
        if self.record is not None:
            self.gesperrt = freigabe.sperrtext(self.user, self.record, alle)
            self.nachweise = freigabe.nachweise(self.record, alle)
        for f in alle:
            if f.key not in self.fields or f.type != Field.CHOICE:
                continue
            jetzt = (self.record.data or {}).get(f.key) if self.record is not None else None
            if self.record is not None:
                gesendet = self.data.get(self.add_prefix(f.key) + VORHER) if self.is_bound else jetzt
                self.fields[f.key].widget.vorher = "" if gesendet is None else gesendet
            self.fields[f.key].widget.gesperrt = {
                r["value"]: freigabe.grund(self.user, r, self.record, gruppen) for r in f.approvals
                if r["value"] != jetzt
                and not policy.darf(self.user, policy.FREIGEBEN, policy.Statuswechsel(f, r["value"], self.record))}

    def _unberuehrt(self, field):
        """Hat die Person die Auswahl mit Freigabe-Regeln so gelassen, wie sie beim Öffnen stand? Dann wird sie
        nicht geschrieben: Ein lange offenes Formular nähme sonst eine Freigabe zurück, ohne dass das jemand will."""
        if self.record is None or not field.approvals or field.type != Field.CHOICE:
            return False
        vorher = self.data.get(self.add_prefix(field.key) + VORHER)
        return vorher is not None and vorher == (self.cleaned_data.get(field.key) or "")

    def _pruefe_freigabe(self, record, data):
        if not self.als_app:
            freigabe.pruefe_aenderung(self.user, self.entity, record, data)

    # ---------- Checkliste ----------

    def _angaben(self):
        """Werte, die bestimmen, welche Prüfpunkte gelten: gesendete Daten, beim Öffnen die Vorbelegung."""
        werte = dict((self.record.data or {}) if self.record is not None else {})
        cleaned = getattr(self, "cleaned_data", None) or {}
        for f in self.entity_fields:
            if f.type not in checkliste.FILTER_TYPES:
                continue
            if not self.is_bound:
                werte[f.key] = self.get_initial_for_field(self.fields[f.key], f.key)
            else:
                werte[f.key] = cleaned[f.key] if f.key in cleaned else self[f.key].value()
        return werte

    def _pruefpunkte(self, field):
        gespeichert = checkliste.eintraege((self.record.data or {}).get(field.key)) if self.record is not None else []
        return [p["punkt"] for p in gespeichert] or checkliste.punkte(field, self._angaben())

    def _clean_checklisten(self, cleaned):
        for f in self.entity_fields:
            if f.type != Field.CHECKLIST or f.key in self.errors:
                continue
            gespeichert = (self.record.data or {}).get(f.key) if self.record is not None else None
            try:
                cleaned[f.key] = checkliste.bereinige(cleaned.get(f.key), self._pruefpunkte(f), gespeichert,
                                                      self.fields[f.key].pflicht)
            except forms.ValidationError as exc:
                self.add_error(f.key, exc)

    def clean(self):
        cleaned = super().clean()
        for f in self.entity_fields:
            if isinstance(self.fields[f.key], LockedReferenceField):
                sent = self.data.get(self.add_prefix(f.key)) if self.data else None
                stored = self.initial.get(f.key) if self.record is not None else None
                if sent not in (None, "") and str(sent) not in (str(stored), f"#{stored}"):
                    self.add_error(f.key, forms.ValidationError(self.fields[f.key].reason, code="locked_reference"))
                continue
            if f.type != Field.PHOTO or not self.fields[f.key].photo_required or f.key in self.errors:
                continue
            value = cleaned.get(f.key)
            existing = (self.record.data or {}).get(f.key) if self.record is not None else None
            if value == REMOVE_PHOTO or (value is None and not existing):
                self.add_error(f.key, forms.ValidationError(self.fields[f.key].error_messages["required"], code="required"))
        self._clean_checklisten(cleaned)
        if not self.errors:
            # Gegen den Stand der Datenbank, nicht gegen den beim Öffnen; save() prüft noch einmal unter Sperre.
            stand = Record.objects.filter(pk=self.record.pk).first() if self.record is not None else None
            try:
                self._pruefe_freigabe(stand, self.json_data())
            except freigabe.Verweigert as exc:
                self.add_error(exc.field if exc.field in self.fields else None,
                               forms.ValidationError(str(exc), code="approval"))
        return cleaned

    def _initial(self, record):
        initial = dict(record.data)
        for f in self.entity_fields:
            value = initial.get(f.key)
            if f.type == Field.DATE and value:
                try:
                    initial[f.key] = date.fromisoformat(value)
                except (TypeError, ValueError):
                    initial[f.key] = None
        return initial

    def json_data(self):
        data = {}
        for f in self.entity_fields:
            if (self.nur is not None and f.key not in self.nur) or self._unberuehrt(f):
                continue
            value = self.cleaned_data.get(f.key)
            if f.type == Field.PHOTO:
                if value == REMOVE_PHOTO:
                    data[f.key] = None
                elif value or self.record is None:
                    data[f.key] = value or None
                continue  # nichts hochgeladen: bisheriges Foto bleibt
            if isinstance(value, date):
                value = value.isoformat()
            elif isinstance(value, Record):
                value = value.pk
            elif value == "":
                value = None
            data[f.key] = value
        return data

    def save(self, user=None):
        created = self.record is None
        record = self.record or Record(entity=self.entity, created_by=user if user and user.is_authenticated else None)
        with transaction.atomic():
            # Die Zeile sperren und ihren jetzigen Stand nehmen: Seit dem Öffnen des Formulars kann jemand
            # freigegeben oder den Eintrag geändert haben. Wirft freigabe.Verweigert.
            stand = None
            if not created:
                stand = Record.objects.select_for_update(of=("self",)).filter(pk=record.pk).first()
                if stand is None:
                    raise freigabe.Verweigert(_("Diesen Eintrag gibt es nicht mehr."))
                record.data = stand.data
            data = self.json_data()
            self._pruefe_freigabe(stand, data)
            self.inzwischen = [(app_i18n.t(f.label), app_i18n.t(jetzt) if jetzt else "–") for f in self.entity_fields
                               for jetzt in [(record.data or {}).get(f.key)]
                               if self._unberuehrt(f) and (jetzt or "") != self.cleaned_data.get(f.key)]
            # Zusammenführen statt ersetzen: Werte von Feldern, die nicht im Formular stehen
            # (gelöschte Felder, von Skripten gefüllte Felder), bleiben erhalten.
            record.data = {**(record.data or {}), **data}
            record._freigabe_person = self.user or user
            record.save()
        hooks.fire_save(record, created, user)
        from ..scripting.triggers import on_save

        on_save(record, created, user)
        record.refresh_from_db()
        return record


class AppForm(forms.ModelForm):
    class Meta:
        model = App
        fields = ["name", "description", "icon", "published", "groups"]
        widgets = {"groups": forms.CheckboxSelectMultiple}


class NewAppForm(forms.ModelForm):
    """Neue App oder Automatisierung. Die Schutzklasse ist Pflicht (Rechtekonzept §3.1), vorausgewählt SC2;
    SC3 nur für Admins (policy.SC3_EINSTUFEN). Ohne user (ältere Aufrufer) gibt es SC3 nicht zur Auswahl."""

    class Meta:
        model = App
        fields = ["name", "description", "icon", "schutzklasse"]
        widgets = {"schutzklasse": forms.RadioSelect}

    def __init__(self, *args, user=None, **kwargs):
        from . import policy
        from ..models import SC2, SC3, SCHUTZKLASSE_CHOICES

        super().__init__(*args, **kwargs)
        field = self.fields["schutzklasse"]
        field.required = True
        field.initial = SC2  # Vorschlag; self.initial (z. B. aus der Einführung) bleibt unverändert
        if user is None or not policy.darf(user, policy.SC3_EINSTUFEN, self.instance):
            field.choices = [c for c in SCHUTZKLASSE_CHOICES if c[0] != SC3]
            field.help_text = _("SC3 stellt ein Admin ein. Genutzte Datenquellen können die Schutzklasse erhöhen.")
        else:
            field.help_text = _("Genutzte Datenquellen können die Schutzklasse erhöhen.")

    def save(self, commit=True):
        self.instance.eingestuft = True  # bewusst gewählt
        return super().save(commit)


class EntityForm(forms.ModelForm):
    class Meta:
        model = Entity
        fields = ["name", "allow_create", "allow_edit", "allow_delete", "read_groups", "write_groups"]
        widgets = {"read_groups": forms.CheckboxSelectMultiple, "write_groups": forms.CheckboxSelectMultiple}


class NewEntityForm(forms.ModelForm):
    """Neue Tabelle nur mit Namen: Die Schalter fehlen im Formular und dürfen nicht als „aus“ gelten."""

    class Meta:
        model = Entity
        fields = ["name"]


class FieldForm(forms.ModelForm):
    class Meta:
        model = Field
        fields = ["label", "type", "required", "show_in_list", "show_in_form", "formula", "choices", "reference", "default"]
        widgets = {"choices": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, app, entity=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.app = app
        self.entity = entity or (self.instance.entity if self.instance.entity_id else None)
        # Eigene Tabellen, freigegebene anderer Apps und das bisherige Ziel (auch nach Entzug der Freigabe)
        reference = self.fields["reference"]
        ids = {e.pk for e in freigaben.fremde(app).values()} | {self.instance.reference_id}
        reference.queryset = (Entity.objects.filter(Q(app=app) | Q(pk__in=ids - {None})).select_related("app")
                              .annotate(_fremd=Case(When(app=app, then=0), default=1, output_field=IntegerField()))
                              .order_by("_fremd", "app__name", "name"))
        reference.label_from_instance = lambda e: freigaben.anzeigename(app, e) + (
            "" if freigaben.freigegeben(app, e) else " – " + gettext("nicht mehr freigegeben"))
        reference.empty_label = "–"
        if self.instance.reference_offen:
            reference.help_text = freigaben.fehlt(self.instance.reference_offen)

    def clean(self):
        from .kontext import vorbelegung_problem
        from ..models import formula_problem

        cleaned = super().clean()
        formula = (cleaned.get("formula") or "").strip()
        if formula:
            if cleaned.get("type") not in (Field.NUMBER, Field.DECIMAL, Field.DATE):
                self.add_error("formula", _("Formeln gibt es nur für die Typen „Ganze Zahl“, „Kommazahl“ und „Datum“."))
            elif self.entity is not None:
                keys = [f.key for f in self.entity.fields.filter(type__in=[Field.NUMBER, Field.DECIMAL, Field.DATE])
                        if f.pk != self.instance.pk]
                problem = formula_problem(formula, keys)
                if problem:
                    self.add_error("formula", problem)
        if cleaned.get("type") == Field.CHOICE and not cleaned.get("choices", "").strip():
            self.add_error("choices", _("Bitte mindestens einen Auswahlwert eintragen."))
        if cleaned.get("type") == Field.CHECKLIST and bool(cleaned.get("choices", "").strip()) == bool(cleaned.get("reference")):
            self.add_error("choices", _("Eine Checkliste braucht entweder Prüfpunkte (einer pro Zeile) oder eine "
                                        "Tabelle mit den Prüfpunkten, nicht beides."))
        elif (cleaned.get("type") == Field.CHECKLIST and cleaned.get("reference")
                and cleaned["reference"].app_id != self.app.pk):
            self.add_error("reference", _("Prüfpunkte kommen aus einer Tabelle dieser App."))
        if (cleaned.get("type") == Field.REFERENCE and not cleaned.get("reference")
                and not self.instance.reference_offen):
            self.add_error("reference", _("Bitte die Tabelle wählen, auf die verwiesen wird."))
        problem = vorbelegung_problem(cleaned.get("type"), cleaned.get("default"), cleaned.get("choices"))
        if problem:
            self.add_error("default", problem)
        return cleaned


class NewPageForm(forms.ModelForm):
    class Meta:
        model = Page
        fields = ["title"]


class ApiKeyForm(forms.ModelForm):
    class Meta:
        model = ApiKey
        fields = ["name", "can_write"]


class CustomBlockForm(forms.ModelForm):
    class Meta:
        model = CustomBlock
        fields = ["name", "description", "settings", "html"]
        widgets = {
            "settings": forms.Textarea(attrs={"rows": 4, "spellcheck": "false"}),
            "html": forms.Textarea(attrs={"rows": 12, "spellcheck": "false", "class": "code"}),
        }
        help_texts = {
            "settings": _("Was man am Baustein einstellen kann. Eine Einstellung pro Zeile: Bezeichnung = Standardwert"),
            "html": _("Erlaubt sind übliche Tags wie div, p, h3, strong, a, img, ul, table. Skripte werden entfernt."),
        }

    def clean_html(self):
        html = sanitize_html(self.cleaned_data["html"])
        if not html.strip():
            raise forms.ValidationError(_("Nach dem Bereinigen ist kein Inhalt übrig. Bitte HTML eintragen."))
        return html


class ScriptForm(forms.ModelForm):
    class Meta:
        model = Script
        fields = ["name", "language", "trigger", "page", "entity", "interval_minutes", "enabled", "code"]
        widgets = {"code": forms.Textarea(attrs={"rows": 22, "spellcheck": "false", "class": "code",
                                                 "autocapitalize": "off", "autocomplete": "off"})}

    def __init__(self, *args, app, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["page"].queryset = app.pages.all()
        self.fields["page"].empty_label = _("Alle Seiten")
        self.fields["entity"].queryset = app.entities.all()
        self.fields["entity"].empty_label = _("Alle Tabellen")
        labels = dict(Script.TRIGGERS)
        self.fields["trigger"].choices = [(key, labels[key]) for key in Script.APP_TRIGGERS]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("language") == Script.JAVASCRIPT and cleaned.get("trigger") in Script.PYTHON_ONLY:
            self.add_error("trigger", _("JavaScript läuft im Browser und kann nur beim Öffnen einer Seite oder per Button starten."))
        if cleaned.get("trigger") == Script.SCHEDULE and not cleaned.get("interval_minutes"):
            self.add_error("interval_minutes", _("Bitte ein Intervall von mindestens einer Minute angeben."))
        return cleaned


class AutomationForm(forms.ModelForm):
    """Einstellungen einer Automatisierung: keine Veröffentlichung, keine Nutzergruppen."""

    class Meta:
        model = App
        fields = ["name", "description", "icon"]


class AutomationScriptForm(forms.ModelForm):
    """Skript einer Automatisierung: immer Python, eigene Auslöser."""

    class Meta:
        model = Script
        fields = ["name", "trigger", "interval_minutes", "daily_time", "weekdays_only", "timeout_minutes",
                  "enabled", "code"]
        widgets = {"code": forms.Textarea(attrs={"rows": 26, "spellcheck": "false", "class": "code",
                                                 "autocapitalize": "off", "autocomplete": "off"}),
                   "daily_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M")}

    def __init__(self, *args, **kwargs):
        from . import platform

        super().__init__(*args, **kwargs)
        labels = dict(Script.TRIGGERS)
        self.fields["trigger"].choices = [(key, labels[key]) for key in Script.AUTOMATION_TRIGGERS]
        self.fields["trigger"].label = _("Wann läuft das Skript?")
        self.fields["timeout_minutes"].min_value = 1
        self.fields["timeout_minutes"].widget.attrs.update(
            min=1, max=platform.value("automation_max_timeout_minutes"))
        self.limit = platform.value("automation_max_timeout_minutes")

    def clean(self):
        cleaned = super().clean()
        trigger = cleaned.get("trigger")
        if trigger == Script.SCHEDULE and not cleaned.get("interval_minutes"):
            self.add_error("interval_minutes", _("Bitte ein Intervall von mindestens einer Minute angeben."))
        if trigger == Script.DAILY and not cleaned.get("daily_time"):
            self.add_error("daily_time", _("Bitte eine Uhrzeit angeben."))
        minutes = cleaned.get("timeout_minutes")
        if minutes is not None and not 1 <= minutes <= self.limit:
            self.add_error("timeout_minutes", _("Erlaubt sind 1 bis %(max)s Minuten.") % {"max": self.limit})
        return cleaned


class QueryForm(forms.ModelForm):
    source = forms.ChoiceField(label=_("Datenquelle"))

    class Meta:
        model = DataQuery
        fields = ["name", "source", "sql", "cache_seconds", "sync_entity", "key_column", "sync_interval"]
        widgets = {"sql": forms.Textarea(attrs={"rows": 12, "spellcheck": "false", "class": "code"})}

    def __init__(self, *args, app, **kwargs):
        from ..anbindung.datasources import describe_sources

        super().__init__(*args, **kwargs)
        choices = [(s["name"], f"{s['name']} ({s['kind']})") for s in describe_sources(app)]
        current = self.instance.source if self.instance and self.instance.pk else ""
        if current and current not in dict(choices):
            choices.append((current, _("%(name)s (nicht eingerichtet)") % {"name": current}))
        self.fields["source"].choices = choices
        self.fields["sync_entity"].queryset = app.entities.all()
        self.fields["sync_entity"].empty_label = _("– nicht spiegeln oder neue Tabelle anlegen –")

    def clean_sql(self):
        from ..anbindung.datasources import QueryError, check_read_only

        sql = self.cleaned_data["sql"]
        try:
            check_read_only(sql)
        except QueryError as exc:
            raise forms.ValidationError(str(exc)) from exc
        return sql
