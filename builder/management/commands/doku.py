"""Doku aktuell halten (siehe builder/doku.py).

    python manage.py doku aktualisieren   # erzeugte Abschnitte neu schreiben
    python manage.py doku pruefen         # Doku gegen den Code prüfen; Exit-Code 1 bei Problemen
"""
from django.core.management.base import BaseCommand, CommandError

from builder import doku


class Command(BaseCommand):
    help = "Erzeugte Doku-Abschnitte aktualisieren oder die Doku gegen den Code prüfen."

    def add_arguments(self, parser):
        parser.add_argument("aktion", choices=["aktualisieren", "pruefen"])

    def handle(self, *args, **options):
        if options["aktion"] == "aktualisieren":
            changed = doku.update()
            for path in changed:
                self.stdout.write(f"aktualisiert: {path.relative_to(doku.ROOT)}")
            if not changed:
                self.stdout.write("Alle erzeugten Abschnitte sind aktuell.")
            return
        problems = doku.check()
        for problem in problems:
            self.stdout.write(problem)
        if problems:
            raise CommandError(f"{len(problems)} Stellen in der Doku passen nicht zum Code.")
        self.stdout.write("Doku passt zum Code.")
