"""Lasttest: Wie schnell bleiben Seiten, API und Export, wenn eine Tabelle viele Einträge hat?

Läuft nur mit LASTTEST=<Anzahl Einträge>, z. B. (PowerShell)

    $env:DEBUG=1; $env:LASTTEST=50000; python manage.py test builder.tests.test_last

und gibt je Aufruf die Zeit und die Zahl der Datenbankabfragen aus. ADR 0001 nennt „einige zehntausend
Einträge je Tabelle“ als Grenze; LASTTEST_BUDGET (Sekunden, Standard 5) ist die Zeit, die ein Aufruf
höchstens brauchen darf. In der CI läuft der Test mit PostgreSQL und 20.000 Einträgen."""
import os
import time
import unittest

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from ..models import ApiKey, Record
from .base import Base

ANZAHL = int(os.environ.get("LASTTEST", "0") or 0)
BUDGET = float(os.environ.get("LASTTEST_BUDGET", "5"))


@unittest.skipUnless(ANZAHL, "nur mit LASTTEST=<Anzahl Einträge>")
class LoadTests(Base):
    def setUp(self):
        super().setUp()
        kategorien = ["IT", "Messtechnik", "Werkstatt", "Labor", "Lager"]
        Record.objects.bulk_create(
            [Record(entity=self.entity, data={
                "bezeichnung": f"Gerät {i}", "kategorie": kategorien[i % len(kategorien)],
                "standort": f"Raum {i % 97}", "anschaffung": f"2026-{i % 12 + 1:02d}-{i % 28 + 1:02d}",
                "preis": float(i % 5000) / 3, "aktiv": i % 3 != 0})
             for i in range(ANZAHL)],
            batch_size=2000)
        self.client.force_login(self.designer)
        self.messungen = []

    def tearDown(self):
        breite = max(len(name) for name, *_ in self.messungen)
        print(f"\nLasttest mit {ANZAHL} Einträgen ({connection.vendor}):")
        for name, sekunden, abfragen in self.messungen:
            print(f"  {name:<{breite}}  {sekunden * 1000:7.0f} ms  {abfragen:4d} Abfragen")
        super().tearDown()

    def messen(self, name, url, headers=None, **params):
        with CaptureQueriesContext(connection) as queries:
            start = time.perf_counter()
            response = self.client.get(url, params, headers=headers)
            dauer = time.perf_counter() - start
        self.assertEqual(response.status_code, 200, f"{name}: {response.status_code}")
        if hasattr(response, "streaming_content"):
            b"".join(response.streaming_content)
            dauer = time.perf_counter() - start
        self.messungen.append((name, dauer, len(queries)))
        self.assertLess(dauer, BUDGET, f"{name} brauchte {dauer:.1f} s bei {ANZAHL} Einträgen")
        return response

    def test_pages_api_and_export_stay_fast(self):
        app, entity = self.app.slug, self.entity.slug
        for page in self.app.pages.all():
            self.messen(f"Seite {page.slug}", reverse("page", args=[app, page.slug]))
        self.messen("Seite gefiltert", reverse("page", args=[app]), q="Gerät 4711")
        self.entity.api_enabled = True
        self.entity.save()
        _key, secret = ApiKey.issue(self.app, "Lasttest")
        auth = {"Authorization": f"Bearer {secret}"}
        self.messen("API Liste", f"/api/v1/{app}/{entity}/", headers=auth)
        self.messen("API gefiltert", f"/api/v1/{app}/{entity}/", headers=auth, kategorie="Labor")
        self.messen("CSV-Export", reverse("entity_export", args=[app, entity]))
