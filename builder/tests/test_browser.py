"""Smoke-Test im echten Browser (Playwright): die Checkliste 14.1 aus docs/RELEASES.md automatisch.

Prüft, was nur mit JavaScript geht oder nur im Browser auffällt: Anmelden und Abmelden, Startseite mit
Widgets und „Anordnen“, Seiten einer App, Eintrag anlegen, ändern und löschen, CSV-Export, Seitenrechte,
Designer speichern, „Was ist neu“, und dass dabei kein Skript an der Content-Security-Policy scheitert.

Läuft nur, wenn Playwright installiert ist, sonst wird er übersprungen:

    pip install playwright tblib
    python -m playwright install chromium
    python manage.py test builder.tests.test_browser

BROWSER_SICHTBAR=1 zeigt das Browserfenster, BROWSER_PFAD nimmt einen vorhandenen Chrome/Chromium
(z. B. auf Firmenrechnern ohne Download). In der CI läuft der Test als eigener Job „Browser“."""
import os
import socket
import threading
import time
import unittest
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.cache import cache
from django.core.management import call_command
from django.core.servers.basehttp import ThreadedWSGIServer
from django.db import connection
from django.test import override_settings
from django.test.testcases import LiveServerThread, QuietWSGIRequestHandler

from ..bausteine.blocks import make_block
from ..kern import geraete
from ..models import App, Device, DevicePage, GroupInfo, Page, Record, TourSeen
from ..entwurf.tours import TOURS
from .base import _DEMO_DIR

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover - ohne Playwright: übersprungen
    sync_playwright = None

# Playwright betreibt den Browser über eine Ereignisschleife im selben Thread; Django hält jeden
# Datenbankzugriff darin sonst für unsicher. Die Testdaten legt nur der Test selbst an.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

PASSWORT = "Browser-Test-1"


class _EineAnfrageJeVerbindung(QuietWSGIRequestHandler):
    """Schließt die Verbindung nach jeder Antwort. Sonst hielte eine offene Keep-Alive-Verbindung des
    Browsers die Sperre unten, und alle anderen Anfragen warteten, bis sie abläuft."""

    def handle(self):
        self.close_connection = True
        self.handle_one_request()
        try:
            self.connection.shutdown(socket.SHUT_WR)
        except OSError:
            pass


class _NacheinanderServer(ThreadedWSGIServer):
    """Beantwortet Anfragen nacheinander. Der Browser lädt Bausteine parallel nach, und die
    Test-Datenbank (SQLite im Arbeitsspeicher) teilt sich eine Verbindung über alle Threads."""

    _sperre = threading.Lock()

    def __init__(self, server_address, handler_class, *args, **kwargs):
        super().__init__(server_address, _EineAnfrageJeVerbindung, *args, **kwargs)

    def process_request_thread(self, request, client_address):
        with self._sperre:
            super().process_request_thread(request, client_address)


class _EinThreadServer(LiveServerThread):
    server_class = _NacheinanderServer


@unittest.skipIf(sync_playwright is None, "Playwright ist nicht installiert (pip install playwright)")
@override_settings(DEMO_DATASOURCE_FILE=os.path.join(_DEMO_DIR, "demo-datenquelle.sqlite3"))
class BrowserSmokeTests(StaticLiveServerTestCase):
    server_thread_class = _EinThreadServer

    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        try:
            cls.browser = cls.playwright.chromium.launch(headless=not os.environ.get("BROWSER_SICHTBAR"),
                                                         executable_path=os.environ.get("BROWSER_PFAD") or None)
        except Exception as exc:
            cls.playwright.stop()
            if os.environ.get("CI"):  # in der CI ist ein fehlender Browser ein Fehler
                raise
            raise unittest.SkipTest(f"Kein Browser für Playwright (python -m playwright install chromium): "
                                    f"{str(exc).splitlines()[0]}") from exc
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        super().tearDownClass()

    def setUp(self):
        cache.clear()
        call_command("demo", verbosity=0)
        self.app = App.objects.get(slug="inventar")
        self.entity = self.app.entities.get()
        self.designer = User.objects.create_user("designer", password=PASSWORT, is_staff=True)
        self.werker = User.objects.create_user("werker", password=PASSWORT)
        self.controller = User.objects.create_user("controller", password=PASSWORT)
        controlling = Group.objects.create(name="Controlling")
        self.controller.groups.add(controlling)
        self.app.created_by = self.designer
        self.app.save()
        self.kosten = Page.objects.create(app=self.app, title="Kosten", slug="kosten", order=99,
                                          layout=[make_block("text", text="Nur fürs Controlling")])
        self.kosten.groups.add(controlling)
        for user in (self.designer, self.werker, self.controller):  # Führungen nicht einblenden
            TourSeen.objects.bulk_create([TourSeen(user=user, tour_id=t) for t in TOURS])

        self.context = self.browser.new_context(locale="de-DE", accept_downloads=True)
        self.page = self.context.new_page()
        self.page.set_default_timeout(15000)
        self.fehler = []
        self.page.on("pageerror", lambda exc: self.fehler.append(f"JavaScript: {exc}"))
        # Fehlermeldungen der Konsole, z. B. Verstöße gegen die Content-Security-Policy. Fehlgeschlagene
        # Anfragen meldet der Browser dort auch; die zählen über ihren Status (500 = Fehler, 403 kann gewollt sein).
        self.page.on("console", lambda msg: self.fehler.append(f"Konsole: {msg.text}")
                     if msg.type == "error" and not msg.text.startswith("Failed to load resource") else None)
        self.page.on("response", lambda r: self.fehler.append(f"Server: {r.status} {r.url}")
                     if r.status >= 500 else None)

    def tearDown(self):
        self.context.close()
        # Kein Skript darf an der Content-Security-Policy oder einem Fehler scheitern.
        self.assertEqual(self.fehler, [], "Fehler im Browser")

    # ---- Hilfen ----

    def url(self, path):
        return self.live_server_url + path

    def anmelden(self, user):
        self.page.goto(self.url("/login/"))
        self.page.fill("#id_username", user.username)
        self.page.fill("#id_password", PASSWORT)
        self.page.get_by_role("button", name="Anmelden", exact=True).click()
        self.page.wait_for_url(lambda url: "/login/" not in url)

    # ---- Checkliste ----

    def test_anmelden_startseite_und_abmelden(self):
        self.anmelden(self.designer)
        expect(self.page.get_by_role("heading", name="Meine Widgets")).to_be_visible()
        self.page.locator("[data-widget-sheet-open]").click()
        expect(self.page.locator("#widget-sheet-title")).to_be_visible()
        self.page.locator("[data-widget-sheet-close]").click()
        self.page.get_by_role("button", name="Abmelden").click()
        self.page.wait_for_url(lambda url: "/login/" in url)
        expect(self.page.locator("#id_username")).to_be_visible()

    def test_personenwahl_hat_am_handy_die_volle_breite(self):
        """Beschriftung und Hilfetext stehen über und unter dem Feld, nicht daneben (Data Owner, Team)."""
        self.anmelden(self.designer)
        self.page.set_viewport_size({"width": 390, "height": 844})
        gruppe = Group.objects.create(name="Linie 3")
        info = GroupInfo.objects.create(group=gruppe, origin=GroupInfo.TEAM, owner=self.designer)
        for path, name in (("/designer/inventar/", "data_owner"), (f"/teams/{info.pk}/", "owner"), (f"/teams/{info.pk}/", "deputy")):
            self.page.goto(self.url(path))
            feld = self.page.locator(f"input[name={name}]")
            self.assertGreater(feld.bounding_box()["width"], 240, name)
        self.page.goto(self.url("/designer/inventar/"))
        zeilen = self.page.locator("#schutzklasse .facts > div")
        self.assertEqual(len({zeilen.nth(i).bounding_box()["x"] for i in range(zeilen.count())}), 1)

    def test_app_seiten_zeigen_liste_kennzahl_und_diagramm(self):
        self.anmelden(self.designer)
        seiten = self.app.pages.exclude(slug="kosten")
        if connection.vendor == "sqlite":
            # „Live-Daten“ startet ein Skript, dessen Antworten ein eigener Thread mit eigener Verbindung
            # liest. SQLite im Arbeitsspeicher sperrt dann die Tabellen der offenen Test-Transaktion.
            # Die CI prüft die Seite mit PostgreSQL.
            seiten = seiten.exclude(slug="live-daten")
        for page in seiten:
            response = self.page.goto(self.url(f"/a/inventar/p/{page.slug}/"))
            self.assertEqual(response.status, 200, page.slug)
            expect(self.page.locator("[data-block]").first).to_be_visible()
        self.page.goto(self.url("/a/inventar/"))
        self.assertGreater(self.page.locator("[data-block]").count(), 2)

    def test_eintrag_anlegen_aendern_loeschen_und_exportieren(self):
        self.anmelden(self.designer)
        vorher = Record.objects.filter(entity=self.entity).count()
        self.page.goto(self.url(f"/a/inventar/t/{self.entity.slug}/neu/"))
        self.page.fill("[name=bezeichnung]", "Browser-Testgerät")
        self.page.select_option("[name=kategorie]", index=1)  # Pflichtfeld
        with self.page.expect_navigation():
            self.page.get_by_role("button", name="Speichern").click()
        record = Record.objects.filter(entity=self.entity).order_by("-id").first()
        self.assertEqual(Record.objects.filter(entity=self.entity).count(), vorher + 1)
        self.assertEqual(record.data["bezeichnung"], "Browser-Testgerät")

        self.page.goto(self.url(f"/a/inventar/t/{self.entity.slug}/{record.pk}/"))
        self.page.fill("[name=bezeichnung]", "Browser-Testgerät 2")
        with self.page.expect_navigation():
            self.page.get_by_role("button", name="Speichern").click()
        record.refresh_from_db()
        self.assertEqual(record.data["bezeichnung"], "Browser-Testgerät 2")

        with self.page.expect_download() as download:
            self.page.evaluate(f"location.href = '/a/inventar/t/{self.entity.slug}/export.csv'")
        self.assertIn("Browser-Testgerät 2", open(download.value.path(), encoding="utf-8-sig").read())

        # Löschen aus der Liste, mit Rückfrage im Dialog des Baukastens (confirm.js, modal.js)
        liste = self.app.pages.get(slug="gerate")
        self.page.goto(self.url(f"/a/inventar/p/{liste.slug}/?q=Browser-Testger%C3%A4t"))
        zeile = self.page.locator("tr", has_text="Browser-Testgerät 2")
        zeile.get_by_role("button", name="Löschen").click()
        self.page.get_by_role("button", name="Ja, fortfahren").click()
        expect(self.page.get_by_text("Gelöscht.")).to_be_visible()
        self.assertFalse(Record.objects.filter(pk=record.pk).exists())

    def test_seitenrechte(self):
        self.anmelden(self.werker)
        response = self.page.goto(self.url("/a/inventar/p/kosten/"))
        self.assertEqual(response.status, 403)
        expect(self.page.get_by_text("Dafür fehlt dir die Berechtigung")).to_be_visible()
        self.page.goto(self.url("/a/inventar/"))
        self.assertEqual(self.page.locator('a[href="/a/inventar/p/kosten/"]').count(), 0)

        self.context.clear_cookies()
        self.anmelden(self.controller)
        response = self.page.goto(self.url("/a/inventar/p/kosten/"))
        self.assertEqual(response.status, 200)
        expect(self.page.get_by_text("Nur fürs Controlling")).to_be_visible()

    def test_designer_speichert_seite(self):
        self.anmelden(self.designer)
        seite = self.app.pages.order_by("order").first()
        stand = seite.layout
        self.page.goto(self.url(f"/designer/inventar/seite/{seite.pk}/"))
        save = self.page.locator("#save")
        expect(save).to_be_visible()
        save.click()
        expect(self.page.get_by_text("Gespeichert").first).to_be_visible()
        seite.refresh_from_db()
        self.assertEqual(len(seite.layout), len(stand))

    def test_was_ist_neu(self):
        self.anmelden(self.designer)
        self.page.goto(self.url("/ueber/"))
        expect(self.page.get_by_text(settings.BAUKASTEN_VERSION).first).to_be_visible()

    def test_diagramme_zeigen_tooltips(self):
        slug = self.entity.slug
        seite = Page.objects.create(app=self.app, title="Diagramme", slug="diagramme", order=98, layout=[
            make_block("chart", width=6, label="Balken", entity=slug, field="kategorie"),
            make_block("donut", width=6, label="Kreis", entity=slug, field="kategorie"),
            make_block("line", label="Linie", entity=slug, aggregate="sum", field="preis", unit="€"),
        ])
        self.anmelden(self.designer)
        self.page.goto(self.url(f"/a/inventar/p/{seite.slug}/"))
        tip = self.page.locator("#chart-tip")

        # Maus: Überfahren zeigt Beschriftung und Wert, das native title weicht
        self.page.locator(".bar-row").first.hover()
        expect(tip).to_be_visible()
        expect(tip.locator(".chart-tip-label")).to_have_text("IT")
        expect(tip.locator(".chart-tip-value")).to_have_text("3")
        self.page.locator(".line-hits span").last.hover()
        expect(tip.locator(".chart-tip-value")).to_contain_text("€")
        self.assertIsNone(self.page.locator(".line-hits span").last.get_attribute("title"))
        self.page.mouse.move(1, 1)
        expect(tip).to_be_hidden()

        # Tastatur: Fokus auf dem Diagramm, Pfeiltasten wandern, Esc schließt
        hits = self.page.locator(".line-hits")
        hits.focus()
        expect(tip).to_be_visible()
        expect(hits).to_have_attribute("aria-describedby", "chart-tip")
        erster = tip.locator(".chart-tip-label").text_content()
        self.page.keyboard.press("End")
        self.assertNotEqual(tip.locator(".chart-tip-label").text_content(), erster)
        self.page.keyboard.press("Escape")
        expect(tip).to_be_hidden()

        # Touch: Tippen zeigt den Wert, Tippen daneben schließt
        touch = self.browser.new_context(locale="de-DE", has_touch=True, is_mobile=True,
                                         viewport={"width": 390, "height": 800})
        touch.add_cookies(self.context.cookies())
        handy = touch.new_page()
        handy.goto(self.url(f"/a/inventar/p/{seite.slug}/"))
        box = handy.locator("svg.donut").bounding_box()  # rechte Hälfte des Rings: erstes Segment (50 %)
        handy.touchscreen.tap(box["x"] + box["width"] * 36.9 / 42, box["y"] + box["height"] / 2)
        expect(handy.locator("#chart-tip .chart-tip-value")).to_have_text("3")
        handy.locator("h3").first.tap()
        expect(handy.locator("#chart-tip")).to_be_hidden()
        touch.close()

    @override_settings(BAUKASTEN_EMBED_HOSTS=["extern.example.com"])
    def test_tafel_zeigt_webseite_ohne_eingabe(self):
        fremd = """<!doctype html><title>Extern</title><body style="margin:0;background:#cde">
            <h1>Fremde Seite</h1><input id="feld">
            <script>var n = 0; function auf() { document.querySelector("h1").textContent = "Eingabe " + (++n); }
            document.addEventListener("click", auf); document.addEventListener("keydown", auf);
            setInterval(function () { document.getElementById("feld").focus(); }, 50);</script>"""
        self.context.route("https://extern.example.com/**", lambda route: route.fulfill(content_type="text/html", body=fremd))
        device = Device.objects.create(name="Tafel 1", rotation_seconds=60)
        seite = Page.objects.create(app=self.app, title="Wetter", slug="wetter", order=101,
                                    layout=[make_block("embed", url="https://extern.example.com/")])
        DevicePage.objects.create(device=device, page=seite, order=1)
        with mock.patch("builder.anbindung.einbettung.sperre", return_value=None):
            self.page.goto(self.url("/tafel/"))
            self.page.fill("#code", geraete.neuer_code(device))
            self.page.click("button.btn")
            ueberschrift = self.page.frame_locator(".tafel-webseite iframe").locator("h1")
            expect(ueberschrift).to_have_text("Fremde Seite")

        flaeche = self.page.locator("[data-flaeche]").bounding_box()
        rahmen = self.page.locator(".tafel-webseite iframe").bounding_box()
        for kante in ("x", "y", "width", "height"):  # füllt alles über der Fußzeile
            self.assertAlmostEqual(rahmen[kante], flaeche[kante], delta=1)

        # Klicks und Tasten kommen nicht an, auch wenn die Webseite sich den Fokus holen will
        self.page.wait_for_timeout(300)
        self.page.keyboard.type("abc")
        expect(ueberschrift).to_have_text("Fremde Seite")
        # (Der erste Klick schaltet auf Vollbild. Chrome verwirft Klicks auf eben erst verschobene fremde Rahmen: warten.)
        self.page.mouse.click(flaeche["width"] / 2, flaeche["height"] / 2)
        self.page.wait_for_timeout(1000)
        self.page.mouse.click(60, 60)
        self.page.keyboard.type("abc")
        self.page.keyboard.press("Tab")
        self.page.keyboard.type("abc")
        expect(ueberschrift).to_have_text("Fremde Seite")
        self.assertEqual(self.page.frame_locator(".tafel-webseite iframe").locator("#feld").input_value(), "")

        # Gegenprobe: Ohne die Sperre der Tafel käme der Klick an
        self.page.evaluate("() => { const s = document.querySelector('.tafel-seite'); s.inert = false; s.style.pointerEvents = 'auto'; }")
        self.page.wait_for_timeout(1000)
        self.page.mouse.click(60, 60)
        expect(ueberschrift).to_have_text("Eingabe 1")
        # Chrome meldet, dass es der Webseite den Fokus verweigert: gewollt
        self.fehler = [f for f in self.fehler if "focus-without-user-activation" not in f]

    def test_tafel_zeigt_restzeit_bis_zum_wechsel(self):
        device = Device.objects.create(name="Tafel 1", rotation_seconds=5)
        seiten = [Page.objects.create(app=self.app, title=f"Tafel {n}", slug=f"tafel-{n}", order=100 + n,
                                      layout=[make_block("text", text=f"Inhalt {n}")]) for n in (1, 2)]
        for order, seite in enumerate(seiten, start=1):
            DevicePage.objects.create(device=device, page=seite, order=order)
        self.page.goto(self.url("/tafel/"))
        self.page.fill("#code", geraete.neuer_code(device))
        self.page.click("button.btn")
        balken = self.page.locator("[data-restzeit]")
        anteil = ("() => { const b = document.querySelector('[data-restzeit]');"
                  " return b.firstElementChild.getBoundingClientRect().width / b.getBoundingClientRect().width; }")

        expect(self.page.locator("[data-punkte]")).to_have_text("1 / 2")
        expect(balken).to_be_visible()
        self.page.wait_for_function(f"() => ({anteil})() > 0.6")
        # Nach dem Wechsel beginnt er von vorn
        expect(self.page.locator("[data-punkte]")).to_have_text("2 / 2")
        self.page.wait_for_function(f"() => ({anteil})() < 0.5")

        # Ohne Verbindung steht nicht fest, wann es weitergeht
        self.context.set_offline(True)
        expect(self.page.locator("[data-offline]")).to_be_visible()
        expect(balken).to_be_hidden()

        # Nur eine Seite: kein Wechsel, kein Balken
        DevicePage.objects.filter(page=seiten[1]).delete()
        self.context.set_offline(False)
        expect(self.page.locator("[data-offline]")).to_be_hidden()
        expect(self.page.locator("[data-punkte]")).to_have_text("")
        expect(balken).to_be_hidden()

    @override_settings(BAUKASTEN_EMBED_HOSTS=["extern.example.com"])
    def test_restzeit_stimmt_bei_langsamer_webseite(self):
        def langsam(route):
            time.sleep(1.5)
            route.fulfill(content_type="text/html", body="<body style='margin:0;background:#cde'><h1>Fremde Seite</h1>")

        self.context.route("https://extern.example.com/**", langsam)
        device = Device.objects.create(name="Tafel 1", rotation_seconds=5)
        for order, block in enumerate((make_block("text", text="Inhalt"), make_block("embed", url="https://extern.example.com/")), 1):
            seite = Page.objects.create(app=self.app, title=f"Tafel {order}", slug=f"tafel-{order}", order=100 + order, layout=[block])
            DevicePage.objects.create(device=device, page=seite, order=order)
        # Je Bild: Seitenzahl und Anteil des Balkens, mit Zeit
        self.context.add_init_script("""window.verlauf = []; setInterval(() => {
            const b = document.querySelector('[data-restzeit]'); if (!b) return;
            verlauf.push([performance.now(), document.querySelector('[data-punkte]').textContent, b.hidden ? -1 :
              b.firstElementChild.getBoundingClientRect().width / b.getBoundingClientRect().width]); }, 50)""")
        with mock.patch("builder.anbindung.einbettung.sperre", return_value=None):
            self.page.goto(self.url("/tafel/"))
            self.page.fill("#code", geraete.neuer_code(device))
            self.page.click("button.btn")
            punkte = self.page.locator("[data-punkte]")
            expect(punkte).to_have_text("2 / 2", timeout=15000)
            expect(self.page.locator(".tafel-webseite iframe")).to_be_visible()
            self.page.wait_for_timeout(2500)
            if os.environ.get("BILD"):
                self.page.screenshot(path=os.environ["BILD"])
            expect(punkte).to_have_text("1 / 2", timeout=15000)
        webseite = [(t, anteil) for t, seite, anteil in self.page.evaluate("verlauf") if seite == "2 / 2"]
        # Die Ladezeit zählt nicht mit: Der Balken beginnt mit der Webseite bei null und ist beim Wechsel voll
        self.assertLess(webseite[2][1], 0.2)
        self.assertGreater(webseite[-1][1], 0.9)
        self.assertGreater(webseite[-1][0] - webseite[0][0], 4500)
