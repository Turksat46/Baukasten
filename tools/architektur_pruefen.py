"""Prüft die Ordnung in builder/ gegen docs/MODULKARTE.md (läuft in der CI, ohne Django).

    python tools/architektur_pruefen.py

Geprüft wird:
1. Jedes Modul in builder/ steht in der Modulkarte (und jedes dort genannte Modul gibt es).
2. Direkt in builder/ liegen nur die Dateien aus OBEN; alles andere gehört in einen Bereich.
3. Ein Bereich importiert nur Bereiche aus tieferen Schichten (SCHICHTEN). Bereiche derselben
   obersten Schicht (Eingänge) dürfen sich gegenseitig nutzen. Bestehende Ausnahmen stehen in
   AUSNAHMEN; neue kommen nur mit Begründung dazu, besser wird der Import aufgelöst.
4. Neuer Code nutzt die neuen Pfade, nicht die alten aus builder/alte_pfade.py.

Exit-Code 1 mit einer Liste der Probleme, sonst 0.
"""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "builder"
KARTE = ROOT / "docs" / "MODULKARTE.md"

# Höhere Zahl = höhere Schicht. Importe gehen nur nach unten.
SCHICHTEN = {
    "schnittstellen": 4, "entwurf": 4, "laufzeit": 4,  # Eingänge
    "appformat": 3,
    "bausteine": 2,
    "scripting": 1,
    "anbindung": 0.5,
    "kern": 0,
}
EINGAENGE = 4

# Was direkt in builder/ liegen darf: Django-Verdrahtung, öffentliche Schnittstelle für Erweiterungen
# (models, hooks, sdk, testing) und Betrieb. Grundlage: darf keinen Bereich importieren.
OBEN = {"__init__", "admin", "alte_pfade", "apps", "doku", "hooks", "metrics", "middleware", "models",
        "release_notes", "testing", "urls"}
GRUNDLAGE = {"builder.models", "builder.hooks"}

# Bekannte Importe gegen die Schichtung, alle erst beim Aufruf einer Funktion (nicht beim Laden).
AUSNAHMEN = {
    ("builder.kern.app_i18n", "builder.bausteine.blocks"),  # Texte der Bausteine zum Übersetzen
    ("builder.kern.forms", "builder.anbindung.datasources"),  # Auswahl aus einer Abfrage
    ("builder.kern.forms", "builder.scripting.triggers"),  # Formular-Auslöser von Skripten
    ("builder.kern.security", "builder.anbindung.plugins"),  # erlaubte Hosts der Plugins für die CSP
    ("builder.anbindung.plugins", "builder.bausteine.blocks"),  # Plugins melden Bausteine an
}


def _module_name(path):
    parts = list(path.relative_to(ROOT).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _modules():
    """Alle Module von builder/, ohne Tests, Migrationen, Befehle und Baustein-Ordner."""
    found = {}
    for path in sorted(BUILDER.rglob("*.py")):
        rel = path.relative_to(BUILDER).parts
        if rel[0] in ("tests", "migrations", "management", "templatetags") or path.name.startswith("test_"):
            continue
        if rel[0] == "bausteine" and len(rel) > 2:  # builder/bausteine/<name>/…: je Baustein ein Ordner
            continue
        found[_module_name(path)] = path
    return found


def _bereich(module):
    parts = module.split(".")
    if len(parts) >= 3 and parts[1] in SCHICHTEN:
        return parts[1]
    if len(parts) == 2 and parts[1] in SCHICHTEN:  # das Paket selbst
        return parts[1]
    return None


def _imports(path, module):
    """(Zielmodul, Zeile) für jeden Import nach builder.*, auch in Funktionen."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    package = module if path.name == "__init__.py" else module.rsplit(".", 1)[0]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, node.lineno
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = package.split(".")
                parts = parts[:len(parts) - (node.level - 1)]
                base = ".".join(parts + ([base] if base else []))
            for alias in node.names:
                yield f"{base}.{alias.name}", node.lineno
            yield base, node.lineno


def _alte_pfade():
    text = (BUILDER / "alte_pfade.py").read_text(encoding="utf-8")
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "BEREICHE":
            bereiche = ast.literal_eval(node.value)
            return {f"builder.{m}" for module in bereiche.values() for m in module}
    raise SystemExit("builder/alte_pfade.py: BEREICHE nicht gefunden")


def _karte(modules):
    """1. Modulkarte vollständig und ohne Leichen."""
    problems = []
    genannt = set(re.findall(r"`(builder/[\w/]+\.py)`", KARTE.read_text(encoding="utf-8")))
    for path in modules.values():
        rel = path.relative_to(ROOT).as_posix()
        if path.name != "__init__.py" and rel not in genannt:
            problems.append(f"{rel}: fehlt in docs/MODULKARTE.md (eine Zeile: wofür, was gehört hierher)")
    for rel in sorted(genannt):
        if not (ROOT / rel).exists():
            problems.append(f"docs/MODULKARTE.md nennt {rel}, die Datei gibt es nicht")
    return problems


def _oben():
    """2. Direkt in builder/ nur das Nötige."""
    return [f"builder/{path.name}: gehört in einen Bereich (siehe docs/MODULKARTE.md)"
            for path in sorted(BUILDER.glob("*.py")) if path.stem not in OBEN]


def _erlaubt(module, target):
    quelle, ziel = _bereich(module), _bereich(target)
    if not quelle or not ziel or quelle == ziel:
        return True
    if SCHICHTEN[quelle] == SCHICHTEN[ziel] == EINGAENGE or SCHICHTEN[ziel] < SCHICHTEN[quelle]:
        return True
    return any(module == von and (target == nach or target.startswith(nach + ".") or nach.startswith(target + "."))
               for von, nach in AUSNAHMEN)


def _importe(modules, alt):
    """3. Schichten und 4. neue Pfade, innerhalb von builder/."""
    problems = []
    for module, path in modules.items():
        where = path.relative_to(ROOT)
        for target, line in _imports(path, module):
            if target in alt:
                problems.append(f"{where}:{line}: alter Pfad {target}, bitte den neuen nutzen")
            elif module in GRUNDLAGE and _bereich(target):
                problems.append(f"{where}:{line}: {module} ist Grundlage und darf {target} nicht importieren")
            elif not _erlaubt(module, target):
                problems.append(f"{where}:{line}: {_bereich(module)} darf {_bereich(target)} nicht importieren "
                                f"({target}); Schichten in docs/MODULKARTE.md")
    return problems


def _aussen(alt):
    """4. Alte Pfade auch außerhalb von builder/ (Einstellungen, Erweiterungen, Beispiel-Plugin)."""
    problems = []
    for folder in ("config", "extensions", "plugins", "tools"):
        for path in (ROOT / folder).rglob("*.py"):
            if path == Path(__file__).resolve():
                continue
            for target, line in _imports(path, _module_name(path)):
                if target in alt:
                    problems.append(f"{path.relative_to(ROOT)}:{line}: alter Pfad {target}, bitte den neuen nutzen")
    return problems


def pruefen():
    modules, alt = _modules(), _alte_pfade()
    return sorted(set(_karte(modules) + _oben() + _importe(modules, alt) + _aussen(alt)))


if __name__ == "__main__":
    found = pruefen()
    for problem in found:
        print(problem)
    if found:
        print(f"\n{len(found)} Problem(e). Überblick und Regeln: docs/MODULKARTE.md")
        sys.exit(1)
    print("Architektur in Ordnung.")
