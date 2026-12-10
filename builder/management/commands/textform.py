"""Apps in der Textform (.baukasten, builder/appformat/dsl) ausgeben, prüfen und einspielen.

    python manage.py textform export <app> [-o datei.baukasten] [--ids]
    python manage.py textform pruefen <datei>                      (JSON oder Text, nichts wird gespeichert)
    python manage.py textform umwandeln <datei> [-o ziel]          (JSON → Text bzw. Text → JSON)
    python manage.py textform einspielen <datei> [--app <app>]     (neue App bzw. bestehende App auf den Stand)

Einspielen läuft wie im Designer: Eine neue App ist ein Entwurf, eine bestehende wird vorher als Version
gesichert, Tabellen mit Daten bleiben erhalten.
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from builder.appformat import ai_designer, dsl, versions
from builder.models import App


def _read(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CommandError(f"{path}: lässt sich nicht lesen ({exc}).") from exc
    try:
        data = dsl.load(text)
    except dsl.DslError as exc:
        raise CommandError(f"{path}:\n  " + "\n  ".join(exc.messages())) from exc
    except ValueError as exc:
        raise CommandError(f"{path}: kein gültiges JSON ({exc}).") from exc
    if isinstance(data, dict) and not isinstance(data.get("app"), dict):  # Format des KI-Designers
        data, _warnings = _normalized(data, path)
    return data


def _normalized(data, path):
    kind = data.get("kind") or (data.get("app") or {}).get("kind")
    kind = App.AUTOMATION if kind == App.AUTOMATION else App.APP
    try:
        return ai_designer.normalize(data, kind=kind)
    except ai_designer.Invalid as exc:
        raise CommandError(f"{path}:\n  " + "\n  ".join(exc.errors)) from exc


class Command(BaseCommand):
    help = "Apps in der Textform (.baukasten) ausgeben, prüfen, umwandeln und einspielen."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="aktion", required=True)
        export = sub.add_parser("export", help="App als Text ausgeben")
        export.add_argument("app", help="Kurzname (slug) der App")
        export.add_argument("-o", "--ausgabe", help="Datei statt Standardausgabe")
        export.add_argument("--ids", action="store_true", help="Baustein-IDs mitschreiben (verlustfrei)")
        check = sub.add_parser("pruefen", help="Datei prüfen, ohne etwas zu speichern")
        check.add_argument("datei")
        convert = sub.add_parser("umwandeln", help="JSON in Text bzw. Text in JSON umwandeln")
        convert.add_argument("datei")
        convert.add_argument("-o", "--ausgabe", help="Datei statt Standardausgabe")
        load = sub.add_parser("einspielen", help="Datei als neue App anlegen oder in eine App einspielen")
        load.add_argument("datei")
        load.add_argument("--app", help="bestehende App (slug), die auf den Stand der Datei gebracht wird")

    def _write(self, text, target):
        if target:
            Path(target).write_text(text, encoding="utf-8", newline="\n")
            self.stdout.write(f"Geschrieben: {target}")
        else:
            self.stdout.write(text, ending="")

    def handle(self, *args, **options):
        action = options["aktion"]
        if action == "export":
            app = App.objects.filter(slug=options["app"]).first()
            if app is None:
                raise CommandError(f"Eine App „{options['app']}“ gibt es nicht.")
            self._write(dsl.dump(versions.snapshot(app), ids=options["ids"]), options["ausgabe"])
        elif action == "umwandeln":
            data = _read(options["datei"])
            is_text = not Path(options["datei"]).read_text(encoding="utf-8").lstrip("﻿ \t\r\n").startswith("{")
            self._write(json.dumps(data, ensure_ascii=False, indent=2) + "\n" if is_text else dsl.dump(data),
                        options["ausgabe"])
        elif action == "pruefen":
            data = _read(options["datei"])
            try:
                data, notes = versions.upgrade(data)
            except versions.InvalidSnapshot as exc:
                raise CommandError(str(exc)) from exc
            _snapshot, warnings = _normalized(data, options["datei"])
            for line in notes + warnings:
                self.stdout.write(f"Hinweis: {line}")
            self.stdout.write(f"In Ordnung: „{data['app'].get('name')}“, {len(data['entities'])} Tabellen, "
                              f"{len(data['pages'])} Seiten, {len(data.get('scripts') or [])} Skripte.")
        else:
            data = _read(options["datei"])
            try:
                if options["app"]:
                    app = App.objects.filter(slug=options["app"]).first()
                    if app is None:
                        raise CommandError(f"Eine App „{options['app']}“ gibt es nicht.")
                    backup, kept, notes = versions.restore_from_file(app, data, filename=Path(options["datei"]).name)
                    self.stdout.write(f"Eingespielt in „{app.name}“; vorher gesichert als Version {backup.number}.")
                    if kept:
                        self.stdout.write("Erhalten (mit Daten, nicht in der Datei): " + ", ".join(kept))
                else:
                    app = versions.import_app(data)
                    notes = app.import_notes
                    self.stdout.write(f"Angelegt: „{app.name}“ ({app.slug}), Entwurf.")
            except versions.AutomationNotAllowed as exc:
                raise CommandError(str(exc)) from exc
            except versions.InvalidSnapshot as exc:
                raise CommandError(str(exc)) from exc
            for line in notes:
                self.stdout.write(f"Hinweis: {line}")
