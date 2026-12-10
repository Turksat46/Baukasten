"""Tooltips der Diagramme: Jedes Diagrammteil trägt Beschriftung und Wert für chart_tips.js.

Das Verhalten im Browser (Hovern, Tippen, Tastatur) prüft test_browser.BrowserSmokeTests."""
import json
from pathlib import Path

from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.test import RequestFactory
from django.urls import reverse

from ..bausteine.blocks import make_block, prep_line
from ..models import App, Page
from .base import Base


class DiagrammTooltipTests(Base):
    def page(self, app, *blocks):
        page = Page.objects.create(app=app, title="Tooltips", slug="tooltips", layout=list(blocks))
        self.client.force_login(self.designer)
        response = self.client.get(reverse("page", args=[app.slug, page.slug]))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_script_on_every_page(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("home")), "builder/chart_tips.js")
        source = Path(finders.find("builder/chart_tips.js")).read_text(encoding="utf-8")
        for needed in ('role", "tooltip"', "aria-live", "aria-describedby", "Escape", "ArrowRight"):
            self.assertIn(needed, source)

    def test_bar_donut_timeline_and_line(self):
        slug = self.entity.slug
        html = self.page(
            self.app,
            make_block("chart", label="Balken", entity=slug, field="kategorie"),
            make_block("donut", label="Kreis", entity=slug, field="kategorie"),
            make_block("timeline", label="Verlauf", entity=slug, field="anschaffung"),
            make_block("line", label="Linie", entity=slug, aggregate="avg", field="preis", unit="€"),
        )
        self.assertIn('class="bar-row" data-tip="', html)
        self.assertRegex(html, r'class="donut-segment seg-1"[^>]* data-tip="[^"]+" data-tip-value="\d+" data-tip-note="\d+ %"')
        self.assertRegex(html, r'<svg class="donut"[^>]*tabindex="0" data-tip-group>')
        self.assertRegex(html, r'class="columns"[^>]*tabindex="0" data-tip-group')
        self.assertRegex(html, r'class="column[^"]*"[^>]* data-tip="[^"]+" data-tip-value="\d+"')
        # Linie: Wert mit Einheit, Monate ohne Wert ohne Einheit; Gruppe für die Pfeiltasten
        self.assertRegex(html, r'<div class="line-hits" tabindex="0" role="group" aria-label="Linie" data-tip-group>')
        self.assertRegex(html, r'data-tip-value="[\d.,]+ €"')
        self.assertIn('data-tip-value="–"', html)
        self.assertNotIn('data-tip-value="– €"', html)
        # Rückfall ohne JavaScript bleibt: das native title
        self.assertRegex(html, r'<span title="[^"]+" data-tip=')

    def test_line_marks_anomalies_for_the_tooltip(self):
        ctx = prep_line(RequestFactory().get("/"), self.app, make_block("line", entity=self.entity.slug))
        self.assertTrue(all(e["anomaly"] is False for e in ctx["entries"]))

    def test_data_science_blocks(self):
        call_command("beispiel_datascience", verbosity=0)
        app = App.objects.get(slug="datascience")
        html = self.page(
            app,
            {"id": "bsc", "type": "scatter", "width": 6, "props": {
                "title": "Streu", "entity": "chargen", "x_field": "temperatur", "y_field": "ausschuss"}},
            {"id": "bbx", "type": "boxplot", "width": 6, "props": {
                "title": "Box", "entity": "chargen", "field": "ausschuss", "group_field": "werk"}},
            {"id": "bhm", "type": "heatmap", "width": 6, "props": {
                "title": "Heat", "entity": "chargen", "mode": "crosstab", "row_field": "werk", "col_field": "status"}},
            {"id": "bhi", "type": "histogram", "width": 6, "props": {
                "title": "Histo", "entity": "chargen", "field": "ausschuss"}},
            {"id": "bsp", "type": "spec_chart", "width": 6, "props": {
                "title": "Spec", "entity": "chargen", "spec": json.dumps(
                    {"mark": "line", "encoding": {"x": {"field": "werk"}, "y": {"field": "ausschuss", "aggregate": "avg"}}})}},
            {"id": "bsb", "type": "spec_chart", "width": 6, "props": {
                "title": "Spec Balken", "entity": "chargen", "spec": json.dumps(
                    {"mark": "bar", "encoding": {"x": {"field": "werk"}}})}},
        )
        self.assertRegex(html, r'class="scatter-dot[^"]*" data-tip="[^"]+" data-tip-value="[^"]+ = [^"]+ · [^"]+ = [^"]+"')
        self.assertRegex(html, r'<a href="[^"]*" aria-label="[^"]+">\s*<circle')
        self.assertRegex(html, r'class="boxplot-track"[^>]*tabindex="0"[^>]*data-tip-value="Median ')
        self.assertRegex(html, r'class="heat-cell[^"]*" title="[^"]+" data-tip="[^"]+"')
        self.assertRegex(html, r'class="bar-row histogram-row"[^>]*data-tip="[^"]+" data-tip-value="\d+ \(\d+ %\)"')
        self.assertRegex(html, r'<div class="line-hits" tabindex="0" role="group" aria-label="Spec" data-tip-group><span data-tip=')
        self.assertRegex(html, r'<div class="bar-row" data-tip="[^"]+" data-tip-value="\d+">')
