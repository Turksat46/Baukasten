"""Doku aktuell halten: erzeugte Abschnitte und Prüfungen gegen den Code.

    python manage.py doku aktualisieren   # erzeugte Abschnitte neu schreiben
    python manage.py doku pruefen         # alles prüfen (läuft auch als Test)

Erzeugte Abschnitte stehen zwischen Markierungen und werden nie von Hand geändert:

    <!-- auto:anzahl-bausteine -->45<!-- /auto:anzahl-bausteine -->

Geprüft wird, was von Hand geschrieben bleibt, aber zum Code passen muss:
- jede Umgebungsvariable aus config/settings.py steht in beiden Handbüchern,
- jede Kennzahl aus builder/metrics.py steht im Betriebshandbuch,
- jeder Standard-Baustein steht in der Bausteintabelle beider Handbücher,
- deutsche und englische Fassung (Handbuch, Tafeln) haben dieselbe Gliederung und dieselben Bilder,
- interne Verweise (#anker) und Verweise auf Dateien im Repository gehen ins Leere nicht,
- Grenzen im Handbuch, die eine Funktion inzwischen aufhebt (GRENZEN unten).
"""
import ast
import re
from itertools import zip_longest
from pathlib import Path

from django.conf import settings
from django.utils import translation
from django.utils.translation import gettext
from markdown.extensions.toc import slugify_unicode

ROOT = Path(settings.BASE_DIR)
DE = ROOT / "docs" / "HANDBUCH.md"
EN = ROOT / "docs" / "HANDBOOK.en.md"
BETRIEB = ROOT / "docs" / "BETRIEB.md"
# Dokumente in zwei Sprachen: gleiche Gliederung, gleich viele Codeblöcke und Tabellenzeilen je Abschnitt
TRANSLATED = [(DE, EN), (ROOT / "docs" / "TAFELN.md", ROOT / "docs" / "TAFELN.en.md")]
DOCS = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "SECURITY.md",
        *sorted((ROOT / "docs").glob("*.md")),
        *sorted((ROOT / "docs" / "adr").glob("*.md")),
        *sorted((ROOT / "docs" / "anleitungen").glob("*.md")),
        *(ROOT / folder / "README.md" for folder in (
            "beispiele/werk", "clients/python", "k8s/lokal/plattform", "plugins/beispiel", "plugins/maschinendaten"))]
MARK = re.compile(r"<!-- auto:(?P<name>[a-z0-9-]+) -->(?P<body>.*?)<!-- /auto:(?P=name) -->", re.S)
# Umgebungsvariablen, die bewusst nicht im Handbuch stehen
ENV_INTERNAL = {"DEMO_DATASOURCE_FILE"}
# Grenzen, die eine Funktion inzwischen aufhebt: (Datei, Satz, der nicht mehr dastehen darf, Begründung)
GRENZEN = [
    (DE, "nicht pro Seite", "Seitenrechte gibt es (Seite → „Sichtbar für“)"),
    (EN, "not per page", "page permissions exist (page → “Visible to”)"),
    (DE, "Bei Fehlern gibt es keine\n  E-Mail", "Alarmierung per E-Mail gibt es (ALERT_CHANNEL)"),
    (EN, "no e-mail", "alerting by e-mail exists (ALERT_CHANNEL)"),
]


# ---------------------------------------------------------------- erzeugte Abschnitte


def _block_count(_lang):
    from .bausteine.blocks import REGISTRY

    return str(len(REGISTRY))


def _field_list(fields):
    return ", ".join(f"`{f['key']}`" for f in fields) or "–"


def _block_reference(_lang):
    """Technische Referenz aller Standard-Bausteine (Schlüssel, Gruppe, Einstellungen)."""
    from .bausteine.blocks import REGISTRY, _attach_where

    _attach_where()  # ergänzt die Einstellung „where“ (Bedingungen), wie im Designer
    translation.activate("de")
    lines = ["| Schlüssel | Baustein | Gruppe | Einstellungen | Interaktiv |", "|---|---|---|---|---|"]
    for key, block in sorted(REGISTRY.items(), key=lambda item: (item[1].category, item[0])):
        lines.append(f"| `{key}` | {block.label} | {block.category} | {_field_list(block.fields)} | "
                     f"{'ja' if block.action else ''} |")
    return "\n" + "\n".join(lines) + "\n"


GENERATORS = {
    "anzahl-bausteine": _block_count,
    "baustein-referenz": _block_reference,
}


def _render(path, text):
    lang = "en" if path.name.endswith(".en.md") else "de"

    def replace(match):
        generator = GENERATORS.get(match.group("name"))
        if generator is None:
            return match.group(0)
        name = match.group("name")
        return f"<!-- auto:{name} -->{generator(lang)}<!-- /auto:{name} -->"

    return MARK.sub(replace, text)


def update(write=True):
    """Schreibt alle erzeugten Abschnitte neu. Gibt die geänderten Dateien zurück."""
    changed = []
    for path in DOCS:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        new = _render(path, text)
        if new != text:
            changed.append(path)
            if write:
                path.write_text(new, encoding="utf-8", newline="\n")
    return changed


# ---------------------------------------------------------------- Prüfungen


def env_names():
    """Namen der Umgebungsvariablen in config/settings.py (über den Syntaxbaum, ohne Ausführen)."""
    tree = ast.parse((ROOT / "config" / "settings.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            on_environ = isinstance(func, ast.Attribute) and getattr(func.value, "attr", None) == "environ"
            if (name == "get" and on_environ) or name in ("env_bool", "env_list"):
                names.add(node.args[0].value)
        if (isinstance(node, ast.Subscript) and getattr(node.value, "attr", None) == "environ"
                and isinstance(node.slice, ast.Constant)):
            names.add(node.slice.value)
    return {n for n in names if isinstance(n, str)}


def _headings(text):
    """Überschriften außerhalb von Codeblöcken: (Ebene, Text)."""
    result, fenced = [], False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and (match := re.match(r"^(#{1,6})\s+(.*?)\s*#*$", line)):
            result.append((len(match.group(1)), match.group(2)))
    return result


def _outline(text):
    """Je Überschrift: (Ebene, Codeblöcke, Tabellenzeilen, Titel) bis zur nächsten Überschrift.

    Übersetzungen ändern die Wörter, aber nicht die Zahl der Codeblöcke und Tabellenzeilen;
    so fällt auch ein fehlender Abschnitt auf, den ein zusätzlicher an anderer Stelle ausgleicht."""
    sections, fenced = [], False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
            if fenced and sections:
                sections[-1][1] += 1
        elif not fenced and (match := re.match(r"^(#{1,6})\s+(.*?)\s*#*$", line)):
            sections.append([len(match.group(1)), 0, 0, match.group(2)])
        elif not fenced and sections and line.startswith("|"):
            sections[-1][2] += 1
    return [tuple(section) for section in sections]


def _anchors(text):
    return {slugify_unicode(re.sub(r"[`*_]", "", title), "-") for _level, title in _headings(text)}


def _links(text):
    fenced, result = False, []
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            result += re.findall(r"\]\(([^)\s]+)\)", line)
            result += re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', line)
    return result


def _check_links(path, text):
    problems = []
    anchors = _anchors(text)
    for target in _links(text):
        if target.startswith(("http://", "https://", "mailto:", "data:")):
            continue
        file_part, _sep, anchor = target.partition("#")
        if not file_part:
            if anchor and anchor not in anchors:
                problems.append(f"{path.relative_to(ROOT)}: Verweis auf #{anchor} – diese Überschrift gibt es nicht")
            continue
        linked = (path.parent / file_part).resolve()
        if not linked.exists():
            problems.append(f"{path.relative_to(ROOT)}: Verweis auf {file_part} – Datei fehlt")
        elif anchor and linked.suffix == ".md" and anchor not in _anchors(linked.read_text(encoding="utf-8")):
            problems.append(f"{path.relative_to(ROOT)}: Verweis auf {file_part}#{anchor} – Überschrift fehlt")
    return problems


def _compare_outlines(german, english):
    """Erste Stelle, an der die Gliederung von Original und Übersetzung auseinanderläuft."""
    if not english.exists():
        return [f"{german.name}: die englische Fassung {english.name} fehlt"]
    pairs = zip_longest(_outline(german.read_text(encoding="utf-8")), _outline(english.read_text(encoding="utf-8")))
    for i, (a, b) in enumerate(pairs, start=1):
        if a is None or b is None or a[:3] != b[:3]:
            return [f"{german.name} / {english.name}: Gliederung DE/EN weicht ab bei Abschnitt {i}: "
                    f"„{a[3] if a else '–'}“ / “{b[3] if b else '–'}” "
                    "(Ebene, Codeblöcke oder Tabellenzeilen unterscheiden sich)"]
    return []


def _block_table(text, heading):
    start = text.find(heading)
    if start < 0:
        return ""
    end = text.find("\n### ", start + len(heading))
    return text[start:end if end > 0 else None]


def check():
    """Alle Prüfungen. Gibt eine Liste verständlicher Probleme zurück (leer = alles gut)."""
    from .bausteine.blocks import REGISTRY

    problems = [f"{path.relative_to(ROOT)}: erzeugte Abschnitte veraltet – python manage.py doku aktualisieren"
                for path in update(write=False)]
    de, en = DE.read_text(encoding="utf-8"), EN.read_text(encoding="utf-8")

    for name in sorted(env_names() - ENV_INTERNAL):
        for path, text in ((DE, de), (EN, en)):
            if f"`{name}`" not in text and not re.search(rf"`{re.escape(name)}[`_*,]", text):
                problems.append(f"{path.name}: Umgebungsvariable `{name}` aus config/settings.py fehlt")

    betrieb = BETRIEB.read_text(encoding="utf-8")
    metrics_source = (ROOT / "builder" / "metrics.py").read_text(encoding="utf-8")
    for metric in sorted(set(re.findall(r'gauge\("(baukasten_[a-z0-9_]+)"', metrics_source))):
        if metric not in betrieb:
            problems.append(f"BETRIEB.md: Kennzahl `{metric}` aus builder/metrics.py fehlt")

    tables = {"de": _block_table(de, "### Bausteine\n"), "en": _block_table(en, "### Blocks\n")}
    for key, block in REGISTRY.items():
        with translation.override("de"):
            label_de = gettext(block.label)
        with translation.override("en"):
            label_en = gettext(block.label)
        if label_de not in tables["de"]:
            problems.append(f"HANDBUCH.md: Baustein „{label_de}“ ({key}) fehlt in der Tabelle „Bausteine“")
        if label_en not in tables["en"]:
            problems.append(f"HANDBOOK.en.md: block “{label_en}” ({key}) is missing from “Blocks”")

    for german, english in TRANSLATED:
        problems += _compare_outlines(german, english)
        if english.exists():
            images = [{link for link in _links(path.read_text(encoding="utf-8")) if link.startswith("bilder/")}
                      for path in (german, english)]
            problems += [f"{german.name} / {english.name}: Bild {name} steht nur in einer Sprachfassung"
                         for name in sorted(images[0] ^ images[1])]

    for path in DOCS:
        if path.exists():
            problems += _check_links(path, path.read_text(encoding="utf-8"))

    for path, phrase, reason in GRENZEN:
        if phrase in path.read_text(encoding="utf-8"):
            problems.append(f"{path.name}: „{phrase.strip()}“ stimmt nicht mehr – {reason}")
    return problems
