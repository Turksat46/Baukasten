"""Prüft, ob die Befehle in .devcontainer/devcontainer.json auf vorhandene Dateien verweisen.

Ein Verweis auf eine fehlende Anforderungsdatei (-r datei.txt) lässt die Einrichtung des
Codespaces scheitern, ohne dass es ein Test merkt. Aufruf (in CI und lokal):

    python tools/devcontainer_pruefen.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / ".devcontainer" / "devcontainer.json"
# -r/--requirement datei sowie bash-Skripte, die ein Befehl startet
FILE_ARGS = re.compile(r"(?:-r|--requirement)\s+(\S+)|bash\s+(\S+)")


def _without_comments(text):
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))


def main():
    config = json.loads(_without_comments(CONFIG.read_text(encoding="utf-8")))
    problems = []
    for key in ("onCreateCommand", "postCreateCommand", "postStartCommand", "postAttachCommand"):
        command = config.get(key)
        if not isinstance(command, str):
            continue
        for match in FILE_ARGS.finditer(command):
            name = match.group(1) or match.group(2)
            if not (ROOT / name).is_file():
                problems.append(f"{key}: Datei „{name}“ fehlt")
    for problem in problems:
        print(problem)
    if problems:
        return 1
    print("devcontainer.json: alle Verweise vorhanden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
