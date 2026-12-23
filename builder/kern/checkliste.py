"""Feldtyp „Checkliste“: Prüfpunkte als Teil eines Eintrags (z. B. Erstteilprüfung, Schichtübergabe).

Die Prüfpunkte stehen fest am Feld (Field.choices, einer je Zeile) oder in einer Tabelle der App
(Field.reference, erstes Feld = Text). Haben Prüfpunkt-Tabelle und Tabelle des Formulars ein Feld mit
gleichem Kurznamen (z. B. ``station``), gelten nur Punkte mit demselben oder leerem Wert.

Gespeichert wird je Punkt der Text mit: ``[{"punkt", "ergebnis", "bemerkung"}, …]``. So bleibt der
Nachweis, wie er war, auch wenn sich die Prüfpunkte später ändern. Beim Bearbeiten gelten deshalb die
gespeicherten Punkte, nicht die heutigen.

Dieses Modul kennt keine Formulare: Formular, API, Skripte und CSV-Import prüfen mit bereinige().
"""
import json
import re

from django.core.exceptions import ValidationError
from django.db.models import prefetch_related_objects
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext, ngettext
from django.utils.translation import gettext_lazy as _

from . import app_i18n
from ..models import Field, Record

IO, NIO, ENTFAELLT, OFFEN = "io", "nio", "entfaellt", "offen"
ERGEBNISSE = [(IO, _("i. O.")), (NIO, _("n. i. O.")), (ENTFAELLT, _("entfällt"))]
STATUS = [(IO, _("i. O.")), (NIO, _("n. i. O.")), (OFFEN, _("offen"))]
SYMBOLE = {IO: "✓", NIO: "✗", ENTFAELLT: "–", None: "○"}
MAX_PUNKTE = 200
MAX_TEXT = 500
# Feldtypen, über die Prüfpunkte eingeschränkt werden (gleicher Kurzname in beiden Tabellen)
FILTER_TYPES = (Field.TEXT, Field.CHOICE, Field.REFERENCE, Field.NUMBER, Field.PERSON)

_SCHREIBWEISEN = {
    IO: {"io", "ok", "inordnung"}, NIO: {"nio", "nok", "notok", "nichtinordnung"},
    ENTFAELLT: {"entfaellt", "entfällt", "na", "n/a", "notapplicable"}, OFFEN: {"offen", "open"},
}


class Formularliste(list):
    """Liste aus dem Formular im Browser: Sie muss genau die geltenden Punkte enthalten. Die API darf
    Punkte weglassen (bleiben offen)."""


class FalscheListe(ValidationError):
    """Die ausgefüllte Liste gehört nicht zu den Angaben im Formular (z. B. Station geändert)."""


# ---------- Auswerten (auch über den rohen, gespeicherten Wert) ----------

def eintraege(wert):
    """Gespeicherter Wert (Liste oder JSON-Text) als Liste von Punkten; Unbrauchbares ergibt []."""
    if isinstance(wert, str):
        try:
            wert = json.loads(wert)
        except ValueError:
            return []
    return [p for p in wert if isinstance(p, dict) and p.get("punkt")] if isinstance(wert, list) else []


def status(wert):
    """„nio“ (mind. ein Punkt n. i. O.), „offen“ (nicht alles beantwortet), sonst „io“; leer: „“."""
    ergebnisse = [p.get("ergebnis") for p in eintraege(wert)]
    if not ergebnisse:
        return ""
    if NIO in ergebnisse:
        return NIO
    return IO if all(e in (IO, ENTFAELLT) for e in ergebnisse) else OFFEN


def schluessel(text, erlaubt=(IO, NIO, ENTFAELLT, OFFEN)):
    """Schreibweise eines Ergebnisses oder Status („n.i.O.“, „NIO“, „i. O.“) → Schlüssel, sonst None."""
    kurz = re.sub(r"[\s.]", "", str(text)).lower()
    return next((key for key in erlaubt if kurz in _SCHREIBWEISEN[key]), None)


def vergleichswert(wert):
    """Für Bedingungen: Status eines gespeicherten Werts bzw. einer Schreibweise als Schlüssel.
    „io“ steht als „ok“, damit „enthält io“ nicht auch „nio“ trifft."""
    if isinstance(wert, str) and not wert.lstrip().startswith("["):
        key = schluessel(wert) or wert.strip().lower()
    else:
        key = status(wert)
    return ("ok" if key == IO else key) or None


def filtere(records, key, text):
    """Einträge, deren Checkliste ``key`` den Status ``text`` hat; None, wenn text kein Status ist."""
    wanted = schluessel(text, (IO, NIO, OFFEN))
    if wanted is None:
        return None
    keep = [pk for pk, wert in records.values_list("pk", f"data__{key}").iterator() if status(wert) == wanted]
    return records.filter(pk__in=keep)


def zusammenfassung(wert):
    """„5 von 6 i. O. · 1 n. i. O.“ für Listen und Karten."""
    punkte = eintraege(wert)
    if not punkte:
        return ""
    anzahl = {key: sum(1 for p in punkte if p.get("ergebnis") == key) for key in (IO, NIO, ENTFAELLT)}
    offen = len(punkte) - sum(anzahl.values())
    teile = [gettext("%(io)s von %(alle)s i. O.") % {"io": anzahl[IO], "alle": len(punkte)}]
    if anzahl[NIO]:
        teile.append(gettext("%(n)s n. i. O.") % {"n": anzahl[NIO]})
    if anzahl[ENTFAELLT]:
        teile.append(ngettext("%(n)s entfällt", "%(n)s entfallen", anzahl[ENTFAELLT]) % {"n": anzahl[ENTFAELLT]})
    if offen:
        teile.append(gettext("%(n)s offen") % {"n": offen})
    return " · ".join(teile)


def _ergebnis_text(ergebnis):
    return str(dict(ERGEBNISSE).get(ergebnis) or gettext("offen"))


def als_tabelle(wert):
    """Alle Punkte als HTML-Tabelle (Detailansicht); jeder Text ist maskiert."""
    zeilen = format_html_join("", '<tr class="pruef-{}"><td>{}</td><td class="pruef-ergebnis"><span aria-hidden="true">{}</span> {}</td><td>{}</td></tr>', (
        (key or OFFEN, app_i18n.t(str(p["punkt"])), SYMBOLE[key], _ergebnis_text(key), str(p.get("bemerkung") or ""))
        for p in eintraege(wert) for key in [p.get("ergebnis") if p.get("ergebnis") in dict(ERGEBNISSE) else None]))
    return format_html(
        '<p class="pruef-summe">{}</p><table class="pruef-tabelle"><thead><tr><th>{}</th><th>{}</th><th>{}</th></tr></thead>'
        "<tbody>{}</tbody></table>", zusammenfassung(wert), gettext("Prüfpunkt"), gettext("Ergebnis"),
        gettext("Bemerkung"), zeilen)


def als_text(wert):
    """Für den CSV-Export: eine Zeile je Punkt, „Punkt: i. O. – Bemerkung“. aus_text() liest das wieder."""
    zeilen = []
    for p in eintraege(wert):
        zeile = f"{p['punkt']}: {_ergebnis_text(p.get('ergebnis'))}"
        zeilen.append(zeile + (f" – {p['bemerkung']}" if p.get("bemerkung") else ""))
    return "\n".join(zeilen)


def aus_text(text, punkte):
    """Zelle aus einer CSV-Datei: JSON oder die Zeilen aus als_text(). Unbekanntes meldet bereinige()."""
    text = text.strip()
    if text[:1] in "[{":
        return _json(text)
    result = []
    for zeile in text.splitlines():
        zeile = zeile.strip()
        if not zeile:
            continue
        punkt = next((p for p in sorted(punkte, key=len, reverse=True) if zeile.startswith(p + ":")), None)
        if punkt is None:
            raise ValidationError(_("Diesen Prüfpunkt gibt es hier nicht: „%(point)s“."), params={"point": zeile[:100]})
        ergebnis, _sep, bemerkung = zeile[len(punkt) + 1:].partition(" – ")
        result.append({"punkt": punkt, "ergebnis": ergebnis.strip(), "bemerkung": bemerkung})
    return result


# ---------- Geltende Punkte ----------

def _glatt(text):
    return " ".join(str(text if text is not None else "").split())


def _wert(field, wert, als_nummer):
    """Vergleichbarer Text eines Filterwerts. Verweise als Nummer oder, gegen ein Textfeld, als Name."""
    if wert is None or wert == "":
        return ""
    if field.type == Field.REFERENCE and not als_nummer:
        record = wert if isinstance(wert, Record) else (
            Record.objects.filter(pk=int(wert), entity_id=field.reference_id).first() if str(wert).isdigit() else None)
        return _glatt(record).casefold() if record is not None else f"#{wert}"
    return _glatt(wert.pk if isinstance(wert, Record) else wert).casefold()


def _fremd(field):
    """Zeigt das Feld auf eine Tabelle einer anderen App? Das gibt es nicht (ADR 0018): Die Punkte erschienen
    sonst ohne Prüfung der Freigabe und der Leserechte, auch Gästen auf öffentlichen Seiten."""
    return bool(field.reference_id) and field.reference.app_id != field.entity.app_id


def filterfelder(field):
    """Felder mit gleichem Kurznamen in Prüfpunkt- und Formular-Tabelle: [(Punktfeld, Formularfeld)]."""
    if not field.reference_id or _fremd(field):
        return []
    eigene = {f.key: f for f in field.entity.fields.all() if f.type in FILTER_TYPES}
    return [(f, eigene[f.key]) for f in list(field.reference.fields.all())[1:]
            if f.key in eigene and f.type in FILTER_TYPES]


def je_angabe(field):
    """punkte(field, …) für viele Einträge auf einmal (CSV-Import): Die Tabelle der Prüfpunkte wird einmal
    gelesen, gleiche Angaben (z. B. dieselbe Station) werden einmal ausgerechnet."""
    if not field.reference_id or _fremd(field):
        return lambda werte: punkte(field, werte)
    prefetch_related_objects([field], "reference__fields", "entity__fields")
    schluessel = [formfeld.key for _punktfeld, formfeld in filterfelder(field)]
    zeilen, gemerkt = list(field.reference.records.order_by("id").values_list("data", flat=True)), {}

    def geltende(werte):
        angabe = tuple(str(werte.get(k)) for k in schluessel)
        if angabe not in gemerkt:
            gemerkt[angabe] = punkte(field, werte, zeilen)
        return gemerkt[angabe]

    return geltende


def punkte(field, werte, zeilen=None):
    """Texte der Prüfpunkte, die für diese Angaben gelten. werte: Werte des Eintrags je Kurzname.
    zeilen: Inhalt der Prüfpunkt-Tabelle, wenn er schon geladen ist (je_angabe)."""
    if not field.reference_id:
        texte = field.choice_list()
    elif _fremd(field):
        return []
    else:
        erstes = next(iter(field.reference.fields.all()), None)
        if erstes is None:
            return []
        filter_ = []
        for punktfeld, formfeld in filterfelder(field):
            als_nummer = (punktfeld.type == formfeld.type == Field.REFERENCE
                          and punktfeld.reference_id == formfeld.reference_id)
            filter_.append((punktfeld, als_nummer, _wert(formfeld, (werte or {}).get(formfeld.key), als_nummer)))
        if zeilen is None:
            zeilen = field.reference.records.order_by("id").values_list("data", flat=True)
        texte = [data.get(erstes.key) for data in zeilen
                 if all(_wert(f, data.get(f.key), nr) in ("", soll) for f, nr, soll in filter_)]
    return list(dict.fromkeys(t[:MAX_TEXT] for t in map(_glatt, texte) if t))


# ---------- Prüfen ----------

def _json(text):
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        raise ValidationError(_("Eine Checkliste ist eine Liste von Prüfpunkten mit Ergebnis (JSON).")) from None


def _roh(eingabe):
    """Eingabe (Liste, {punkt: ergebnis} oder JSON-Text) als Liste von (Punkt, Ergebnis, Bemerkung)."""
    if isinstance(eingabe, str):
        eingabe = _json(eingabe)
    if isinstance(eingabe, dict):
        eingabe = [{"punkt": k, **v} if isinstance(v, dict) else {"punkt": k, "ergebnis": v} for k, v in eingabe.items()]
    if not isinstance(eingabe, list) or not all(isinstance(p, dict) and isinstance(p.get("punkt"), str) for p in eingabe):
        raise ValidationError(_("Eine Checkliste ist eine Liste von Prüfpunkten mit Ergebnis (JSON)."))
    if len(eingabe) > MAX_PUNKTE:
        raise ValidationError(_("Eine Checkliste hat höchstens %(max)s Prüfpunkte."), params={"max": MAX_PUNKTE})
    return [(_glatt(p["punkt"]), p.get("ergebnis"), p.get("bemerkung")) for p in eingabe]


def bereinige(eingabe, erwartet, gespeichert=None, pflicht=False):
    """Prüft eine Eingabe gegen die geltenden Punkte und gibt die zu speichernde Liste zurück (None: leer).

    gespeichert: bisheriger Wert des Eintrags; seine Punkte gehen vor ``erwartet``. Ein {punkt: ergebnis}
    ändert nur die genannten Punkte, eine Liste ersetzt alle Ergebnisse."""
    alt = {p["punkt"]: p for p in eintraege(gespeichert)}
    if alt:
        erwartet = list(alt)
        if eingabe == gespeichert and not isinstance(eingabe, Formularliste):  # unverändert: nicht anfassen
            if pflicht and any(p.get("ergebnis") not in dict(ERGEBNISSE) for p in alt.values()):
                raise ValidationError(_("Bitte alle Prüfpunkte beantworten."), code="required")
            return gespeichert
    if len(erwartet) > MAX_PUNKTE:
        raise ValidationError(_("Eine Checkliste hat höchstens %(max)s Prüfpunkte."), params={"max": MAX_PUNKTE})
    teilweise = isinstance(eingabe, dict) or (isinstance(eingabe, str) and eingabe.lstrip().startswith("{"))
    zeilen = _roh(eingabe) if eingabe not in (None, "") else []
    genannt = [z[0] for z in zeilen]
    if isinstance(eingabe, Formularliste) and genannt != erwartet:
        raise FalscheListe(_("Die Prüfpunkte passen nicht zu den Angaben im Formular (z. B. Station geändert). "
                             "Es wurde nichts gespeichert. Hier steht jetzt die passende Liste; bitte ausfüllen und "
                             "noch einmal speichern."))
    unbekannt = [p for p in genannt if p not in erwartet]
    if unbekannt:
        raise ValidationError(_("Diesen Prüfpunkt gibt es hier nicht: „%(point)s“."), params={"point": unbekannt[0][:100]})
    if len(set(genannt)) != len(genannt):
        raise ValidationError(_("Ein Prüfpunkt kommt doppelt vor."))
    werte = {p: (alt[p].get("ergebnis"), alt[p].get("bemerkung")) for p in alt} if teilweise else {}
    werte.update({p: (e, b) for p, e, b in zeilen})
    if not erwartet:
        if pflicht:
            raise ValidationError(_("Für diese Angaben gibt es keine Prüfpunkte (z. B. Station wählen)."), code="required")
        return None
    result, ohne_bemerkung, offen = [], [], 0
    for punkt in erwartet:
        ergebnis, bemerkung = werte.get(punkt, (None, ""))
        if ergebnis in (None, ""):
            ergebnis = None
            offen += 1
        else:
            key = schluessel(ergebnis) if isinstance(ergebnis, str) else None
            if key is None:
                raise ValidationError(_("„%(value)s“ ist kein Ergebnis. Erlaubt: io, nio, entfaellt."),
                                      params={"value": str(ergebnis)[:50]})
            if key == OFFEN:
                offen += 1
            ergebnis = None if key == OFFEN else key
        if bemerkung is not None and not isinstance(bemerkung, str):
            raise ValidationError(_("Eine Bemerkung ist ein Text."))
        bemerkung = (bemerkung or "").replace("\x00", "").strip()
        if len(bemerkung) > MAX_TEXT:
            raise ValidationError(_("Eine Bemerkung hat höchstens %(max)s Zeichen."), params={"max": MAX_TEXT})
        if ergebnis == NIO and not bemerkung:
            ohne_bemerkung.append(punkt)
        result.append({"punkt": punkt, "ergebnis": ergebnis, "bemerkung": bemerkung})
    fehler = []
    if pflicht and offen:
        fehler.append(ValidationError(_("Bitte alle Prüfpunkte beantworten."), code="required"))
    fehler += [ValidationError(_("„n. i. O.“ braucht eine Bemerkung: %(point)s"), params={"point": p}, code="remark")
               for p in ohne_bemerkung[:10]]
    if fehler:
        raise ValidationError(fehler)
    return result
