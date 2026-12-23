"""Freigabe-Regeln am Auswahlfeld im Designer: Zeilen fürs Formular bauen und wieder einlesen.

Je Auswahlwert eine Zeile: Haken „geschützt“, Gruppen, „Vier Augen“, „Sperre“. Kommt ohne JavaScript aus.
Was die Regeln bedeuten und wer sie durchsetzt, steht in kern/freigabe.py.
"""
from django.contrib.auth.models import Group
from django.utils.translation import gettext as _

from ..kern import freigabe
from ..models import Field

PREFIX = "freigabe"


def zeilen(field, post=None):
    """Eine Zeile je Auswahlwert, dazu Regeln für Werte, die es in der Auswahl nicht mehr gibt.
    post: abgeschicktes Formular (nach einem Fehler), sonst der gespeicherte Stand."""
    regeln = {r["value"]: r for r in field.approvals or [] if isinstance(r, dict) and r.get("value")}
    if post is not None and f"{PREFIX}-anzahl" in post:
        regeln = {r["value"]: r for r in _gesendet(post)}
    werte = list(field.choice_list()) if field.type == Field.CHOICE else []
    vorhanden = list(Group.objects.order_by("name").values_list("name", flat=True))
    result = []
    for i, wert in enumerate(werte + [v for v in regeln if v not in werte]):
        regel = regeln.get(wert) or {}
        gewaehlt = regel.get("groups") or []
        namen = vorhanden + sorted(set(gewaehlt) - set(vorhanden))
        result.append({
            "name": f"{PREFIX}-{i}", "wert": wert, "fehlt": wert not in werte, "an": wert in regeln,
            "gruppen": [{"name": n, "an": n in gewaehlt, "fehlt": n not in vorhanden} for n in namen],
            "four_eyes": regel.get("four_eyes", False), "lock": regel.get("lock", False)})
    return result


def _gesendet(post):
    try:
        anzahl = min(max(int(post.get(f"{PREFIX}-anzahl") or 0), 0), 1000)
    except ValueError:
        anzahl = 0
    return [{"value": post.get(f"{PREFIX}-{i}-wert", "").strip(), "groups": post.getlist(f"{PREFIX}-{i}-gruppen"),
             "four_eyes": f"{PREFIX}-{i}-vier-augen" in post, "lock": f"{PREFIX}-{i}-sperre" in post}
            for i in range(anzahl) if f"{PREFIX}-{i}-an" in post]


def uebernehmen(form, field, post):
    """Liest die Regeln aus dem Formular nach field.approvals; Fehler landen am Formular. Fehlt der Abschnitt
    im Formular, bleiben die Regeln. Ein geschützter Wert darf nicht unbemerkt aus der Auswahl fallen."""
    regeln = field.approvals or []
    if f"{PREFIX}-anzahl" in post:
        try:
            regeln = freigabe.saubere_regeln(_gesendet(post))
        except ValueError as exc:
            form.add_error(None, str(exc))
            return
        bekannt = set(Group.objects.values_list("name", flat=True)) | freigabe.genannte_gruppen(field.approvals)
        if freigabe.genannte_gruppen(regeln) - bekannt:
            form.add_error(None, _("Diese Gruppe gibt es nicht (mehr). Bitte die Seite neu laden."))
            return
    if regeln and form.cleaned_data.get("type") != Field.CHOICE:
        form.add_error("type", _("Das Feld hat Freigabe-Regeln. Entferne sie zuerst, dann lässt sich der Typ ändern."))
        return
    werte = [c.strip() for c in (form.cleaned_data.get("choices") or "").splitlines()]
    fehlt = [r["value"] for r in regeln if r["value"] not in werte]
    if fehlt:
        form.add_error("choices", _("Für „%(value)s“ gibt es eine Freigabe-Regel. Nimm dort den Haken heraus oder "
                                    "lass den Auswahlwert stehen.") % {"value": fehlt[0]})
        return
    form.instance.approvals = regeln
