"""Schichtmodell: welche Schicht läuft gerade, welche war davor.

Das Modell steht in den Plattform-Einstellungen (/admin/ → Einstellungen, sonst Umgebungsvariable
SHIFTS), je Zeile eine Schicht:

    Früh=06:00-14:00
    Spät=14:00-22:00
    Nacht=22:00-06:00

Lücken sind erlaubt (dann läuft keine Schicht), Überlappungen nicht. Der Schichttag ist der Kalendertag,
an dem die Schicht beginnt: Die Nachtschicht um 02:00 Uhr gehört zum Vortag.

    from builder.kern import schicht
    schicht.aktuelle()   # Schicht(name="Früh", datum=…, beginn=…, ende=…) oder None
    schicht.vorige()     # zuletzt beendete Schicht
"""
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from datetime import timezone as fester_abstand

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext as _

from . import platform

log = logging.getLogger(__name__)

STANDARD = "Früh=06:00-14:00\nSpät=14:00-22:00\nNacht=22:00-06:00"
MAX_SCHICHTEN = 12
MAX_NAME = 40
TAG = 24 * 60
_ZEIT = r"(\d{1,2}):(\d{2})"
_ZEILE = re.compile(rf"^([^=]+)=\s*{_ZEIT}\s*[-–]\s*{_ZEIT}$")


@dataclass(frozen=True)
class Schicht:
    """Eine Schicht an einem bestimmten Tag. beginn und ende tragen den UTC-Abstand, der zu ihrer Uhrzeit
    gilt; ende - beginn ist darum auch in der Nacht der Zeitumstellung die echte Dauer."""

    name: str
    datum: date
    beginn: datetime
    ende: datetime

    def als_dict(self):
        """Für Skripte: nur Text."""
        return {"name": self.name, "datum": self.datum.isoformat(),
                "beginn": self.beginn.isoformat(), "ende": self.ende.isoformat()}


def _minuten(stunde, minute, zeile, ende=False):
    stunde, minute = int(stunde), int(minute)
    if minute > 59 or stunde > 24 or (stunde == 24 and (minute or not ende)):
        raise ValidationError(_("Schichtmodell, Zeile „%(line)s“: Die Uhrzeit gibt es nicht (00:00 bis 23:59, Ende auch 24:00).")
                              % {"line": zeile})
    return stunde * 60 + minute


def lesen(text):
    """Schichtmodell als Liste (Name, Beginn, Dauer) in Minuten, nach Beginn sortiert.

    Wirft ValidationError, wenn etwas nicht stimmt. Statt Zeilen gehen auch Semikolons (Umgebungsvariable)."""
    schichten, namen = [], set()
    zeilen = [z.strip() for z in re.split(r"[\r\n;]+", str(text or "")) if z.strip()]
    if not zeilen:
        raise ValidationError(_("Das Schichtmodell ist leer. Beispiel: Früh=06:00-14:00"))
    if len(zeilen) > MAX_SCHICHTEN:
        raise ValidationError(_("Höchstens %(max)s Schichten.") % {"max": MAX_SCHICHTEN})
    for zeile in zeilen:
        treffer = _ZEILE.match(zeile)
        name = treffer.group(1).strip() if treffer else ""
        if not name or len(name) > MAX_NAME:
            raise ValidationError(_("Schichtmodell, Zeile „%(line)s“: Erwartet wird Name=Beginn-Ende, z. B. Früh=06:00-14:00.")
                                  % {"line": zeile[:80]})
        if name.casefold() in namen:
            raise ValidationError(_("Schichtmodell: Die Schicht „%(name)s“ steht doppelt.") % {"name": name})
        namen.add(name.casefold())
        beginn = _minuten(treffer.group(2), treffer.group(3), zeile)
        ende = _minuten(treffer.group(4), treffer.group(5), zeile, ende=True)
        if beginn == ende:
            raise ValidationError(_("Schichtmodell, Zeile „%(line)s“: Beginn und Ende sind gleich. "
                                    "Ein ganzer Tag ist 00:00-24:00.") % {"line": zeile})
        schichten.append((name, beginn, ende - beginn if ende > beginn else ende - beginn + TAG))
    schichten.sort(key=lambda s: s[1])
    for i, (name, beginn, dauer) in enumerate(schichten):
        naechste = schichten[(i + 1) % len(schichten)]
        naechster_beginn = naechste[1] + (TAG if i == len(schichten) - 1 else 0)
        if beginn + dauer > naechster_beginn:
            raise ValidationError(_("Schichtmodell: „%(a)s“ und „%(b)s“ überschneiden sich.")
                                  % {"a": name, "b": naechste[0]})
    return schichten


def pruefen(text):
    """Prüfung für Formulare: leer ist erlaubt (dann gilt die Umgebung)."""
    if str(text or "").strip():
        lesen(text)


def modell():
    """Gültiges Schichtmodell. Ein Fehler in der Umgebungsvariable legt keine Seite lahm: dann gilt der Standard."""
    text = platform.value("shifts") or STANDARD
    try:
        return lesen(text)
    except ValidationError as exc:
        log.warning("Schichtmodell (SHIFTS) ist ungültig, es gilt der Standard: %s", " ".join(exc.messages))
        return lesen(STANDARD)


def _zeitpunkt(tag, minuten):
    """Ortszeit am Tag (Minuten seit Mitternacht, auch über 24 Uhr hinaus) als Zeitpunkt mit festem UTC-Abstand.

    Eine Uhrzeit, die es wegen der Umstellung auf Sommerzeit nicht gibt (02:30), rückt eine Stunde vor;
    kommt sie im Herbst doppelt vor, zählt die erste."""
    tage, rest = divmod(minuten, TAG)
    ort = datetime.combine(tag + timedelta(days=tage), time(rest // 60, rest % 60),
                           tzinfo=timezone.get_default_timezone())
    lokal = ort.astimezone(fester_abstand.utc).astimezone(timezone.get_default_timezone())
    return lokal.replace(tzinfo=fester_abstand(lokal.utcoffset()), fold=0)


def _jetzt(jetzt):
    jetzt = jetzt or timezone.now()
    if timezone.is_naive(jetzt):
        jetzt = timezone.make_aware(jetzt, timezone.get_default_timezone())
    return jetzt.astimezone(fester_abstand.utc)  # Vergleiche in UTC, sonst zählt die Wanduhr


def _umgebung(jetzt):
    """Alle Schichten der letzten Tage und von heute, zeitlich sortiert."""
    heute = jetzt.astimezone(timezone.get_default_timezone()).date()
    schichten = modell()
    return [Schicht(name, tag, _zeitpunkt(tag, beginn), _zeitpunkt(tag, beginn + dauer))
            for tag in (heute - timedelta(days=n) for n in (2, 1, 0)) for name, beginn, dauer in schichten]


def aktuelle(jetzt=None):
    """Die laufende Schicht oder None, wenn gerade keine läuft (Lücke im Schichtmodell)."""
    jetzt = _jetzt(jetzt)
    return next((s for s in _umgebung(jetzt) if s.beginn <= jetzt < s.ende), None)


def vorige(jetzt=None):
    """Die Schicht vor der laufenden; in einer Lücke die zuletzt beendete."""
    jetzt = _jetzt(jetzt)
    beendet = [s for s in _umgebung(jetzt) if s.ende <= jetzt]
    return beendet[-1] if beendet else None


def letzte(jetzt=None, anzahl=6):
    """Die zuletzt beendeten Schichten, neueste zuerst, höchstens anzahl und nur aus den letzten Tagen (_umgebung).
    So holt ein geplantes Skript nach, was beim Stillstand des Hintergrunddienstes ausgefallen ist."""
    jetzt = _jetzt(jetzt)
    return [s for s in reversed(_umgebung(jetzt)) if s.ende <= jetzt][:anzahl]


def schichttag(jetzt=None):
    """Schichttag der laufenden Schicht, in einer Lücke der letzten Schicht."""
    schicht = aktuelle(jetzt) or vorige(jetzt)
    return schicht.datum if schicht else timezone.localdate(_jetzt(jetzt), timezone.get_default_timezone())


def fuer_skripte(jetzt=None):
    """{"schicht": …, "vorige_schicht": …, "letzte_schichten": […]} für den Kindprozess der Skripte."""
    jetzt = jetzt or timezone.now()
    laufend, davor = aktuelle(jetzt), vorige(jetzt)
    return {"schicht": laufend.als_dict() if laufend else None,
            "vorige_schicht": davor.als_dict() if davor else None,
            "letzte_schichten": [s.als_dict() for s in letzte(jetzt)]}
