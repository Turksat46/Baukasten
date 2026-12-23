"""Hilfe: zeigt das Handbuch und die Tafel-Anleitung in der Oberfläche an.

Die Markdown-Dateien in docs/ verweisen wie auf GitHub relativ aufeinander und auf docs/bilder/. In der
Oberfläche gelten andere Adressen; _links_anpassen übersetzt sie. Dokumente, die es hier nicht gibt
(Betriebshandbuch, Konzepte), bleiben als Text mit Dateinamen stehen statt als toter Link.
"""
import re
from functools import lru_cache
from pathlib import Path

import markdown
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse
from django.utils.translation import get_language
from django.utils.safestring import mark_safe
from markdown.extensions.toc import slugify_unicode

DOCS = Path(settings.BASE_DIR) / "docs"
HANDBOOK = DOCS / "HANDBUCH.md"
HANDBOOK_EN = DOCS / "HANDBOOK.en.md"
BOARDS = DOCS / "TAFELN.md"
BOARDS_EN = DOCS / "TAFELN.en.md"
# Dokumente mit eigener Seite in der Oberfläche: Dateiname -> Name der Adresse
PAGES = {HANDBOOK.name: "help", HANDBOOK_EN.name: "help", BOARDS.name: "help_boards", BOARDS_EN.name: "help_boards"}

IMAGE_TYPES = {".png": "image/png", ".svg": "image/svg+xml"}
IMG_RE = re.compile(r'(<img\b[^>]*?\bsrc=")([^"]+)(")')
LINK_RE = re.compile(r'<a href="([^"]+)">(.*?)</a>', re.S)
STATIC_PREFIX = "../builder/static/"


def _image_url(match):
    src = match.group(2)
    if src.startswith("bilder/"):
        src = reverse("help_image", args=[src.removeprefix("bilder/")])
    elif src.startswith(STATIC_PREFIX):
        src = static(src.removeprefix(STATIC_PREFIX))
    return match.group(1) + src + match.group(3)


def _link(match):
    target, label = match.groups()
    file_name, _sep, anchor = target.partition("#")
    if not file_name or re.match(r"[a-z][a-z0-9+.-]*:|/", file_name):
        return match.group(0)
    if file_name in PAGES:
        return f'<a href="{reverse(PAGES[file_name])}{"#" + anchor if anchor else ""}">{label}</a>'
    return f"{label} (<code>docs/{file_name}</code>)"


def _links_anpassen(html):
    return LINK_RE.sub(_link, IMG_RE.sub(_image_url, html))


@lru_cache(maxsize=8)
def _render(path, mtime):
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists"],
        extension_configs={"toc": {"slugify": slugify_unicode, "toc_depth": "2-3"}},
    )
    text = path.read_text(encoding="utf-8")
    # Erste Überschrift steht schon im Seitenkopf.
    if text.startswith("# "):
        text = text.split("\n", 1)[1]
    # Der Verweis auf die andere Sprachfassung hilft nur auf GitHub, hier wählt der Sprachumschalter.
    text = re.sub(r"^\[(English version|Deutsche Fassung)\]\([^)]*\)\n", "", text, flags=re.M)
    html = md.convert(text)
    return _links_anpassen(html), md.toc_tokens


def _document(german, english, language=None):
    language = (language or get_language() or "de").split("-", 1)[0]
    path = english if language == "en" else german
    if not path.exists():
        path, language = german, "de"
    if not path.exists():
        return "", [], language
    html, toc = _render(path, path.stat().st_mtime_ns)
    return html, toc, language


def handbook(language=None):
    """Gibt (html, toc_tokens, language) zurück; neu gerendert bei Dateiänderung."""
    return _document(HANDBOOK, HANDBOOK_EN, language)


@login_required
def help_page(request):
    html, toc, language = handbook()
    return render(request, "builder/help.html", {
        # Handbuch aus dem Repository (docs/), nicht aus Eingaben
        "handbook": mark_safe(html), "toc": toc, "handbook_language": language,  # nosec B308 B703
    })


@login_required
def boards_page(request):
    """Anleitung für Bildschirme in der Halle (docs/TAFELN.md)."""
    html, toc, language = _document(BOARDS, BOARDS_EN)
    return render(request, "builder/help.html", {
        "boards": True,
        "handbook": mark_safe(html), "toc": toc, "handbook_language": language,  # nosec B308 B703
    })


@login_required
def image(request, name):
    """Bild aus docs/bilder/. Nur Namen, die dort wirklich liegen, nie ein Pfad aus der Adresse."""
    for path in (DOCS / "bilder").iterdir():
        if path.name == name and path.suffix in IMAGE_TYPES:
            response = FileResponse(path.open("rb"), content_type=IMAGE_TYPES[path.suffix])
            response["Cache-Control"] = "private, max-age=3600"
            return response
    raise Http404
