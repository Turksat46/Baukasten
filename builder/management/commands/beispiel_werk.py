"""Lädt die Werks-Apps aus beispiele/werk/*.json: python manage.py beispiel_werk [--neu] [--nur gmd-oee,…]

Die Dateien erzeugt beispiele/werk/erzeugen.py. Jede Datei ist eine Definition im Format des
KI-Designers (ai_designer.normalize) plus Beispieldaten:
- „@-3“ in einem Datumsfeld heißt „heute minus 3 Tage“,
- „#4“ in einem Verweisfeld zeigt auf den 4. Beispieleintrag der Zieltabelle,
- „=Name“ in einem Verweisfeld zeigt auf den Eintrag mit diesem Namen, auch in einer anderen Werks-App,
- „schicht:0“, „schichttag:-1“, „stunde:-2“ meinen die laufende oder vorige Schicht und Stunden davor,
- „schichtstunde:-1:3“ ist die 4. Stunde der vorigen Schicht; Stunden, die noch nicht begonnen haben oder die es in
  der Schicht nicht gibt, lassen den ganzen Eintrag weg,
- „_von“ und „_frei_von“ (1, 2, …) nennen die Beispielperson, die angelegt und die freigegeben hat; „_fertig“: Der
  Eintrag steht schon so da, wie ihn das Skript „Nach dem Speichern“ hinterlässt (spart je Eintrag einen Prozess),
- „bild:datei.jpg“ in einem Foto-Feld ist ein Bild aus beispiele/werk/bilder/.
Tabellen, die eine Werks-App für andere freigibt („freigaben“), werden geteilt, bevor die nutzende App geladen
wird; Gruppen aus Freigabe-Regeln entstehen als Teams. Nach dem Anlegen eines Eintrags laufen die Skripte „Nach dem Speichern“ wie beim Speichern im Formular.
Sind alle Apps geladen, laufen ihre zeitgesteuerten Skripte einmal, sonst fehlte bis zum ersten Lauf des
Hintergrunddienstes, was sie schreiben (z. B. Schichtberichte). „zeitstempel“ {Tabelle: Feld} datiert solche
Einträge auf den Zeitpunkt in diesem Feld zurück, damit die Berichte der letzten Schichten nicht alle „heute“ heißen.

--tafel "EPS-3 Servoeinheit" legt für die Vorführung einen Bildschirm mit den Seiten der App „Linien-TV“ an und
gibt den Kopplungscode aus (mehrfach möglich, je Linie eine Tafel).
"""
import json
import re
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from builder.appformat import ai_designer, versions
from builder.kern import audit, freigaben, geraete, schicht
from builder.kern.rich import store_image
from builder.models import App, Device, DevicePage, Entity, Field, GroupInfo, Record, Script
from builder.scripting import triggers

ORDNER = Path(settings.BASE_DIR) / "beispiele" / "werk"
DATUM = re.compile(r"^@([+-]?\d+)$")
VERWEIS = re.compile(r"^#(\d+)$")
ZEIT = re.compile(r"^(schicht|schichttag|stunde|stundentag|maschinenstunde:[A-Z0-9-]+):-?(\d+)$")
SCHICHTSTUNDE = re.compile(r"^schichtstunde:-?(\d+):(\d+)$")
BILD = re.compile(r"^bild:([a-z0-9-]+\.jpg)$")


def _schicht(zurueck):
    """Die laufende Schicht (in einer Lücke die letzte) oder eine davor."""
    jetzt = timezone.now()
    laufend = schicht.aktuelle(jetzt) or schicht.vorige(jetzt)
    for _i in range(zurueck):
        laufend = schicht.vorige(laufend.beginn) or laufend
    return laufend


def schichtstunde(zurueck, nummer):
    """„06:00“ für Stunde nummer (ab 0) einer Schicht; None, wenn es sie nicht gibt oder sie noch bevorsteht."""
    s = _schicht(int(zurueck))
    beginn = s.beginn + timedelta(hours=int(nummer))
    if beginn >= s.ende or beginn > timezone.now():
        return None
    return f"{timezone.localtime(beginn).hour:02d}:00"


def zeitwert(art, zurueck):
    """„schicht:-1“, „schichttag:0“, „stunde:-2“ zum Zeitpunkt des Ladens."""
    zurueck = int(zurueck)
    if art.startswith(("stunde", "maschinenstunde")):
        zeit = timezone.localtime(timezone.now() - timedelta(hours=zurueck))
        if art == "stunde":
            return f"{zeit.hour:02d}:00"
        tag = zeit.date().isoformat()  # Schlüssel wie plugins/maschinendaten: „ANLAGE|JJJJ-MM-TT|HH“
        return tag if art == "stundentag" else f"{art.partition(':')[2]}|{tag}|{zeit.hour:02d}"
    laufend = _schicht(zurueck)
    return laufend.name if art == "schicht" else laufend.datum.isoformat()


class Command(BaseCommand):
    help = "Legt die Werks-Apps (Produkttest) mit Beispieldaten an."

    def add_arguments(self, parser):
        parser.add_argument("--neu", action="store_true", help="Vorhandene Werks-Apps ersetzen.")
        parser.add_argument("--nur", default="", help="Nur diese Apps (Kurznamen, durch Komma getrennt).")
        parser.add_argument("--tafel", action="append", default=[], metavar="LINIE",
                            help="Bildschirm mit den Seiten der App „Linien-TV“ für diese Linie anlegen und den "
                                 "Kopplungscode ausgeben (mehrfach möglich).")
        parser.add_argument("--ordner", default=str(ORDNER), help="Ordner mit den JSON-Dateien.")

    def handle(self, *args, **options):
        files = sorted(Path(options["ordner"]).glob("*.json"))
        if not files:
            raise CommandError(f"Keine App-Dateien in {options['ordner']} – zuerst beispiele/werk/erzeugen.py ausführen.")
        nur = {s.strip() for s in options["nur"].split(",") if s.strip()}
        self.verbosity = options["verbosity"]
        self.ordner = Path(options["ordner"])
        owner = get_user_model().objects.filter(is_superuser=True).order_by("id").first()
        alle = [json.loads(path.read_text(encoding="utf-8")) for path in files]
        # {nutzende App: [(Quell-App, Tabelle)]}; Quellen zuerst laden, damit Verweise auf sie gelten
        self.geteilt = {}
        for data in alle:
            for tabelle, apps in (data.get("freigaben") or {}).items():
                for slug in apps:
                    self.geteilt.setdefault(slug, []).append((data["slug"], tabelle))
        geladen = []
        with audit.quiet():
            for data in sorted(alle, key=lambda d: self._tiefe(d["slug"])):
                if nur and data["slug"] not in nur:
                    continue
                app = self._load(data, options["neu"], owner)
                if app:
                    geladen.append((app, data.get("zeitstempel") or {}))
            for app, zeitstempel in geladen:
                self._zeitgesteuert(app, zeitstempel)
        for linie in options["tafel"]:
            self._tafel(linie, owner)

    def _zeitgesteuert(self, app, zeitstempel):
        for script in app.scripts.filter(enabled=True, trigger=Script.SCHEDULE, language=Script.PYTHON):
            result = triggers.execute(script, Script.SCHEDULE)
            if not result.ok:
                self.stdout.write(self.style.WARNING(f"  {app.slug}: Skript „{script.name}“: {result.error_text()}"))
        for tabelle, feld in zeitstempel.items():
            for record in Record.objects.filter(entity__app=app, entity__slug=tabelle):
                zeit = parse_datetime(str(record.data.get(feld) or ""))
                if zeit:
                    Record.objects.filter(pk=record.pk).update(created_at=zeit, updated_at=zeit)

    def _tafel(self, linie, owner):
        """Bildschirm „Linien-TV <Linie>“ mit allen Seiten der App, die im Menü der Tafel stehen sollen."""
        app = App.objects.filter(slug="gmd-linien-tv").first()
        if app is None:
            raise CommandError("Die App „Linien-TV“ (gmd-linien-tv) ist nicht geladen.")
        linien = [str(r) for r in Record.objects.filter(entity__app__slug="gmd-stammdaten", entity__slug="linien")]
        if linie not in linien:
            raise CommandError(f"Die Linie „{linie}“ gibt es nicht. Vorhanden: {', '.join(linien)}")
        device, _neu = Device.objects.get_or_create(name=f"Linien-TV {linie}"[:80], linie=linie,
                                                    defaults={"created_by": owner, "rotation_seconds": 20})
        device.releases.all().delete()
        # „Einrichten“ ist zum Bedienen da und gehört nicht auf den Bildschirm.
        for order, page in enumerate(app.pages.exclude(slug="einrichten").order_by("order", "id"), start=1):
            DevicePage.objects.create(device=device, page=page, order=order)
        code = geraete.neuer_code(device)
        self.stdout.write(self.style.SUCCESS(
            f"Tafel „{device.name}“: am Bildschirm /tafel/ öffnen und {code} eingeben "
            f"({geraete.CODE_MINUTEN} Minuten gültig)."))

    def _tiefe(self, slug, gesehen=()):
        """0: liest keine andere Werks-App, sonst eins mehr als die tiefste Quelle."""
        quellen = {q for q, _t in self.geteilt.get(slug, []) if q not in gesehen and q != slug}
        return max((1 + self._tiefe(q, (*gesehen, slug)) for q in quellen), default=0)

    def _freigaben(self, app):
        """Tabellen anderer Werks-Apps, die diese App liest, für sie freigeben."""
        for quelle, tabelle in self.geteilt.get(app.slug, []):
            entity = Entity.objects.filter(app__slug=quelle, slug=tabelle).first()
            if entity is None:
                self.stdout.write(self.style.WARNING(f"  {app.slug}: {quelle}:{tabelle} fehlt, zuerst {quelle} laden."))
                continue
            freigaben.setze(entity, [*entity.shared_apps.all(), app])

    def _wieder_freigeben(self, app):
        """Ist nur die Quell-App ersetzt worden, bekommen vorhandene nutzende Apps die Freigabe zurück."""
        for slug, quellen in self.geteilt.items():
            nutzer = App.objects.filter(slug=slug).first()
            for quelle, tabelle in quellen:
                if nutzer and quelle == app.slug:
                    entity = app.entities.get(slug=tabelle)
                    freigaben.setze(entity, [*entity.shared_apps.all(), nutzer])

    def _gruppen(self, data, owner):
        """Gruppen aus Freigabe-Regeln anlegen. Neue bekommen den Verwalter als Mitglied, sonst könnte beim
        Vorführen niemand freigeben; vorhandene Gruppen bleiben, wie sie sind."""
        namen = {g for e in data.get("entities", []) for f in e["fields"] for r in f.get("approvals") or []
                 for g in r["groups"]}
        for name in sorted(namen):
            group, neu = Group.objects.get_or_create(name=name)
            if neu:
                GroupInfo.objects.get_or_create(group=group, defaults={"origin": GroupInfo.TEAM, "owner": owner})
                if owner:
                    owner.groups.add(group)

    def _load(self, data, replace, owner):
        slug = data["slug"]
        existing = App.objects.filter(slug=slug)
        if existing.exists():
            if not replace:
                self.stdout.write(f"{slug}: gibt es schon (mit --neu ersetzen).")
                return None
            existing.delete()
        definition = {k: data[k] for k in ("name", "icon", "description", "entities", "pages", "scripts") if k in data}
        self._gruppen(data, owner)
        app = App.objects.create(name=data["name"], slug=slug, published=True, created_by=owner)
        self._freigaben(app)
        try:
            snapshot, warnings = ai_designer.normalize(definition, app)
        except ai_designer.Invalid as exc:
            app.delete()
            raise CommandError(f"{slug}: " + "; ".join(exc.errors)) from exc
        versions.apply(app, snapshot)
        for page in data.get("pages", []):
            if page.get("public"):
                app.pages.filter(slug=page["slug"]).update(public=True)
        # Der KI-Designer legt Skripte ausgeschaltet an (ein Mensch prüft sie erst). Diese Beispiele
        # stammen aus dem Repository und sind geprüft, darum hier gleich einschalten.
        app.scripts.update(enabled=True)
        self._wieder_freigeben(app)
        count = self._data(app, data.get("beispieldaten") or {})
        if self.verbosity:
            for w in warnings:
                self.stdout.write(self.style.WARNING(f"  {slug}: {w}"))
            self.stdout.write(self.style.SUCCESS(f"{slug}: {app.name} – {count} Einträge (/a/{slug}/)"))
        return app

    def _nummer(self, field, name):
        """Nummer des Eintrags mit diesem Namen in der Zieltabelle des Verweises."""
        if field.reference_id not in self.namen:
            key = field.reference.label_key() if field.reference_id else None
            self.namen[field.reference_id] = {str(r.data.get(key)): r.pk for r in field.reference.records.all()} if key else {}
        return self.namen[field.reference_id].get(name)

    def _person(self, nummer):
        """Beispielperson ohne Passwort (kann sich nicht anmelden), nur als „angelegt von“."""
        if not nummer:
            return None
        user, neu = get_user_model().objects.get_or_create(
            username=f"werk-beispiel-{nummer}", defaults={"first_name": "Beispiel", "last_name": f"Person {nummer}"})
        if neu:
            user.set_unusable_password()
            user.save()
        return user

    def _data(self, app, rows_by_table):
        today = timezone.localdate()
        self.namen = {}  # Verweise „=Name“, je App neu (Zieltabellen können gerade erst gefüllt worden sein)
        entities = {e.slug: e for e in app.entities.all()}
        created = {}  # slug -> [pk, …] in Reihenfolge der Beispieldaten
        count = 0
        # Tabellen ohne Verweise zuerst, damit „#n“ aufgelöst werden kann
        def hat_verweise(slug):
            return entities[slug].fields.filter(type=Field.REFERENCE, reference__app=app).count()

        order = sorted(rows_by_table, key=hat_verweise)
        save_scripts = {s.entity_id for s in Script.objects.filter(app=app, trigger=Script.SAVE, enabled=True)}
        has_global_save = Script.objects.filter(app=app, trigger=Script.SAVE, enabled=True, entity__isnull=True).exists()
        for slug in order:
            entity = entities[slug]
            fields = {f.key: f for f in entity.fields.all()}
            created[slug] = []
            run_scripts = has_global_save or entity.pk in save_scripts
            for row in rows_by_table[slug]:
                values, weglassen = {}, False
                for key, value in row.items():
                    f = fields.get(key)
                    if f is None:
                        continue
                    if f.type == Field.DATE and isinstance(value, str) and DATUM.match(value):
                        value = (today + timedelta(days=int(DATUM.match(value).group(1)))).isoformat()
                    elif f.type == Field.REFERENCE and isinstance(value, str) and VERWEIS.match(value):
                        target = created.get(f.reference.slug if f.reference else "", [])
                        index = int(VERWEIS.match(value).group(1)) - 1
                        value = target[index] if 0 <= index < len(target) else None  # wie das Formular: Zahl
                    elif f.type == Field.REFERENCE and isinstance(value, str) and value.startswith("="):
                        value = self._nummer(f, value[1:])
                    elif isinstance(value, str) and SCHICHTSTUNDE.match(value):
                        value = schichtstunde(*SCHICHTSTUNDE.match(value).groups())
                        weglassen = weglassen or value is None
                    elif isinstance(value, str) and ZEIT.match(value):
                        value = zeitwert(*ZEIT.match(value).groups())
                    elif f.type == Field.PHOTO and isinstance(value, str) and BILD.match(value):
                        datei = self.ordner / "bilder" / BILD.match(value).group(1)
                        value = store_image(app, datei.read_bytes()) if datei.exists() else None
                    values[key] = value
                if weglassen:
                    continue
                record = Record(entity=entity, data=values, created_by=self._person(row.get("_von")))
                record._freigabe_person = self._person(row.get("_frei_von"))  # steht im Nachweis der Freigabe
                record.save()
                if run_scripts and not row.get("_fertig"):
                    triggers.on_save(record, True, None)
                created[slug].append(record.pk)
                count += 1
        return count
