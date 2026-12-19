"""Einstufung einer App im Designer: Schutzklasse (SC1–SC3) und Data Owner (Rechtekonzept Schritt 2).

Noch ohne Regeln: Die Schutzklasse sperrt nichts, sie wird nur festgehalten und angezeigt. Was wer darf,
entscheidet builder/kern/policy.py:
- EINSTUFEN (Schutzklasse und Data Owner ändern): wer die App verwaltet (Eigentümerin, Admins).
- SC3_EINSTUFEN (auf SC3 hochstufen): nur Admins.
Herunterstufen geht nur mit Begründung; sie steht im Änderungsprotokoll.

Die wirksame Schutzklasse (App.wirksame_schutzklasse) ist das Maximum aus dieser Einstufung und den
Datenquellen, die Abfragen oder Skripte der App nutzen. Die Schutzklasse einer Datenquelle setzt der Betrieb unter /admin/.
"""
from django import forms
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.translation import gettext as _, gettext_lazy
from django.views.decorators.http import require_POST

from ..kern import audit, personen, policy
from ..models import SC3, SCHUTZKLASSE_CHOICES, App, schutzklasse_rang
from .designer import designer_required


class EinstufungForm(forms.Form):
    schutzklasse = forms.ChoiceField(label=gettext_lazy("Schutzklasse"), choices=SCHUTZKLASSE_CHOICES,
                                     widget=forms.RadioSelect)
    data_owner = forms.CharField(
        label=gettext_lazy("Data Owner"), required=False, max_length=150,
        help_text=gettext_lazy("Benutzername der Person aus dem Fachbereich, die für die Daten verantwortlich ist. "
                               "Kann die Eigentümerin sein."))
    begruendung = forms.CharField(
        label=gettext_lazy("Begründung"), required=False, max_length=300,
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text=gettext_lazy("Pflicht beim Herunterstufen; steht im Änderungsprotokoll."))

    def __init__(self, *args, app, user, **kwargs):
        kwargs.setdefault("initial", {"schutzklasse": app.schutzklasse,
                                      "data_owner": app.data_owner.get_username() if app.data_owner else ""})
        super().__init__(*args, **kwargs)
        self.app, self.user = app, user

    def clean_data_owner(self):
        text = self.cleaned_data.get("data_owner", "").strip()
        if not text:
            return None
        owner = personen.finde(text)
        if owner is None:
            raise forms.ValidationError(_("Es gibt kein aktives Konto „%(name)s“.") % {"name": text[:60]})
        return owner

    def clean(self):
        data = super().clean()
        neu, alt = data.get("schutzklasse"), self.app.schutzklasse
        if not neu:
            return data
        if neu == SC3 and alt != SC3 and not policy.darf(self.user, policy.SC3_EINSTUFEN, self.app):
            self.add_error("schutzklasse", _("Auf SC3 stufen nur Admins hoch. Bitte einen Admin darum bitten."))
        if schutzklasse_rang(neu) < schutzklasse_rang(alt) and not data.get("begruendung", "").strip():
            self.add_error("begruendung", _("Zum Herunterstufen von %(alt)s auf %(neu)s bitte eine Begründung angeben.")
                           % {"alt": alt, "neu": neu})
        return data


@designer_required
@require_POST
def speichern(request, app):
    """Einstufung speichern (Karte „Schutzklasse und Data Owner“ im Designer)."""
    app = get_object_or_404(App, slug=app)
    policy.pruefe(request.user, policy.EINSTUFEN, app)
    zurueck = redirect(reverse("designer_app", args=[app.slug]) + "#schutzklasse")
    form = EinstufungForm(request.POST, app=app, user=request.user)
    if not form.is_valid():
        for fehler in form.errors.values():
            for text in fehler:
                messages.error(request, _("Einstufung nicht gespeichert: %(fehler)s") % {"fehler": text})
        return zurueck
    neu, owner = form.cleaned_data["schutzklasse"], form.cleaned_data["data_owner"]
    changes = {}
    if neu != app.schutzklasse:
        changes["schutzklasse"] = [app.schutzklasse, neu]
    if (owner.pk if owner else None) != app.data_owner_id:
        changes["data_owner"] = [app.data_owner.get_username() if app.data_owner else None,
                                 owner.get_username() if owner else None]
    if not app.eingestuft:
        changes["eingestuft"] = [False, True]
    if not changes:
        messages.info(request, _("Nichts geändert."))
        return zurueck
    abwaerts = schutzklasse_rang(neu) < schutzklasse_rang(app.schutzklasse)
    app.schutzklasse, app.data_owner, app.eingestuft = neu, owner, True
    with transaction.atomic(), audit.quiet():  # ein Eintrag mit Begründung statt des allgemeinen „geändert“
        app.save(update_fields=["schutzklasse", "data_owner", "eingestuft"])
    begruendung = form.cleaned_data.get("begruendung", "").strip()
    note = (f"Herabgestuft: {begruendung}" if abwaerts else "Einstufung geändert"
            + (f": {begruendung}" if begruendung else ""))
    audit.log("update", "app", app=app, target_id=app.pk, label=app.name, changes=changes, note=note)
    messages.success(request, _("Einstufung gespeichert: %(sc)s.") % {"sc": neu})
    return zurueck


def karte(app, user):
    """Kontext für die Karte „Schutzklasse“ im Designer."""
    quellen = [{"name": c.name, "schutzklasse": c.schutzklasse,
                "hebt": schutzklasse_rang(c.schutzklasse) > schutzklasse_rang(app.schutzklasse)}
               for c in app.genutzte_datenquellen().order_by("name")]
    darf = policy.darf(user, policy.EINSTUFEN, app)
    return {
        "einstufung_form": EinstufungForm(app=app, user=user) if darf else None,
        "einstufen_darf": darf,
        "sc3_darf": policy.darf(user, policy.SC3_EINSTUFEN, app),
        "wirksame_schutzklasse": app.wirksame_schutzklasse,
        "schutzklasse_quellen": quellen,
    }
