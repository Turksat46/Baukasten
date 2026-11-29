"""Leistung: Die Zahl der Datenbankabfragen darf nicht mit der Zahl der Einträge wachsen."""
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext

from ..models import App, Record
from .base import Base


class QueryCountTests(Base):
    def test_record_labels_cost_one_query_per_table(self):
        key = self.entity.fields.first().key
        Record.objects.bulk_create([Record(entity=self.entity, data={key: f"Gerät {i}"}) for i in range(40)])
        with CaptureQueriesContext(connection) as ctx:
            labels = [str(r) for r in self.entity.records.all()]
        self.assertIn("Gerät 7", labels)
        self.assertLessEqual(len(ctx), 2, f"{len(ctx)} Abfragen für 46 Einträge")

    def test_label_follows_field_order_after_change(self):
        first = self.entity.fields.first()
        record = self.entity.records.first()
        self.assertEqual(str(record), str(record.data.get(first.key) or f"#{record.pk}"))
        second = self.entity.fields.exclude(pk=first.pk).first()
        second.order = first.order - 1
        second.save()
        record = Record.objects.get(pk=record.pk)
        expected = record.data.get(second.key)
        self.assertEqual(str(record), str(expected) if expected not in (None, "") else f"#{record.pk}")

    def test_datascience_page_queries_do_not_grow_with_records(self):
        call_command("beispiel_datascience", verbosity=0)
        app = App.objects.get(slug="datascience")
        self.client.force_login(self.designer)
        page = app.pages.order_by("order", "id").first()
        url = f"/a/{app.slug}/p/{page.slug}/"

        def count():
            with CaptureQueriesContext(connection) as ctx:
                self.assertEqual(self.client.get(url, {"_": "x"}).status_code, 200)
            return len(ctx)

        before = count()
        for entity in app.entities.all():
            sample = entity.records.first()
            if sample:
                Record.objects.bulk_create([Record(entity=entity, data=dict(sample.data)) for _ in range(60)])
        after = count()
        self.assertLessEqual(after - before, 10, f"vorher {before}, nachher {after} Abfragen")
